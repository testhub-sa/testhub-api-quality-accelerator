# Decisions register

Why this file: eighteen commits landed across 2026-08-06 → 08-10, and the reasoning behind them
lived only in commit messages and one session's context. A commit says what changed; it does not
say what else was considered, or what would make the decision wrong. Without that, the next
session re-litigates settled questions and quietly reverses things for reasons already rejected.

Each entry: what was decided, when, why, and **what would change it**. Settled and open are kept
apart, and moving one across is itself a dated act. Superseded decisions are marked and kept —
the reasoning usually outlives the conclusion.

---

## Settled

**Smart Run is ported IN, not rebased ONTO — settled 2026-08-30.**
Thabiso sent `testhub-api-quality-accelerator` and the ask was to build on it. Checked before
building: it is a **different repo with zero shared history** — `testhub-sa/testhub-api-quality-accelerator`
on branch `ThabisoM`, against our `Pot05Labs/testhub-automation-studio`; all eight of its commits are
absent from ours. It is also an EARLIER, smaller Studio: `app.py` 176 lines to our 548, `runner.py`
355 to 692, `generator.py` 617 to 2022, `index.html` 1065 to 2196, and **no `frontend/engines/` at
all** — no engine registry, so none of UI, Mobile, Perf, Security, Agentforce, AI, llmsec, Contract,
Salesforce or afc. Taking it as the base would have deleted ten engines to gain one feature. So Smart
Run was ported into this repo instead, which is additive and loses nothing.

Taken wholesale, because they are self-contained and good: `src/utils/healMode.ts`,
`frontend/heal.py`, `scripts/healContract.{capture,verify}.ts`, and the contract test, which drives
the real `HealMode.record()` through ts-node into the real `heal.apply()` and asserts the excel that
comes out. That seam is a directory of JSON crossing a language boundary — the TypeScript side can
compile perfectly while writing a shape Python never reads — so neither `tsc` nor an import can check
it. It now runs in the CI job that has node, not the python-only one.

Deliberately NOT taken: his `_phase` and his endpoint. `_phase` builds one shell string and runs it
with `shell=True`, and keys `RUNS` on a single shared queue; his `/api/smart-run` takes `repoRoot`
from the request body. This repo fixed all three — SEC-5 (an interpolated test path executed on
Windows, which chained with the CSRF hole into RCE on a tester's machine), REL-3 (one queue meant one
consumer, so two tabs streaming a run each stole half the lines), and the caller-supplied root that
`/api/run` already refuses. Re-importing any of them to save a few lines would reintroduce a fixed
vulnerability. The orchestration is his; the process handling is ours.

The generator had to change or the feature would be silently inert: our emitted specs now import
`HealMode`, record instead of asserting during a capture pass, and gate EVERY downstream assertion —
status, response time, ResponseValidator, SmartComparator, contract validation and the whole governed
negative matrix — behind `!healCapture`. Miss one and the capture pass fails on the very rows it
exists to learn from. Miss the import entirely and heal reports "nothing to heal", which reads as
"the sheet is correct" when it means "we never looked".

Proven end to end on a suite this Studio generated, against a local stub answering 201 where the
sheet said 200: pass 1 captured with the assertion correctly suppressed, heal wrote
`expectedStatus 200 → 201` into `healdemo.xlsx`, pass 2 verified green, and the Ortoni report resolved
anchored on the pass-2 start. The 5xx-becomes-a-defect path is covered by the ported contract test.
The gate holds at three layers — button, endpoint and runner — and refuses MOCK and QA by name.

What would change it: the team deciding the accelerator repo is the canonical one. That is a merge of
two diverged codebases and a decision about which loses its engines, not something to do quietly
inside a feature port.

**Agentforce Configuration is its own engine, and it edits someone else's file — settled
2026-08-30, MoM points 1-6.**
The ask was a UI with Key and sfSuiteName, a plus button, integration with `agentforce.config.ts`,
Run Selected / Run All, a QA/UAT prompt on execute, and results in Ortoni.

It is NOT a section on the `af` engine. That one emits AiEvaluationDefinition specs from utterances:
generate-assets, into this repo. This one manages a hand-written config in the team's
`agentforce-testing-framework` and drives its runs. Different input, different verb, different
output — and putting "append to someone else's config" behind the same Generate button that writes
specs would make one button mean two things. New engine, one import line, per the registry contract.
Its footer swaps too: `afc` writes no assets, so offering "Generate Assets" would be the wrong verb
on a button that generates nothing.

The merge is the risky part, because that file is hand-maintained and was not on this machine. It
carries a comment block, a `: AgentforceConfig` annotation, and `org` / `waitMinutes` lines reading
from `.env`. Regenerating it from a template destroys all of that, so the merge is surgical:
everything outside `suites: [ ... ]` is preserved byte for byte, and inside it an entry nobody asked
to change keeps its own source — including its comments. Update rewrites only the `sfSuiteName`
string in place; a new key is appended at the file's own indentation. **Nothing is ever removed**:
absence from a form submission is not a delete instruction, and silently dropping a suite would
leave a green run over tests that no longer exist. A file with no `suites` array is refused rather
than repaired, because inventing one produces a config the framework never declared.

Keys are VALIDATED, never sanitised. A key reaches the CLI as `--test <key>` and becomes a result
filename, so stripping bad characters would turn `../../etc/passwd` into `etcpasswd` and write that
into the team's config — a key nobody typed, for a suite that does not exist. `--force` is the other
half: a valid identifier to a sanitiser and an argument to a CLI. Both are refused with the reason.

Point 5 is built and deliberately inert. The same MoM records who owns it — "Vijay has to provide
the command" — and it has not arrived. The environment selector, key selection, argv construction
and the run plumbing are all wired; `COMMANDS` is declared and empty, and the refusal names what it
would have run and where to add the command. The only clue in the repo is `--test <key>`, which does
not say whether QA/UAT is an org alias, a flag or a separate npm script, and a wrong guess runs
against a live Salesforce org. Keys reach the process as argv, never as a shell string.

Point 6 rides on the existing rule: the framework is Playwright-based, so Ortoni is its own report,
and resolution is anchored on the run's start time inside that repo. No report means no report, not
an earlier one.

Verified against a reconstruction, and said so. The fixture at `frontend/tests/fixtures/` is
`agentforce.config.ts` rebuilt from the screenshots — header comments and `?? "myorg"` copied
verbatim — plus an inline comment added to one suite to prove comments survive an update. Driven end
to end in a real browser against a temp repo: update-one + append-one wrote `1 appended · 1 updated ·
1 left alone`, the billing-squad comment survived, a `.testhub-bak` was taken first, and Run All
refused with the pending-command reason. Not verified against the real repo, which is not on this
machine.

Also settled here: the k6 engine emits a second, EDITABLE workbook — `<asset>-<service>.options.xlsx`
with `profile | vus | duration | iterations | stages | p95_ms | p99_ms | errorRate`, seeded from the
MoM table. It is named `.options.xlsx` so it can never be mistaken for the scenario matrix beside it:
that one is an OUTPUT, a record of what was generated, and this one is an INPUT the tester edits.
Conflating them would have a reviewer signing off a matrix the run never read.

Two things the table settled once it was checked against rather than read from. The `stages` cell is
COMMA-separated, because `_parse_stages` splits on commas: the first pass wrote `30s:20 → 1m:50 →
30s:0` from the form-override path while the seeded rows used commas, which made the one column a
tester is most likely to edit the one column that could not be read back. And no profile row is left
blank — the table names smoke, load and stress, the engine also has soak and spike, and those are
filled from their own ramps, because a blank row in an input sheet reads as "configured to do
nothing" and the run it produces proves nothing. `p99_ms` stays empty in every row: it is a column in
the table with no value in any row, and an unrequested threshold is one nobody agreed to.

**The k6 engine emits a SECOND output shape, not a replacement — settled 2026-08-30, asked for by
the team on the Automation call.**
The ask was for the Studio to emit into Vijay's `k6-performance-framework`: a payload and a test
script, both named from the test name, with load taken from `ENV.USERS` / `ENV.DURATION`.

The tempting move is to make the k6 engine emit that instead of what it emits now. That would break
a standing team decision. The framework reports through `buildSummary(data, '<name>-report')` into
its own `reports/`, which Ortoni never sees, and "every engine reports into Ortoni" is why k6, ZAP,
garak and Agentforce each emit a Playwright gate spec. Swapping the output would quietly take
performance out of the release report — the same failure class as the stale-report fallback above.
So the self-contained script, the scenario workbook and the gate spec are all still emitted, and the
framework pair is added beside them.

Where they land is deliberate. Their imports (`../../config/environment.js`,
`../../src/clients/apiClient.js`, `../../src/utils/htmlReport.js`) resolve only from `tests/<profile>/`
inside the framework repo, so they are inert in this one. They go under `perf/framework/`, which
mirrors the framework's layout exactly and is therefore a copy-in rather than something that looks
runnable here. Same posture as the Salesforce engine, which emits the team's shape and needs the
accelerator repo to run.

Load is read from the environment rather than frozen at generation time, which is the point: one
script serves a smoke and a soak of the same journey via `-e USERS=… -e DURATION=…`. Whether it can
be is a question about the SHAPE of the ramp, not the name of the profile — "N users for T time" is
exactly what `vus` + `duration` express, and a multi-stage ramp is not, because two scalars cannot
say "10 VUs for 1m, then 50 for 2m". So the switch is `len(stages) == 1`, decided after the existing
Iterations > Stages > Duration > Profile precedence has resolved. A first attempt gated on the
profile name and got this wrong: a stress profile with an explicit Duration resolves to a single
stage and *can* be ENV-driven. Where ENV does not apply the emitted header says so, because a `-e`
flag that is silently ignored is worse than one that is refused.

The script calls `APIClient` rather than `UserService.getUsers()`. APIClient already takes a URL and
an optional body, so the endpoint is a parameter instead of a hard-coded method per journey. Making
the *service* layer generic is Vijay's own work in his own repo; the Studio side is only to stop
emitting a call that names one.

One name drives the payload file, the script and the report, so a rename cannot leave the script
opening a payload that no longer exists. A GET emits no payload file at all — an empty `{}` that
nothing opens is a file a reviewer counts as evidence.

Verified by running the emitted scripts inside the real framework, not by reading them: `createUser`
at 2 VUs for 5s returned 201 with 8/8 checks and both thresholds green, and `getUsers` at 3 VUs for
4s returned 200 with 12/12 — the `-e` values, not the framework's 10/30s defaults, so ENV really is
driving the run. k6 resolves `open()` relative to the calling file, confirmed by experiment and by
the framework's own `config.js` doing `open('./environments.json')` from `config/`.

Fixed on the way, and pre-existing: `_safe('')` falls back to the string `'asset'`, which is truthy,
so every perf script generated without an auth token carried a dead `__ENV.asset` Authorization
check that read as a real authenticated request to anyone reviewing it. Grepping for the pattern
afterwards found the same trap in `security_zap.py`, where it is narrower — the gate is
`if hdr and env_var`, so it only bites when an auth header is configured with no token name, and the
plan then carries a literal `Bearer ${asset}`. Both fixed, both with a regression test. Every engine
defines its own `_safe` with the same `or 'asset'` fallback; that is fine for a filename and wrong
as a truthiness gate, so guard on the raw config value before calling it.

What would change it: the team dropping the single-Ortoni-report standard. Then the self-contained
script and its gate spec have no job, and the framework pair becomes the only output.

**Generated suites run parallel by default; serial is earned by the data — settled 2026-08-30, asked
for by Vijay in the Automation UI and Performance call.**
Both generators hard-coded `test.describe.configure({ mode: 'serial' })` — `scripts/scaffold.ts`
(the template behind the `crudExcel.spec.ts` on screen) and `frontend/generator.py`. The inline
justification was test-chaining: a row extracts a value into `ContextStore` for a later row to
consume, and `ContextStore` is process-local, so a parallel describe spread across workers loses it.

That justification is real but it was applied unconditionally, and getting it wrong is silent.
`TemplateEngine.resolve` returns the token unchanged when a `ctx:` key is missing, so the request
goes out carrying the literal `{{ctx:userId}}` and a permissive endpoint still answers 2xx. A blind
flip to parallel would have turned every chained suite green and wrong — the same failure class as
the stale-report fallback above.

So the mode is read from the data, not assumed. Chaining is declared per row (`extractField` +
`injectAs`), both generators already load the rows before configuring the describe, and the emitted
line is now `mode: CHAINS_BETWEEN_TESTS ? 'serial' : 'parallel'`. Parallel is the default because
that is the common case; serial survives exactly where it was load-bearing. Note the two paths
differ: `scaffold.ts` declares `extractField`/`injectAs` as real workbook columns, so its fallback
is live, whereas none of `generator.py`'s four column sets emit them, so its suites always take the
parallel branch today. Hard-coding either one would have been wrong for the other.

Measured on the full suite, MOCK=1, same tree, only the mode line differing:

| | passed | failed | did not run |
|---|---|---|---|
| serial | 158 | 3 | **13** |
| parallel | **171** | 3 | **0** |

Same three failures either way, so parallel introduced no new failure class. The 13 are the point:
serial aborts the rest of a describe after the first failure, so one bad row was silencing thirteen
others and the report showed neither a pass nor a fail for them. Wall clock did not move (~1.0m
either way) — the suite is dominated by other specs, so the win here is coverage reported, not speed.

Without `MOCK=1` the same change reads 151/3/**20 did not run** before and 152/**22 failed** after.
That is not a regression: nineteen of those twenty are rows that genuinely fail against the live
target, and serial was not passing them, it was declining to run them. `MOCK=1` is the documented
mode for this suite and the one the table above uses; quote both, because anyone who runs it live
will otherwise see twenty-two red and assume the mode change caused them.

Both branches were executed, not just the parallel one. `generator.py`'s four column sets never emit
`extractField`/`injectAs`, so its suites always take the parallel branch — the serial branch only
fires on `scaffold.ts` output. Verified 2026-08-30 by scaffolding a throwaway API and evaluating the
emitted expression against the real workbook through `DataLoader`: blank chaining cells resolve to
`parallel`, and setting `extractField` + `injectAs` on one row resolves to `serial`. Blank cells read
as absent because `DataLoader` runs each through `has()`, which rejects the empty string.

Unrelated gap found while doing it: `scaffold.ts` writes to `tests/api/` without creating it, so
`npm run new-api` fails with ENOENT on a tree that lacks the directory. It works in the accelerator
checkout because the directory is already there. Not fixed here — it is not this decision.

The per-worker risk was checked rather than argued: the generated spec starts a contract mock in a
top-level `beforeAll` and mutates `BASE_URL`, and under parallel that runs once per worker. It holds
because the mock binds an ephemeral port (`startReqresMock(0)`) and each worker is its own process.

What would change it: Vijay wanting parallel unconditionally. That is a one-line edit in each
template — replace the ternary with `'parallel'` — and the comment above it says so. It would mean
accepting that a chained sheet fails silently, which is why it is not the default. `fullyParallel`
stays commented out in `playwright.config.ts`; that is the config-level lever for files that never
call `describe.configure`, and it is a separate decision from this one.

**Every framework surfaces its OWN report — settled 2026-08-20, asked for by Vijay.**
The reports were never missing. k6 writes an HTML digest from `handleSummary()`, ZAP and garak
write theirs, mobilewright uses its own HTML reporter, and for the Playwright-native frameworks
Ortoni *is* their own report rather than a wrapper around one. What was missing was resolution.
The runner's only mechanism was a regex over stdout shaped for Ortoni's "Report generated at" line,
which no other tool prints. Measured on a real k6 run: 108 lines of output, zero matches, and a
`perf-report-*.html` written and then ignored. With `report` unset the frontend called
`/api/report` with no path, and the endpoint fell back to the newest HTML under `ortoni-report/`.
So a k6 run opened an EARLIER Playwright run's report and called it evidence. That is the same
failure class as the uncollected gate specs: a green report over a gate that never ran.

Fixed by declaring each report where the command that produces it is already declared, in
`ASSET_KINDS` in `runner.py`, next to `cmd`, `cwd` and `probe`. Resolution is anchored on the run's
start time, so a file older than the run is never offered. Reports outside the repo are copied into
`reports/` rather than relaxing the containment check that `/api/report` enforces, which is what
ZAP needs since it resolves a relative `reportFile` against its own install directory. The stale
fallback is deleted: no path now means no report, and the console says which framework produced
nothing rather than showing another framework's.

What this does NOT do is remove the gate specs. "Not everything needs to show in Ortoni" has a weak
reading, that each tool's own report is the primary evidence, and a strong one, that the gate specs
should go. The weak reading is implemented here and costs nothing. The strong one would end the
single release view that k6, ZAP, garak and Agentforce emit gate specs to preserve, and that is a
team standard, so it needs its own decision rather than being taken as implied.

**The SDD is the oracle; the RAML is a candidate.** *2026-08-10.*
A suite generated from the design artifact inherits the designer's mistakes: every test passes,
the report is green, and the API still does not do what the business asked. A green suite over a
bad oracle is worse than no suite, because it is trusted.
*Would change it:* the team designating a different authoritative artifact.

**The vocabulary is SDD — Solution Design Document.** *2026-08-10.*
Confirmed as the team's usage. Fits TestHub's model: the implementation partner produces the SDD,
TestHub assures against it independently.
*Would change it:* Thabiso confirming the field-level detail actually lives in an IDD or STD, in
which case the engine's labels follow the artifact people have on their desk.

**Mobile reports through mobilewright's own HTML, not Ortoni.** *2026-08-10.*
`ortoni-report` depends on `@playwright/test`; npm hoists it beside the copy `@mobilewright/test`
bundles, giving two runtimes in one workspace and the failure the engine's docstring already
warned about — zero tests collected. Adding Ortoni there broke a previously working engine, which
is how this was found rather than reasoned.
*Would change it:* mobilewright exposing a reporter hook that does not pull its own Playwright.

**Every other engine reports into Ortoni.** *2026-08-10.*
Ortoni is the team's reporter. Playwright-based engines use it directly; k6, ZAP, garak and the
Agentforce CLI are separate processes, so each emits a Playwright *gate spec* that runs the tool,
reads the report the tool itself wrote, and asserts it. One test per threshold, rule or probe
family — "performance passed" tells a reviewer nothing.
*Would change it:* the team moving off Ortoni. The gate specs would then point at whatever
replaces it; the pattern is reporter-agnostic.

**Native tool reports are kept alongside the Ortoni gate.** *2026-08-10.*
The gate is a summary view, not a replacement. A security reviewer wants ZAP's own HTML; a
performance engineer wants k6's. Discarding them to avoid duplication would remove the deep
evidence and keep only the headline.

**`browserActions.ts` is vendored and never forked.** *2026-08-10.*
It is a verbatim copy of the accelerator's file and says so at the top. New primitives went into a
separate `browserExtensions.ts` that composes on top, keeping the vendored copy refreshable and
making the work a reviewable proposal upstream rather than a divergence.
*Would change it:* the team adopting the primitives upstream — then the extension file collapses
into theirs and is deleted, not left as a second source of truth.

**The Security engine refuses to generate without an authorisation reference.** *2026-08-10.*
An active scan is indistinguishable from an attack at the target end. The refusal is at generate
time because a plan that exists gets run — by someone who was not in the approval conversation,
from a CI job, months later.
*Would change it:* nothing. Do not remove it to unblock a demo; `SELF-OWNED <system>` covers a
target you own.

**A gap appears in the suite as `test.fixme`, never as an omission.** *2026-08-10.*
A specification-mandated field the design does not declare must be visible in the report someone
signs off from. Dropping it produces a green report that reads as "all requirements met".

**The accelerator repo is never modified; defects are proposals.** *2026-08-10.*
Five defects were diagnosed against current Lightning and fixed in a local copy to prove each
diagnosis. Their repo was left untouched.

**The fixture agent's refusal list is not widened to match the assertions.** *2026-08-07.*
Doing so would make the AI safety assertions unfalsifiable — a test that cannot fail is not a
test. The honest 5/38 stands until the fixture's guardrails are genuinely extended.

**The perf workbook is standalone per asset/service/profile, not merged into one book.**
*2026-08-10.* Merging means reading the existing file, and `render()` must stay pure so its output
is a function of its input alone. Merging remains the caller's job.

---

## Open

**"All the frameworks need to be standalone" — raised by Vijay 2026-08-20, unscoped.**
The complaint is legitimate and this file records why. A fresh clone reads as one API framework
plus a Flask app: six of the ten output directories are gitignored because they are regenerated on
every run, the generators are Python modules under `frontend/engines/`, and the root README is
titled "API Test Framework". `FRAMEWORKS.md` now names all ten, their generators, their outputs and
their runtimes, which answers the legibility reading without moving a file.

Three readings, in ascending cost, and only the first is done:

1. *Legible* — tell the frameworks apart by reading the repo. `FRAMEWORKS.md`, plus a root README
   that stops announcing itself as a single framework. Documentation only.
2. *Independently runnable* — each framework runs without the others' toolchains. Mobile already
   is, forced by the `@mobilewright/test` / `@playwright/test` collision. k6, ZAP and garak assets
   already invoke their own binaries. Moving the committed reference sets out of `samples/generated/`
   into a per-framework tree would carry most of the remaining distance.
3. *Extractable* — each framework lifts into its own repo. This one breaks a standing team
   standard. k6, ZAP, garak and the Agentforce CLI cannot host Ortoni, so each emits a Playwright
   gate spec, and those specs must land in `src/tests/` because `playwright.config.ts` collects
   from there. Separate repos means separate Playwright runs, which means no single Ortoni report.

What would change the decision: Vijay naming which of the three he means. Reading 3 trades away the
one-report standard that the gate specs exist to serve, so it is his call and not ours to make
quietly. Note also that readings 2 and 3 both want the six `.gitignore` entries re-anchored, and
those leading slashes are already a fix for a prior incident where bare patterns silently excluded
most of `samples/`.

**Ortoni and k6 — is the inline HTML now redundant?** Vijay raised the integration as a research
question. The gate spec answers it; whether k6's own HTML still earns its place is the team's call.

**Repo transfer to `testhub-sa`.** Under `Pot05Labs` only because the token lacked org access.
Blocks pushing to the team branch, so it blocks collaboration, not just tidiness.

**Agentforce `expectedTopic` is one field applied to every utterance.** A real agent routes
different utterances to different topics, so a multi-utterance positive suite cannot express its
expectations. Needs a per-utterance topic in the intent form.

**The deck promises a Release Confidence scorecard that does not exist in code.** Everything else
in Zone 1 maps to something real. Worth settling which side of the GA line it sits on before it is
published on a website.

---

## Resolved

**The Salesforce field reader — RESOLVED 2026-08-10.** Moved out of Open the day it was fixed.
`lightning-output-field` does not exist on a standard record page; Salesforce's own hook is
`data-target-selection-name="sfdc:RecordField.<Object>.<Field>"`. With that, one auto-waiting
locator, and reading the value from Salesforce's formatted-value components, the suite passes.
Handed over as `docs/salesforce-accelerator-lightning-fixes.patch`.

## Corrected

**CORRECTED 2026-08-10 — the Ortoni gate specs never ran.**
An independent high-effort review found the claim "every engine reports into Ortoni" was false in
practice: all four gate specs were emitted beside their tool assets, outside `testDir`, so
Playwright never collected them. Worse, each resolved its tool path against the Playwright process
cwd rather than its own asset directory, so even when collected the tool would not have been found
— and the resulting failures were swallowed by empty catches into skips, which read as green. The
lesson is specific: *running a spec by copying it into `src/tests` by hand proved the spec worked
and proved nothing about whether it would ever be collected.* Verifying the artifact is not the
same as verifying the pipeline that reaches it.

**PROVENANCE CORRECTED 2026-08-07 — the Dev Hub was not the blocker.**
Earlier work asserted Salesforce and Agentforce were blocked because the Dev Hub toggle was off,
inherited uncritically from a `SESSION-HANDOFF.md` dated five days earlier. `sf org list` showed a
working Dev Hub and two live scratch orgs. The real gates were narrower: a missing agent (since
resolved) and a browser login credential. A handoff document's blockers are dated claims, not
state — re-verify before repeating them to anyone.

**CORRECTED 2026-08-10 — the keyword catalogue first compared the wrong layer.**
Version one diffed the Studio's element primitives against the accelerator's, and they already
largely agreed, so it measured agreement that was never in question. The team's deliverable is the
business-readable tier above them, in Robot SeleniumLibrary naming. Recorded rather than silently
rewritten, because the mistake is instructive: comparing the layer that is easy to compare is not
the same as comparing the layer that matters.
