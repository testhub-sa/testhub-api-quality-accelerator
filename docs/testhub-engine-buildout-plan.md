# TestHub Automation Studio — bringing the other engines to life

**Date:** 2026-08-02 · Grounded in the code as it stands in `testhub api accelerator framework update`, verified against this machine.

---

## 1. Where the Studio actually is

One engine is live. Seven are labels.

`frontend/static/index.html:806` — the `MODULES` array:

| id | Module | State |
|---|---|---|
| `api` | API Test Automation | **live** — full intent → matrix → assets → run → evidence |
| `ui` | UI Test Automation | stub — renders a COMING SOON panel |
| `mob` | Mobile Test Automation | stub |
| `sf` | Salesforce Test Automation | stub |
| `perf` | Performance Testing | stub |
| `sec` | Security Testing | stub |
| `af` | Agentforce Testing | stub |
| `ai` | AI Agentic Testing | stub |

A stub is ~1 line of config plus a shared placeholder panel (`#module-stub`). There is no per-engine code behind any of the seven. That is the honest starting position, and it matches the architecture slide: Zone 2 shows one BETA and seven COMING SOON.

## 2. What an engine actually costs here

This is the important part, and it is better news than "seven products". The API accelerator is not a monolith — it is **five well-defined slots**. A new engine fills the same five.

| # | Slot | Where it lives today (API) | Size |
|---|---|---|---|
| 1 | **Rail entry** | `MODULES` in `index.html:806` | 1 line |
| 2 | **Intent panel** — the capture form | `#module-api` markup + `refresh()` | ~250 lines markup, ~150 JS |
| 3 | **Scenario matrix** — intent → the row set | `build_matrix()`, `build_matrix_form()`, `build_matrix_binary()`, `build_matrix_mft()` in `generator.py` | ~110 lines each |
| 4 | **Asset renderers** — rows → runnable files | `render_data_ts*()`, `render_test_ts()`, `write_excel()` | ~120–200 lines per body format |
| 5 | **Execute + evidence** | `/api/generate`, `/api/run`, SSE stream, `runner.py`, Ortoni | mostly **reusable as-is** |

`generator.py` is 1,674 lines, and the great majority of it is slots 3 and 4 *for six body formats*. The framing that matters: **you already built the hard, general machinery once.** Slot 5 is engine-agnostic. Slot 1 is trivial. The real per-engine work is slots 2–4, and only slot 4 is genuinely engine-specific — it is "what does a runnable asset look like for this tool".

That is why this is a sequencing problem, not a seven-products problem.

## 3. Feasibility offline — verified on this machine

I checked rather than assumed:

```
k6         NOT FOUND          ← performance engine binary absent
zap.sh     NOT FOUND          ← no ZAP install, no /Applications/*ZAP*
appium     /opt/homebrew/bin/appium     ← PRESENT
java       /usr/bin/java                 ← present (ZAP is a JVM daemon)
docker     /usr/local/bin/docker         ← present
xcrun      present            ← iOS simulators available
Android SDK ~/Library/Android/sdk        ← PRESENT
Playwright + chromium                    ← installed, already proven by the API suite
```

| Engine | Can it be built AND proven offline? | Blocker |
|---|---|---|
| **UI (Playwright Web)** | ✅ Yes, fully | None. Same runtime already installed and proven. |
| **Performance (k6)** | ⚠️ Assets yes, execution no | k6 binary absent. One `brew install k6` fixes it — but that needs network once. |
| **Mobile (Appium)** | ⚠️ Better than expected | Appium, xcrun and the Android SDK are all here. Needs a simulator/emulator booted; provable locally, not trivially. |
| **Security (ZAP)** | ⚠️ Assets yes, execution no | No ZAP. Java is present, so a local install works; the Docker route needs a network pull once. |
| **Salesforce UI** | ❌ Not end-to-end | Needs a sandbox org. Assets and keyword layer can be built offline; the proof cannot. |
| **Agentforce** | ❌ Not offline, by definition | Requires a live Agentforce/Testing Center endpoint. |
| **AI Agentic** | ❌ Not offline, by definition | Requires live model endpoints to evaluate agents against. |

Note this cuts **with** Lusanda's constraint, not against it. Her requirement — "must run fully within the client's network, no reliance on TestHub infrastructure during execution" — is satisfied by every engine above, because in all cases the *execution* is a local binary against a client endpoint. The offline problem here is only about **proving it on this laptop today**, not about the product's runtime model. Worth separating those two in the pitch; they get conflated easily.

> **UPDATE 2026-08-02 — section 4 below is now partly superseded.** We were given access to
> `testhub-sa/testhub-salesforce-automation-accelerator`. The keyword layer it describes was
> **deleted on 24 Jul** (commit `44b01f9`) in favour of page objects + fixtures. See
> `testhub-salesforce-alignment.md`. The coordination risk was real; the resolution is the
> opposite of what section 4 assumed.

## 4. The coordination risk, stated plainly

Vijay, Ashok and Sailesh are **already building the UI keyword layer** — `BrowserActions.ts` is done, `elementUtils.ts`, `BasePage`, `SFActions` are next, three layers, ~50% of Copado's keyword set for MVP, builder pattern for custom fields (per the 25 Jul notes and the 30 Jul MoM).

**I checked: none of those files are on this machine.** I have only seen `BrowserActions.ts` in a screenshot.

So there is a fork with real consequences:

- If the Studio's UI engine emits Playwright that calls **their keyword layer**, the two efforts compose — Studio becomes the governance/intent surface on top of the team's framework. That is exactly the Zone 1 / Zone 2 split the architecture slide already promises.
- If it emits raw Playwright, you have built **a second, competing UI framework** inside the same company, and the group will notice before the pilot does.

The first is obviously right. It means the UI engine's slot 4 renderer is blocked on having their keyword layer — or at minimum, its agreed function signatures. **Getting `BrowserActions.ts` + the reusable-functions list onto disk is the single highest-leverage unblock for the whole buildout.** It is also literally an open action item in the 25 Jul notes ("List Reusable Functions").

## 5. Recommended order

Driven by: provable offline, engine already installed, team momentum, and pilot value.

1. **UI (Playwright Web)** — the only engine that is 100% offline-provable today, shares the installed runtime, and has active team investment. Also the natural base layer for Salesforce UI.
2. **Performance (k6)** — smallest conceptual jump from the API engine. You already capture endpoint, method, payload, auth, thresholds. A k6 script is close to a re-render of data you collect *right now*. Highest reuse of slots 2–3 of any engine.
3. **Security (ZAP)** — same input surface again (endpoint + auth + payload), plus an OWASP API Top 10 rule set. Assets buildable offline; execution needs the install.
4. **Salesforce UI** — sits on top of #1's keyword layer. Sequenced after UI, not parallel to it.
5. **Mobile (Appium)** — toolchain is present, so this is more reachable than the slide implies; still the largest slot-2 rebuild (device matrix, capabilities, app upload).
6. **Agentforce**, 7. **AI Agentic** — assets and governance only until live endpoints exist. Be explicit with the group that these two are half-buildable, rather than letting them read as equivalent to the others.

Doing #2 immediately after #1 is deliberate: k6 gives you a **second live engine fastest**, which is what turns the Zone 2 slide from one BETA into a credible platform before the Cloud23 pilot.

## 6. Two decisions I need from you

Everything above is unblocked. These two are not, and they each roughly halve or double the work.

### A. What does "live" mean per engine?

- **(a) Assets only** — the Studio captures intent and emits governed, runnable files into the framework, same contract as the API accelerator. The user runs them.
- **(b) Assets + execution + evidence** — the Studio also runs them and streams results into the Ortoni evidence model, as the API engine does today.

For UI, both are reachable. For Mobile, Agentforce and AI Agentic, only (a) is honest right now. My recommendation: **(b) for UI and Performance, (a) for the rest**, and label them differently in the rail so the group is never misled about which is which — that is a Trust point, not a UX one.

### B. Which tree does this land on?

The zip lineage and the `ThabisoM` branch have already diverged once (~38 files differ; each side has files the other lacks). Building seven engines on the wrong lineage compounds that badly. Options:

- Bring `ThabisoM` up to the zip lineage first, then build on the branch.
- Build on the zip lineage and reconcile later (not recommended — the gap widens).
- Start a fresh integration branch off whichever tree you declare canonical.

I would resolve this **before** writing engine code, not after.

---

## What I can start on the moment you answer

- **UI engine, slot by slot** — rail entry, intent panel, scenario matrix, renderer, wiring — verified the same way the API engine was: headless Playwright, zero console errors, generated assets actually run.
- If `BrowserActions.ts` and the reusable-functions list land on disk, the renderer targets their keyword layer from day one and the two workstreams converge instead of competing.

One note on approach: this is a large, parallelisable build — seven engines with a shared five-slot anatomy is close to an ideal fan-out. If you want me to orchestrate it that way rather than sequentially, say so explicitly and I will.
