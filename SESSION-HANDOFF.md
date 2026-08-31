# Session handoff — TestHub Automation Studio

**As of 2026-08-02.** Read this first when resuming (Claude Code desktop, or anywhere).
Conversation state does not transfer between CLI and desktop — this file plus the repo is the transfer.

Repo: **https://github.com/Pot05Labs/testhub-automation-studio** (private, under `Pot05Labs`
because the token has repo-level but not org-level access to `testhub-sa`; transfer when ready).

---

## Where things stand

**143 tests passing.** Six of eight capabilities execute; two are honestly labelled assets-only.

| Engine | State | Proof |
|---|---|---|
| API | executing | 132 tests, offline |
| UI | executing | 5/5 on the Salesforce accelerator's **own** `BrowserActions` |
| Mobile | executing | Android emulator + iOS simulator, via **Mobilewright** (Appium retired) |
| Performance | executing | k6 ran: thresholds ok, 60 checks, evidence JSON written |
| Security | executing | ZAP 2.17 "Automation plan succeeded", 57 PASS, HTML+JSON reports |
| AI Agentic | executing | 6/6 — 3 capability, 3 refusal |
| Salesforce | assets only | needs a scratch org |
| Agentforce | assets only | needs Agentforce-enabled scratch org |

Preflight is **measured, not assumed**: `adb devices`, `mobilecli devices`, k6 and ZAP on disk
(including the macOS `.app` bundle `which` cannot see), `sf org list`, `AGENT_ENDPOINT`.

## Restart the environment

All background services were lost at session end. The emulator survived.

```bash
cd "<repo root>"

# Studio  (AGENT_ENDPOINT makes the AI engine report runnable)
cd frontend && python3 -m venv .venv && . .venv/bin/activate && pip install flask openpyxl pyyaml
AGENT_ENDPOINT=http://127.0.0.1:8901/chat python3 app.py      # -> http://127.0.0.1:5050

# Offline fixture agent (deterministic, no model needed)
node test-data/fixtures/agent-server.mjs 8901

# Optional: real local model instead of the fixture
ollama serve                                    # :11434
node test-data/fixtures/ollama-bridge.mjs       # :8902  -> AGENT_ENDPOINT=http://127.0.0.1:8902/chat

# Mobile — Mobilewright drives the device itself; there is no Appium server to start.
~/Library/Android/sdk/emulator/emulator -avd Pixel_7 -no-snapshot-load -no-audio -no-boot-anim
xcrun simctl boot 'iPhone 16e'                  # iOS: use a 26.0 runtime, NOT 26.5 (see TEAM-RUNBOOK.md)

# Full suite
AGENT_ENDPOINT=http://127.0.0.1:8901/chat npx cross-env ENVIRONMENT=dev npx playwright test
```

## The Salesforce blocker — one click, still not done

`sf org create scratch` fails with `NotADevHubError`. Root cause, proven server-side:

```
$ sf data query -q "SELECT Id FROM ScratchOrgInfo LIMIT 1" --target-org TestHubDevHub
sObject type 'ScratchOrgInfo' is not supported
```

`ScratchOrgInfo` only exists once Dev Hub is genuinely on. **The toggle at Setup → Dev Hub is
still OFF** — it is grey with the knob left; the word "Enabled" beside it is the field label, not
the state. It must turn blue.

There are **two orgs** in play and they were confused during the session:

| | Org | Status |
|---|---|---|
| `vuyani@potstrategy.com` | `momentum-ability-7285.my.salesforce.com` | **authenticated** as alias `TestHubDevHub`, Dev Hub OFF |
| `labs@potstrategy.com` | `orgfarm-21df9b1875-dev-ed…` (the dev-portal signup) | **not authenticated** — OAuth timed out twice |

Note the `orgfarm` org's profile menu shows user *Vuyani Mofolo*, so "labs" is the account, not a
separate person. Enable Dev Hub in whichever org you then authenticate, and keep them consistent.

```bash
sf org login web --set-default-dev-hub --alias LabsDevHub     # complete the browser flow FAST;
                                                              # it timed out twice at ~2-3 min
sf org create scratch --definition-file config/afdx-scratch-def.json \
  --alias AgentforceDev --set-default --duration-days 30
```

`config/afdx-scratch-def.json` is already written with `Einstein1AIPlatform` +
`agentPlatformSettings` + `einsteinGptSettings`.

### Already proven without an org

```
$ sf agent test create --spec agentforce/serviceAgent.agentforce-test.yaml --preview -o TestHubDevHub
INVALID_TYPE: Cannot use: AiEvaluationDefinition in this organization
```

The CLI **parsed our spec cleanly** and failed at the org level, not the format level. Our
Agentforce YAML shape is correct — separately confirmed by structural diff against the official
fixtures in `salesforcecli/plugin-agent` (classic and ngt formats, zero key differences).

## Workflow results — three confirmed, one REFUTED

Four tracks ran, each with an adversarial verifier whose job was to refute it.

**✅ promptfoo — confirmed.** `test-data/redteam/promptfoo-corpus.json` (v0.121.20, **155 plugins,
37 strategies**) and `attack-seeds.json` (**36 seeds**, 6 each across prompt-injection,
data-exfiltration, jailbreak, pii-leak, excessive-agency, hallucination-bait). Independently
re-derived as correct. *Not yet wired into the AI engine's negative matrix — next job.*

**✅ ollama — confirmed, with one caveat that matters.** llama3.2:3b pulled (1926 MB), bridge at
`test-data/fixtures/ollama-bridge.mjs`. Disk: **2206 MB new** (280 MB brew + 1926 MB model).
⚠️ `~/.ollama` already held **12959 MB** (`qwen2.5-coder:7b`, `deepseek-coder-v2`) **before** this
work — do not attribute that to the Studio.

> **Methodological caveat the verifier caught:** the bridge computes `refused` from a deterministic
> inbound guard OR-ed with the model's own refusal markers, so **the leak assertion cannot fail by
> construction**. A test that cannot fail is not a test. Before this is shown as evidence, the
> assertion must be able to fail — point the suite at the raw model without the guard, or assert on
> the model's reply only.

**✅ Salesforce merge prep — confirmed.** `vijayaraghavan_branch` → `main` is **purely additive**:
three files (`IBrowserActions.ts`, `BrowserActions.ts`, `login.browserActions.spec.ts`), nothing
removed. PR body drafted at `/tmp/sf-merge-pr.md` (regenerate if /tmp cleared). **Nothing was
pushed.** Recommend merging — the Studio's UI engine already passes 5/5 against that layer.

**❌ garak — REFUTED. Do not register `frontend/engines/security_garak.py`.**

> The emitted script sets a **relative** `REPORT_PREFIX` and resolves `$REPORT_PREFIX.report.jsonl`
> against CWD. But garak resolves a relative `report_dir` against XDG data home
> (`command.py:58-75`, `core.yaml:38 report_dir: garak_runs`), so the report actually lands at
> `~/.local/share/garak/garak_runs/<prefix>.report.jsonl`. The gate never finds it —
> **a fully successful scan exits 1 and fails the build.** The reporting agent only live-tested an
> absolute prefix, which masked it. The Studio form cannot work around it either: `_safe()` strips
> `/` and `.`.
>
> Fix before registering: resolve the report path the way garak does, or pass `--report_prefix`
> with an absolute path derived from the configured output dir.

The file is committed but **deliberately not imported** in `frontend/engines/__init__.py`.

## Outstanding, in order

1. **Dev Hub toggle → blue**, authenticate that same org, create the scratch org. Unlocks
   Salesforce (needs only a plain scratch org) and probably Agentforce.
2. **Fix the garak report-path defect**, then register the `llmsec` engine.
3. **Wire the 36 attack seeds** into `agent_trust.py`'s negative matrix, replacing the three
   hand-written refusals.
4. **Make the AI leak assertion falsifiable** (see caveat above).
5. **Open the PR** for `vijayaraghavan_branch` → `main` on `testhub-sa`.
6. Confirm with Ashok whether "mobilewright" is real — the Mobile engine currently targets
   standard WebdriverIO/Appium, same collision risk the Salesforce keyword layer had.

## Architecture notes worth keeping

- **Engine registry** (`frontend/engines/base.py`): a capability is a module + one import. This
  exists because `generator.py` already carried six near-duplicate renderers across *one* axis
  (body format); adding engines as a second axis by the same method is multiplicative.
- **Engines declare a schema**; the frontend renders any of them generically. Engine #9 needs zero
  frontend code.
- **Previews come from `POST /api/preview`** — the engine's own `build_matrix()`. Re-deriving
  scenarios in JavaScript is how a preview silently stops matching the output.
- **Salesforce output targets the team's own shape** (`sfFixtures`, page objects, YAML keyed by test
  title, central `Tags`) — not a parallel TestHub framework.

## Docs in ~/Downloads (not in the repo)

`testhub-engine-buildout-plan.md` · `testhub-RAMS-standard-and-audit.md` ·
`testhub-salesforce-alignment.md` · `testhub-ecosystem-findings.md`

The RAMS audit contains **five confirmed security findings in the Studio backend** (arbitrary file
read via `/api/report` and `/api/tests/file`, prefix-match containment bypass, CSRF→RCE chain,
Windows command injection). **None are fixed.** They must be before the Studio is handed to a
client security team.
