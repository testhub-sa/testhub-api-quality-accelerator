# Salesforce accelerator — five Lightning fixes

**For Vijay.** Patch: `salesforce-accelerator-lightning-fixes.patch` (4 files, ~146 lines).
Apply with `git apply` from the accelerator root, on `vijayaraghavan_branch`.

Every one of these was found by running the suite against a live scratch org, and each fix was
verified by the run getting further. The end state: **the Salesforce suite passes** —
`Name: "Acme Corporation" ✓ · Industry: "Technology" ✓`, 2 passed / 0 failed.

Two of these mean the Salesforce suite currently cannot pass for anyone, on any modern org — they
are not scratch-org quirks.

---

## 1. Login assumes a single-page form; Salesforce is identity-first

`LoginPage.login()` fills `#username`, then `#password`, then submits. Salesforce now serves an
**identity-first** login: the username page contains no password field at all, and the password
step renders only after the username is submitted. The suite times out waiting for `#password` on
a page that does not have one.

Confirmed at `test.salesforce.com` as well as the org's own domain, so it is not scratch-org
specific.

**Fix:** submit the username, wait for the password field, then continue. The extra submit is
skipped when the field is already present, so a legacy single-page org still works.

## 2. No handling for the first-login identity interstitial

A first login into a fresh org redirects through `contentDoor` to **"Register Your Mobile Phone"**
before reaching the app. Every post-login assertion blocks behind it.

**Fix:** dismiss with **"Remind Me Later"** — deliberately not *"I Don't Want to Register My
Phone"*, because a test should not permanently alter a user's security preferences. Note it has to
be *waited* for: an immediate `isVisible()` check loses the race against the redirect chain.

## 3. `POST_LOGIN_URL_PATTERN` misses the Setup domain

```ts
const POST_LOGIN_URL_PATTERN = /\.salesforce\.com|\.force\.com/;
```

Salesforce lands Setup on `*.my.salesforce-setup.com`. The hyphen breaks both alternatives, so the
pattern never matches. This was **already flaky rather than working** — it only passed by racing an
intermediate redirect before the browser reached the Setup domain.

**Fix:** add `\.salesforce-setup\.com`.

## 4. The record title locator matches nothing

```ts
pageTitle: 'h1.slds-page-header__title'
```

On a current record page the only `<h1>` in the document is the **app name** in the context bar,
and no element carries a `page-header__title` class. Measured: 1 `h1` (the app name), 0 elements
with that class.

**Fix:** target `<records-entity-label>`, the component that holds the record title.

Related, in `AccountPage`: Lightning opens an Account on the **Related** tab, but the field values
live on **Details**. The page objects assume Details is already active, so the Details tab is now
activated after navigation.

## 5. Field reading targets a component that is not on the page

```ts
this.container.locator(`lightning-output-field[field-name="${fieldApiName}"]`)
```

`<lightning-output-field>` only exists inside `lightning-record-form` / `lightning-record-view-form`
components. A standard record page does not render it — measured on a live org: **0 matches**.

Salesforce's own hook on a record page is the `data-target-selection-name` attribute,
`sfdc:RecordField.<Object>.<FieldApiName>` — the same identifier the Lightning App Builder uses to
target a field. Measured: **21 matches**.

**Fix**, in three parts, each of which was needed:

- **Match either form in one locator**, not `count()`-then-choose. `count()` resolves immediately,
  so on a tab that is still rendering it returns 0 and silently selects the branch that cannot
  match. Playwright's auto-waiting only helps when both alternatives sit inside the same locator.
- **Read the value from Salesforce's formatted-value component** (`lightning-formatted-text` and
  siblings). Inline edit wraps the value in a clickable affordance, so container `innerText`
  returns `"Acme Corporation\nEdit Account Name"`. Stripping buttons removes the value with it —
  the value lives *inside* the button.
- **Fall back** to container text with the trailing `Edit <label>` line dropped, for field types
  that render without a formatted component.

---

## Also worth knowing

The added login steps push a login past the suite's **60-second test timeout**; the runs above used
`--timeout=240000`. Worth raising the default for Salesforce projects.

## How to reproduce

```bash
sf org generate password --target-org <alias>        # scratch orgs have no password by default
sf data create record -s Account \
  -v "Name='Acme Corporation' Industry='Technology'" --target-org <alias>

# .env.dev: BASE_URL (org instance), SF_LOGIN_URL, ADMIN_USERNAME, ADMIN_PASSWORD
SF_ACCOUNT_ID=<record id> ENV=dev npx playwright test tests/salesforce/<spec> --timeout=240000
```

No credentials are stored in this repository; the scratch-org password lived in a local `.env`
outside it and was deleted after the run.
