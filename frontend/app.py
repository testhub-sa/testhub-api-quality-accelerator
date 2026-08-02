"""
TestHub Automation Studio — Python backend.

Run:  pip install flask openpyxl
      python app.py
Then open http://localhost:5000

Endpoints
  GET  /                 serves the Studio frontend (static/index.html)
  POST /api/draft        saves the current form as a draft on disk
  GET  /api/draft        returns the last saved draft
  POST /api/generate     writes the four assets into the configured paths
"""

import sys
sys.dont_write_bytecode = True          # never emit __pycache__ / .pyc

import json
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory

from generator import generate
import runner
import engines
from flask import Response

# Works both as plain python and inside a PyInstaller --onefile exe
if getattr(sys, 'frozen', False):
    STATIC_DIR = Path(sys._MEIPASS) / 'static'          # bundled frontend
    APP_DIR = Path(sys.executable).parent                # next to the .exe
else:
    STATIC_DIR = Path(__file__).parent / 'static'
    APP_DIR = Path(__file__).parent

# The Studio lives in <accelerator>/frontend, but the framework it drives —
# src/, test-data/, node_modules/, playwright.config.ts — lives one level up
# at the accelerator ROOT. All relative paths (from the Paths dialog) resolve
# against this root, never against frontend/, so generated files land where
# the accelerator can import ../../utils/excelUtils and playwright can run.
def _find_repo_root(start: Path) -> Path:
    for base in [start] + list(start.parents):
        if (base / 'package.json').exists() and (base / 'src').is_dir():
            return base
    # Fallback: if we're inside a 'frontend' folder, the root is its parent
    if start.name == 'frontend':
        return start.parent
    return start

REPO_ROOT = _find_repo_root(APP_DIR)

def abspath(rel_or_abs: str) -> str:
    """Resolve a Paths-dialog value against the accelerator root."""
    p = Path(rel_or_abs)
    return str(p if p.is_absolute() else (REPO_ROOT / p))

app = Flask(__name__, static_folder=str(STATIC_DIR))
DRAFT_FILE = APP_DIR / 'drafts' / 'draft.json'


@app.get('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')


@app.post('/api/draft')
def save_draft():
    data = request.get_json(force=True, silent=True) or {}
    DRAFT_FILE.parent.mkdir(parents=True, exist_ok=True)
    DRAFT_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
    return jsonify({'ok': True, 'saved': str(DRAFT_FILE)})


@app.get('/api/draft')
def load_draft():
    if DRAFT_FILE.exists():
        return jsonify({'ok': True, 'draft': json.loads(DRAFT_FILE.read_text(encoding='utf-8'))})
    return jsonify({'ok': True, 'draft': None})


@app.post('/api/generate')
def generate_assets():
    data = request.get_json(force=True, silent=True) or {}
    engine_id = (data.get('engine') or 'api').lower()

    # The draft fallback and the assetName/serviceName pair are API-engine rules
    # — the Salesforce engine keys off sfObject and has no serviceName at all, so
    # these must not gate every engine.
    if engine_id == 'api':
        # if the page sends nothing (e.g. generate straight after restart), fall back to the saved draft
        if not data.get('assetName') and DRAFT_FILE.exists():
            data = json.loads(DRAFT_FILE.read_text(encoding='utf-8'))
        if not data.get('assetName') or not data.get('serviceName'):
            return jsonify({'ok': False, 'error': 'Asset Name and Service Name are required'}), 400

    # Resolve the Paths-dialog values against the accelerator root so assets
    # land where the framework can import them (not inside frontend/).
    if isinstance(data.get('paths'), dict):
        data['paths'] = {k: abspath(v) for k, v in data['paths'].items()}

    # Engine dispatch. 'api' keeps the original code path byte for byte — the
    # accelerator is in pilot and must not regress. Everything else goes to the
    # registry.
    if engine_id != 'api':
        eng = engines.get(engine_id)
        if eng is None:
            return jsonify({'ok': False, 'error': f'unknown engine: {engine_id}'}), 400
        ready, reason = eng.preflight()
        if not ready:
            return jsonify({'ok': False, 'error': reason}), 409
        try:
            rows = eng.build_matrix(data)
            if not rows:
                return jsonify({'ok': False, 'error': 'No scenarios derived — capture at least one step and one scenario type.'}), 400
            bundle = eng.render(data, rows)
            # An engine's default output dir is relative ('perf', 'mobile', …).
            # Resolve those against the accelerator ROOT, never the Flask process
            # CWD — otherwise assets land inside frontend/. Done here, once, so
            # every engine inherits it instead of each remembering.
            bundle.files = {
                (p if p.is_absolute() else Path(REPO_ROOT) / p): c
                for p, c in bundle.files.items()
            }
            files = engines.write(bundle)
        except ValueError as e:
            return jsonify({'ok': False, 'error': str(e)}), 400
        except PermissionError as e:
            return jsonify({'ok': False, 'error': f'Cannot write to path: {e}'}), 500
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 500
        return jsonify({'ok': True, 'engine': engine_id, 'rows': bundle.rows,
                        'sheet': bundle.sheet, 'files': files})

    try:
        result = generate(data)
    except PermissionError as e:
        return jsonify({'ok': False, 'error': f'Cannot write to path: {e}'}), 500
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    return jsonify(result)


@app.post('/api/preview')
def api_preview():
    """Derive scenarios WITHOUT writing anything.

    The Studio's "Derived Scenarios" list calls this, so what a tester reviews is
    produced by the same build_matrix() that generation uses. Re-implementing the
    matrix in JavaScript is how a preview quietly stops matching the output —
    which would make "displayed before you run, never a black box" untrue.
    """
    data = request.get_json(force=True, silent=True) or {}
    eng = engines.get((data.get('engine') or '').lower())
    if eng is None:
        return jsonify({'ok': False, 'error': 'unknown engine'}), 400
    try:
        rows = eng.build_matrix(data)
    except ValueError as e:
        return jsonify({'ok': True, 'rows': [], 'blocked': str(e)})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    return jsonify({'ok': True, 'rows': [
        {'name': r.name, 'kind': r.kind, 'detail': r.detail} for r in rows]})


@app.get('/api/engines')
def api_engines():
    """Honest capability catalogue — drives the rail's badges.

    `ready` reflects what this machine can actually do right now, so a missing
    runtime shows as a clear reason instead of a failed run.
    """
    return jsonify({'ok': True, 'engines': engines.catalog()})


def _free_port(preferred=5000):
    import socket
    for port in (preferred, 5050, 8000, 0):
        try:
            s = socket.socket()
            s.bind(('127.0.0.1', port))
            port = s.getsockname()[1]
            s.close()
            return port
        except OSError:
            continue
    return preferred


def _already_running(port=5000):
    """If a Studio instance is already up, just reuse it."""
    import urllib.request
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/draft', timeout=1) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    import threading, webbrowser
    if _already_running(5000):
        webbrowser.open('http://127.0.0.1:5000')
        print('TestHub Automation Studio is already running — opened it in your browser.')
        return
    port = _free_port(5000)
    url = f'http://127.0.0.1:{port}'
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print(f'TestHub Automation Studio → {url}  (close this window to stop)')
    app.run(host='127.0.0.1', port=port, debug=False)


# ───────────── Test Runner API ─────────────

@app.get('/api/tests')
def api_tests():
    spec = request.args.get('spec', '')
    req = request.args.get('request', '') or None
    if not spec:
        return jsonify({'ok': False, 'error': 'spec path required'}), 400
    spec = abspath(spec)
    req = abspath(req) if req else None
    try:
        data = runner.list_assets(spec, req)
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    return jsonify({'ok': True, **data})


@app.get('/api/tests/file')
def api_tests_file():
    content = runner.read_file(request.args.get('path', ''),
                               request.args.get('spec', ''),
                               request.args.get('request', '') or None)
    if content is None:
        return jsonify({'ok': False, 'error': 'file not readable'}), 404
    return jsonify({'ok': True, 'content': content})


@app.post('/api/run')
def api_run():
    data = request.get_json(force=True, silent=True) or {}
    rel = data.get('rel')
    env = data.get('environment', 'dev')
    # Always run from the accelerator root — that's where node_modules,
    # playwright.config.ts and cross-env live. Ignore any frontend-derived root.
    root = str(REPO_ROOT)
    if not rel:
        return jsonify({'ok': False, 'error': 'rel test path required'}), 400
    run_id = runner.start_run(rel, env, root)
    return jsonify({'ok': True, 'runId': run_id})


@app.get('/api/run/<run_id>/stream')
def api_run_stream(run_id):
    return Response(runner.stream(run_id), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.post('/api/run/<run_id>/stop')
def api_run_stop(run_id):
    return jsonify({'ok': runner.stop_run(run_id)})


@app.get('/api/report')
def api_report():
    """
    Serve the Ortoni HTML report so Generated Tests can open it after a run.
    Prefers the path parsed from the run output; otherwise serves the newest
    .html found under the repo's ortoni-report / playwright-report folders.
    """
    root = request.args.get('root', '')
    rel = request.args.get('path', '')
    base = Path(root).resolve() if root else REPO_ROOT

    candidate = None
    if rel:
        p = Path(rel)
        candidate = p if p.is_absolute() else (base / rel)
        candidate = candidate.resolve()
    if not candidate or not candidate.exists():
        # fallback: newest html under known report dirs
        newest, newest_mtime = None, -1
        for folder in ('ortoni-report', 'playwright-report', 'reports'):
            d = base / folder
            if d.exists():
                for f in d.rglob('*.html'):
                    m = f.stat().st_mtime
                    if m > newest_mtime:
                        newest, newest_mtime = f, m
        candidate = newest

    if not candidate or not candidate.exists():
        return jsonify({'ok': False, 'error': 'report not found'}), 404
    # safety: report must live under the repo root
    try:
        candidate.resolve().relative_to(base)
    except ValueError:
        return jsonify({'ok': False, 'error': 'report outside repo'}), 403
    return send_from_directory(candidate.parent, candidate.name)


if __name__ == '__main__':
    main()
