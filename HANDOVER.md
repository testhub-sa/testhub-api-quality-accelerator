# HANDOVER — TestHub API Studio (MVP1)

Written at close of MVP1 build. Purpose: state what is settled, what is verified,
what is open, and what a reviewer will find — so this can be handed over and the
next framework started without carrying undocumented context in anyone's head.

---

## 1. The settled artifact contract

Reconciled across Vijay's 14 Jul engine push, his 18:42 folder message, the formal
MoM, and the 15 Jul review. Where sources conflicted, **the pushed code won** — the
principle applied all week.

| Artifact | Path | Source of truth |
|:--|:--|:--|
| Execution metadata | `test-data/excel/<api-name>-tests.xlsx` | Vijay's scaffold (`npm run new-api`) |
| Request payload | `test-data/request/json/<api-name>/…` | 14 Jul push (`requestBodyFile` column) |
| Expected response | `test-data/response/json/<api-name>/…` | 15 Jul review (symmetric folders) |
| Playwright spec | `tests/api/<api-name>.spec.ts` | accelerator's own template, byte-matched |

**Naming note, deliberately settled:** the 18:42 message described *folder structure*,
not filenames. Filenames follow the scaffold (`<api-name>-tests.xlsx`), because that
is what the engine's own generator produces and what its docs reference. If Vijay wants
plain `<api-name>.xlsx`, it is a one-line change in three places — but the scaffold
should change with it, or the repo carries two conventions.

**Negative rows** reuse the one base payload and carry a `payloadMutation` instruction
(`emptyPayload` · `invalidJson` · `missingField:<f>` · `invalidField:<f>`). This is the
bridge between Thabiso's proven rules and Vijay's file-based contract: his logic, the
engine's shapes, one column instead of a hand-written class per API.

---

## 2. The negative matrix — provenance and formula

**Rules authored by Thabiso**, proven in production against ABSA APIs, decoded from
`life.xlsx` (21 rows) and `users.data.ts` on his `ThabisoM` branch. Encoded into the
studio, guarded by `integration/matrix-rules.test.mjs` (20/20 categories, fails on
regression).

Formula: **17 fixed rows + 2 per payload field.**
2 fields → 20 rows. 20 fields → 57 rows. Typed by hand today; generated from one input now.

| Category | Count | Status |
|:--|:--|:--|
| Happy path | 1 | as declared |
| Empty payload · Invalid JSON | 2 | 400 |
| Missing `<field>` · Invalid `<field>` | 2 × fields | 400 |
| Accept negatives (xml/html/text/png/pdf) | 5 | 406 |
| Invalid Content-Type | 1 | 415 |
| Invalid endpoint | 1 | 404 |
| Unsupported methods | 6 | 405 |

Body-less methods (GET/DELETE) skip payload and header categories automatically.

---

## 3. Verification record

- **Engine contract:** studio-generated assets executed *inside* the updated accelerator,
  through its own `DataLoader` → `RequestBuilder` → `SmartComparator` chain — **5/5 passed**,
  including a `{{ctx:*}}` token resolving from inside a payload file.
  Evidence: `integration/evidence/2026-07-14-v3-contract-run.txt`.
- **Demo arc:** `npm test` → generate → mock → execute → evidence — **6/6**, demonstrated
  live 15 Jul.
- **Matrix guard:** 20/20 categories, GET-skip rule enforced.
- **CI:** both gated on every push (`.github/workflows/assurance.yml`).

---

## 4. Open items — carried, not hidden

1. **Optional fields treated as mandatory.** Every payload field gets missing + invalid
   rows; genuinely optional fields produce a wrong 400 assertion the tester must remove.
   Inherited from AutoPilot's own approach. Resolves when contract input returns (MVP2) —
   or sooner with a mandatory-field declaration in the UI. **Needs a decision.**
2. **Single-test spec model.** The MoM specified one test covering all scenarios; the
   14 Jul push kept row-per-test. Studio tracks the push. **Deferred or dropped — Vijay's call.**
3. **`expectedFile` retention.** The MoM implied the response paste-box supersedes it; the
   push keeps the column. Studio keeps it and auto-fills it. **Confirm intended shape.**
4. **Contract validation opt-in.** `ContractValidator` does an exact path-template lookup;
   resolved/`{{ctx:*}}` endpoints don't match and it throws rather than skipping. Off by
   default (`--with-contract-validation`). **Engine-side fix needed for parameterized paths.**
5. **Migration parity is fork-only.** `loadParity`, `parityEngine`, `evidenceSealer`,
   `parityMigration.spec` work in the enhanced fork; upstream lacks them until pushed.
6. **`env.yaml` default targets** point at a public API now requiring a personal key, with
   no strict negative semantics. Local mock is the correct target. Separate PR.
7. **Thabiso's branch divergence.** `ThabisoM` carries uncommitted work that comments out
   `dataLoader.ts` and uses `.data.ts` payload classes — the pre-14-Jul pattern. His *rules*
   are preserved here on the agreed contract; his *branch* still needs reconciling with him
   present. **Not actioned unilaterally — his work, his branch.**

---

## 5. For a reviewer landing cold (the MuleSoft test)

Sixty seconds to orientation:

- `README.md` — what it does, what's generated, what is *not* yet true (stated plainly).
- `frontend/index.html` — open it, no install. Two instruments: Row Builder, Workbook Generator.
- `npm test` — the whole arc, offline, ends on evidence.
- `integration/evidence/` — sealed proof, not claims.
- `integration/matrix-rules.test.mjs` — the negative rules, executable and guarded.

The reviewer's question — *what was sent, what was expected, on whose authority* — is
answered by four identically-named files per API and an evidence report per run.

---

## 6. Credit, as it stands

- **Vijay Dhanapal** — the accelerator: engine, auth strategies, SmartComparator, chaining,
  scaffold, and the 14 Jul payload-file contract this generates against.
- **Thabiso Mjakhula** — the negative-scenario matrix: rules proven in production, decoded
  and encoded here with the categories intact.
- **Vuyani Mofolo** — API Studio: the front end, the generators, the contract reconciliation,
  and the verification discipline (built with Claude as a force multiplier — stated openly,
  as it has been throughout).

---

<sub>TestHub · Independent Quality & Trust Engineering · Technology That Earns Trust</sub>
