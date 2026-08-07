# Salesforce — assets generated, execution blocked on a scratch org

No sample HTML report exists for this capability yet, and we will not fake one.

The Studio **does** generate the Salesforce assets — in the team's own framework shape
(sfFixtures, page objects, YAML test data keyed by test title, central Tags):

- `../../generated/sfSpec/account.spec.ts`
- `../../generated/sfData/sf-account.yaml`

Execution needs a scratch org, and `sf org create scratch` fails with `NotADevHubError`
because the Dev Hub toggle (Setup → Dev Hub) is still OFF in the authenticated org.
The moment that toggle turns blue and a scratch org exists, these specs run through the
same Playwright/Ortoni pipeline as the UI report in this pack — same report format.
