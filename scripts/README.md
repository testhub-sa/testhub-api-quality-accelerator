# scripts/

Pilot-readiness tooling for the API Automation Framework + TestHub Studio.

## `demo.sh` — one-command offline demo

```bash
bash scripts/demo.sh
```

Runs the whole thing end to end, deterministically and offline — safe to show a
client, safe to re-run. It:

1. Ensures Node deps (`npm ci` only if `node_modules` is missing).
2. Runs the deterministic **framework suite** — `132 passed`, ~1.4s, self-mocking
   (`npx cross-env ENVIRONMENT=dev playwright test`).
3. Ensures a Python venv at `frontend/.venv` with **flask + openpyxl**.
4. Generates **all 6 body formats** via the Studio engine (`frontend/gen_driver.py`):
   JSON, XML/SOAP, multipart form-data, x-www-form-urlencoded, binary, MFT.
5. Runs the **5 generated HTTP suites** against the bundled contract mock
   (`MOCK=1 … playwright test src/tests/studio*`) — `98 passed`, ~1.6s.
6. Prints a summary and **deletes the generated `studio*` artifacts** so the repo
   is left pristine (cleanup also runs on failure, via an `EXIT` trap).

Notes:
- **No network, no real secrets.** Every suite self-mocks; the framework suite
  runs on the committed `.env.example` placeholders.
- **MFT** is generated but not run in the demo: it performs a *real* authenticated
  file transfer, so its happy path is an integration test (needs a reachable
  target + `MFT_PASSWORD`). The other 5 formats are fully offline-deterministic.
- **Idempotent.** Deps and venv are created only if missing; artifacts are cleaned
  before the framework run (so the count can't be inflated) and again at the end.
- Requires: Node + npm, `python3` (3.9+), and `bash`.

## `ci.yml` — GitHub Actions (`.github/workflows/ci.yml`)

Runs the deterministic framework suite on every push / PR to `main` (and via
`workflow_dispatch`):

1. Checkout → setup **Node 20 (LTS)** with npm cache.
2. `npm ci`.
3. `npx playwright install --with-deps chromium`.
4. Seed placeholder `.env` from `.env.example` (git-ignored `.env` is absent on a
   fresh checkout; the self-mocks ignore the values).
5. `npx cross-env ENVIRONMENT=dev playwright test` — fails the job on any failure.

The suites self-mock, so **CI needs no network access and no real secrets.**

### Node version

The repo is dev-tested on Node 26; CI pins **Node 20** (current LTS) for
stability. The only dependency with a floor above Node 18 is `cross-env@10`
(needs `>=20.11`), which the latest 20.x satisfies. Everything else
(`@playwright/test`, `ts-node`, `typescript`, `@types/node`) is Node-20
compatible. Bump to 22 only if a future dependency requires it.
