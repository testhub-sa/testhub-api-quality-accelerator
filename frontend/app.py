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

import json
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory

from generator import generate
import runner
from flask import Response

import sys

# Works both as plain python and inside a PyInstaller --onefile exe
if getattr(sys, 'frozen', False):
    STATIC_DIR = Path(sys._MEIPASS) / 'static'          # bundled frontend
    APP_DIR = Path(sys.executable).parent                # next to the .exe
else:
    STATIC_DIR = Path(__file__).parent / 'static'
    APP_DIR = Path(__file__).parent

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
    # if the page sends nothing (e.g. generate straight after restart), fall back to the saved draft
    if not data.get('assetName') and DRAFT_FILE.exists():
        data = json.loads(DRAFT_FILE.read_text(encoding='utf-8'))
    if not data.get('assetName') or not data.get('serviceName'):
        return jsonify({'ok': False, 'error': 'Asset Name and Service Name are required'}), 400
    try:
        result = generate(data)
    except PermissionError as e:
        return jsonify({'ok': False, 'error': f'Cannot write to path: {e}'}), 500
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    return jsonify(result)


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
    rel, env, root = data.get('rel'), data.get('environment', 'dev'), data.get('repoRoot')
    if not rel or not root:
        return jsonify({'ok': False, 'error': 'rel test path and repoRoot required'}), 400
    run_id = runner.start_run(rel, env, root)
    return jsonify({'ok': True, 'runId': run_id})


@app.post('/api/smart-run')
def api_smart_run():
    """
    Smart Run: capture pass -> heal the excel statuses -> verify pass ->
    auto-open evidence. Proxy URLs accept any status; non-proxy URLs accept
    below 500; 5xx on a non-proxy URL becomes a documented defect.
    Allowed on dev / sit / uat / prod only, never mock (also enforced in
    runner.start_smart_run).
    """
    data = request.get_json(force=True, silent=True) or {}
    rel, env, root = data.get('rel'), data.get('environment', 'dev'), data.get('repoRoot')
    if not rel or not root:
        return jsonify({'ok': False, 'error': 'rel test path and repoRoot required'}), 400
    run_id = runner.start_smart_run(rel, env, root)
    return jsonify({'ok': True, 'runId': run_id})


@app.get('/api/run/<run_id>/stream')
def api_run_stream(run_id):
    return Response(runner.stream(run_id), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.post('/api/run/<run_id>/stop')
def api_run_stop(run_id):
    return jsonify({'ok': runner.stop_run(run_id)})


if __name__ == '__main__':
    main()
