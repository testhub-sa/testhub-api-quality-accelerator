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
