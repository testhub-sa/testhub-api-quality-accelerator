# Integration drop-in (re-verified 2026-07-11, functional generation only)

**Re-run today, from a clean `npm install`, against your actual repo — not carried over from
an earlier session.** 8/8 rows passed: `[POST] Onboard Private Client`, `[GET] Read Client
Profile`, `[POST] Issue Life Policy`, `[GET] Read Policy`, `[PATCH] Amend Cover to R2m`,
`[POST] Add 100% Beneficiary`, plus 2 cleanup deletes — through the framework's own
`DataLoader → RequestBuilder → SmartComparator → ContextStore` chain, including cross-sheet
`{{ctx:*}}` chaining and cleanup. This run used the **current, fixed** generator output —
`contractFile` absent (opt-in only, see root README for why) — so Step 6 Contract Validation
never fired. This claim covers functional generation only; migration parity is not covered by
this spec or this claim — see the root README's Verified Compatibility section for that status.

## Files
- `generatedExcel.spec.ts` → copy to `tests/api/`. Same execution chain as
  crudExcel.spec.ts, but enumerates journey sheets instead of hardcoding 'CRUD'.

## Config required (one of):
1. Add to config/env.yaml under each environment's `services:`
     lifeproducts: http://localhost:4010    # or the real target
2. Or per-run:  SERVICE_URL_LIFEPRODUCTS=<url>

## One finding still open
env.yaml dev/qa/sit all point baseUrl + `generic` at https://reqres.in, which is now a parked
ad domain. Every unsheeted row targets a dead API. Migration patch offered, not applied.

## Run
  node mock-server.mjs --port 4010 &
  BASE_URL=http://localhost:4010 SERVICE_URL_LIFEPRODUCTS=http://localhost:4010 \
    npx playwright test tests/api/generatedExcel.spec.ts
