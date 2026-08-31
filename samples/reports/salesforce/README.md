# Salesforce — PASSING, after five fixes to the accelerator

Run 2026-08-10 against live scratch org `AgentforceDev`, with a real Account record
(`001cU00001145o8QAA` — Acme Corporation / Technology) seeded via the CLI.

**Status 2026-08-10: the suite passes** — `Name: "Acme Corporation" ✓ · Industry: "Technology" ✓`,
2 passed / 0 failed against a live scratch org, with the generated spec unmodified. The five
accelerator defects below are fixed and handed over as a patch:
`docs/salesforce-accelerator-lightning-fixes.patch` (+ `.md` write-up).

**The Studio's Salesforce engine works.** The generated spec compiles, its imports resolve
against the team's framework, it authenticates, it navigates to the correct record, and it drives
the accelerator's page objects exactly as designed. What it cannot do is finish, because the
accelerator's page-object layer no longer matches the Salesforce UI it targets.

That is the finding. It is not a Studio defect, and it affects every Salesforce test the team
runs — not just generated ones.

## Five defects found, in the order they surfaced

Each was diagnosed from a real failure, fixed in a local copy, and the run pushed further.
**Nothing in the accelerator repo was modified** — these are proposals, not changes.

**1. Login assumes a single-page form; Salesforce is identity-first.**
`LoginPage.login()` fills `#username`, then `#password`, then submits. Salesforce now serves an
identity-first login: the username page contains no password field at all, and the password step
only renders after the username is submitted. The run timed out waiting for `#password` on a page
that does not have one — at `test.salesforce.com` too, so it is not scratch-org specific.
*Fix:* submit the username, wait for the password field, then continue. Legacy single-page orgs
still work if the extra submit is skipped when the field is already present.

**2. No handling for the first-login identity interstitial.**
A fresh org redirects through `contentDoor` to "Register Your Mobile Phone" before the app. Every
post-login assertion blocks behind it. *Fix:* dismiss with "Remind Me Later" — deliberately not
"I Don't Want to Register My Phone", since a test should not permanently alter a user's security
preferences. Note the prompt loses a race against an instant `isVisible()` check; it has to be
waited for properly.

**3. `POST_LOGIN_URL_PATTERN` misses the Setup domain.**
`/\.salesforce\.com|\.force\.com/` does not match `*.my.salesforce-setup.com`, where Salesforce
lands Setup — the hyphen breaks it. This was already flaky rather than working: it only passed by
racing an intermediate redirect. *Fix:* add `\.salesforce-setup\.com`.

**4. The record title locator matches nothing.**
`pageTitle: 'h1.slds-page-header__title'`. On a current record page the only `<h1>` in the entire
document is the app name in the context bar, and no element carries a `page-header__title` class.
The title lives in the `<records-entity-label>` web component. *Fix:* target that.

**5. Field reading targets a component that is not on the page.**
`LightningRecordForm.getFieldValue()` looks for `lightning-output-field[field-name="..."]`.
A live probe found **zero** such elements on the Account Details tab (and zero
`records-record-layout-item`). This one is left for the team: identifying the correct component is
their call, not ours.

Also worth knowing: Lightning opens an Account on the **Related** tab, so the Details tab must be
activated before any field read — the page objects assume Details is already active. And the added
login steps push a login past the suite's 60-second test timeout.

## Reproducing

```bash
sf org generate password --target-org AgentforceDev      # scratch orgs have no password by default
sf data create record -s Account -v "Name='Acme Corporation' Industry='Technology'" \
  --target-org AgentforceDev
# in the accelerator, with .env.dev holding BASE_URL / SF_LOGIN_URL / ADMIN_USERNAME / ADMIN_PASSWORD:
SF_ACCOUNT_ID=<id> ENV=dev npx playwright test tests/salesforce/<spec> --timeout=240000
```

Generated assets: `../../generated/sfSpec/account.spec.ts`, `../../generated/sfData/sf-account.yaml`.

No credentials are stored in this repository. The scratch-org password was written to a local
`.env` outside it and deleted after the run.
