# Smart Run — self-healing status codes + defect pack

Smart Run lets TestHub Automation Studio update the governed excel for you.
Instead of a tester opening the sheet and correcting expected status codes by
hand, the Studio runs the service, learns what the system actually returns,
edits the excel, reruns for clean evidence, and opens the report.

## The rules

The decision is made per row, from the fully resolved URL (service base URL
from `config/env.yaml` plus the `Endpoint` / `endpoint` cell):

| URL contains "proxy"? | Actual status | What happens |
| --- | --- | --- |
| Yes (eproxy, experience proxy, salesforce proxy, anything with "proxy") | Any status at all (200, 201, 207, 400, 500, ...) | Accepted. The status is written into the excel automatically. No restriction. |
| No | Below 500 (200, 201, 207, 400, ...) | Accepted. Written into the excel automatically. |
| No | 500 and above | **Defect.** The excel is never changed for this row. The full evidence is retained in a separate defect pack with a consolidated explanation so the tester can raise a bug for the responsible developer. The row is excluded from the verification pass so the final evidence contains the successful runs. |

Scope: Smart Run applies on **DEV, SIT, UAT and PROD only. Never MOCK.**
The gate is enforced in three places that must stay in sync:

- `src/utils/healMode.ts` → `HEAL_ENVIRONMENTS`
- `frontend/heal.py` → `HEAL_ENVIRONMENTS`
- `frontend/runner.py` → `HEAL_ENVIRONMENTS` (plus the button gating in
  `frontend/static/index.html`)

Adding QA to the scope is a one-word change in those lists.

## The flow

```
⚡ Smart Run (Studio button)
   │
   ├─ PASS 1 · capture      npx cross-env ENVIRONMENT=<env> playwright test <spec>
   │                        HEAL_MODE=capture HEAL_RUN_DIR=<dir>
   │                        Every row executes. Actual status + full
   │                        request/response evidence recorded per row.
   │                        No status assertions in this pass. Chaining
   │                        (extractField → injectAs) and cleanup still run.
   │
   ├─ HEAL · frontend/heal.py
   │                        Applies the rules above. Writes accepted
   │                        statuses into the ExpectedStatus / expectedStatus
   │                        cells (openpyxl, in place, formatting kept).
   │                        Builds the defect pack + skip list.
   │
   ├─ PASS 2 · verify       Same command, HEAL_MODE=verify
   │                        HEAL_SKIP_FILE=<skiplist.json>
   │                        The healed sheet runs for real. Defect rows are
   │                        skipped with a "Defect" annotation.
   │
   └─ EVIDENCE              The newest Ortoni report html opens in the
                            browser automatically. The defect report opens
                            too when defects exist.
```

## Artefacts

- **Updated excel** — the same governed workbook the spec loads, statuses
  corrected in place.
- **`defect-reports/<service>_<env>_<timestamp>/`**
  - `DEFECT-REPORT.html` — consolidated, printable. One section per defect:
    scenario, classification, environment, request (headers redacted, body
    included), actual vs expected status, response body, a plain-language
    explanation of what happened, and the exact reproduce command. Ready to
    paste into a bug for a specific developer.
  - `evidence.json` — the raw captures for the defect rows.
  - `skiplist.json` — read by pass 2 to exclude the defect rows.
- **Ortoni evidence** — pass 2 output under `ortoni-report/...`, opened
  automatically.
- **`.testhub/heal/<runId>/`** — the per-row capture files from pass 1
  (safe to delete at any time).

## Credentials per environment

Smart Run runs the service for real, so every pass needs a real token. The
environment picked in the Studio is passed to Playwright as `ENVIRONMENT`, and
MuleSoft resolves its own credential set from it — nothing else has to be
selected or edited:

| Studio selection | Credentials read from `.env` |
| --- | --- |
| DEV | `MULESOFT_DEV_TOKEN_URL` · `MULESOFT_DEV_CLIENT_ID` · `MULESOFT_DEV_CLIENT_SECRET` · `MULESOFT_DEV_SCOPE` |
| SIT | `MULESOFT_SIT_*` |
| UAT | `MULESOFT_UAT_*` |
| PROD | `MULESOFT_PROD_*` |

The chain is `AuthStrategyResolver.resolve('mulesoft')` ->
`new MulesoftAuth()` -> `getMulesoftAuthConfig()` ->
`MULESOFT_${ENVIRONMENT}_*`. `MulesoftAuth` takes its config as a defaulted
constructor argument, so **passing an explicit config to it bypasses the
per-environment lookup entirely** and pins every environment to one credential
set. That is exactly the bug the resolver used to carry. Leave the constructor
call bare.

`scope` is optional; the other three are required and fail loudly by name if
missing. Tokens are cached per strategy instance and refreshed 30 seconds
before expiry.

The other strategies (`apikey`, `basic`, `oauth2`, `salesforce`, `none`) are
unchanged and still read their flat variables — only MuleSoft is
environment-aware, because only MuleSoft has a credential set per environment.

Not in scope: `qa`. It exists in `config/env.yaml` and in the Studio dropdown,
but `getMulesoftEnvironment()` rejects it and Smart Run does not heal it. A QA
run with `authType: mulesoft` will fail at token time by design. Add
`MULESOFT_QA_*` and put `'qa'` in the four scope lists if that ever changes.

## Verifying the two halves still agree

`src/utils/healMode.ts` and `frontend/heal.py` talk to each other through a
directory of JSON files. That seam crosses a language boundary, so `tsc` and
the Python imports both pass while the two sides disagree about a field name.

```bash
npm run typecheck           # the TypeScript half compiles
npm run test:heal-contract  # the two halves actually agree
```

`frontend/test_heal_contract.py` drives the real `HealMode.record()` through
ts-node, feeds the real capture files to the real `heal.apply()`, and asserts
on the workbook that comes out: a non-proxy 4xx written back, a non-proxy 5xx
withheld and turned into a defect, a proxy 5xx accepted and written back,
uncaptured rows untouched, credentials absent from every artefact, and a
multi-megabyte binary body summarised rather than expanded. It works on a copy
in a temp directory and never touches the repo's own workbooks.

Run it after changing either file. A rule that only lives on one side of the
seam is the failure mode this catches.

## Notes

- Credential-bearing headers (Authorization, x-api-key, cookies and
  friends) are masked before they land in any evidence file.
- Proxy rows that return a 5xx are accepted per the proxy rule, but they are
  listed in an "Informational" section of the defect report and called out
  in the run log so the team can decide whether any deserve a closer look.
- Smart Run heals status codes and nothing else. A row can pass the capture
  pass and still fail the verification pass on a schema, contract, response
  body or response time assertion — those are not status corrections and are
  deliberately left alone. Specs run `test.describe.configure({ mode: 'serial' })`,
  so the first such failure stops the rows after it and the evidence for them
  is not produced. Fix the row, or run pass 2 again once it is addressed.
- Row matching for the write-back is by test name, with the row position
  plus endpoint and method as tie-breakers. Duplicate names update the
  first occurrence and log a warning.
- A normal ▶ Execute Tests run is untouched by all of this: without
  `HEAL_MODE` set, every assertion behaves exactly as before. `capturing()`
  additionally re-checks the environment, so even a stray `HEAL_MODE` in a
  shell cannot silently disarm the assertions on MOCK or QA.
- Both spec generators emit the hooks: the Studio's ▸ Generate button
  (`frontend/generator.py`) and the browser's download-as-zip path
  (`SPEC_TPL` in `frontend/static/index.html`). The five suites that shipped
  with the repo were retrofitted with the same block.
- Capture files are named
  `<sheet>__<rowIndex>__<row-name>__<pid>__<seq>.json`. The pid and sequence
  keep the 5 Playwright workers from colliding; `heal.py` only globs the
  directory, so the shape is for humans debugging a run.
