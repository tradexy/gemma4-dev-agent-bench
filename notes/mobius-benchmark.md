# Mobius "Scaffolding × Capacity" benchmark (public, Apache-2.0)

Source: https://github.com/mobius-style/gemma4-scaffold-capacity
Paper: "Scaffolding Helps the Smallest Gemma 4 Agent, Not the Larger Ones"
Pre-registered factorial: 3 capacities × 2 scaffold levels × 5 seeds on **104 scorable public tasks**.
The 104 tasks were selected with the **real `verify_task` path**: gold patch passes and empty patch fails.
Raw data: `research/mobius/data/gold_empty_verification.jsonl`, `data/runs.jsonl` (4,056 runs).

## Results (104 public tasks, 5 seeds each)

| model | min scaffold | max scaffold | mean duration | calls |
|---|---|---|---|---|
| Gemma E4B | **0.100** | **0.154** | 70 s | ~10 |
| Gemma 12B | 0.252 | 0.231 | ~320 s | ~40 |
| Gemma 26B-A4B | 0.277 | 0.267 | ~300 s | ~42 |

- E4B is the only model where the scaffold helps: +5.4 points, CI [0.023, 0.088].
- 12B/26B: scaffold effect is null; capacity dominates.
- 26B-A4B local 0.277 is roughly the public 0.24–0.29 frontier.

## The two scaffolds

- **min**: one-sentence system prompt, single agent.
- **max**: `prompts/system_full.md` (2,096 chars, 9 rules) + the sample `code_analyzer` sub-agent,
  9 tools, 50 calls / **6 min** / 150 s / 80 turns, temp 1.0, top_p 0.95,
  max_output 16,384, thinking 4,096, `include_thoughts: true`.

## Cost/failure structure

| cell | time-cap rate | tool-cap rate | submit_patch rate | mean calls |
|---|---|---|---|---|
| E4B max | 0% | 0% | 0.98 | 10 |
| 12B min | 44% | 12% | 0.34 | 39 |
| 26B min | 36% | 5% | 0.60 | 41 |

- E4B never hits caps: it submits after ~9 calls. Resolved E4B runs use 7.7 calls; failures 10.7.
- 12B/26B hit the 6-min cap in a third to a half of runs. A 7–8 min cap would let them finish.
- Resolved runs are **shorter and faster** than failures (26B: 244 s vs 328 s, 37 vs 42 calls),
  and call `submit_patch` more often. Efficiency is part of the skill.

## What we use it for

1. **Dev benchmark**: `eval_bundles/taskset104.json` (104 scorable tasks) and
   `eval_bundles/dev20_clean.json` / `dev40_clean.json` (subsets, patch ≤ 20k chars).
2. **Small-model lane**: `submissions/e4b_max_scaffold` replicates the E4B max recipe
   (max_output reduced to 8,192 for the 32k vLLM context).
   `submissions/e4b_max_verify` adds "run one targeted check before submit_patch".
3. **Budget hypothesis for 31B**: 50 calls / 7–8 min, with triage so trap tasks bail out early.
