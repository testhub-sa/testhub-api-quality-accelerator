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
import signal
import subprocess
import threading
import uuid
from pathlib import Path

ANSI = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07')

RUNS = {}          # run_id -> {'proc', 'queue', 'done', 'exit'}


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
    """Safe read: only files inside the configured framework folders."""
    p = Path(abs_path).resolve()
    allowed = [Path(spec_path).resolve()]
    if request_path:
        allowed.append(Path(request_path).resolve())
    if not any(str(p).startswith(str(a)) for a in allowed):
        return None
    if p.suffix != '.ts' or not p.is_file():
        return None
    return p.read_text(encoding='utf-8', errors='replace')


# ───────────────────────── execution ─────────────────────────

def start_run(rel_test_path: str, environment: str, repo_root: str) -> str:
    """Spawn the playwright run; returns a run id whose output can be streamed."""
    env_name = re.sub(r'[^A-Za-z0-9_-]', '', environment or 'dev').lower()
    rel = rel_test_path.replace('\\', '/')
    cmd = f'npx cross-env ENVIRONMENT={env_name} playwright test {shlex.quote(rel) if os.name != "nt" else rel}'

    run_id = uuid.uuid4().hex[:12]
    q = queue.Queue()
    q.put(f'$ {cmd}')
    q.put(f'  (cwd: {repo_root})')
    q.put('')

    child_env = dict(os.environ)
    child_env['FORCE_COLOR'] = '0'          # clean text for the CLI window
    child_env['CI'] = '1'                    # non-interactive playwright output

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=repo_root,
            shell=True,                      # resolves npx on Windows (npx.cmd)
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=child_env,
            bufsize=1,
        )
    except Exception as e:
        q.put(f'[runner] failed to start: {e}')
        RUNS[run_id] = {'proc': None, 'queue': q, 'done': True, 'exit': -1}
        return run_id

    RUNS[run_id] = {'proc': proc, 'queue': q, 'done': False, 'exit': None, 'report': None}

    report_re = re.compile(r'(?:Ortoni Report generated at|report[:\s]+)\s*(.+?\.html)', re.IGNORECASE)

    def pump():
        for line in proc.stdout:
            clean = ANSI.sub('', line.rstrip('\n'))
            m = report_re.search(clean)
            if m:
                RUNS[run_id]['report'] = m.group(1).strip().strip('"')
            q.put(clean)
        proc.wait()
        RUNS[run_id]['exit'] = proc.returncode
        RUNS[run_id]['done'] = True
        q.put(None)                          # end-of-stream sentinel

    threading.Thread(target=pump, daemon=True).start()
    return run_id


def stream(run_id: str):
    """Generator of SSE events for a run's output."""
    run = RUNS.get(run_id)
    if not run:
        yield 'event: end\ndata: {"exit": -1, "error": "unknown run"}\n\n'
        return
    q = run['queue']
    while True:
        try:
            line = q.get(timeout=30)
        except queue.Empty:
            yield ': keepalive\n\n'
            continue
        if line is None:
            yield 'event: end\ndata: ' + json.dumps({'exit': run['exit'], 'report': run.get('report')}) + '\n\n'
            return
        yield 'data: ' + json.dumps({'line': line}) + '\n\n'


def stop_run(run_id: str) -> bool:
    run = RUNS.get(run_id)
    if not run or run['done'] or not run['proc']:
        return False
    try:
        if os.name == 'nt':
            subprocess.run(f'taskkill /F /T /PID {run["proc"].pid}', shell=True,
                           capture_output=True)
        else:
            run['proc'].terminate()
        return True
    except Exception:
        return False
