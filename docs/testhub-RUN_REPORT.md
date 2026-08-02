# TestHub API Quality Accelerator — setup & run report

**Date:** 2026-08-02 · **Machine:** macOS (darwin 25.6.0) · **Source:** `testhub api accelerator framework update.zip` (Jul 24, 12:34)

## Result: everything in HANDOFF.md's "Set up & run" reproduced green.

| Step | Command | Result |
|---|---|---|
| 1 | `cp .env.example .env` | ok — placeholders only, no secrets |
| 2 | `npm ci` | ok, exit 0 |
| 3 | `npx playwright install chromium` | ok |
| 4 | `npx cross-env ENVIRONMENT=dev playwright test` | **132 passed (4.5s)**, offline |
| 5 | `bash scripts/demo.sh` | **DEMO OK** — framework 132 passed; generated HTTP suites 132 passed (json, xml, form, urlencoded, binary; MOCK=1); all 6 formats generated; artifacts cleaned up |
| 6 | Studio UI (`frontend/app.py`) | live on **http://127.0.0.1:5050**, `GET /` → 200 |

Claims in HANDOFF.md verified: 132/132, ~1–2s runtime (measured 4.5s), no network, deterministic.

## Deviations from the handoff docs

1. **`docs/` is absent from this zip.** HANDOFF.md's "Where things are" table points at six files that are not present:
   `docs/TESTHUB_READINESS.md` ("read this"), `docs/NOTE_FOR_THABISO_auth_codes.md`, `docs/STEP4_PATCH_PLANS.md`,
   `docs/testhub-strategy-brief.html`/`.pdf`, `docs/testhub-roi-dashboard.html`.
   `CLAUDE.md` additionally points at `TESTHUB_TASK_BRIEF.md`, `SPEC_GAP.md`, `docs/thabiso-spec.txt` — also absent.
   `.gitignore` does **not** exclude `docs/`, so this is a packaging gap, not intentional.
   All of these exist in a newer sibling archive: `~/Downloads/archives/testhub-automation-studio-handoff.zip` (Jul 24, 14:43).
   **Consequence:** open decision #1 (auth-negative → 401) cannot be evaluated from this zip — its justification lives in the missing note.

2. **Studio console check still unverified.** HANDOFF.md notes the "no console errors" check was static-only. The Chrome
   extension was not connected here either, so it remains unverified. Server-side evidence is positive: `GET /` 200,
   `GET /api/draft` 200, `GET /api/tests` 200, only a `favicon.ico` 404.

3. **`npm ci` reported audit advisories.** Not investigated — run `npm audit` if that matters for the client hand-off.

## Change made: Expected Response JSON no longer shows sample data

Per team feedback (Lusanda Madinda, 25 Jul): the Expected Response JSON box must be an empty landing area and must not
pre-populate invented response data.

**Finding:** the value in the screenshot — `{ "data": { "id": "__DEFINED__", "name": "Ada Lovelace" } }` — **does not exist
anywhere in this zip.** `grep -rn "Lovelace"` returns nothing. That screenshot is from a different build.

Note the `data` wrapper in the screenshot: that is reqres.in response shape, not this build's placeholder shape. So it is
plausibly an actual **value** sitting in the field on Lusanda's machine — a restored draft, or a preset in a newer build —
rather than a placeholder. **If so, the edit below does not address their complaint**, and fixing it would require the
build they are actually running.

What this build actually does, in `frontend/static/index.html:285`:
- the textarea is **empty**; the sample JSON was a `placeholder` attribute, not a value;
- the placeholder read `{ "id": "__DEFINED__", "createdAt": "__DEFINED__" }` — which still contains `__DEFINED__`, one of the
  two strings the feedback names, and still reads as pre-filled response data.

**Edit applied** — placeholder replaced with a neutral, non-data hint:

```
placeholder="Paste the captured response payload — leave empty if none has been captured yet"
```

Verified served: `curl http://127.0.0.1:5050/` shows the new placeholder, and `GET /api/draft` returns `{"draft":null}`
on a fresh install, so the field starts genuinely empty.

**Left alone deliberately:** `index.html:1190` restores `f-expected` from a saved server-side draft
(`frontend/drafts/draft.json`). That replays the user's *own* prior input, not invented data, so it does not conflict with
the feedback. If the team wants the field blank on every load regardless, that line is the one to change — flag it and it's
a one-liner.

## Change 2: preview panel reduced to two tabs — Summary (housing Scenarios) + Generated Assets

Requested 2026-08-02. All in `frontend/static/index.html`.

| # | Change | Location |
|---|---|---|
| 1 | Removed the **Scenarios** tab button | tab bar |
| 2 | Moved **Derived Scenarios** (heading, subtitle, `#scn-rows`) into `#tab-summary`, directly under the readiness banner | `#tab-summary` |
| 3 | Deleted the `#tab-scenarios` panel wrapper | — |
| 4 | Removed the **Test Summary** block — heading, "Review the captured intent…" subtitle, and the `#summary-cards` grid (METHOD / EXPECTED STATUS / BODY FORMAT / ENDPOINT / ENVIRONMENT / AUTHENTICATION / SCENARIOS) | `#tab-summary` |
| 5 | Removed the now-dead `sc` array + `#summary-cards` render in `refresh()`; kept `$('pv-name').textContent = asset` | `refresh()` |
| 6 | Scenario count badge moved from the tab onto the "Derived Scenarios" heading (`#tab-scn-count` → `#scn-count`) so the count is not lost | markup + `refresh()` |
| 7 | Renamed third tab **Generated Tests → Generated Assets** (`initRunner()`); markup fallback label also updated | tab bar + `initRunner()` |
| 8 | Dropped `'scenarios'` from the tab-switch id list | tab click handler |

Final tabs: **Summary** · **Generated Assets**.

### Verified headlessly (Playwright + chromium, against the live Studio on :5050)

```
tabs:            ["Summary", "Generated Assets"]
hasTestSummary:  false
scnVisible:      true     scnCount: 8     scnRows: 8
assetVisible:    true
tab switching:   files shows / summary hides / summary returns  — all ok
after edits:     scnCount 8, scnRows 8 (refresh() re-derives cleanly)
console errors:  []       page errors: []
```

That zero-error result also **closes the "no console errors" gap** HANDOFF.md left unverified — the Chrome extension was
still unavailable, but headless Playwright (already installed for the framework) checks the same thing.

Screenshot: `~/Downloads/testhub-studio-summary.png`.

### Flagged, not changed

The Summary tab still contains a section labelled **"Generated Assets (preview)"** (`#asset-list`) — the planned output
paths shown before generation. That label now collides with the new tab name. Left as-is because removing or renaming it
was not requested; suggest renaming the in-Summary section to "Planned Output (preview)" if the duplication bothers the team.

The `.summary-card` / `.summary-k` CSS rules are now unused. Harmless; left in place.

## Pushed to GitHub

Commit [`2f850b7`](https://github.com/testhub-sa/testhub-api-quality-accelerator/commit/2f850b71f8d7a9d4c75af76e16ffe5d17a604c41)
on branch **`ThabisoM`** (note the capitalisation — there is no `thabisom`). One file changed:
`frontend/static/index.html`. Co-authored by `Thabiso0116` and Claude, matching the trailer style already used in this repo.

Fast-forward push, branch was 0 behind. The `frontend/__pycache__/*.pyc` files (committed in this repo) were touched by
running the Studio locally and were reverted before staging — they are not in the commit.

### ⚠ The branch and this zip are different lineages

`ThabisoM` was last updated **21 Jul**; this zip is **23–24 Jul**. They are not the same tree:

- **~38 shared files differ in content**, including `frontend/generator.py`, `frontend/app.py`, `package.json`,
  `playwright.config.ts`, and core `src/utils/*`.
- **In the zip but not the branch:** `HANDOFF.md`, `SETUP.md`, `scripts/demo.sh`, `scripts/stress-test.sh`,
  `mocks/reqresContractServer.ts`, `mocks/uploadContractServer.ts`, `mocks/strictContractServer.ts`,
  `frontend/gen_driver.py`, `frontend/metrics.py`, `frontend/stress_gen.py`, all of `src/builders/*`.
- **On the branch but not in the zip:** `contracts/openapi/clients.yaml`, `mocks/strict-mock.mjs`, `tests/api/*.spec.ts`,
  `src/tests/customer-service/`, `src/requestPayload/life/`, `test-data/request/*`, plus committed
  `ortoni-report/*` and `frontend/__pycache__/*.pyc` artifacts.

So the commit gives the branch **the UI change only**. The branch still lacks the 22–24 July framework work. Because the
two index.html files had different baselines, the changes were **ported by hand** rather than patch-applied, and
re-verified against the branch build independently.

Deciding whether to sync the rest of the zip onto `ThabisoM` is a separate call — it would be a large commit that also has
to resolve the branch-only files above. Not done unilaterally.

### Two pre-existing crashes fixed along the way

Found while verifying the branch build; both are branch-only (the zip lineage had already removed this dead code):

1. `$('tab-configure').style.display` — no `#tab-configure` element exists, so **every tab click threw a TypeError** on
   the pristine branch. Replaced with a null-guarded loop over the real panels.
2. `renderFilesTab()` targets `#files-empty` / `#files-view`, which `initRunner()` replaces with the Test Runner markup.
   This threw as soon as fix #1 stopped masking it, so the call was removed.

Branch build now reports zero console/page errors under the same headless check.

## Not run

- `bash scripts/stress-test.sh` (determinism / generator fuzz / concurrency) — available, not executed.
- Live-target runs against ABSA MuleSoft C4E — needs a real endpoint; open decision #2.
