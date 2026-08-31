# TestHub API Quality Accelerator — Setup

Stand the framework and the Automation Studio up on a clean machine.

## 1. Prerequisites
- Node.js 18+ and npm
- Python 3.10+ (for the Studio; tested on 3.14)
- Git

## 2. Clean checkout (avoid duplicate-folder drift)
Work from **one** cloned copy. If you unzip into a folder that already
exists, the OS creates `... 2`, `... 3` copies — and running the Studio from
one while editing another causes "works on my machine" confusion.

```bash
git clone <repo-url> testhub-api-quality-accelerator
cd testhub-api-quality-accelerator
```

## 3. Framework dependencies
```bash
npm install
npx playwright install
```

## 4. Environment
```bash
cp .env.example .env
# edit .env with your real values (API keys, service URLs, MFT_PASSWORD, ...)
```
Every variable in `.env.example` is read by `config/config.ts` and
`src/auth/AuthStrategyResolver.ts`. `.env` is git-ignored — never commit it.

## 5. Run the example suites (proves the install)
```bash
npx cross-env ENVIRONMENT=dev playwright test src/tests/formExample
npx cross-env ENVIRONMENT=dev playwright test src/tests/xmlExample
```
Green here means the framework is wired correctly end to end.

## 6. Automation Studio (the generator UI)
The Studio lives in `frontend/` and drives asset generation.

```bash
cd frontend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install flask openpyxl
python3 app.py
```
It prints a `127.0.0.1:PORT` line and opens your browser. Fill the form,
choose a body format, Generate — assets are written into the repo paths shown
in the **Paths** dialog (defaults already point at `src/requestPayload`,
`src/tests`, `test-data/excel`, `test-data/json`).

To restart later: `cd frontend && source .venv/bin/activate && python3 app.py`.

## Body formats supported
JSON · XML/SOAP · multipart/form-data · x-www-form-urlencoded · binary · MFT Zone

## Negative matrix
On by default. Generated negatives assert **standards-correct** client errors
(400 missing/empty, 422 invalid field, 404 endpoint, 405 method, 406 Accept,
415 Content-Type). Tune expected statuses per your target API if it differs.

## MFT Zone & secrets
The MFT password field stores an **environment-variable reference** (e.g.
`MFT_PASSWORD`), resolved from `.env` at runtime. No secret is ever written
into a generated asset.
