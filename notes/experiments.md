# Experiments

Fixed rules: one change at a time where possible; compare on the same dev set; record mean wall-clock
per task so the 12 h global budget stays visible. Public LB moves ~±0.08 on one submission, so never
call a winner from one LB line.

| id | date | variant | change vs previous | dev set | resolved | mean wall s | LB | notes |
|---|---|---|---|---|---|---|---|---|
| A0 | 2026-11-09 | v1_31b_anchor | public 0.24 bundle, byte-identical | dev20 | (queued) | | pending 58156947 | anchor; 31B, 28 calls, 8 min, temp 0.2 |
| A1 | 2026-11-09 | v2_31b_prompt | + double-JSON unescape + compaction state note | dev20 | (queued) | | | same eval run as A0 |
| B0 | | v3_31b_triage | + file-tree hint + Tier A/B/C triage/anytime patch | dev20 | | | | next |
| B1 | | v4_31b_lean | v3 + drop write_file and graph tools | dev20 | | | | tests write_file parser-failure claim |
| B2 | | v5_31b_40calls | v3 + 40 calls / 8 min | dev20 | | | | tests tool-budget gain vs 12 h cap |
| B3 | | v6_31b_36calls7min | v3 + 36 calls / 7 min | dev20 | | | | safer cap variant |

## Reference numbers from public work
- Controlled local ablation (129 tasks, faster GPUs): reference 48; temp 0.0 47; temp 0.4 51; temp 1.0 51;
  thinking 2048 50; thinking 6144 48; summaries off 35; thinking off 23.
- Tool budget 50 -> 25 calls cost 14 tasks in the same ablation.
- Public LB = 58 tasks; one task = 0.0172. One score has ~±0.08–0.11 95% noise.
- Local 48/129 = 37%; public LB 0.24 = 14/58 = 24% (hidden repos are harder).

## Run 1 in progress (2026-11-09)
- v1 first two tasks: fastapi_14492 resolved in 12 calls / 64 s; fastapi_13537 resolved in 18 calls / 326 s.
- vLLM boot 506 s. Sandbox ensurepip warnings are harmless.
- Mean so far 195 s/task -> 116 tasks ~6.3 h, inside the 12 h cap.

## Run 1 result (dev20, 2026-11-09)
| variant | resolved | rate | mean calls | mean agent s | median wall s |
|---|---|---|---|---|---|
| v1_31b_anchor | 10/20 | 0.50 | 23.7 | 256 | 273 |
| v2_31b_prompt | 10/20 | 0.50 | 24.2 | 280 | 232 |

- 5 of the 20 tasks are known-unscorable from the gold audit; on the 15 scorable tasks both are **10/15 = 0.667**.
- Projected global time at 256 s/task: 116 tasks = **8.3 h** (inside 12 h).
- v2 swapped one win/loss vs v1: fixed fastapi_15589 (wrong-fix -> correct, 485 s)
  but lost fastapi_9753 to the 8-min cap. Net wash.
- v1 trace findings:
  - `fastapi_14873`: 28 calls, **no edit**; attempted the edit at call 32 after budget exhaustion.
  - `rich_4076`: found the cause, attempted the edit at call 32, budget exhausted; **one edit away**.
  - Shell escaping: v1 emitted `grep -n \"class APIRouter\"` (literal backslashes) 3x and got
    "No such file or directory"; v2's escaping note removed these errors.
  - Docstring reads: the model burned calls on 150-line chunks of `applications.py` docstrings.
- Conclusion: the 28-call cap is the binding constraint on 3-4 failures; the model does not respect
  the "edit by call 12" rule. Next: v3 triage (force an early best-guess edit) and v5 40 calls.

## Run 2 result (hard17, 2026-11-09)
| variant | resolved | rate | mean calls | mean agent s | empty patches |
|---|---|---|---|---|---|
| v1_31b_anchor (28/8) | 3/17 | 0.176 | 23.8 | 364 | 4 |
| v3_31b_triage (28/8) | 3/17 | 0.176 | 23.0 | 348 | 5 |
| v5_31b_40calls (40/8) | 2/17 | 0.118 | 30.1 | 406 | 5 |

- v1 and v3 resolved **exactly the same 17 tasks**; v3 is slightly faster. Triage is neutral on hard tasks.
- v5 **lost** rich_3718 (which v1/v3 resolved) and spent 40 calls into the 8-min wall on most tasks.
- The hard17 set is saturated (large patches, ambiguous issues); the 28-call/8-min config is **better** than 40/8 there.
- **Negative result:** raising the call cap is not the lever on hard tasks; the time cap/patch quality is.
- Follow-up: run v10 (hard edit gate + shell/read discipline) alone on the 6 known failures/controls
  (failure6: fastapi_15589, fastapi_14873, rich_4076, requests_7205, requests_7315, fastapi_14492).
  v1's outcomes on those are already known, so only v10 needs running.

## Run 3 result (failure6, v10 hard gate, 2026-11-09)
| task | v1 | v10 |
|---|---|---|
| fastapi_15589 | False | **True** (592 chars, 17 calls, 336 s) |
| fastapi_14873 | False | False (patch=0) |
| rich_4076 | False | False (patch=0, 8-min timeout) |
| requests_7205 | False | False (same wrong patch) |
| requests_7315 | False | False |
| fastapi_14492 | True | True (control) |

- v10: **2/6** vs v1 **1/6** — one genuine conversion (fastapi_15589), no regressions on the control.
- The hard edit gate still does not force an edit on the two vague tasks; the model explores to the cap.
- v10 is the best main-lane candidate we have: v3 base (neutral on hard17) + hard gate + shell/read discipline.
- Quota after run 3: ~2.1 h until Nov 14. No further 31B evals this week.
- Next: wait for anchor score. If >= 0.22, submit v10; otherwise the E4B hedge is the better slot.

## Anchor result — 2026-11-10 00:49 UTC
- Submission 58156947 (v1, public-0.24 bundle) scored **0.12** public (7/58). The 0.10 sample was 6/58.
- The public 0.24 claim did **not** reproduce. Possible causes:
  1. public-LB noise ±0.08 (shape-of-doubt measured a similar bundle at 0.18);
  2. hidden scoring uses **private repos**, so public-task prompt tuning does not transfer;
  3. the static 8-min/120-task run may hit the 12 h global cliff.
- Local dev20 (10/15 scorable) is **not predictive**; stop treating it as a score proxy.
- E4B max scaffold submitted as the approved fallback: **58180540** (2026-11-10 00:50 UTC), pending.
- Auto-submit script stopped after the anchor landed; no uncontrolled submissions.

## Reassessment after anchor 0.12
- Stop using dev20/dev17 local rates as a score proxy: hidden scoring is on private repos and the local
  sandbox is not the scorer.
- Two risks for the main lane: (a) true hidden rate of the 0.24 prompt is ~0.12–0.18, not 0.24;
  (b) the 8-min static config can hit the 12 h global cliff, especially on the private half.
- Candidates built:
  - `v12_31b_5min`: v1 prompt + 24 calls / **5 min** — timeout-safe diagnostic on the proven prompt.
  - `v14_31b_generic`: Mobius generic `system_full.md` + analyzer + 9 tools, 50 calls / **6 min**,
    31B — tests whether a general (non-public-task-tuned) scaffold transfers to private repos.
- E4B max scaffold submitted 2026-11-10 00:50 UTC (ref **58180540**), pending.
- Decision after the E4B score:
  - E4B >= 0.12 -> submit v14 (generic 31B) next.
  - E4B < 0.10  -> submit v12 (5-min proven prompt) next; then consider LoRA.

## 2026-11-10 — E4B hedge result and public-frontier research
- E4B max scaffold (ref 58180540) scored **0.05** public. The Mobius local 0.154 did not transfer.
  The small-model leader remains 0.12; our hedge is not competitive.
- Public research (one-bundle-three-outcomes, 2026-11-03):
  - The exact 0.24 bundle scored **0.24 / 0.17 / 0.15 / 0.12 / no-score** across identical draws.
  - The budget-fit bundle was scored 10x by other teams: **8–11 tasks of 58 = 0.14–0.19**.
  - The 8-min cap lands at ~12 h for 120 tasks; byte-identical bundles have exceeded runtime.
  - A **7-min cap finishes** and scored 0.15 in their test; a 6-min cap costs 3–5 tasks.
- Failure-driven prompt rules gain ~1-3 local points, invisible at 58 tasks. The only nonzero pooled
  gain was a DPO adapter (~1 task). Wrong fixes remain the dominant failure class.
- Conclusion: the no-training public frontier is **0.15–0.19**; 0.20+ needs a better model.
  Our 0.12 is a low draw of the same bundle. Next main entry: **v15 (7-min cap)**.

## Submission log
| ref | date | candidate | public |
|---|---|---|---|
| 58104135 | Nov 7 | sample | 0.10 |
| 58156947 | Nov 9 | v1 31B, 8 min | 0.12 |
| 58180540 | Nov 10 | E4B max scaffold | 0.05 |
| 58217850 | Nov 11 00:01 | v15 31B, 7 min | PENDING (expected 0.15–0.17) |

## 2026-11-12 — v15 result
- v15 (31B, 7-min cap, ref 58217850) scored **0.12**, identical to v1 at 8 min.
- So the 7-min cap did not change the score; the 0.12 is a genuine hidden-set rate, not a timeout artefact.
- Two independent draws of the public-tuned bundle: 0.12, 0.12. The public research's 0.14–0.19 does not reproduce for us.
- Remaining materially different candidate: **v14 generic 31B** (Mobius full prompt + analyzer + 9 tools, 50 calls / 6 min).
| 58270387 | Nov 12 10:56 | v14 generic 31B (Mobius full prompt + analyzer, 50 calls/6 min) | PENDING |
| 58315783 | Nov 13 16:xx | v16 generic 31B + thinking 2048 | PENDING |
| 58315783 | Nov 13 16:55 | v16 generic 31B + thinking 2048 | 0.12 |
| 58355551 | Nov 14 | v18 generic 31B, 7-min cap | ERROR: exceeded 12 h |
| 58383347 | Nov 15 12:00 | v19 public 0.22 setup (40 calls / 8 min) | **0.17** (rank ~2806) |
| 58431841 | Nov 16 13:35 | v20 A1 6-min + Scott LoRA v1 | **0.13** |
| 58479027 | Nov 17 18:4x | v21 v19 setup at 6 min / 32 calls | PENDING |

## 2026-11-16 — v19 scored 0.17 (new best)
- v19 completed at **0.17**, rank ~2806/5620. Best result so far (previous best v14 = 0.15).
- The 8-min / 40-call cap did **not** time out here, so cap-bound behaviour, not the cap value,
  is what killed v18.
- v20 (A1 6-min + Scott LoRA v1, the 0.17 public architecture) submitted as ref 58431841.
- Submission gotcha: `kaggle competitions submit` rejects any file not literally named
  `submission.zip` (HTTP 400 FAILED_PRECONDITION). Use `tools/submit.sh`, which copies it.

## 2026-11-15 — v18 timed out; 7-min cap is dead
- v18 (ref 58355551) status COMPLETE but `error_description`: "Your submission notebook exceeded
  the allowed runtime." No partial score: a timeout is a whole-submission error.
- So the 7-min cap is **not** the safe setting people claimed; 6-min (v14, A1) is the only cap that
  has completed for us. Treat 6 min as the hard maximum.
- v19 (40 calls / **8 min**) carries the same timeout risk; it is already submitted and cannot be
  changed. If it errors, fall back to v20 (A1 6-min + adapter) as the next slot.

## 2026-11-17 — v20 scored 0.13: adapter path dropped
- v20 (A1 6-min + Scott LoRA v1) = **0.13**, below v19's 0.17 and below the 0.15 fallback.
- The public 0.17 measured on 23 Oct did not transfer; A1+LoRA is not better than our
  own v19 setup. **Adapter-from-public-kit path closed.**
- Submitted **v21** (v19 setup, 6 min / 32 calls) as ref 58479027 — an independent draw on
  the best architecture, and a cap-safe one.
- Remaining upside: adapter trained on our own dev trajectories, or prompt/architecture
  merge. Must be validated on the demo harness before it gets a slot.

## 2026-11-18 — measurement rebuilt; v19/v21 paired run started

- **Corrected a false belief:** `research/eval_run3/results/*/traces/*.json` *do* contain tool
  calls (ATIF v1.7: 13–33 `tool_calls` per task). The gap was never trace capture — it was that
  no local run has ever exceeded **17 tasks**, so the local number had ±0.10 of noise.
- Also corrected: `kernelsPublishingDisabledDeadline` (Nov 25) is the *notebook publish* cutoff.
  **Submissions run until Dec 2**; Nov 25 is entry/team merger. We have ~14 slots, not 6.
- Fixed dev set **`eval_bundles/dev37.json`** (37 tasks: fastapi 19, rich 13, requests 4, httpx 1)
  stratified to the 129-task repo mix, 27 known-broken fastapi ids excluded, seed 20261118.
  Built by `tools/make_dev37.py`. 37 × ~7 min ≈ 4.5 h = one session.
- Eval kernel patched (`tools/patch_eval_notebook.py`): `DEV_SET` selectable (default `dev37`),
  resumable via `/kaggle/working/results_<variant>.csv`, `MAX_WALL_HOURS=8.5` guard, and a
  failure taxonomy (`no_patch` / `tests_failed` / `error`) so the next lever targets the real
  failure mode instead of guessing.
- Kernel v5 pushed (`sudogrep/gemma4-eval-loop`), dataset v2 = dev37 + v19 + v21 bundles.
  Run = **v19 then v21 on the same 37 tasks** → first paired baseline, and the only direct test
  of whether the 6-min cap costs tasks.

## 2026-11-17 — own-trajectory LoRA: feasibility verified, EV is a bet
- `training/smoke/` proves the 31B QAT int4 checkpoint loads **and trains a LoRA step on one free
  Kaggle L4 (24 GB)**; a PEFT-format adapter was saved (`training/smoke_adapter/`). No paid compute.
- `research/scott-kit/scripts/` ships working `sample.py` (real harness + logging proxy that records
  the exact served prompts/responses, since ADK compacts), `train.py` (QLoRA r16/a32,
  assistant-only loss, chunked attention for head_dim 512, chunked CE, PEFT export) and
  `eval_adapter.py` (paired rich-fold run). Apache-2.0, reusable.
- Train needs `google/gemma-4/other/gemma-4-31b-it-qat-q4_0-unquantized/2` (confirmed public);
  serve uses the `-w4a16-ct/2` checkpoint. Session shape `NvidiaL4`.
- Warning from the kit author: his own rebuild was never validated (GPU quota) and community
  reports show LoRA SFT lowering loss without moving solve rate. Our v20 (0.13) agrees.
- Cost of a real attempt: 3 Kaggle sessions (sample 4-10 h, train 4.5 h, eval 3 h).
  Stop rule: ship only if it beats the same bundle without the adapter on the paired rich fold.
- Docs refreshed for handover: `PLAN.md` (status, dead ends, checklist, training path) and
  `README.md` (layout, ops, transfer checklist).

## 2026-11-19 — v21 = 0.15; v22 fails gate; stop micro-tuning, submit the proven config
- v21 (v19 setup at 6 min / 32 calls) scored **0.15** — one task off v19's 0.17, inside noise.
- v22 (fast turns: timeout 120, output 4096, thinking 2048, 6 tools) = **8/37 local vs v19's 10/37**.
  Gained 2, lost 4 (McNemar p≈0.7), cap hits 11→8, empty patches 3→1. Net: **no signal**.
- Conclusion: at 37 tasks the local harness cannot resolve <~4 tasks, so 4.5 h GPU runs on prompt
  micro-tweaks are coin flips. Stop buying them.
- Every submission so far was a *derivative* of a public bundle with budgets cut (6–7 min, 32 calls).
  We never tested the field's actual best config. Submitting that instead.
- **v23 = byte-identical public 0.24 bundle** (28 calls / 8 min / 240 s / 8192 out / thinking 4096),
  ref **58546007**. Refs are 4 tasks apart per 0.017, so this tests a real hypothesis, not a tweak.

## 2026-11-20 — v23 (byte-exact 0.24 bundle) scored 0.15; the 0.29 was a metric bug
- **v23 = 0.15**, 24 h after submission. The public bundle its author scored 0.24 with lands at
  0.15 for us — matching "most-run public config averages 10/58" (0.17), not the 0.24 headline.
- Staff (discussion 760126): "We fixed a bug in the metric that was allowing some agents to achieve
  improperly high scores… rescored the involved submissions." The 0.29 is **gone**; #1 is now 0.24.
- Staff also confirm: ties break by submission date; deterministic inference would not remove
  submission variance.
- Community (760126, 760309): nobody has beaten the variance; SFT/RL/OPD reports are all flat;
  local 127-task scores do not predict the LB.
- Consequence: our 0.15–0.17 sits at the *average* of the strongest public configs, not below them.
  The gap to 0.24 is a draw plus a small true-rate delta, not a broken submission path.
- Submitted **v24 = v19 + `timeout_seconds: 120`** (single change; v22 confounded this with
  thinking/output cuts). Ref **58600617**. Tests the one measured mechanism: 11/37 tasks hit the
  8-min cap, and one slow pytest can eat 40 % of a task.

## 2026-11-21 — v24 (120 s cap) = 0.17, ties v19; v25 = early-edit rules submitted
- **v24 = 0.17**, identical to v19. The 120 s command cap is **neutral**: same score, and it removes
  the failure mode where one slow pytest eats 40 % of a task. Keep it (free insurance), don't credit it.
- v19 still wins a tie on date (Nov 15 vs Nov 20) — earliest submission wins ties.
- Traces of the v19 run show **14 of 30 tasks continued after `submit_patch`**, so submitting early is
  free and repeatable: the harness records the tree, not a single terminal action.
- Submitted **v25** (ref **58657759**): v24 plus the three rules the failure audit justifies —
  edit by call 6 (gold file appears at call 2 on median), submit by call 20, then keep improving and
  submit again. Targets the 11/41 "found the file, never edited" bucket.

## 2026-11-22 — v25 = 0.18 (new best); v26 mechanism moved but score did not
- **v25 = 0.18**, ref 58657759 (submitted Nov 21 00:56, scored ~29 h later). First move off 0.17.
  v25 = v24 + edit-by-call-6 + submit-by-call-20 + keep improving after submitting.
- Traces of v19 show the harness records the tree, not a terminal action: **14 of 30 tasks continued
  after `submit_patch`**, so early submission is free and repeatable. That is why v25 works.
- **v26** (v25 + mandatory one-round verification) local read: **10/37, same as v19**, but
  "tasks that ran a test" jumped 4/37 → 16/37 and calls-to-first-edit got worse (12.1 → 14.4).
  Reading: the hidden test is usually added by the PR, so existing repo tests cannot confirm the new
  behaviour, and the added prompt bulk dilutes the budget rules. **Not submitted.**
- Storage: `data/` trimmed 21 GB → 5.8 MB (snapshots/embeddings/graphs/wheels are mounted by the
  Kaggle kernel; local copies bought nothing). Project now 3.0 GB.
- Awaiting operator approval before any further submission. Recommended: redraw v25 (our best) and
  select finals v25 + v19.

## 2026-11-22 (later) — v27_clean6_hygiene submitted & safety-floor finals selected
- **Finals locked (`2/2`):** Manually selected **`v25`** (`0.18`, `2026-11-21 08:16 UTC`) and **`v19`** (`0.17`, `2026-11-15 12:00 UTC`, earlier tie-break date) on Kaggle *My Submissions*.
- **Submitted `v27_clean6_hygiene`** (`2026-11-22 16:39:42 UTC`, status `PENDING` / `Notebook Running` / `Scoring...`, `2,561` bytes, `sha256: 2d9dc046ad03abab13aaf84da97ffd9b6c16bdb2553539fe211748efcbd124f7`).
- Description: `v27_clean6_hygiene: 6 tools (no graph), T=0.4 top_k=64 think=3072 max_out=16384, 90s cmd, edit-loop+tmp+PYTHONPATH+submit fixes`.
- Also created `v28_temp10_think2048`, `v29_e4b_small_bonus`, `PLAN_GEM4_261122.md`, and `tools/colab_eval_a100.ipynb` for Colab A100 80GB (`TP=1`) paired evaluation (`dev37` / `solvable_all`).

## 2026-11-23 — Colab A100 dev37 paired run 1 + ATIF forensics -> v30 & v31
- **Kaggle status (`2026-11-23 10:13 UTC`):** `v27_clean6_hygiene` (`2026-11-22 16:39:42 UTC`) is still `Notebook Running` (`18h ago`, no Public LB score yet). `2/2` finals remain locked on `v25` (`0.18`) and `v19` (`0.17`).
- **Colab A100 (`80GB`) paired `dev37` run 1 (`111/111` tasks, unpacked to `research/colab_dev37_run1/gemma4_eval_runs/`):**
  - `v25_early_edit`: **8/37** (`21.62%`), 27.84 calls, **241.72s** agent (`8.06h` proj / 120), `err=0 / no_patch=2 / tests_failed=27`.
  - **`v27_clean6_hygiene`**: **9/37** (`24.32%`), 28.32 calls, **214.16s** agent (**7.14h** proj / 120), `err=4 / no_patch=3 / tests_failed=21` (**+1 `rich_3676`, -0 lost vs `v25`**).
  - `v28_temp10_think2048`: **8/37** (`21.62%`), 29.32 calls, **224.85s** agent (`7.50h` proj / 120), `err=0 / no_patch=1 / tests_failed=28` (**-1 `rich_3777` vs `v27`**).
- **Root causes found in `colab_dev37_run1` CSVs & ATIF traces:**
  1. `max_output_tokens: 16384` under `max_model_len: 32768` leaves only `16384` input tokens (just `2,048` above `COMPACTION_TOKEN_THRESHOLD=14336`), crashing `v27` with `ContextWindowExceededError` (`input_tokens >= 16385`) on `rich_3772` & `rich_3944` (`patch=0`). Fixed via `max_output_tokens: 8192` (`v29` already uses `8192`).
  2. `thinking_budget: 3072` allowed multi-minute thinking stalls (`rich_3180`: 21 calls / 484.3s, `rich_3934`: 26 calls / 484.2s -> 8m timeouts, `patch=0`), whereas `v28`'s `2048` eliminated all 4 `v27` crashes/timeouts (`rich_3180` & `rich_3934` produced patches).
  3. `"For FastAPI docs-code tasks, edit under docs_src/."` trapped `fastapi_14487` in `docs_src/` for 40 calls (`patch=0`), missing `docs/en/docs/`.
  4. Trailing-colon `edit_file` calls (`new_string` ending in `:`) dropped `old_string` (`fastapi_5624`, `fastapi_15589`), `T=1.0` emitted literal `\"` syntax errors on `rich_3777` (`v28` regression), and `fastapi_14301` paged sequentially through `Doc(...)` signatures before the 1-line fix; also `v28` recorded `fastapi_14873` as `resolved=True` with `patch_chars=0`.
  5. **Colab harness bug (`starlette==1.0.0`):** Relaxing the wheelhouse `starlette` conflict installed `starlette==1.0.0` (removing `Router.__init__(..., on_startup=...)`), causing `exit_code=2` pytest collection failures across 8/19 FastAPI tasks (`14301`, `14306`, `14448`, `14487`, `14609`, `14616`, `15030`, `5624`) even when `v27` wrote the exact gold fix on `fastapi_14301`.
- **Built next candidates (`submissions/`) + hardened `tools/colab_eval_a100.ipynb`:**
  - `v30_v27_ctx8k_hygiene`: `v27` (`T=0.4, top_k=64, think=3072`) + `max_output_tokens: 8192` + `docs/en/docs/` & `docs_src/` search rule + executable-code `git grep`/anti-Doc-paging rule + no-trailing-`:` / 1-strike Python fallback + `python3 -m py_compile` before `submit_patch`.
  - `v31_v30_think2048`: identical to `v30` except `thinking_budget: 2048` to eliminate 8-min thinking timeouts.
  - `tools/colab_eval_a100.ipynb`: updated default `VARIANTS` to `['v25_early_edit', 'v30_v27_ctx8k_hygiene', 'v31_v30_think2048']` in `RUN_SUBDIR='gemma4_eval_runs_v30'`, made Google Drive mount required (`ALLOW_LOCAL_FALLBACK=False`), added 2-stage `starlette>=0.49.1,<1.0` conflict preference + `Router.__init__` `on_startup` smoke check, and disabled Rich progress redraws (`TERM=dumb`, `NO_COLOR=1`, `RICH_FORCE_TERMINAL=0`, `TTY_INTERACTIVE=0`).

## 2026-11-23 (later) — `v27` LB `0.13`, Colab Run 2 (`11/37`), `RULES.md`, and `v30` `Kaggle Error`
- **`v27_clean6_hygiene` LB (`58731504`, `2026-11-22T16:39:42.077Z`):** Scored **`0.13`** (`COMPLETE`, `contentLength: 96168`). Queue cleared afterward.
- **Colab A100 Run 2 (`research/colab_dev37_run2/`, `starlette>=0.49.1,<1.0` fix verified):**
  - **`v30_v27_ctx8k_hygiene`:** **`11/37` (`29.73%`)** (`10/34` = `29.41%` shared), `29.46` calls, **`239.6s`** agent (`7.99 h` proj / 120), `4` empty patches (`3` on 34), `2` errors (**`0` `ContextWindowExceededError`**).
  - **`v31_v30_think2048`:** **`11/37` (`29.73%`)** (`10/34` = `29.41%` shared), `30.16` calls, `268.3s` agent (`8.94 h` proj / 120), `3` empty patches (`2` on 34), `2` errors (**`0` `ContextWindowExceededError`**).
  - **`v25_early_edit`:** **`10/34` (`29.41%`)** (Colab disconnected before last 3 tasks), `26.06` calls, `253.1s` agent (`8.44 h` proj / 120), `2` empty patches, `1` error (`0` ctx).
- **`RULES.md` & Kaggle forum check (`2026-11-23 22:20–23:09 UTC`):** Created `RULES.md`. Thread `761004` (silent-`0.00` COMPLETE bug on byte-identical 31B runs) under staff investigation (`Ryan Holbrook`); `24–27+ h` queue (`760471`); deadlines: Entry / Team Merger & `kernelsPublishingDisabledDeadline` `2026-11-25 23:59 UTC`, Final Submission `2026-12-02 23:59 UTC`. Account `sudo grep` compliant.
- **`v30_v27_ctx8k_hygiene` attempt #1 (`58798776`, `2026-11-23T23:04:04.830Z`):** Submitted **as tested** (rejected `<= 10 calls` early-submit edit because 6/11 solves ran in 30–40 calls and `submit_patch` exits the loop cleanly while costing `0` calls), `2,698` bytes (`sha256: 53af28734685258ece8124f3fff692869124f2da881713f61d30e368618b58c3`). Immediately returned **`Kaggle Error`** (`KERNEL_RUN_UNKNOWN_ERROR`, `contentLength: 0`; UI banner: *"A system error. Please try resubmitting to resolve the error..."*). Daily quota was **not** consumed (`1 submissions remaining today`, resetting in an hour), no widespread error outage reported on Discussion, and **`2/2` finals (`v25` `0.18` + `v19` `0.17`) remain selected and untouched**.
- **`v30_v27_ctx8k_hygiene` CLI resubmit (`58798939`, `2026-11-23T23:11:26.630Z`):** Operator rebuilt `dist/v30_v27_ctx8k_hygiene.zip` (`2.63 kB`) via `scripts/make_submission.py` and submitted via `tools/submit.sh`; verified **`Notebook Running`** (`KERNEL_RUN_RUNNING`), `0 submissions remaining today`, **`2/2` finals (`v25` `0.18` `58657759` + `v19` `0.17` `58383347`) untouched**.

## 2026-11-25 — `v30` `Notebook Timeout`, Nov 25 finals/forum check, and `v25` redraw #2 submitted
- **`v30_v27_ctx8k_hygiene` (`58798939`, `2026-11-23T23:11:26.630Z`):** Ended in **`Notebook Timeout`** (`KERNEL_RUN_TIMEOUT` / `RERUN_STATE_ERROR_CAUSE_KERNEL_RUN_TIMEOUT`, `contentLength: 0`, no score).
  - **Root cause:** Fixing `max_output_tokens` (`16384 -> 8192`) kept long tasks from crashing (`214.2s -> 239.6s` on A100), and `v30`'s prompt (`Calls 9–35 (Verify & Refine)` + calling `submit_patch` last instead of `v25`'s Call-20 early-exit termination) raised average calls from `v25`'s `26.06` to `29.46` (+`py_compile`/`git status`/repro steps). Scaled to Kaggle `4×L4` (`~325s`/task × `120` + setup/Phase 2 `pytest`), total runtime tipped past the 12-hour global limit.
- **Nov 25 compliance, LB & forum check (`2026-11-25 ~13:30 UTC`):**
  - **`2/2` Finals verified locked** ahead of `2026-11-25 23:59 UTC` cutoff (`v25` `58657759` `0.18` + `v19` `58383347` `0.17`). Leaderboard top **`0.24`** (18 teams); `sudo grep` **`#2024`** at **`0.18`** (6,704 teams).
  - **`discussion/761004`:** Ryan Holbrook (Kaggle Staff, Nov 24) confirmed a **faulty GPU** active since Oct 12 affected ~125 `0.00` runs; quarantined and being rerun. (`discussion/761467` also shows other `max_time_minutes: 8` runs hitting 12h timeout.)
- **Submitted `v25_early_edit` redraw #2 (`58892603`, `2026-11-25T14:27:47.423077800Z`):**
  - Byte-identical package of `submissions/v25_early_edit/` (`3,494` bytes, `sha256: ac15fbb60ebccd953577d4ca525a37f2785416a2d021980900a8583171d98842`; 9 tools, 40 calls / 8 min, 120s command cap, edit-by-6, submit-by-20).
  - Description: `v25_early_edit redraw #2 (byte-identical to 0.18 ref 58657759: 9 tools, 40 calls/8min, 120s cmd, edit-by-6, submit-by-20)`.
  - Verified **`Notebook Running`** (`17s` post-refresh), **`2/2` finals untouched**.



## 2026-11-27 — v32 shipped (ref 58998501)
- 58892603 (byte-identical v25 redraw) scored **0.17** after ~36 h queue — confirms the v25 band is
  0.17–0.18, one task of draw noise. Not a regression, but it cost a day.
- **v32 = v25 + fail-safe hygiene**, shipped as `58998501`:
  - 6 tools (the 3 graph tools removed — 0 calls across 148 traces)
  - one-strike `edit_file` -> Python replace; `/tmp`-only scratch; `py_compile` + `git status` pre-submit
  - unchanged dynamics: T=0.2, think 4096, out 8192, 40 calls / 8 min, 120 s cap, edit-by-6, submit-by-20
  - zero added calls per task, so the 12 h cliff (which killed v30 at 29.5 calls/task) stays clear
- Files: `submissions/v32_win/`, `dist/submission_v32_win.zip`
  (sha256 a64de1b6…40ff1), runbook `tools/READY_TO_SHIP.md`, guarded submit `tools/ship.sh`.
- Finals unchanged: v25 `58657759` 0.18 + v19 `58383347` 0.17.

## 2026-11-29 — v32 = 0.12 (regression, confirmed locally); v25 redraw #3 shipped
- **v32 (58998501) = 0.12** on the LB. Paired dev37 confirms it is real, not a draw:
  v25 **12/37 (0.324)** vs v32 **8/37 (0.216)**; v32 also produced 3 empty patches vs 1.
- What hurt: the pre-submit `py_compile && git status` step and the one-strike `edit_file` fallback
  make the agent stop earlier (283 s vs 337 s per task) and submit less complete work. Speed without
  accuracy is a net loss. v32 is retired; v25 stays the champion build.
- v32 was faster (proj 9.43 h, safe_12h True) vs v25 (11.24 h, False) — margin vs score trade-off is
  settled in favour of score: v25 has completed on the real grader twice.
- Shipped **v25 redraw #3**, ref **59108914** (byte-identical to 0.18 ref 58657759).
  Last safe slot per the runbook. Finals remain v25 58657759 (0.18) + v19 58383347 (0.17).
- Nov 28 slot was missed (no submission); the 0.12 result consumed the day.

## 2026-11-30 — nothought gate: no promotion; redraw #4 shipped (59175909)
- Paired dev37, **single variable** (`include_thoughts: false`, everything else byte-identical to v25):
  v25 **9/37** vs v35_nothought **9/37** — equal. But nothought had **11 timeouts vs 7** and 5 empty
  patches vs 4, and `safe_12h: False` for both (11.45 h vs 11.70 h projected).
  → The "lean history beats compaction" hypothesis is not supported. No promotion. v25 remains champion.
- Same v25 build measured **12/37** (eval_run9) and **9/37** (eval_run10) — ±3 tasks run-to-run locally.
  Reinforces the noise floor: never promote on a local delta below 4 tasks.
- 59108914 (v25 redraw #3) scored **0.15**. v25 draws now: 0.18, 0.17, 0.15 → true rate ≈0.17, wide.
- Shipped **v25 redraw #4**, ref **59175909**, using the Nov 30 slot (it would otherwise expire).
  Remaining play: one more draw on Dec 1 if #4 clears early, then select the two best finals.
