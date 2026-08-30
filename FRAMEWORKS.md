# The ten frameworks in this repo

One repo, ten test frameworks, one Studio that generates assets for all of them.

This file exists because a fresh clone does not look like ten frameworks. It looks like an
API framework with a Flask app attached. Two reasons, both deliberate and both listed in
`docs/DECISIONS.md`:

1. **Most framework output is gitignored.** `/perf/`, `/security/`, `/mobile/`,
   `/agentforce/`, `/ai-agentic/` and `/llmsec/` are the Studio's default output
   directories at the repo root. They are regenerated on every run, so they are not
   tracked. In a fresh clone they do not exist at all until someone generates into them.
   The committed evidence lives in `samples/generated/` (one directory per capability)
   and `samples/reports/` (one HTML report per executable capability).
2. **The generators are Python, not TypeScript.** Each framework's asset generator is one
   module in `frontend/engines/`. That is the framework's real source of truth, and it is
   not where a tester looks for a test framework.

## The map

| # | Capability | Studio id | Generator | Assets land in | Runs with | Its own report |
|---|---|---|---|---|---|---|
| 1 | API Test Automation | `api` | `frontend/generator.py` | `src/tests/`, Excel in `test-data/` | `npx cross-env ENVIRONMENT=dev playwright test` | `ortoni-report/**/*.html` |
| 2 | Contract & Requirements Assurance | `contract` | `engines/contract_first.py` | `contract/` | assets only, nothing to execute | `*.coverage.json` + `*.query-log.md` |
| 3 | UI Test Automation | `ui` | `engines/ui_playwright.py` | `src/tests/<asset>/` | Playwright | `ortoni-report/**/*.html` |
| 4 | Salesforce Test Automation | `sf` | `engines/salesforce.py` | `tests/salesforce/`, `src/testdata/yaml/` | Playwright, **inside the accelerator repo** | Ortoni, in the accelerator repo |
| 5 | Agentforce Testing | `af` | `engines/agent_trust.py` | `agentforce/` + gate spec in `src/tests/` | `sf agent test run` | `scripts/agentforce-report.py` renders the CLI's JSON |
| 6 | AI Agentic Testing | `ai` | `engines/agent_trust.py` | `test-data/ai-agentic/` + spec in `src/tests/` | Playwright | `ortoni-report/**/*.html` |
| 7 | Mobile Test Automation | `mob` | `engines/mobile_mobilewright.py` | `mobile/`, a self-contained workspace | `npx mobilewright test` | `playwright-report/index.html` in that workspace |
| 8 | Performance Testing | `perf` | `engines/perf_k6.py` | `perf/` + gate spec in `src/tests/`, **plus** a k6-performance-framework pair under `perf/framework/` | `k6 run` | `perf-report-<asset>-<service>.html` + `perf-summary-*.json`; the framework pair reports `<name>-report.html` through the framework's own `buildSummary` |
| 9 | Security Testing | `sec` | `engines/security_zap.py` | `security/` + gate spec in `src/tests/` | ZAP headless | `zap-report-<asset>-<service>.html` + `zap-summary-*.json` |
| 10 | LLM Security Scanning | `llmsec` | `engines/security_garak.py` | `llmsec/` + gate spec in `src/tests/` | `garak` via the emitted shell script | `garak-runs/<prefix>.report.html` + `.report.jsonl` |

Performance is the one capability with two output shapes. The self-contained script runs here and
reports into Ortoni through its gate spec. The `perf/framework/` pair is shaped for the team's
`k6-performance-framework` repo — it mirrors that repo's layout so the tree is a copy-in, and it is
inert here because its imports resolve only from inside it. Load comes from `-e USERS=… -e DURATION=…`
rather than being frozen into the file, so one emitted script serves a smoke and a soak of the same
journey. See `docs/DECISIONS.md`.

## What each one needs before it can run here

| Capability | Runtime it needs | Preflight says so? |
|---|---|---|
| API, UI | Node, Playwright, chromium | yes |
| Contract | nothing, it reads documents | n/a, assets only |
| Salesforce | the accelerator repo checked out, plus a scratch org login | yes |
| Agentforce | `sf` CLI, an authenticated org with an agent | yes |
| AI Agentic | `AGENT_ENDPOINT` pointing at an agent | yes |
| Mobile | `mobilecli`, plus a booted Android emulator or iOS simulator | yes |
| Performance | `k6` on PATH | yes |
| Security | ZAP installed, plus an authorisation reference | yes, and it refuses without the reference |
| LLM Security | `garak` installed | yes |

Preflight is measured, never assumed. A missing runtime reads as "k6 is not installed",
never as a failed run. `GET /api/engines` returns the live answer for this machine.

## Reports: each framework shows its own

Run anything from the Studio and the report that opens is that framework's own.
The console names it, so there is no guessing which tool produced what:

    [runner] k6 report: perf-report-clients-customer-service.html
    [runner] Ortoni report: ortoni-report/.../binary_dev_2026-08-20.html
    [runner] this run produced no Agentforce report

Where each report lives is declared in `frontend/runner.py`, in `ASSET_KINDS`,
next to the command that runs the tool. That is the same place the run cwd and
the runtime probe live, so adding a tool means declaring its report in the same
breath as declaring how to run it.

Resolution is anchored on the run's start time. A report file older than the run
is a previous run's evidence and is never offered. This matters more than it
sounds: before this change, a k6 run ended with no report path, the frontend
asked for "the report" with no path at all, and the server handed back the newest
Ortoni HTML lying around. A performance run displayed some earlier functional
run's report as its evidence.

Ortoni is not being displaced. For the four Playwright-native frameworks (API,
UI, Salesforce, AI Agentic) Ortoni **is** the framework's own report. For k6,
ZAP, garak and Agentforce it stays as the roll-up: each still emits a Playwright
gate spec that runs the tool and asserts the summary the tool wrote, so one
release view still exists. The native report is the detail, the gate is the
sign-off line. Mobile is the exception and always was, because
`@mobilewright/test` bundles a conflicting `@playwright/test`, so it cannot host
Ortoni at all.

## How standalone each one actually is

Three different things get called "standalone". They are not the same and they do not cost
the same.

- **Legible.** You can open the repo and tell the frameworks apart. That is what this file
  is for.
- **Independently runnable.** A framework runs without the other frameworks' toolchains
  installed. Mobile already is, and had to be: `@mobilewright/test` bundles its own
  `@playwright/test`, which collides with this repo's copy, so the Mobile engine emits a
  workspace with its own `package.json` and config. The k6, ZAP, garak and Agentforce
  assets each run their own binary and do not need the others.
- **Extractable.** A framework could be lifted into its own repo. This one is not free.
  k6, ZAP, garak and the Agentforce CLI are separate processes that cannot host Ortoni, so
  each emits a Playwright *gate spec* that runs the tool and asserts the summary the tool
  wrote. Those gate specs land in `src/tests/` because that is where
  `playwright.config.ts` collects from (`testDir: "./src/tests"`). Split the frameworks
  into separate repos and there is no longer one Playwright run, which means no longer one
  Ortoni report. That is the team standard being traded away, so it is a team decision.

## Adding an eleventh

One module in `frontend/engines/` implementing the four-method contract in `base.py`
(`schema`, `preflight`, `build_matrix`, `render`), and one import line in
`engines/__init__.py`. The frontend needs no changes: eight of the ten render from the
schema the engine declares. API, UI and Salesforce predate the generic panel and ship
hand-built HTML instead.
