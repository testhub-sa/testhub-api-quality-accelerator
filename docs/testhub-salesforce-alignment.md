# Alignment: Studio UI engine ↔ Vijay's Salesforce accelerator

**Date:** 2026-08-02 · Source: `testhub-sa/testhub-salesforce-automation-accelerator` @ `main` (read-only clone)

## The headline

**The keyword-driven design is gone.** I built the Studio's UI engine against the
`BrowserActions.ts` surface from the 30 Jul screenshot. That surface no longer exists.

```
commit 44b01f9  vijdhal <dhanapalvijayaraghavan@gmail.com>  2026-07-24
  Replace keyword-driven engine with SFReusablePage; add Contact create flow

  Removes ElementUtil/KeywordEngine/LocatorUtil and the keyword-library spec
  in favor of consolidating reusable Lightning record actions into SFReusablePage.

  -  src/utils/ElementUtil.ts                 262 ---
  -  src/utils/KeywordEngine.ts                40 ---
  -  src/utils/LocatorUtil.ts                  47 ---
  -  src/keywords/SalesforceKeywordLibrary.ts  63 ---
  -  tests/keyword/keyword-driven.spec.ts      17 ---
```

`BrowserActions.ts`, `ElementUtil.ts`, `KeywordEngine.ts`, `SalesforceKeywordLibrary.ts` exist
**only in that repo's history**. Note the date: **24 Jul** — the same day as the zip we've been
working from, and six days before the 30 Jul MoM that still described the keyword plan.

I have corrected the headers in `src/ui/browserActions.ts` and `src/ui/elementActions.ts`, which
claimed alignment with that surface. That claim was false and would have misled the team.

## What they actually build now

| Layer | Files |
|---|---|
| Fixtures | `src/fixtures/sfFixtures.ts` — injects page objects + `comparator`; `_autoLogin` auto-fixture, persona-driven |
| Page objects | `src/pages/BasePage.ts` → `salesforce/SFReusablePage.ts` → `LoginPage` · `AccountPage` · `ContactPage` |
| Lightning components | `LightningRecordForm` · `LightningLookup` · `LightningCombobox` · `LightningDataTable` · `LightningToast` |
| Data loaders | `src/testdata/loaders/` — `ExcelReader` · `JsonReader` · `YamlReader` |
| Utils | `salesforceLocatorUtil` · `DynamicLocatorUtil` · `StringUtil` · `Logger` · `RetryHandler` · `StorageStateManager` |
| Tags | `src/tags/tags.ts` — central vocabulary, native Playwright `{ tag: [...] }`, incl. `Tags.persona(role)` |

Their conventions, verbatim from their `claude.md`:

> Tests are data-driven from Excel, YAML, and JSON files. Execution is persona-driven (multiple users
> per test) and tag-driven (include/exclude, matching Robot's tag behavior). Never hardcode secrets —
> all secrets and credentials come from environment variables. Supported environments: uat, qa,
> preprod. Module/suite names are discovered from the tests/ folder structure. Preserve backward
> compatibility... Prefer incremental changes over rewrites.

A current test is thin, and the shape is very generatable:

```ts
test('TC_SF_Contact_001 - Create new contact with multiple fields',
  async ({ contactPage, comparator }, testInfo) => {
    const { contact } = getTestData(testInfo.title);      // YAML keyed by TEST TITLE
    await contactPage.createContact(contact);
    await contactPage.verifySaveToast();
    const uiSnapshot = await contactPage.getFieldValues(Object.keys(contact));
    for (const [field, expected] of Object.entries(contact))
      comparator.compare(field, uiSnapshot[field] ?? '', String(expected));
    comparator.logSummary();
  });
```

## Divergences to resolve

| # | Theirs | Ours (accelerator/Studio) | Call |
|---|---|---|---|
| 1 | Page objects + fixtures | Keyword layer | **Theirs.** Reshape the Studio's SF output; keep keywords only for generic Web UI, if at all |
| 2 | `tests/` · `src/testdata/` | `src/tests/` · `test-data/` | Engine must emit per-target paths — already configurable via the Paths dialog |
| 3 | Envs `uat / qa / preprod` | `dev / qa / sit` | Reconcile; env name is emitted into every asset |
| 4 | Data keyed by **test title** | Row-indexed Excel | Adopt theirs for SF — it is a genuinely good convention and the Studio can emit both sides |
| 5 | Central `Tags` vocabulary | Inline `@Asset_API` strings | Adopt a shared vocabulary; ours drift by construction |
| 6 | Secrets from env vars only | Same (MFT uses env refs) | **Already aligned** |

## BUILT — Salesforce engine, emitting their shape (2026-08-02)

Lusanda's roadmap puts Salesforce as the next MVP with immediate market demand, so it was built ahead of
Performance. `frontend/engines/salesforce.py` emits **two files**, in their layout:

* `tests/salesforce/<slug>.spec.ts` — imports `sfFixtures`, uses the `contactPage` / `accountPage` /
  `comparator` fixtures, tags from the central `Tags` vocabulary
* `src/testdata/yaml/sf-<slug>.yaml` — keyed by the exact generated test title

Object support mirrors what their page objects can actually do, verified by reading the classes:

| Object | Their capability | Engine emits |
|---|---|---|
| Contact | `ContactPage.createContact()` exists | create + verify-every-field, plus a required-field-omitted negative |
| Account | `AccountPage` is navigate/read only — **no create flow** | verify-existing-record by `SF_ACCOUNT_ID` |

No Account create flow is generated, because their framework has none. Inventing one would emit a spec
that cannot compile.

### Verified against the real repo

A Contact suite was generated into a clean clone of `testhub-salesforce-automation-accelerator`:

```
$ tsc --noEmit                       # their tsconfig, their code + generated spec
  → 0 errors in the generated spec

$ npx playwright test tests/salesforce/studiocontact.spec.ts --list
  [sf-chromium] › studiocontact.spec.ts:28:7 › Salesforce Contact (Studio) ›
      TC_SF_StudioContact_001 - Create Contact with multiple fields
  [sf-chromium] › studiocontact.spec.ts:42:7 › Salesforce Contact (Studio) ›
      TC_SF_StudioContact_002 - Create Contact without LastName is rejected
  Total: 2 tests in 1 file
```

Playwright resolves the imports, the fixtures, the tags and the project. Short of a sandbox org, that is
as far as verification can go — and it is far enough to say the output drops straight into their repo.

The engine declares `canExecute: false` and the Studio says so in plain words: *"Execution needs a sandbox
org and that repo checked out — not runnable from the Studio."* Assets, honestly labelled; no pretending.

### Two defects found in their repo while verifying

Both pre-existing, both worth passing to Vijay:

1. **`@faker-js/faker` is imported but not declared.** `src/utils/StringUtil.ts:1` imports it; it appears in
   neither `dependencies` nor `devDependencies`. A clean `npm ci` then `tsc` fails immediately.
2. **`faker.phone.number('##########')` uses the removed v8 signature** (`StringUtil.ts:22`). On faker v9+
   this is a type error: *Type '"##########"' has no properties in common with type '{ style?: ... }'*.
   Once #1 is fixed by installing current faker, #2 breaks the build.

## Recommendation

The Salesforce engine should not emit keywords. It should emit **their shape**: a spec importing
`sfFixtures`, a YAML block keyed by the generated test title, and tags from the central vocabulary —
so a Studio-generated Salesforce test is indistinguishable from one Vijay wrote by hand, and drops
straight into their repo.

That is a much stronger story than a parallel keyword engine, and it is the Zone 1 / Zone 2 split the
architecture slide already promises: TestHub governs and generates, their framework executes.

**Open question for Vijay:** was the keyword engine dropped for good, or parked? The 30 Jul MoM still
described the keyword plan (`BrowserActions` → `elementActions` → `BasePage` → `SFActions`), six days
after the commit that removed it. Worth confirming before either side builds further — that gap is
exactly the kind of thing that produces two competing frameworks.
