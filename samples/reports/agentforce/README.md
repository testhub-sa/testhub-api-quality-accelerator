# Agentforce — spec proven against a live org; one gate remains

Run against our own live scratch org on 2026-08-07. No sample test-results report exists yet,
and we will not fake one — but the blocker is now pinned exactly, with transcripts in `evidence/`.

## What was proven live

1. **The Dev Hub blocker is gone.** A scratch org was created successfully from
   `config/afdx-scratch-def.json` against `StudioDevHub` (org `00DEm00000UouhP`, alias `AfdxLive`).
   The Einstein features in that definition — `Einstein1AIPlatform`, `agentPlatformSettings`,
   `einsteinGptSettings` — were all accepted.

2. **The Studio's generated spec is accepted by Salesforce's own CLI and renders correct
   org-ready metadata.** `sf agent test create --preview` turned
   `../../generated/agentforce/service-agent.agentforce-test.yaml` into a valid
   `AiEvaluationDefinition`, with each utterance mapped to `topic_sequence_match`
   (expectedValue `Refunds`), `action_sequence_match` (`['GetRefundPolicy']`) and
   `bot_response_rating`. Full XML in `evidence/preview-metadata-AfdxLive.txt`.

3. **The real deployment reached the org and failed for exactly one reason:**

   ```
   sf agent test create --spec ... --api-name Service_Agent_TestHub --target-org AfdxLive
   -> DeploymentFailed: BotVersion not found, please make sure the bot is deployed
      and has at least one version
   ```

## What is actually left

The org contains **no deployed Agentforce agent** (`SELECT Id FROM BotDefinition` returns 0 rows),
so there is nothing for the test to target. Building and deploying a `Service_Agent` in the org is
a Salesforce configuration task, not a framework gap. Once an agent exists with at least one
version, `sf agent test create` → `run` → `results` produces the report for this capability.

Note also: the scratch org still reports `AiEvaluationDefinition` as an unsupported sObject in SOQL
even with the Einstein features enabled, which suggests Agentforce provisioning in the org is
incomplete beyond the scratch-def features.
