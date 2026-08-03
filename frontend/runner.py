"""
TestHub Automation Studio — test runner.

Discovers .data.ts / .test.ts files inside the framework paths and executes
Playwright specs with live, line-by-line output streaming (SSE) so the
frontend can render a real CLI view.

Command executed (exactly as specified, placeholders filled from the UI):
    npx cross-env ENVIRONMENT=<env> playwright test src/tests/<asset>/<service>.test.ts
run from the framework repo root (derived from the configured Test Script path).
"""

import json
import os
import re
import queue
import shlex
import shutil
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path

ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07')

RUNS = {}          # run_id -> {'proc', 'queues', 'done', 'exit', 'lines', 'report'}

# REL-2: RUNS grew forever — every process handle, queue and captured line was
# retained for the life of the Studio. Completed runs are evicted oldest-first
# once the cap is reached, so a long session cannot leak indefinitely.
MAX_RETAINED_RUNS = 20

# REL-4: a hung Playwright run used to occupy its slot forever. Hard ceiling.
RUN_TIMEOUT_S = int(os.environ.get('TESTHUB_RUN_TIMEOUT_S', '1800'))


def _evict_finished_runs() -> None:
    finished = [rid for rid, r in RUNS.items() if r.get('done')]
    while len(RUNS) > MAX_RETAINED_RUNS and finished:
        RUNS.pop(finished.pop(0), None)


# ───────────────────────── discovery ─────────────────────────

def repo_root_from_spec(spec_path: str) -> Path:
    """
    C:/.../testhub-api-quality-accelerator/src/tests → repo root is the folder
    containing 'src'. Fallback: two levels up from the tests folder.
    """
    p = Path(spec_path)
    for parent in [p] + list(p.parents):
        if parent.name.lower() == 'src':
            return parent.parent
    return p.parent.parent if len(p.parents) >= 2 else p


def list_assets(spec_path: str, request_path: str | None = None) -> dict:
    """Walk the framework folders and return every asset's test + data files."""
    root = repo_root_from_spec(spec_path)
    tests_dir = Path(spec_path)
    out, assets = {'repoRoot': str(root), 'assets': []}, {}

    if tests_dir.is_dir():
        for f in sorted(tests_dir.rglob('*.test.ts')):
            asset = f.parent.name if f.parent != tests_dir else '(root)'
            rel = f.relative_to(root).as_posix() if root in f.parents else f.as_posix()
            assets.setdefault(asset, {'asset': asset, 'tests': [], 'data': []})
            assets[asset]['tests'].append({'name': f.name, 'service': f.name.replace('.test.ts', ''),
                                           'rel': rel, 'abs': str(f),
                                           'mtime': int(f.stat().st_mtime)})
    if request_path and Path(request_path).is_dir():
        for f in sorted(Path(request_path).rglob('*.data.ts')):
            asset = f.parent.name
            assets.setdefault(asset, {'asset': asset, 'tests': [], 'data': []})
            assets[asset]['data'].append({'name': f.name, 'abs': str(f),
                                          'mtime': int(f.stat().st_mtime)})
    out['assets'] = sorted(assets.values(), key=lambda a: a['asset'])
    return out


def read_file(abs_path: str, spec_path: str, request_path: str | None) -> str | None:
    """Safe read: only .ts files inside the configured framework folders.

    SEC-3: containment was `str(p).startswith(str(a))`, which is a STRING prefix
    test, not a path test — '/repo/src/tests-evil/x.ts' passes as inside
    '/repo/src/tests'. `is_relative_to` compares path components.

    NOTE: app.py's /api/tests/file no longer calls this with caller-supplied
    roots (SEC-2); it validates against REPO_ROOT itself. This function is kept
    correct for any internal caller.
    """
    p = Path(abs_path).resolve()
    allowed = [Path(spec_path).resolve()]
    if request_path:
        allowed.append(Path(request_path).resolve())
    if not any(p.is_relative_to(a) for a in allowed):
        return None
    if p.suffix != '.ts' or not p.is_file():
        return None
    return p.read_text(encoding='utf-8', errors='replace')


# ───────────────────────── execution ─────────────────────────

def _resolve_npx() -> str | None:
    """Locate npx without a shell. On Windows it is npx.cmd, which is exactly
    what `shell=True` used to resolve for us."""
    for name in ('npx.cmd', 'npx') if os.name == 'nt' else ('npx',):
        found = shutil.which(name)
        if found:
            return found
    return None


def start_run(rel_test_path: str, environment: str, repo_root: str) -> str:
    """Spawn the playwright run; returns a run id whose output can be streamed.

    SEC-5: this used to build ONE STRING and hand it to `shell=True`, with
    `shlex.quote` applied only when `os.name != 'nt'`. On Windows the
    caller-supplied test path went in raw, so rel = 'x.test.ts & whoami'
    executed. Chained with the CSRF hole (SEC-4) that was remote code execution
    on a tester's machine — and Windows is a first-class target here
    (build_exe.bat, the PyInstaller spec, the .bat launcher all ship).

    Now: an argv list with shell=False. No quoting, no interpolation, no shell to
    inject into on any platform.

    REL-1: `shell=False` also fixes stop. Previously terminate() killed the shell
    and left npx/playwright orphaned. start_new_session puts the child in its own
    process group so stop_run can signal the whole tree.
    """
    env_name = re.sub(r'[^A-Za-z0-9_-]', '', environment or 'dev').lower()
    rel = rel_test_path.replace('\\', '/')

    npx = _resolve_npx()
    run_id = uuid.uuid4().hex[:12]
    q = queue.Queue()

    if npx is None:
        RUNS[run_id] = {'proc': None, 'queues': [], 'lock': threading.Lock(),
                        'lines': ['[runner] npx not found on PATH — install Node.js 18+'],
                        'done': True, 'exit': -1, 'report': None}
        return run_id

    argv = [npx, 'cross-env', f'ENVIRONMENT={env_name}', 'playwright', 'test', rel]

    q.put('$ ' + ' '.join(shlex.quote(a) for a in argv))   # display only
    q.put(f'  (cwd: {repo_root})')
    q.put('')

    child_env = dict(os.environ)
    child_env['FORCE_COLOR'] = '0'          # clean text for the CLI window
    child_env['CI'] = '1'                    # non-interactive playwright output

    popen_kw = {}
    if os.name != 'nt':
        popen_kw['start_new_session'] = True          # own process group -> killpg
    else:
        popen_kw['creationflags'] = getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)

    try:
        proc = subprocess.Popen(
            argv,
            cwd=repo_root,
            shell=False,                     # SEC-5 — never a shell
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=child_env,
            bufsize=1,
            **popen_kw,
        )
    except Exception as e:
        RUNS[run_id] = {'proc': None, 'queues': [], 'lock': threading.Lock(),
                        'lines': [f'[runner] failed to start: {e}'],
                        'done': True, 'exit': -1, 'report': None}
        return run_id

    # REL-3: one shared queue meant one consumer. Two browser tabs streaming the
    # same run each stole half the lines, and a reconnect lost everything already
    # drained. Every consumer now gets its own queue, fed from a replay buffer so
    # a late or reconnecting subscriber sees the run from the beginning.
    seeded = []
    while True:
        try:
            seeded.append(q.get_nowait())
        except queue.Empty:
            break

    RUNS[run_id] = {'proc': proc, 'queues': [], 'lines': list(seeded),
                    'done': False, 'exit': None, 'report': None,
                    'lock': threading.Lock()}
    _evict_finished_runs()

    report_re = re.compile(r'(?:Ortoni Report generated at|report[:\s]+)\s*(.+?\.html)', re.IGNORECASE)

    def _broadcast(run_id, item):
        run = RUNS.get(run_id)
        if not run:
            return
        with run['lock']:
            if item is not None:
                run['lines'].append(item)
            for cq in list(run['queues']):
                cq.put(item)

    def pump():
        deadline = time.monotonic() + RUN_TIMEOUT_S
        try:
            for line in proc.stdout:
                clean = ANSI.sub('', line.rstrip('\n'))
                m = report_re.search(clean)
                if m:
                    RUNS[run_id]['report'] = m.group(1).strip().strip('"')
                _broadcast(run_id, clean)
                if time.monotonic() > deadline:
                    # REL-4: hard ceiling. Kill the tree, do not just stop reading.
                    _broadcast(run_id, f'[runner] run exceeded {RUN_TIMEOUT_S}s — terminating')
                    stop_run(run_id)
                    break
            proc.wait()
        finally:
            run = RUNS.get(run_id)
            if run is not None:
                run['exit'] = proc.returncode
                run['done'] = True
            _broadcast(run_id, None)         # end-of-stream sentinel
            _evict_finished_runs()

    threading.Thread(target=pump, daemon=True).start()
    return run_id


def stream(run_id: str):
    """SSE generator. Each caller gets its OWN queue, pre-seeded with everything
    already emitted (REL-3), so multiple tabs and reconnects both work."""
    run = RUNS.get(run_id)
    if not run:
        yield 'event: end\ndata: {"exit": -1, "error": "unknown run"}\n\n'
        return

    my_q = queue.Queue()
    with run['lock']:
        backlog = list(run['lines'])
        already_done = run['done']
        run['queues'].append(my_q)

    try:
        for line in backlog:
            yield 'data: ' + json.dumps({'line': line}) + '\n\n'
        if already_done:
            yield ('event: end\ndata: '
                   + json.dumps({'exit': run['exit'], 'report': run.get('report')}) + '\n\n')
            return

        while True:
            try:
                line = my_q.get(timeout=30)
            except queue.Empty:
                yield ': keepalive\n\n'
                continue
            if line is None:
                yield ('event: end\ndata: '
                       + json.dumps({'exit': run['exit'], 'report': run.get('report')}) + '\n\n')
                return
            yield 'data: ' + json.dumps({'line': line}) + '\n\n'
    finally:
        with run['lock']:
            if my_q in run['queues']:
                run['queues'].remove(my_q)


def stop_run(run_id: str) -> bool:
    run = RUNS.get(run_id)
    if not run or run['done'] or not run['proc']:
        return False
    try:
        if os.name == 'nt':
            # argv form, no shell — the PID is ours, but keep it out of a shell anyway.
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(run['proc'].pid)],
                           capture_output=True)
        else:
            # REL-1: terminate() only ever killed the shell, leaving npx ->
            # playwright -> workers running. start_new_session() gave the child
            # its own process group, so signal the GROUP and the tree dies.
            try:
                os.killpg(os.getpgid(run['proc'].pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                run['proc'].terminate()
        return True
    except Exception:
        return False
