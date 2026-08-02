# Ecosystem scan — what to adopt, and how to test agents without buying sandboxes

**Date:** 2026-08-02 · Verified against live sources, not recalled.

---

## 1. The headline: you do not need a paid sandbox for Agentforce

**A free Developer Edition org can act as a Dev Hub, and Dev Hubs mint Agentforce-enabled scratch orgs.**
That removes the blocker on the Studio's two remaining assets-only engines.

Required in the scratch org definition file:

```json
{
  "features": ["Einstein1AIPlatform"],
  "settings": {
    "agentPlatformSettings":  { "enableAgentPlatform": true },
    "einsteinGptSettings":    { "enableEinsteinGptPlatform": true }
  }
}
```

```bash
sf org create scratch --definition-file config/afdx-scratch-def.json \
  --alias AgentforceDev --set-default --duration-days 30
```

`Einstein1AIPlatform` is documented as supported in **Developer and Enterprise editions**. Scratch orgs are
free, disposable and last up to 30 days — which is a better CI story than a sandbox anyway, because each
pipeline run can create and destroy its own org.

**One caveat I could not resolve from the docs:** the Agentforce guide states the Dev Hub "must have your
Data 360 licenses", and does not say whether a free Developer Edition satisfies that. That is the single
question to answer before promising it to the group — sign up for a DE org and try the command. Fifteen
minutes, and it decides whether Salesforce + Agentforce become live engines.

## 2. A real defect this scan found

The Agentforce engine was emitting a spec the CLI would have **rejected**.

I checked the official fixtures in `salesforcecli/plugin-agent`
(`test/mock-projects/agent-generate-template/specs/`) and found **two** valid formats — neither of which
was the one we emitted:

| Format | Shape | Fixture |
|---|---|---|
| **classic** | `testCases[].utterance` + `expectedTopic` / `expectedActions` / `expectedOutcome` | `testSpec.yaml`, `eval-test-spec.yaml` |
| **ngt** | `testCases[].inputs[].utterance` + `scorers[].name`/`expected`, plus `subjectVersion` | `ngtTestSpec.yaml` |

We were emitting `expectations:` with `expectedValue:` — which resembles the *compiled*
`AiEvaluationDefinition` metadata, not the authoring spec. The scorer names
(`topic_sequence_match`, `action_sequence_match`, `bot_response_rating`) were right; the surrounding keys
were not.

**Fixed.** The engine now emits both formats, selectable, and I structurally diffed our output against the
official fixtures:

```
classic   top-level missing=none extra=none   testCase missing=none extra=none
ngt       top-level missing=none extra=none   testCase missing=none extra=none
          scorer keys ours=[expected, name]  official=[expected, name]
```

That is org-free validation of an org-bound format — exactly the "way around the sandbox" worth having.
`eval-with-context.yaml` also shows an optional `contextVariables: [{name, value}]` per test case, which is
worth adding when we need CaseId/RoutableId-scoped tests.

## 3. Do not build an agent-eval framework — we would lose

Real numbers, pulled live (all pushed within the last three days):

| Project | Stars | What it is | Relevance |
|---|---:|---|---|
| `ollama/ollama` | 177,558 | Local model serving | **Highest.** Makes AI Agentic testable against a *real* model offline, not just our fixture |
| `promptfoo/promptfoo` | 23,839 | Prompt/agent testing + **red teaming** | Attack corpus we should borrow rather than hand-write |
| `openai/evals` | 19,090 | Eval harness + registry | Reference, less active (last push Apr 2026) |
| `confident-ai/deepeval` | 17,331 | pytest-native LLM eval | Closest to our "tests as assets" model |
| `vibrantlabsai/ragas` | 15,084 | RAG/LLM eval metrics | Only if RAG enters scope |
| `NVIDIA/garak` | 8,651 | LLM vulnerability scanner | The **ZAP of LLMs** — direct analogue to our Security engine |
| `Giskard-AI/giskard-oss` | 5,727 | LLM agent eval/testing | Scanning + reporting |
| `UKGovernmentBEIS/inspect_ai` | 2,448 | UK AI Safety Institute eval framework | **Regulatory credibility** in banking |

### What I would actually do with these

- **`garak` is the strategic one.** Our Security engine wraps ZAP for APIs. `garak` is precisely the same
  pattern for LLMs — a scanner with a probe catalogue. Wrapping it makes AI Agentic a *scanner-backed*
  engine like Security, instead of only running the cases a human thought of. That is the difference
  between "we tested what you asked" and "we probed for what you did not think of".
- **`promptfoo`'s red-team corpus** should seed the AI engine's negative matrix. Our current refusal cases
  are hand-written by me; theirs are maintained by a project with 23.8k stars and an adversarial focus.
- **`inspect_ai`** matters for the ABSA/regulated conversation specifically. Being able to say evaluations
  align with the UK AI Safety Institute's framework is a trust argument no competitor slide has.
- **`ollama`** replaces the fixture agent with a genuine local model — same offline guarantee, real
  behaviour. `brew install ollama && ollama pull llama3.2` and `AGENT_ENDPOINT` points at it.

Note: promptfoo was **acquired into OpenAI's Frontier infrastructure (March 2026)**. Still open source and
active, but worth knowing before making it a dependency.

## 4. Where this leaves the eight engines

| Engine | Now | Path to live |
|---|---|---|
| API · UI · Mobile · Performance · Security · AI Agentic | **executing** | — |
| Salesforce | assets | free DE org → Dev Hub → scratch org |
| Agentforce | assets | same scratch org, `Einstein1AIPlatform` |

Both remaining gaps close through the **same** free scratch-org path. That is one afternoon, not a
procurement cycle.

## 5. Branch merge picture (Salesforce accelerator)

Across the five branches, `main` and `vijayaraghavan_branch` differ by exactly **three files** — all
additions on Vijay's side, nothing removed:

```
vijay-only: src/interfaces/IBrowserActions.ts
vijay-only: src/utils/BrowserActions.ts
vijay-only: tests/salesforce/login.browserActions.spec.ts
main-only : (none)
```

So the keyword layer is **purely additive** to `main`. The earlier reading — that commit `44b01f9`
"replaced" the keyword engine — was only half the story: `ElementUtil`/`KeywordEngine`/`LocatorUtil` were
dropped, but `BrowserActions` was rebuilt cleaner on Vijay's branch and composes with the page objects
rather than competing. `StoragestateUtil` and `locatorUtil` are older snapshots still carrying the deleted
utils; `ElementUtil` is the oldest.

**Recommendation:** merge `vijayaraghavan_branch` → `main`. It is a three-file fast-forward in substance,
and it is the layer the Studio's UI engine already runs against (verified: 5/5 passing on his
`BrowserActions`).

---

## Suggested next moves, in order

1. **Sign up a free Developer Edition org, enable Dev Hub, run the scratch-org command.** Settles the
   Data 360 question and unlocks the last two engines.
2. **Merge `vijayaraghavan_branch` → `main`** so there is one keyword layer, not two.
3. **`brew install ollama`** — swap the fixture agent for a real local model; AI Agentic keeps its offline
   guarantee and gains real behaviour.
4. **Wrap `garak`** as the AI Agentic scanner backend, the way Security wraps ZAP.
5. **Seed the negative matrix from `promptfoo`'s red-team corpus** instead of hand-written refusals.

## Sources

- [Agentforce scratch org access](https://developer.salesforce.com/docs/ai/agentforce/guide/scratch-org.html)
- [Scratch orgs with Agentforce (2GP guide)](https://developer.salesforce.com/docs/atlas.en-us.pkg2_dev.meta/pkg2_dev/dev2gp_scratch_orgs_agentforce.htm)
- [Agentforce-enabled scratch orgs from Developer Edition](https://salesforcefaqs.com/create-agentforce-enabled-scratch-orgs-from-salesforce-developer-edition/)
- [Salesforce scratch orgs, updated 2026](https://www.salesforceben.com/salesforce-scratch-orgs/)
- [Top 5 LLM evaluation frameworks](https://deepeval.com/blog/top-5-llm-evaluation-frameworks)
- [Agent evaluation 2026: DeepEval, Promptfoo, LangSmith](https://technspire.com/en/blog/agent-evaluation-2026-deepeval-promptfoo-langsmith)
- [Top AI agent eval tools after Promptfoo's exit](https://dev.to/thedailyagent/top-5-ai-agent-eval-tools-after-promptfoos-exit-576i)
- `salesforcecli/plugin-agent` official spec fixtures (read via GitHub API)
