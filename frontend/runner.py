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
import time
import uuid
import webbrowser
from pathlib import Path

import heal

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

    RUNS[run_id] = {'proc': proc, 'queue': q, 'done': False, 'exit': None}

    def pump():
        for line in proc.stdout:
            q.put(ANSI.sub('', line.rstrip('\n')))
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
            yield 'event: end\ndata: ' + json.dumps({'exit': run['exit']}) + '\n\n'
            return
        yield 'data: ' + json.dumps({'line': line}) + '\n\n'


def stop_run(run_id: str) -> bool:
    run = RUNS.get(run_id)
    if not run or run['done']:
        return False
    run['stop'] = True                      # smart runs abort between phases
    if not run['proc']:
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


# ───────────────────────── smart run (heal) ─────────────────────────
#
# Two-pass, self-healing execution driven from the Studio:
#
#   Pass 1  npx cross-env ENVIRONMENT=<env> playwright test <spec>
#           with HEAL_MODE=capture — every row runs and records its ACTUAL
#           status + full request/response evidence.
#   Heal    frontend/heal.py applies the rules and edits the excel:
#             proxy URL (contains "proxy")  -> any status accepted
#             normal URL, status  < 500     -> accepted, written back
#             normal URL, status >= 500     -> DEFECT: documented in the
#                                              defect pack, never written back
#   Pass 2  same command with HEAL_MODE=verify — the healed sheet runs for
#           real; defect rows are skipped with an annotation so the final
#           evidence contains the successful runs.
#
# Afterwards the newest Ortoni evidence html (and the defect report, when
# defects exist) opens in the browser automatically.
#
# Scope: dev / sit / uat / prod only. Never mock.

HEAL_ENVIRONMENTS = {'dev', 'sit', 'uat', 'prod'}   # sync: heal.py, healMode.ts


def _phase(run_id: str, cmd: str, repo_root: str, extra_env: dict,
           q: queue.Queue, label: str) -> int:
    """Runs one Playwright phase, streaming its output into the queue."""
    q.put('')
    q.put(f'━━━ {label} ━━━')
    q.put(f'$ {cmd}')
    q.put('')

    child_env = dict(os.environ)
    child_env['FORCE_COLOR'] = '0'
    child_env['CI'] = '1'
    child_env.update(extra_env)

    try:
        proc = subprocess.Popen(
            cmd, cwd=repo_root, shell=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding='utf-8', errors='replace',
            env=child_env, bufsize=1,
        )
    except Exception as e:
        q.put(f'[smart-run] failed to start phase: {e}')
        return -1

    RUNS[run_id]['proc'] = proc
    for line in proc.stdout:
        q.put(ANSI.sub('', line.rstrip('\n')))
    proc.wait()
    RUNS[run_id]['proc'] = None
    return proc.returncode


def _open_evidence(repo_root: str, since: float, q: queue.Queue):
    """Opens the newest Ortoni report produced after `since`."""
    newest, newest_m = None, since
    base = Path(repo_root) / 'ortoni-report'
    if base.is_dir():
        for f in base.rglob('*.html'):
            m = f.stat().st_mtime
            if m >= newest_m:
                newest, newest_m = f, m
    if newest:
        q.put(f'[smart-run] evidence: {newest}')
        try:
            webbrowser.open(newest.resolve().as_uri())
            q.put('[smart-run] evidence opened in your browser')
        except Exception as e:
            q.put(f'[smart-run] could not auto-open evidence: {e}')
    else:
        q.put('[smart-run] no new Ortoni evidence html was found')


def start_smart_run(rel_test_path: str, environment: str,
                    repo_root: str) -> str:
    """Spawns the two-pass smart run; returns a streamable run id."""
    env_name = re.sub(r'[^A-Za-z0-9_-]', '', environment or 'dev').lower()
    rel = rel_test_path.replace('\\', '/')
    base_cmd = (
        f'npx cross-env ENVIRONMENT={env_name} playwright test '
        f'{shlex.quote(rel) if os.name != "nt" else rel}'
    )

    run_id = uuid.uuid4().hex[:12]
    q = queue.Queue()
    RUNS[run_id] = {'proc': None, 'queue': q, 'done': False,
                    'exit': None, 'stop': False}

    def finish(code):
        RUNS[run_id]['exit'] = code
        RUNS[run_id]['done'] = True
        q.put(None)

    def orchestrate():
        q.put(f'⚡ Smart Run · {rel} · environment {env_name.upper()}')

        if env_name not in HEAL_ENVIRONMENTS:
            q.put(f'[smart-run] blocked: Smart Run applies on '
                  f'{", ".join(sorted(e.upper() for e in HEAL_ENVIRONMENTS))} '
                  f'only, never MOCK. Selected: {env_name.upper()}.')
            q.put('[smart-run] use the normal ▶ Execute Tests for this '
                  'environment.')
            return finish(2)

        if 'mock' in Path(rel).name.lower():
            q.put('[smart-run] blocked: mock suites are outside the Smart '
                  'Run scope.')
            return finish(2)

        run_dir = Path(repo_root) / '.testhub' / 'heal' / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        # ── Pass 1: capture actual statuses + evidence ─────────────────
        code1 = _phase(run_id, base_cmd, repo_root,
                       {'HEAL_MODE': 'capture', 'HEAL_RUN_DIR': str(run_dir)},
                       q, 'PASS 1 / 2 · capture actual statuses')
        if RUNS[run_id]['stop']:
            q.put('[smart-run] stopped during pass 1; excel untouched')
            return finish(code1 if code1 is not None else -1)

        # ── Heal: write statuses back + build the defect pack ──────────
        q.put('')
        q.put('━━━ HEAL · updating the excel from the captured statuses ━━━')
        try:
            summary = heal.apply(repo_root, run_dir, env_name, rel)
        except Exception as e:
            q.put(f'[smart-run] heal step failed: {e}')
            return finish(-1)

        for u in summary['updated']:
            tag = ' · proxy' if u['proxy'] else ''
            q.put(f"  ✓ {u['workbook']} · {u['sheet']} · \"{u['row']}\": "
                  f"expectedStatus {u['old']} → {u['new']}{tag}")
        if summary['unchanged']:
            q.put(f"  = {summary['unchanged']} row(s) already correct")
        for p5 in summary['proxy_5xx']:
            q.put(f"  ! proxy row \"{p5['row']}\" returned HTTP "
                  f"{p5['status']} and was auto-accepted per the proxy rule")
        for d in summary['defects']:
            q.put(f"  ✘ DEFECT {d['id']} · \"{d['row']}\" · {d['method']} "
                  f"{d['endpoint']} returned HTTP {d['status']} "
                  f"(kept out of the excel)")
        for w in summary['warnings']:
            q.put(f'  ⚠ {w}')
        for u in summary['unmatched']:
            q.put(f'  ⚠ could not locate excel row for "{u}"')
        if summary['report_html']:
            q.put(f"  ▸ defect report: {summary['report_html']}")
        if not summary['updated'] and not summary['defects']:
            q.put('  = nothing to heal; the sheet already matches the system')

        if RUNS[run_id]['stop']:
            q.put('[smart-run] stopped before the verification pass')
            return finish(0)

        # ── Pass 2: verify against the healed sheet ────────────────────
        extra = {'HEAL_MODE': 'verify'}
        if summary['skip_file']:
            extra['HEAL_SKIP_FILE'] = summary['skip_file']
        pass2_started = time.time()
        code2 = _phase(run_id, base_cmd, repo_root, extra, q,
                       'PASS 2 / 2 · verification + evidence')

        # ── Evidence: auto-open the report(s) ──────────────────────────
        q.put('')
        _open_evidence(repo_root, pass2_started, q)
        if summary['report_html']:
            try:
                webbrowser.open(Path(summary['report_html']).resolve().as_uri())
                q.put('[smart-run] defect report opened in your browser')
            except Exception as e:
                q.put(f'[smart-run] could not auto-open the defect report: {e}')

        n_def = len(summary['defects'])
        q.put('')
        q.put(f"[smart-run] done · {len(summary['updated'])} status(es) "
              f"updated · {n_def} defect(s)"
              + (' · defect rows excluded from evidence' if n_def else ''))
        finish(code2)

    threading.Thread(target=orchestrate, daemon=True).start()
    return run_id
