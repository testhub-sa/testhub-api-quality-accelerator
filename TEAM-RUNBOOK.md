# TestHub Automation Studio — Team Runbook

**Start here.** The other docs in this repo are history: how we got to each decision
(`docs/`), what a past session left behind (`SESSION-HANDOFF.md`), how the framework
itself is laid out (`FRAMEWORK_GUIDE.md`). This file is the one you need to run the
thing on your own machine and see it work.

---

## 1. Fifteen minutes to a running Studio

Verified by cloning this repo into an empty directory and following only these steps.

```bash
git clone <repo-url> testhub-automation-studio
cd testhub-automation-studio

npm install
npx playwright install

# DO NOT SKIP. Without .env the example suites fail on their first run —
# verified: 1 failed / 29 did not run before this step, 30 passed after it.
cp .env.example .env
# Then set API_KEY to the public demo key named in .env.example to run the
# bundled examples as-is, or to your own key.

cd frontend
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install flask openpyxl
python3 app.py
```

The Studio opens a browser at `http://127.0.0.1:5000` (it falls back to 5050 then 8000
if a port is taken). If it says *"already running … refusing to start a second
instance"*, that is deliberate — two Studios would share one `drafts/draft.json`.

**You now have eight engines in the left rail, and you can generate assets from all
eight.** Running what they generate is a separate question — that is section 2.

---

**Python 3.10+.** Tested on 3.14. Below 3.10 the Studio does not start at all —
it fails to import, rather than degrading. Older docs said 3.9+; that was wrong.

**Regenerating will not eat your edits.** If you hand-edit a generated spec and
regenerate, the Studio returns 409 and lists the files it refused to touch,
rather than silently replacing them. Files it wrote itself are reissued without
fuss. If you really do want them replaced, send `overwrite: true`.

## 2. What you can run, and what you need to install

This is the honest split, and it is the part worth understanding before you demo
anything.

Every engine **emits assets with nothing extra installed.** That is the product: you
describe test intent, the Studio writes governed, reviewable automation. Whether your
machine can also *execute* those assets depends on what is on it, and the Studio tells
you which — it probes your machine rather than assuming.

| Engine | Generate | Execute needs | Install |
|---|---|---|---|
| **API** | ✅ | nothing beyond npm | already done in §1 |
| **UI** | ✅ | Node 18+ / Playwright | already done in §1 |
| **Performance** | ✅ | k6 | `brew install k6` |
| **Security** | ✅ | OWASP ZAP | [download ZAP](https://www.zaproxy.org/download/) |
| **LLM Security** | ✅ | garak | `uv tool install garak` — **isolated, never in the Studio venv** (it pulls torch + transformers) |
| **Mobile** | ✅ | Android emulator or iOS simulator | Android Studio, and/or Xcode |
| **Salesforce** | ✅ | your own authenticated org | `sf org login web` |
| **Agentforce** | ✅ | your own Agentforce-enabled scratch org | see §5 |

**The five-minute demo path is API + UI.** They need nothing beyond §1. If you are
showing this to someone and want zero risk, show those two.

### Preflight is measured, not assumed

Each engine probes for what it needs — `adb devices`, `mobilecli devices`, `sf org
list`, k6 and ZAP on disk (including macOS `.app` bundles that `which` cannot see),
`AGENT_ENDPOINT` — and reports what it found. A missing tool produces a clear
"not installed, here is the install command" state, never a stack trace and never a
silent no-op.

So if an engine shows amber on your machine, that is the system working. Read the
reason: it names the tool and the command.

---

## 3. Known walls — read before you hit them

These cost real time to find. None of them are things you can reason your way past.

**iOS: use a 26.0 simulator, not 26.5.** On the iOS 26.5 runtime, the devicekit 0.0.23
agent's WebDriverAgent never becomes ready — at any timeout. It is a runtime/agent
incompatibility, not a configuration you can fix. iOS 26.0 works.

**iOS first run is slow, and that is expected.** A cold run downloads the agent,
installs an XCUITest runner and waits for WebDriverAgent — measured at 23.5s on a
virgin simulator. The engine floors the iOS timeout at 180s so this cannot look like a
test failure. Do not "helpfully" lower it.

**Real iOS devices need a PAID Apple Developer Program membership.** Not a
preference — measured. `mobilecli` re-signs the devicekit test runner but never
rewrites its bundle ID, so your provisioning profile must cover
`com.mobilenext.devicekit-iosUITests.xctrunner`. Attempting to register that App ID
under a free Personal Team returns:

> Failed Registering Bundle Identifier: The app identifier
> "com.mobilenext.devicekit-iosUITests.xctrunner" cannot be registered to your
> development team because it is not available.

mobile-next owns it. The only way around it is a **wildcard** App ID (`TEAMID.*`),
which is created in the Certificates, Identifiers & Profiles portal — paid membership
only. We confirmed the limitation is exactly this and nothing else: the same build with
a bundle ID we own succeeded on the free tier, issuing a certificate, registering the
iPhone, and producing profile `YF66ZQQGU9.com.potstrategy.signtest.probe` — note
**explicit**, never wildcard. That is what a free Personal Team gives you.

So: free tier signs your own apps on your own device fine; it cannot sign somebody
else's test runner. Simulator testing is fully proven. Real-device works when the
client supplies a wildcard provisioning profile, which is normal for mobile CI.

**The Paths dialog only steers some engines.** It offers four fields — Request
Payload, Test Script, Test Data (Excel), Response — which are the API
accelerator's outputs, and it is shown on every engine. "Test Script" also
steers the UI and AI engines. The Mobile, Performance, Security, LLM Security,
Agentforce and Salesforce engines read different keys and always write to their
own defaults under the repo root (`mobile/`, `perf/`, `security/`, `llmsec/`,
`agentforce/`, `tests/salesforce/`, `src/testdata/yaml/`). Changing the dialog
does not move them. Nothing is lost — the files are exactly where those engines
document them — but do not expect the dialog to relocate them.

**Mobile is Mobilewright, not Appium.** Appium is retired. Anything in `docs/` or
`SESSION-HANDOFF.md` that says otherwise is a historical record. There is no Appium
server to start.

**Mobile assets are a separate npm workspace on purpose.** `@mobilewright/test` bundles
its own `@playwright/test`; sharing the accelerator's `node_modules` produces "two
different versions of @playwright/test" and nothing runs.

**A Salesforce Starter trial cannot be a Dev Hub.** The Dev Hub settings page simply
404s. You need a Developer Edition org. This is the single most time-wasting dead end
in the whole setup.

---

## 4. Proving it works

```bash
# Studio unit tests — determinism, safety invariants, catalog integrity
frontend/.venv/bin/python -m pytest frontend/tests -q          # 56 passing

# The framework's own suites (both verified on a clean clone)
npx cross-env ENVIRONMENT=dev playwright test src/tests/formExample   # 30 passed
npx cross-env ENVIRONMENT=dev playwright test src/tests/portal        #  5 passed — UI

# Both suites also run in CI on every push to main — the framework suite and the
# Studio suite are separate jobs, so neither can hide a failure in the other.
```

The generator tests are worth understanding, because they are what makes the output
trustworthy rather than merely present. They assert that the same intent produces
byte-identical assets (without which no golden-file review is possible), that no
invented HTTP status codes appear, and that no secret literal is ever written into a
generated asset.

---

## 5. Salesforce and Agentforce — you need your own org

You cannot use someone else's. Both engines need an org you have authenticated.

1. Sign up for a **Developer Edition** org (not a Starter trial — see §3).
2. Enable Dev Hub: Setup → Dev Hub → toggle on. The toggle reads "Enabled" when it is
   on, and the UI is genuinely ambiguous. The definitive check is not the page — it is
   `sf data query -q "SELECT Id FROM ScratchOrgInfo" -o <alias>` succeeding.
3. `sf org login web`
4. `sf org create scratch -f config/afdx-scratch-def.json -a MyDev -d 30`

Scratch orgs expire. Check yours before you demo: `sf org list --json`.

---

## 6. Three defects we found in the team's Salesforce framework

Found while running the existing framework against a real scratch org. **Nothing was
changed in the team's repos** — these are reports, for whoever owns that code.

| Where | Problem | What actually works |
|---|---|---|
| `LoginPage` | Expects `#password`, but a scratch org renders the "Log In to Sandbox" page | Handle the sandbox login form |
| modal selector | `section.slds-modal` | `div.slds-modal` |
| field selector | `lightning-input-field[field-name="FirstName"] input` returns **0 matches** | `input[name="firstName"]` |

All three were observed against a live org, not inferred from reading the code.

---

## 7. Where things stand

**Proven end to end, executing:** API, UI, Performance, Security, LLM Security, Mobile
(Android emulator + iOS simulator), AI Agentic.

**Assets proven, execution needs your own org:** Salesforce, Agentforce.

Some source files under `src/ui/` are vendored from Vijay's branch and carry attribution
headers naming him as the author.

## 8. Known gaps

Written down rather than left to be discovered. Nothing here blocks using the Studio;
they are the honest edges. Roughly in the order they are worth attention.

| # | Gap | Why it matters |
|---|---|---|
| 1 | **`generator.py` is 1,767 lines** with 6 near-duplicate `render_data_ts*` and 4 `build_matrix*` | Not cosmetic. A wrong HTTP-status assumption had to be fixed in three separate places because of this duplication, and the first fix missed two of them. The next defect will behave the same way. |
| 2 | **Windows is unproven** | Two Windows-specific bugs were found and fixed (ZAP detected via `zap.bat`, platform-aware install hints) and the process handling is cross-platform, but no one has actually run this on Windows. |
| 3 | **Salesforce APIs are not covered** | What exists is Salesforce *UI* automation — page objects and flows. API-level Salesforce testing remains future work. |
| 4 | **Real-device iOS needs a paid Apple Developer membership** | Measured, not assumed — see §3. Simulator testing is fully proven. |
| 5 | **UI engine has never run against a real Cloud23 application** | It is proven against a local fixture and the accelerator's own keyword layer. |
| 6 | **iOS 26.5 does not work at all** | devicekit 0.0.23's WebDriverAgent never becomes ready, at any timeout. Use an iOS 26.0 simulator. |
| 7 | **Two test-data conventions** | The API engine writes `test-data/excel`; the Salesforce engine writes `src/testdata/yaml`. Pick one. |
| 8 | **No `src/interfaces/`** | Interfaces live only in `src/ui/interfaces/`; the auth classes declare theirs inline. The coding standard asks for interfaces and gets them, just not centrally. |
| 9 | **The Paths dialog steers only some engines** | See §3. Four fields, six engines that ignore them. |
| 10 | **The Studio runs on Flask's development server** | Correct for a localhost tool, and it binds to 127.0.0.1 with a CSRF guard. It is not a production server and is not meant to be one. |

### What is deliberately NOT a gap

The engines that emit assets but cannot execute them — Salesforce, Agentforce, and any
engine on a machine without its tooling — are not broken. Emitting a reviewable,
governed asset is the product; execution depends on what your machine and your org can
reach, and preflight tells you which. An amber badge is the system being honest.
