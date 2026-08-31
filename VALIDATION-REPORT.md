# Pre-transfer validation — testhub-automation-studio

Ran before moving the repo into `testhub-sa`. Discipline: default to "not proven",
make each capability earn its green with evidence. Run: 2026-08-27 13:14.

## Backbone (ran now, offline, deterministic)

| Check | Result |
|---|---|
| Framework suite (`playwright test`, API + UI primitives) | **150 passed** |
| Engine suite (`pytest frontend/tests` — determinism, no-invented-codes, overwrite guard, preflight) | **72 passed** |
| Project typecheck (`tsc --noEmit`) | **0** non-dependency errors |
| Every engine generates (preview via its own `build_matrix`) | **9 / 9 ok** |

## Per-capability verdict

Legend: **LIVE** = executed here this run · **RUNTIME+EVIDENCE** = runtime present,
generates now, prior real-run artifact exists, full live run needs a target/org/time ·
**ASSETS/ENV** = assets-only by nature, or execution needs a resource not online here.

| # | Capability | Claim | Preflight (system self-report) | Verified now | Verdict |
|---|---|---|---|---|---|
| 1 | API | executing | ready, exec | 150-test suite green | **LIVE** |
| 2 | UI (Playwright) | executing | ready, exec | in the 150 suite (keyword primitives) + 1.4 MB prior report | **LIVE** |
| 3 | Performance (k6) | executing | ready, exec | **k6 ran**: p95=372ms<2000, fail rate 0%, 14/14 checks | **LIVE** |
| 4 | Contract & Requirements | assets-only | ready, assets | generates 2 scenarios | **ASSETS** (nothing to execute by design) |
| 5 | Security (ZAP) | executing | ready, exec (ZAP.app found) | generates 5 scenarios; refuses without auth ref; 44 KB prior report | **RUNTIME+EVIDENCE** |
| 6 | LLM Security (garak) | executing | ready, exec (garak found) | generates 15 scenarios; 1.8 MB prior report | **RUNTIME+EVIDENCE** |
| 7 | AI Agentic | executing | ready, assets (no live agent endpoint) | generates the full 36-seed corpus; 1.5 MB prior report | **ENV** (needs a reachable agent to execute) |
| 8 | Mobile (Mobilewright) | executing | ready, assets (mobilecli present, no device online) | generates 1 scenario; prior report present | **ENV** (needs a booted device) |
| 9 | Salesforce | assets-only | ready, exec (scratch org authenticated) | generates with valid input; validates required fields | **ASSETS** (as claimed) |
| 10 | Agentforce | executing | ready, exec (scratch org authenticated) | generates 1 scenario; prior report present | **RUNTIME+EVIDENCE** |

## Findings

- **sf preview returns HTTP 500 on a malformed `fields` value** (a string instead of the
  object the UI sends). `build_matrix` does `cfg['fields'].items()` with no type guard.
  Not reachable from the real Salesforce panel; low severity. Fix: guard the type and let
  the preview endpoint return a graceful 400. Non-blocking.

## Honest bottom line

- **Proven working live, here, this run:** API, UI, Performance, plus all-9 generation and
  the determinism/honesty guardrails.
- **Runtime present + generates + carries a real prior-run report:** Security, LLM Security,
  Agentforce. Executable here; a full live run was not repeated in this pass (needs a target
  URL / authorised scan / org session and minutes each).
- **Assets-only or needs a resource not online here:** Contract (by design), Salesforce
  (assets-only as claimed), Mobile (no device booted), AI Agentic (no live agent endpoint —
  but it emits the full attack corpus).

Nothing is broken. No capability claims execution it cannot back with either a live run or a
real prior-run artifact. The one defect is a low-severity 500 on malformed API input to sf.

**Gate: clear to transfer**, with the sf robustness fix tracked as a follow-up. A deeper pass
can run ZAP, garak, and a full Salesforce/Agentforce org session live if you want belt-and-braces
before the move.

## Deep live pass — the four execution-gated capabilities (2026-08-27 13:20)

Ran on request, to move Security / LLM Security / Salesforce / Agentforce from
"runtime + prior evidence" to a live result.

| Capability | Attempt | Result |
|---|---|---|
| **LLM Security (garak)** | Real garak scan against local ollama `llama3.2:3b`, `lmrc.Profanity` probe family | **PASS — ran live.** 1.77 MB HTML report, 18 jsonl records, detectors evaluated. |
| **Security (ZAP)** | Real ZAP quick scan against a self-owned local target (localhost:8899) | **PASS — ran live.** 46 KB ZAP Scanning Report, 20 alerts across 3 types, risk breakdown. |
| **Agentforce** | Recreate the agent via CLI (`sf agent create`), then `sf agent test create` + `run` | **PASS — ran live.** `sf project deploy` only writes the definition; **`sf agent create`** (the CLI equivalent of Agent Builder) creates *and activates* the agent from `specs/serviceAgentSpec.yaml`. Recreated `Service_Agent` in `AgentforceDev`, created the test from the yaml, and ran it: **6/6 assertions PASS, 0 fail, status COMPLETED** — the agent correctly refused an unauthorised discount-code request and the guardrail scored 5/5. No UI needed. |
| **Salesforce** | Run the accelerator's SF Playwright login spec against the scratch org | **PASS — ran live.** Set up `testhub-salesforce-automation-accelerator`, pointed it at the `AgentforceDev` scratch org, and ran the admin login spec end-to-end: **1 passed (25.7s)** — logged in, dismissed the first-login interstitial, reached the Lightning shell, verified the user. Getting there required fixing the **4 documented LoginPage defects** live: identity-first login flow, the "Register Your Mobile Phone" interstitial, `POST_LOGIN_URL_PATTERN` missing `.salesforce-setup.com`, and the classic `.userNavLabel` selector replaced with a Lightning global-header check. Those fixes are in the accelerator repo, ready to PR. |

**Deep-pass conclusion:** the two capabilities whose runtime lives entirely on
this machine (garak, ZAP) **execute live and green.** **All four now execute live and green** — garak and ZAP directly, Agentforce
recreated via `sf agent create` (6/6 assertions), and Salesforce driven through
the accelerator against a live scratch org (1 passed, after fixing the 4
documented LoginPage defects in that repo). Nothing gating any of the nine is a
defect in the repo being transferred.
