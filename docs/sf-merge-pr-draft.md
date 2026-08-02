# Merge `vijayaraghavan_branch` into `main` — keyword-driven `BrowserActions` utility

## Summary

Adds a Robot-Framework-style keyword-driven browser lifecycle utility (`BrowserActions`)
plus its interface and a demonstrating Playwright spec, so tests can drive their own
Browser/BrowserContext/Page instead of relying on the `@playwright/test` `page` fixture.
The resulting page is handed to the existing `LoginPage` object, so the rest of the
framework works unchanged.

- Base: `main` @ `53173a1`
- Head: `vijayaraghavan_branch` @ `1e09b99` ("Initial commit", vijdhal <dhanapalvijayaraghavan@gmail.com>, 2026-07-31)

## Merge status: clean fast-forward

`main` is a direct ancestor of `vijayaraghavan_branch`. No conflicts, no merge commit required.

```
$ git merge-base origin/main origin/vijayaraghavan_branch
53173a18b6c14ef51a66fc4ca886fea5fce0b0bd
$ git rev-parse origin/main
53173a18b6c14ef51a66fc4ca886fea5fce0b0bd

$ git merge-base --is-ancestor origin/main origin/vijayaraghavan_branch && echo "YES: fast-forward possible"
YES: fast-forward possible

$ git merge-tree --write-tree --messages origin/main origin/vijayaraghavan_branch
ab315715f8677f37fee77d01dee8b88417a8f778
merge-tree exit: 0                       # exit 0 + no conflict messages = clean

$ git rev-parse origin/vijayaraghavan_branch^{tree}
ab315715f8677f37fee77d01dee8b88417a8f778 # identical to merge-tree result
```

Confirmed empirically with a local `--ff-only` merge (local only; never pushed):

```
$ git checkout -b merge-verify origin/main
$ git merge --ff-only origin/vijayaraghavan_branch
Updating 53173a1..1e09b99
Fast-forward
 src/interfaces/IBrowserActions.ts             |  34 ++++
 src/testdata/excel/sf-contacts.xlsx           | Bin 8680 -> 8696 bytes
 src/utils/BrowserActions.ts                   | 223 ++++++++++++++++++++++++++
 tests/salesforce/login.browserActions.spec.ts |  51 ++++++
 tests/salesforce/login.excel.spec.ts          |   1 +
 5 files changed, 309 insertions(+)
 create mode 100644 src/interfaces/IBrowserActions.ts
 create mode 100644 src/utils/BrowserActions.ts
 create mode 100644 tests/salesforce/login.browserActions.spec.ts
```

Commits ahead: **1**. Commits behind: **0**.

## Exact file list

| Status | File | Notes |
|---|---|---|
| **A** | `src/interfaces/IBrowserActions.ts` | +34 — new interface, `BrowserName`, `OpenBrowserOptions` |
| **A** | `src/utils/BrowserActions.ts` | +223 — `BrowserActions` class + module-level keyword functions |
| **A** | `tests/salesforce/login.browserActions.spec.ts` | +51 — new spec exercising the keywords |
| **M** | `tests/salesforce/login.excel.spec.ts` | +1 — a single blank line. Cosmetic, no behavior change. |
| **M** | `src/testdata/excel/sf-contacts.xlsx` | **Binary — an edit to existing data, NOT additive. See below.** |

Nothing removed. No changes to `package.json`, `package-lock.json`, `tsconfig.json`,
`playwright.config.ts`, or `.github/workflows/`.

## "Additive" caveat — the xlsx is a data edit, not an addition

`git diff --stat` reports "309 insertions(+), 0 deletions" but that count **excludes the
binary xlsx**. Unpacking both revisions and reading them with the repo's own `exceljs`
shows one existing cell was **changed**:

```
########## OLD (main) ##########
--- sheet: Contacts ---
1: [null,"key","Role","firstName","lastName","email"]
2: [null,"TC_Login_Excel_001 - Login with role-based credentials","Admin","Michael","Chen","michael.chen@example.com"]

########## NEW (vijayaraghavan_branch) ##########
--- sheet: Contacts ---
1: [null,"key","Role","firstName","lastName","email"]
2: [null,"TC_Login_Excel_001 - Login with role-based credentials","Admin, Agent, Banker","Michael","Chen","michael.chen@example.com"]
```

Cell **B2 (`Role`): `"Admin"` -> `"Admin, Agent, Banker"`**. No rows added or removed.
The remaining internal deltas are noise (`docProps/core.xml` modified timestamp,
`xl/workbook.xml` revisionPtr GUID, column widths, active-cell selection, and a
sharedStrings index reshuffle).

So: the **code** is purely additive; the **test data** is not.

## Verification actually run

Environment: macOS (darwin 25.6.0), Node v26.0.0, npm 11.12.1, fresh clone of
`testhub-sa/testhub-salesforce-automation-accelerator`, push remote disabled locally.

### 1. `npm ci`

```
added 414 packages, and audited 415 packages in 4s
69 packages are looking for funding
13 vulnerabilities (3 low, 2 moderate, 7 high, 1 critical)
```

Succeeded. `package-lock.json` is unchanged by this merge, so one install covers both
the baseline and merged runs.

### 2. `tsc --noEmit` — baseline on `main` @ `53173a1`

`typescript` is **not** a declared dependency of this repo (absent from both
`package.json` and `package-lock.json`), so a pinned compiler was used:
`npx -p typescript@5.9.3 tsc --noEmit -p tsconfig.json` (Version 5.9.3).
`tsconfig.json` has `"include": ["src/**/*", "tests/**/*", "playwright.config.ts"]`,
so the new spec **is** in scope.

```
exit code: 2
src/utils/StringUtil.ts(1,23): error TS2307: Cannot find module '@faker-js/faker' or its corresponding type declarations.
```

**1 error** — the known pre-existing faker issue. It is still present.

### 3. `tsc --noEmit` — merged result @ `1e09b99`

```
exit code: 2
src/utils/StringUtil.ts(1,23): error TS2307: Cannot find module '@faker-js/faker' or its corresponding type declarations.
tests/salesforce/login.browserActions.spec.ts(45,31): error TS2345: Argument of type 'import(".../node_modules/playwright-core/types/types").Page' is not assignable to parameter of type 'import(".../node_modules/@playwright/test/node_modules/playwright-core/types/types").Page'.
  The types returned by 'evaluateHandle(...)' are incompatible between these types.
  ...
```

**2 errors.** Error count went 1 -> 2. **This merge introduces one new type error.**

### 4. Playwright test collection on the merged tree

```
$ ENV=dev npx playwright test --list
  [sf-chromium] › salesforce/login.browserActions.spec.ts:37:7 › Salesforce Login (BrowserActions keywords) › TC_Login_BrowserActions_001 - Open Salesforce login via BrowserActions keywords
  ...
Total: 15 tests in 7 files
```

The new spec is discovered and transpiles. The Salesforce specs were **not executed** —
those need live org credentials.

### 5. Data-path execution (no live org needed)

A throwaway spec was run against the merged tree to execute the real `ExcelReader` and
`YamlReader` code paths. Output is quoted under Risk 2 below. The temp spec was deleted
afterwards; `git status --porcelain` is clean.

## Risks

### 1. New TS2345 type error (introduced by this branch)

`tests/salesforce/login.browserActions.spec.ts:45` — `new LoginPage(getPage())`.

Root cause is a **pre-existing dependency skew** that this branch is the first code to
expose. `package.json` declares both:

```
"@playwright/test": "^1.60.0"   ->  nests its own playwright-core 1.60.0
"playwright":       "^1.61.1"   ->  top-level playwright-core 1.61.1
```

Installed versions confirmed: `node_modules/playwright-core` = **1.61.1**,
`node_modules/@playwright/test/node_modules/playwright-core` = **1.60.0**.

`BrowserActions.ts` line 1 imports from `'playwright'`, while `LoginPage` expects the
`Page` type from `'@playwright/test'`. Two structurally-incompatible `Page` types.

This does **not** break CI today: `.github/workflows/playwright.yml` runs `npm ci`,
`npx playwright install chromium`, then the Playwright runner — there is no `tsc` step
and no `typecheck`/`lint` npm script. Playwright transpiles via esbuild without
typechecking, which is why collection succeeded above. But it will break any editor,
IDE, or future typecheck gate.

Suggested fix (either is a one-liner, both are safe):
- Align the two Playwright packages to the same version in `package.json`, or
- Import `Page`/`Browser`/`BrowserContext` in `BrowserActions.ts` from `'@playwright/test'`
  instead of `'playwright'`.

### 2. The xlsx edit will fail `login.excel.spec.ts` at runtime

`login.excel.spec.ts` (already on `main`) does:

```ts
const roles = contact.Role.split(',').map(role => role.trim()).filter(Boolean);
for (const [index, role] of roles.entries()) {
  const cred = yamlReader.getCredentialByRole(role);
```

With `Role` now `"Admin, Agent, Banker"`, this iterates three personas instead of one.
But `src/testdata/yaml/credentials.yaml` only defines **`Admin`, `Educator`, `manager`,
`readonly`, `invalid`** — there is **no `Agent` and no `Banker`**. `getCredentialByRole`
throws on an unknown role (`YamlReader.ts:157-162`).

**Verified by execution**, not inference — a throwaway spec (since deleted) was run
through the real `ExcelReader` and `YamlReader` against the merged tree:

```
$ ENV=dev npx playwright test tests/data/zz-verify-temp.spec.ts --project=chromium --reporter=line
[ExcelReader] Cached → src/testdata/excel/sf-contacts.xlsx (1 row(s))
ROLES PARSED FROM XLSX: ["Admin","Agent","Banker"]
ROLE "Admin"  -> OK (credential found)
ROLE "Agent"  -> THROWS: No credentials for role "Agent" in credentials.yaml. | Available roles: Admin, Educator, manager, readonly, invalid
ROLE "Banker" -> THROWS: No credentials for role "Banker" in credentials.yaml. | Available roles: Admin, Educator, manager, readonly, invalid
  1 passed (925ms)
```

Additionally, the loop asserts `verifyLoggedInUser(contact.firstName)` — i.e. it expects
every one of the three personas to be "Michael", which is unlikely to hold.

CI runs Playwright automatically **on push to `main`**, so this would surface as a red
build on the first push after merge.

**Recommendation:** either revert `sf-contacts.xlsx` to the `main` version, or add
`Agent` and `Banker` blocks to `credentials.yaml` (plus the matching `*_USERNAME` /
`*_PASSWORD` GitHub Environment secrets, which the workflow's documented secret list
does not currently include).

### 3. Pre-existing, not caused by this branch

- `StringUtil.ts` still imports `@faker-js/faker`, which is not a declared dependency.
- `npm ci` reports 13 vulnerabilities (1 critical, 7 high).
- `typescript` is not a declared dependency, so there is no reproducible typecheck.

### 4. Process

The single commit is titled **"Initial commit"** with no body, authored from an external
email address, and lands 274 lines of new utility/interface code plus a test-data edit.
Consider squash-merging with a descriptive message rather than fast-forwarding the
existing title onto `main`.

## Verdict

The merge itself is **clean — a true fast-forward with zero conflicts**. The new code is
additive. Two issues should be resolved before merging: the Playwright version skew
causing the new TS2345, and the `sf-contacts.xlsx` role edit that references credentials
that do not exist.

---

*Nothing was pushed, no PR was opened, and no remote merge was performed. All work was
done in a throwaway clone at `/tmp/sf-merge-work/repo` with its push remote disabled
(`git remote set-url --push origin DISABLED_NO_PUSH`).*
