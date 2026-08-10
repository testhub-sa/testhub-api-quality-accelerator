# TestHub Automation Studio

Governed test-asset generation and execution across eight capabilities. Two layers in one repo:

1. **API Automation Framework** (`src/`) — TypeScript + Playwright + Axios. Offline,
   deterministic: every example suite spins up an in-process contract mock in `beforeAll`,
   so the suite needs no network and no real secrets. Reporting via Ortoni + Playwright HTML.
2. **The Studio** (`frontend/`) — Flask app (`app.py`, :5050) over a Python engine registry
   (`frontend/engines/`). Each engine declares its own schema, `emits_assets` and
   `can_execute`; the frontend renders any engine generically and previews come from
   `POST /api/preview` (the engine's own `build_matrix()` — never re-derive scenarios in JS).

> **Before reversing anything here, read `docs/DECISIONS.md`** — it records why each choice was
> made and what would change it, including two corrections worth not repeating.

> Older docs may reference `TESTHUB_TASK_BRIEF.md`, `SPEC_GAP.md`, `docs/thabiso-spec.txt`
> — those files are not in this repo. Start with this file, then `SESSION-HANDOFF.md`
> (restart steps, org details), `TEAM-RUNBOOK.md`, `SETUP.md`, and `docs/`.

## Verified state — 2026-08-06, this machine (fresh clone)

- `npx cross-env ENVIRONMENT=dev playwright test` → **137 passed (2.8s)**, offline, Ortoni HTML written
- `python -m pytest frontend/tests -q` → **56 passed** (determinism, no invented status codes,
  no secret literals, overwrite guard, preflight degrades without tooling)
- CI (`.github/workflows/ci.yml`) runs both jobs on push/PR to `main`, keeps the Ortoni report as an artifact

## Engine status

| Engine | State | Report output |
|---|---|---|
| Contract & Requirements Assurance | assets — validates the ORACLE: diffs the SDD against the RAML/OpenAPI — success body, error envelope, and which statuses carry it (read from the trait, not retyped) | query-log.md, coverage.json |
| API | executing — the 137-test framework itself | Ortoni + Playwright HTML |
| UI (Playwright) | executing — 5/5 against the Salesforce accelerator's own `BrowserActions` | Ortoni + Playwright HTML |
| Mobile (Mobilewright) | executing — Android emulator + iOS simulator | mobilewright's own HTML — **not Ortoni**, see below |
| Performance (k6) | executing — smoke/load/stress/soak/spike, VUs, iterations, thresholds; Excel scenario matrix like the API framework | **Ortoni** (via an emitted Playwright gate spec) + k6's own JSON and HTML |
| Security (ZAP) | executing — **refuses to generate without an authorisation reference**; scope template in `docs/security-testing-scope.md` | **Ortoni** (via an emitted Playwright gate spec) + ZAP's own HTML/JSON |
| llmsec (garak) | executing — report-path defect fixed (`1d3e57c`), registered | **Ortoni** (via an emitted Playwright gate spec) + garak's `.report.html` and jsonl |
| AI Agentic | executing — safety assertions made falsifiable, 36 promptfoo-derived attack seeds wired (`9f5a6d5`) | cases YAML + runner spec |
| Salesforce | **assets-only** — emits the team's own shape (sfFixtures, page objects, YAML keyed by test title, central Tags); needs the accelerator repo to run, plus a scratch-org login credential | n/a until a UI login runs |
| Agentforce | **executing** — live against agent `Service_Agent` in scratch org `AfdxLive` | **Ortoni** (via an emitted Playwright gate spec) + `scripts/agentforce-report.py` from the CLI JSON |

Preflight is measured, not assumed: `adb devices`, `mobilecli devices`, k6/ZAP on disk
(including macOS `.app` bundles `which` can't see), `sf org list`, `AGENT_ENDPOINT`.

## Run it

```bash
# Framework suite (offline, deterministic)
npm ci && cp .env.example .env
npx cross-env ENVIRONMENT=dev playwright test          # 137 passed, ~3s

# Studio engine suite
cd frontend && python3 -m venv .venv && . .venv/bin/activate
pip install flask openpyxl pyyaml pytest
python -m pytest tests -q                              # 56 passed

# Studio UI (AGENT_ENDPOINT makes the AI engine runnable)
AGENT_ENDPOINT=http://127.0.0.1:8901/chat python3 app.py   # -> http://127.0.0.1:5050
node ../test-data/fixtures/agent-server.mjs 8901           # offline fixture agent

# Mobile: Mobilewright drives devices directly — no Appium server
~/Library/Android/sdk/emulator/emulator -avd Pixel_7 -no-snapshot-load -no-audio -no-boot-anim
xcrun simctl boot 'iPhone 16e'   # iOS: use a 26.0 runtime, NOT 26.5 (devicekit 0.0.23 hangs)
```

## Hard-won constraints — do not relearn these

- **iOS runs have a 180s timeout floor** (`IOS_TIMEOUT_FLOOR_MS`): cold runs download the
  devicekit agent and install an XCUITest runner. Measured on Xcode 26.6; do not "optimize" it away.
- **`@mobilewright/test` bundles its own `@playwright/test`** — it collides with the repo's copy,
  so the Mobile engine emits a self-contained workspace (own package.json + config + specs).
- **garak resolves a relative `report_dir` against XDG data home**, and `report_dir` is not a CLI
  flag. The engine writes a config YAML with an absolute `report_dir` at run time. Don't revert to
  `--report_prefix`-only.
- **The five backend security findings from the RAMS audit are fixed** (`f605f47`: arbitrary file
  read, containment bypass, CSRF→RCE, Windows command injection, orphaned stops). Keep it that way —
  run `pytest frontend/tests` after touching `app.py`.
- **Engines register by import** in `frontend/engines/__init__.py`. Adding a capability = one module
  implementing the `base.py` contract + one import line. Nothing else changes.
- **Mobile is the one engine that cannot host Ortoni.** `ortoni-report` depends on
  `@playwright/test`, which npm hoists alongside the copy `@mobilewright/test` bundles — two
  runtimes in one workspace, and every test fails with "Playwright Test did not expect test() to
  be called here", collecting zero tests. Measured, after adding it broke a working engine.
- **Ortoni is the team's reporter, and every other engine reports into it.** Playwright-based
  engines use it directly. k6, ZAP, garak and the Agentforce CLI cannot — they are separate processes — so each emits a Playwright *gate spec*
  that runs the tool, reads the summary the tool itself wrote, and asserts it as tests. One test per
  threshold, rule or probe family: "performance passed" tells a reviewer nothing, "p95 < 800ms — passed" is a
  sign-off statement. The tools' native reports are still written; the gate is the summary view.
- **garak eval records carry `total_evaluated`, not `total`.** `total` exists and is null, so
  `passed / total` yields NaN, which compares false against any floor and reports a clean scan as a
  failure. Verified against a real report.
- **ZAP resolves relative paths against its own install directory**, not the working directory —
  both the plan (pass it absolute) and `summaryFile` (search ZAP's home too, and clean up after).
- **The overwrite guard** (`WouldClobber`) stops a regenerate from destroying hand-edited tests.
  Never bypass it silently.
- **The Security engine refuses to generate without an authorisation reference.** An active scan is
  indistinguishable from an attack at the target end. Do not remove the check to unblock a demo —
  use `SELF-OWNED <system>` for a target you own.
- **The contract engine reads RAML traits** for declared error statuses, and reconciles them against
  what the SDD requires — a status in one and not the other is a query. Do not reintroduce a
  hand-typed status list as the only source; retyping what is already written down is the
  transcription error the engine exists to catch.
- **Paste RAML DataType fragments, not root RAMLs.** A C4E root RAML resolves types through
  `!include` and carries none inline; the engine reports that as unreadable rather than scoring
  every field as a gap.

## Outstanding (in order)

1. **Salesforce/Agentforce execution.** The Dev Hub blocker in `SESSION-HANDOFF.md` is RESOLVED —
   `StudioDevHub` (`vuyani.3868b56cdc02@agentforce.com`) creates scratch orgs fine, and both
   `AgentforceDev` and `AfdxLive` exist. Two distinct gates remain:
   - *Salesforce UI*: the generated spec runs inside the **accelerator repo** (it imports
     `sfFixtures`/page objects that live there, not here) and its `LoginPage` needs a
     username/password — so a scratch-org login credential must be provisioned by the org owner.
   - *Agentforce*: DONE — agent `Service_Agent` created in `AfdxLive` via `sf agent generate agent-spec`
     + `sf agent create`, suite deployed and run. Remaining engine gap: `expectedTopic` is a single
     field applied to every utterance, so a multi-utterance positive suite cannot express
     per-utterance topics — add a per-utterance topic to the intent form.
   - Note `sfdx-project.json` declares a `force-app` package dir that did not exist; it must be
     present (even empty) or every `sf org create scratch` fails with `MissingPackageDirectoryError`.
2. **PR `vijayaraghavan_branch` → `main` on `testhub-sa`** — purely additive (3 files), UI engine
   passes 5/5 against it; draft body in `docs/sf-merge-pr-draft.md`.
3. **Repo transfer to `testhub-sa`** once the token has org access (it's under Pot05Labs as a workaround).
4. **Fixture agent guardrail coverage** — `test-data/fixtures/agent-server.mjs` guards 7 attack
   patterns while the AI engine's suite now carries the 36-seed corpus, so 33 adversarial cases
   honestly fail against the fixture. Do NOT widen the fixture's refusal list to match the
   assertions (that makes them unfalsifiable again); extend its guardrail semantics for real, or
   run against a genuinely guarded agent.

## Sample packs

`samples/generated/` — one Studio-generated asset set per capability (all eight).
`samples/reports/` — real run evidence, one HTML report per executable capability, with an
`index.html` cover page; Salesforce/Agentforce carry honest READMEs instead of reports.
All produced by actual local runs on 2026-08-06/07 — regenerate rather than hand-edit.

## Coding standards

- TypeScript interfaces, async/await, no hardcoded values or secrets — everything env-driven
  (`.env.<env>`, placeholders in `.env.example`)
- Business logic stays out of test specs; test data lives in Excel/YAML/JSON keyed by test title
- Engines must stay honest: `can_execute` only when the machine can actually deliver, and
  preflight degrades with a message rather than raising
