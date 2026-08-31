# TestHub Automation Studio — Handoff

**State:** green, deterministic, offline. Handed off for review.

- Framework suite: **132/132**, ~1–2s, no network.
- Studio generates all 6 body formats; the five HTTP suites reproduce their given
  reference sheets **row-for-row** and run green.
- Stress-tested: determinism, generator fuzz, concurrency (`scripts/stress-test.sh`).

---

## Set up & run (fresh clone/zip)

```bash
cp .env.example .env                 # placeholders are enough — suites self-mock
npm ci
npx playwright install chromium

# 1. The framework suite — deterministic, offline
npx cross-env ENVIRONMENT=dev playwright test          # 132 passed

# 2. One-command demo: suite + generate all 6 formats + run generated
bash scripts/demo.sh

# 3. Stress test (proof of rigor)
bash scripts/stress-test.sh

# 4. The Studio UI
cd frontend && python3 -m venv .venv && . .venv/bin/activate
pip install flask openpyxl && python app.py           # http://localhost:5000 (or 5050)
```

`.env` is intentionally **not** in this zip (no secrets). The deterministic suite
runs on the committed `.env.example` placeholders because every example suite
starts an in-process contract mock and never hits a live API.

---

## The core principle (please keep it)

**The given reference Excel sheet for each body format is the source of truth for
scenarios. The generator reproduces it verbatim — all rows, exact codes. No
invention.** Verified match: form 30/30 · json 21/21 · xml 19/19 · urlencoded
31/31 · binary 31/31.

Mock routing follows the sheets: form → strict `uploadContractServer` (its sheet
is standards-correct); json/xml/urlencoded/binary → `reqresContractServer` (their
sheets are permissive). Endpoint shape drives PUT/PATCH (resource `/…/<id>` → 200,
collection → 404), so the mock returns the sheet's code naturally.

---

## What needs YOUR decision

1. **Auth-negative codes → 401.** The one place we did *not* reproduce the sheets
   verbatim, because they encoded a bug (see `docs/NOTE_FOR_THABISO_auth_codes.md`).
   "Missing/Invalid API Key" now genuinely drops/corrupts the key → **401**.
   Please confirm 401 is the intended contract.
2. **Target API for real runs.** The suites are green against contract mocks. When
   pointed at a real API (ABSA's MuleSoft C4E), the expected codes are what *their*
   API returns — the sheet is the scenario spec, the target API is the judge.

---

## Where things are

| Path | What |
|---|---|
| `src/` | The framework (payload builders, request/response, validators, mocks consumers) |
| `frontend/generator.py` | The Studio engine (yours — reviewable diffs) |
| `frontend/app.py`, `static/` | Flask Studio + UI |
| `frontend/gen_driver.py` | Dev driver — generates all 6 formats programmatically |
| `frontend/metrics.py` | ROI / value metrics engine |
| `mocks/` | `reqresContractServer` (permissive), `uploadContractServer` (strict multipart), `strictContractServer` (unused after the fidelity correction — safe to delete) |
| `test-data/excel/*.xlsx` | The **given reference sheets** — the scenario spec |
| `scripts/demo.sh`, `scripts/stress-test.sh` | One-command demo + stress harness |
| `.github/workflows/ci.yml` | Deterministic offline CI |
| `docs/TESTHUB_READINESS.md` | Full status, architecture, decisions (read this) |
| `docs/STEP4_PATCH_PLANS.md` | Spec-gap analysis / plans |
| `docs/NOTE_FOR_THABISO_auth_codes.md` | The auth-code justification (decision #1) |
| `docs/testhub-strategy-brief.html` + `.pdf` | Founder strategy brief |
| `docs/testhub-roi-dashboard.html` | Live ROI calculator (multi-currency) |

## Notes
- **MFT** is an integration format (real authenticated transfer) — local negatives
  (bad creds→401, missing file→400) are deterministic; the happy path needs a live
  target.
- The Studio UI's live "no console errors" check was verified statically only
  (browser extension wasn't available) — worth a 2-minute manual pass.
- `mocks/strictContractServer.ts` and the `frontend/metrics.py`/dashboard are
  additive; the framework does not depend on them.
