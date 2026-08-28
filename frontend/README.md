# TestHub Automation Studio — Python Backend

Connects the Studio frontend to a local Flask backend that writes test assets
**directly into your accelerator repo paths** (no zip download).

## Launching (pick one — easiest first)

**Option A — TestHubStudio.exe (recommended for testers)**
Run `build_exe.bat` once on any machine with Python; distribute the resulting
`dist\TestHubStudio.exe`. End users just double-click it — no Python, no pip,
no terminal. The Studio opens in their browser automatically.

**Option B — Start TestHub Studio.bat**
Double-click it. First run auto-creates a private environment and installs
dependencies (~1 min); every run after that launches in seconds and opens the
browser for you.

**Option C — manual (developers)**
```
pip install -r frontend/requirements.txt
python app.py
```

In all cases the app picks a free port, opens the browser itself, and if a
Studio instance is already running it simply focuses that one instead of
starting a second copy.

## How it works

- **Save Draft** → POST `/api/draft` — form state saved to `drafts/draft.json` on disk; auto-restored on page load.
- **Generate Test Assets** → POST `/api/generate` — the backend follows the four paths from the Paths modal (e.g. `C:/Users/Melokuhle/testhub-api-quality-accelerator/...`) and writes:
  1. `<Request Payload>/<Asset Name>/<Service Name>.data.ts` — payload builder generated from your actual payload fields (createX, mandatoryOnly, emptyPayload, missingField, invalidField, invalidJson + build switch).
  2. `<Test Script>/<Asset Name>/<Service Name>.test.ts` — excel-driven Playwright spec with correct imports, sheet name and negative-matrix assertions.
  3. `<Test Data (Excel)>/<Asset Name>.xlsx` — sheet named `<Service Name>` with the full governed matrix (happy path, mandatory-only, empty payload, missing/invalid per field, invalid JSON, invalid endpoint, unsupported methods, invalid Accept headers, invalid content type).
  4. `<Response>/<Asset Name>/<Service Name>.json` — the expected response body.

## Test Runner (Generated Files tab → Test Runner)

The right-hand tab is now a live CLI runner that monitors your framework:

- **Framework Monitor** — lists every `*.test.ts` (from your Test Script path) and
  `*.data.ts` (from your Request Payload path), grouped by asset, straight off disk.
  ↻ Refresh or reopen the tab to pick up newly generated files.
- Select a `.test.ts`, press **▶ Execute Tests** — the backend runs
  `npx cross-env ENVIRONMENT=<env> playwright test src/tests/<asset>/<service>.test.ts`
  from the accelerator repo root (auto-detected via `package.json`), with the
  environment taken from the Environment dropdown in the header.
- Output streams **live** into the terminal pane (pass/fail colorized), with a
  ■ Stop button to kill a run mid-flight.

Requires Node.js on the machine, plus `cross-env` and `@playwright/test`
installed in the accelerator repo (they already are if the repo runs today).

## Generic by design

- **Any payload fields** — columns and payload methods are derived from whatever JSON you enter (JS-style `{ name: 'x' }` is accepted too).
- **Duplicate field names** → renamed `Field`, `Field_1`, `Field_2`… consistently in both the excel sheet and the `.data.ts`, so the right cell always feeds the right payload key.
- **GET services** — with the "GET with body" toggle on, the payload is treated as a request body; otherwise it becomes a `Params` column read via a `params()` helper, and `build()` returns `undefined` for the body.
- **No duplicates** — existing folders are reused and existing files overwritten in place; re-generating never creates copies.

## Smart Run (self-healing statuses)

The ⚡ Smart Run button next to ▶ Execute Tests runs the selected spec twice
with a heal step in between: pass 1 captures the actual status of every excel
row, `heal.py` writes accepted statuses back into the governed excel (proxy
URLs accept any status; non-proxy URLs accept below 500; a 5xx on a
non-proxy URL becomes a documented defect and is never written back), and
pass 2 reruns against the healed sheet for clean evidence. The newest Ortoni
report and the defect report open in the browser automatically.

Scope: DEV / SIT / UAT / PROD only, never MOCK. Full details in
`../SMART-RUN.md`.
