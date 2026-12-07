# PLAN — Gemma 4 Developer Agent (main track)

**Authoritative handover + strategy file.** If chat history is lost, read this, then `README.md`
(layout) and `notes/experiments.md` (chronology). A new agent should be able to resume from §0.

Last updated: **2026-11-25**, after `v30` (`58798939`) hit `Notebook Timeout`, Nov 25 cutoff checks passed, and `v25` redraw #2 (`58892603`) was submitted.

---

## 0. Resume here (new agent, read this first)

**Where we stand:** best public **0.18** (v25, `#2024` of 6,704 teams). **`v25` redraw #2 pending** (ref `58892603`, submitted `2026-11-25 14:27:47 UTC`, verified `Notebook Running`). `v30` (`58798939`) ended in **`Notebook Timeout`** (`KERNEL_RUN_TIMEOUT`, no score). `v27` scored **0.13**. Leaderboard top **0.24** (18 teams). Entry & publish freeze **2026-11-25 23:59 UTC** (`2/2` finals locked & verified beforehand); final deadline **2026-12-02 23:59 UTC**; practical last dependable submission **~2026-11-30** (~4 daily slots left after today's at 20–27+ h turnaround).

**Compute reality:** Kaggle leaderboard grading does **not** consume our notebook GPU hours. On
Kaggle's `4× NVIDIA L4` (`96 GB`, **`2×` quota burn rate**), we have **`23h 11m` of 30h left
(~`11.5 h` wall clock)** until reset on **`2026-11-28 00:00 UTC`** (plus a fresh 30h / ~15h wall
allowance after Nov 28). At measured Kaggle speeds (~`3.4–3.6 h` wall = **`~6.8–7.2` quota h**
per 37-task variant), this window fits **up to 3 single-variant runs** (or **1 paired 2-variant run
~`14` quota h + 1 single-variant run**). Colab Pro is currently at **0 compute units** until
monthly renewal (free-tier T4 cannot serve 31B int4), and any future Colab credits are reserved for
the operator's other competitions.

**Hard rule from the operator: never submit without explicit approval, and never start a Kaggle GPU
eval without explicit approval + cost estimate.** Prepare, validate, show the diff of intent, then
wait.

**Next three actions, in order:**

1. **Wait for `v25` redraw #2 (`58892603`) LB score** — do not spend GPU or submit anything else until it
   lands (and daily slot resets `2026-11-26 00:00 UTC`).
2. **Choose next slot strategy (`v25`-base `v32` vs capped-calls `v30b` vs another `v25` redraw)** — only run a Kaggle `4×L4`
   eval (using the hardened workbook in `tools/eval_kernel/gemma4-eval-loop.ipynb`) if we need to verify `proj_120_h < 10h` and lift before spending one of the final ~4 daily LB slots.
3. **Re-confirm `2/2` finals after `58892603` scores and again before `2026-12-02 23:59 UTC`** (currently locked on `v25` `58657759` `0.18` + `v19` `58383347` `0.17`).

**Do not** rebuild an adapter, lower budgets, add graph tools, or ship a skills bundle without a
local measurement (§4).

---

## 0.1 Resources available (and their cost)

| Resource | What we have | Rules of use |
|---|---|---|
| **This Mac** | 10-core, ~30 GB free disk now; shared with other chats | Build/validate/pack/submit only: seconds per action. Nothing here runs the model. Keep it light; `data/` was trimmed 21 GB → 5.8 MB (§11). |
| **Kaggle** | Free tier: **30 h/week GPU** (`L4×4` burns quota at **`2×` wall-clock rate** per `/overview`); competition data + wheelhouse + 31B model mount instantly; **1 submission/day** | The sole host for 31B local evals (~`3.4–3.6 h` wall = ~`6.8–7.2` quota h per 37-task variant on `L4×4`) and submissions. Live-verified `2026-11-23 23:33 UTC`: **`06:49 / 30 hrs` used** (`23h 11m` quota = `~11.5 h` `4×L4` wall remaining; resets **`2026-11-28 00:00 UTC`**). Internet OFF; restricted strictly to this competition. |
| **Colab (Free tier / 0 Pro units)** | Currently **0 compute units** until monthly billing renewal; drops to free CPU / dynamic T4 (`15–16 GB` VRAM — **A100 unavailable**) | Cannot serve 31B int4. Already ran Run 1 + Run 2 here; reserve any future monthly Colab renewal strictly for the operator's **other** competitions. |
| **Model API keys** | `GEMINI_API_KEY` present in the operator's shell; DeepSeek can be added | Used **only** by the local bench app (`app/`), never by a submission. Keys are never stored in the repo. |

---

## 1. Where we are

| | |
|---|---|
| Competition | Kaggle · Google DeepMind · *Gemma 4 Developer Agent* (main track) |
| **Best public** | **0.18** — v25, ref `58657759` (scored 2026-11-22) |
| Second best | 0.17 — v19 `58383347` (Nov 15) and v24 `58600617` (Nov 20) |
| Leaderboard top | **0.24**, dense cluster of ~20 teams (#1 Yike Xu) |
| Gap | **0.06 ≈ 3.5 tasks** on a 58-task public LB |
| Entry / merger deadline | 2026-11-25 23:59 UTC |
| Notebook publish freeze | 2026-11-25 (`kernelsPublishingDisabledDeadline` — publishing only) |
| **Final submission deadline** | **2026-12-02 23:59 UTC** |
| Pending | `v25_early_edit` redraw #2 (ref `58892603`, `Notebook Running` since `2026-11-25 14:27 UTC`; `v30` `58798939` timed out; `v27` `58731504` scored `0.13`) |

**The aim is to win.** Our builds sit 3–4 tasks under the top; identical submissions vary by ±3
tasks (0.12–0.22 measured), so the gap is one draw plus a small true-rate delta. Winning needs the
best true rate we can build plus a good private-half draw — not a 0.50 agent (§4.4).

---

## 2. What the competition actually is

Submit `submission.zip` = ADK agent config (prompt, tool list, budgets, optional LoRA). Score =
share of hidden Python issues whose `pytest` validation passes.

- **All-or-nothing per task.** All hidden tests pass, or zero. Empty diff = zero.
- **~120 hidden tasks in one 12-hour window**, ~6 min/task. Exceeding 12 h errors the *whole*
  submission with no partial score (we lost v18 this way).
- **Public LB = 50 % of the hidden set (58 tasks)**; final standing is the private half. 1 task =
  0.0172. Identical files have scored 7–13 of 58.
- **1 submission/day**, one pending at a time (pending blocks the slot), **2 finals selected**
  (if `< 2` selected, Kaggle auto-selects from **best scoring** submissions; manual selection is what locks tie-break timestamps and is required for the Small Model Bonus), **ties break by submission date** (earliest wins).
- Queue reality (staff, discussion 760471): **8–9 h queue + 2–2.5 h scoring**, ~94 % under 24 h.
- Model must be a permitted Gemma 4 checkpoint; we use `gemma-4-31b-it-qat-w4a16-ct`.

---

## 3. Submission history

| Ref | Build | Config | Public |
|---|---|---|---|
| — | sample config | provided baseline | 0.10 |
| 58180540 | E4B max scaffold | E4B | 0.05 |
| 58217850 | v15 | 31B, 7-min cap | 0.12 |
| 58315783 | v16 | 31B, thinking 2048 | 0.12 |
| 58270387 | v14 | generic 31B, 50 calls / 6 min | 0.15 |
| 58355551 | v18 | 31B, 7-min cap | **timeout, no score** |
| 58383347 | v19 | 0.22 setup: 40 calls / 8 min, 9 tools | **0.17** |
| 58431841 | v20 | A1 + public LoRA | 0.13 |
| 58479027 | v21 | v19 at 6 min / 32 calls | 0.15 |
| 58546007 | v23 | byte-exact public "0.24" bundle | 0.15 |
| 58600617 | v24 | v19 + 120 s command cap | **0.17** |
| **58657759** | **v25** | v24 + edit-by-6 + submit-by-20 + keep improving | **0.18** |
| 58731504 | v27_clean6_hygiene | 6 tools, T=0.4, think 3072, max_out 16384, 90 s cmd | 0.13 |
| 58798776 | v30 attempt 1 (web) | Same zip as v30; transient `KERNEL_RUN_UNKNOWN_ERROR` (slot not consumed) | error, no score |
| 58798939 | v30_v27_ctx8k_hygiene | v27 + max_out 8192 + docs/edit-1strike/py_compile (`submit_patch` last) | **timeout, no score** |
| 58892603 | v25_early_edit redraw #2 | Byte-identical to `v25` (`58657759`, `0.18`) | **PENDING** |

Built but **not submitted**: `v22_fast_turns` (8/37 Kaggle `4×L4`); `v26_verify` (10/37 Kaggle `4×L4`);
`v28_temp10_think2048` (8/37 Colab Run 1); `v31_v30_think2048` (11/37 Colab Run 2, 268.3 s vs `v30`'s
239.6 s); `v29_e4b_small_bonus` (unsubmitted E4B config).

---

## 4. Evidence: what is proven, what is dead

### 4.1 Budget is the strongest lever measured
50 calls/6 min → 0.15 (v14); 32 calls/6 min → 0.15 (v21); 7-min cap → 0.12 (v15) and a whole-
submission timeout (v18); 40 calls/8 min → 0.17 (v19, v24) and **0.18 (v25)**. Never shrink it.

### 4.2 Edit earlier (v25's change) is the only prompt change that beat 0.17 on LB
v25 = v24 + "edit by call 6 / submit by call 20 / keep improving after submitting" → **0.18**, our
first move off 0.17. Older `v19` traces showed 14 of 30 tasks executing more tool calls after
`submit_patch` inside the same turn, **however** `HARNESS_README.md` (`§5.3`, `§10`) specifies that
once a turn finishes with `patch_submitted == True`, the outer loop **immediately terminates** (and
`§8.1` automatically recovers unsubmitted working-tree edits if calls or time expire). Most of v25's
gain therefore plausibly comes from **"edit by call 6"** (cutting empty patches — `2/34` in Colab
Run 2) rather than "submit early and keep going". Note `v30` avoids calling `submit_patch` mid-work
and calls it last (`tool_calls_remaining <= 2` or `< 60 s`).

### 4.3 The 120 s command cap is neutral, keep it
v24 = 0.17, identical to v19, and it removes "one slow pytest eats 40 % of a task". Free insurance.

### 4.4 The 0.29 was a metric bug, not a target
Staff (discussion 760126): *"a bug in the metric was allowing some agents to achieve improperly
high scores… rescored."* Top is 0.24. Staff also confirm ties break by date and that deterministic
inference would not remove submission variance.

### 4.5 Adapters / SFT are dead — three independent confirmations
v20 (A1+LoRA) 0.13 vs 0.17 without; a competitor's A1/A2/A3 LoRAs scored 31/37/31 of 98 vs 38/98
prompt-only (A2 = 0.12 on LB); LoRA serving overhead is −22–25 % tokens/s ≈ **−5.4 pp (7 tasks)** at
a fixed cap (discussion 760309). The 13 h SFT plan is cancelled.

### 4.6 Local eval does not predict the LB
dev37 reads 0.27 where the LB reads 0.15–0.18; a competitor reads 44 % locally against a 0.24 top.
Only **paired** comparisons are meaningful, and at n=37 the resolution is ~4 tasks.

### 4.7 Verification is mechanically possible but did not pay (v26)
Forcing one test run after the first edit moved "tasks that ran a test" from **4/37 → 16/37**, yet
the score stayed **10/37** and calls-to-first-edit got *worse* (12.1 → 14.4). Reading: the hidden
test is usually added by the PR, so existing repo tests cannot confirm the new behaviour; the extra
prompt bulk also dilutes the budget rules. **Don't ship v26 as-is.**

### 4.8 Small models, graph tools, public kits
E4B 0.05; 12B 0.10–0.13; 26B-A4B not permitted. `search_similar_code` / `get_code_neighbors` /
`get_code_subgraph`: 0 useful hits in 21 queries. Public adapter kit: 0.13 for us.

### 4.9 Field failure taxonomy (discussion 751596, 41 failed runs)
18 right file/wrong fix · **11 found the file and never edited** · 7 edited other files · 3 edited far
from the change · 2 never found it. Median call where the gold file first appears: **2**. Localisation
is solved; committing to an edit and getting the semantics right are the failures.

---

## 5. Measurement setup

- **Dev set `eval_bundles/dev37.json`** — 37 tasks, stratified fastapi 19 / rich 13 / requests 4 /
  httpx 1, the 27 unrunnable fastapi ids excluded, seed 20261118. Built by `tools/make_dev37.py`.
- **Kaggle `4×L4` runs:** v19 **10/37** (`eval_run4`, 328.9 s/task, ~3.4 h wall) · v22 **8/37**
  (`eval_run5`, 331.2 s/task) · v26 **10/37** (`eval_run6`, 317.1 s/task; 16/37 ran a test).
- **Colab A100 paired runs (`research/colab_dev37_run1` & `run2`):**
  - **Run 1 (`starlette==1.0.0` harness bug, pre-fix):** v25 **8/37** (241.7 s) · **v27 9/37**
    (214.2 s) · v28 **8/37** (224.9 s). Proves `v27` was not worse locally despite scoring `0.13`
    on LB (where it had `2` `ContextWindowExceededError` crashes at `max_output_tokens=16384`).
  - **Run 2 (`starlette>=0.49.1,<1.0` fixed):** **v30 11/37** (239.6 s, `7.99 h` proj, `0` ctx
    crashes) · **v31 11/37** (268.3 s, `8.94 h` proj, `0` ctx crashes) · v25 **10/34** (253.1 s;
    disconnected before last 3 tasks; `0` ctx crashes). Full `logs/` & `traces/` under
    `research/colab_dev37_run2/results/dev37/`.
- **Noise floor:** at n=37 the harness cannot resolve less than ~4 tasks. Treat smaller deltas as
  undecided.
- Practical rule: don't spend a 3.5 h (`~7` quota h) GPU run on a prompt micro-tweak. Use Kaggle
  `4×L4` paired evals selectively when testing a clear mechanical change or verifying runtime margin
  against the 12 h wall.

## 6. Statistical model

Private score ≈ Binomial(60, p_true). sd = ±0.05 at p=0.17, ±0.06 at p=0.24. Therefore:

- One submission cannot separate 0.17 from 0.24 — **two or three draws per build** are needed.
- A p=0.20 build lands 0.26+ about 10 % of the time. With **~5–6 dependable slots** before the
  Nov 30 freeze there is a real chance of a top-3 public draw, and the private half is an
  independent draw.
- 0.40–0.50 is not supported by any evidence: the field's best is 0.24 after the metric fix, and
  every capability intervention tested (SFT, distillation, RFT) came back flat.

---

## 7. Development strategy

**Rule 0 — each submission is a draw; spend it on the highest expected true rate, or on a redraw of
the best build, never on an unmeasured hunch.**

### 7.1 Final week: disciplined single changes & guarded GPU validation
Multi-change bundles (`v22`, `v27`, `v30` — whose LB score is still pending) make single-draw LB
attribution hard. Going forward, every remaining submission must be **either** a redraw of the
best-known build (`v30` or `v25`) **or** a single, interpretable change. Because we still have
`23h 11m` of Kaggle GPU quota (`~11.5 h` `4×L4` wall before Nov 28, plus `30h` reset on Nov 28),
spend `4×L4` runs only when the hardened workbook pre-flight passes cleanly and a concrete
mechanism fix (such as eliminating Run 2's `read_file`/`edit_file` repeat loops) needs verification.

### 7.2 Slot plan (~4 dependable slots after `58892603` before Nov 30 freeze)
1. **Wait for `v25` redraw #2 (`58892603`) LB score:**
   - Already proves whether `v25` gets a stronger public draw; `58657759` (`0.18`) + `58383347` (`0.17`) remain safe as locked finals unless `58892603 >= 0.18`.
2. **At most one measured single-change improvement (`v32`)** if justified (validated first on Kaggle
   `4×L4` to verify both solve rate AND 12 h runtime margin — either `v25` + clean 6 tools / edit-fallback, or `v30` capped to `max_tool_calls: 28` + early exit so it cannot breach 12 h).
3. **Final redraw(s) of the best 12h-safe build** in the late window so we hold two strong independent draws.
4. **Stop submitting after ~Nov 30**: with a `20–27+ h` queue, later runs risk missing Dec 2.
5. Re-confirm `2/2` finals (`v25` + `v19` or updated top-2) after every score and before `2026-12-02`.

### 7.3 What is worth vs not worth a slot
- **Prompt / edit-fallback hygiene (`v32` candidate if `v30` isn't already optimal):** In Run 2 logs,
  `v30` still hit `8–10×` consecutive `edit_file` failures (`fastapi_14609`, `fastapi_14986`) and
  `read_file` pagination / backtick syntax loops (`fastapi_15280`, `httpx_3672`, `rich_3772`),
  while `rich_4079` tried its first edit on Call 41. Replacing failed `edit_file`/`read_file`
  calls immediately with `sed -n 'A,Bp'` + a short Python patch script targets those 4 recoverable
  misses. *(Do NOT force early `submit_patch` before edits stabilize — per `HARNESS_README.md`
  `§5.3`/`§10`, completing a turn with `patch_submitted=True` terminates the loop, and `§8.1`
  recovers unsubmitted edits automatically.)*
- **Skills** (`.py` via `run_skill_script`) stay out: high risk (`silent 0.00` caution in §7.2 of
  prior notes) with minimal remaining runway.

### 7.4 Defensive
Keep `v19` (`0.17`, Nov 15) as a fallback second final: earliest timestamp wins exact score ties.

---

## 8. Harness / infrastructure quick reference

**Submit** (the uploaded file must literally be named `submission.zip`; `tools/submit.sh` handles it):

```bash
python3 scripts/validate_submission.py submissions/<dir>
python3 scripts/make_submission.py --src submissions/<dir> --out dist/<name>.zip
bash tools/submit.sh dist/<name>.zip "<description>"      # needs operator approval first
kaggle competitions submissions gemma-4-developer-agent
```

**Local eval on Kaggle `4×L4`** (**WARNING: `L4×4` burns weekly GPU quota at `2×` wall clock** —
a 37-task variant takes **~3.4–3.6 h wall = ~6.8–7.2 quota hours**; live quota as of `2026-11-23
23:33 UTC` is **`23h 11m` (`~11.5 h` wall) remaining until `2026-11-28 00:00 UTC`**):

```bash
# 1. Re-generate hardened eval notebook if modified (runs preflight GPU/starlette/YAML checks before vLLM)
python3 tools/patch_eval_notebook.py
# 2. Bundle dataset & push kernel ONLY after operator approval + quota check
python3 -c "import json;json.dump(['<variant_1>'],open('eval_bundles/variants.json','w'))"
kaggle datasets version -p eval_bundles -m "run <variant_1>"
kaggle kernels push -p tools/eval_kernel                        # sudogrep/gemma4-eval-loop
bash tools/watch_eval.sh research/eval_run<N>                    # optional background watcher
kaggle kernels output sudogrep/gemma4-eval-loop -p research/eval_run<N> -o
```

`tools/patch_eval_notebook.py` patches `tools/gemma4-eval-loop.ipynb` and mirrors it to
`tools/eval_kernel/gemma4-eval-loop.ipynb` with: selectable `DEV_SET` (strict assert, no silent
fallback), ordered `variants.json`, pre-vLLM 1-second GPU/`starlette`/YAML/`!include` preflight,
per-variant resumable CSVs (`var_rows` isolated), NaN-safe error taxonomy, `MAX_WALL_HOURS=7.8`
outer+inner guard, and `try/finally` `server_instance.stop()` cleanup.

**Bench app** (`app/`, not scored): runs the same six tools and budgets against any local repo with
DeepSeek / Gemini / offline mock, sandboxed with `sandbox-exec` (no network, writes confined).
`python3 app/server.py` → prints a tokenised localhost URL. Useful for prompt iteration with zero
GPU and zero slots.

---

## 9. Daily operating procedure

1. `kaggle competitions submissions gemma-4-developer-agent` — a `PENDING` row blocks everything.
2. Record score + ref in `notes/experiments.md` the same day.
3. Decide: ≥ 0.18 → candidate final · 0.16–0.17 → keep only if the mechanism is better · < 0.16 →
   discard the idea, not the family.
4. One submission/day, and **only with operator approval**.
5. Keep two finals explicitly selected (if `< 2` selected, auto-selection picks from **best scoring**; manual selection locks tie-break timestamps and is required for the Small Model Bonus).

## 10. Final-selection checklist — **re-verified `2026-11-25 14:28 UTC`; re-verify at Dec 2**

- [x] On *My Submissions*, selected **v25 (ref `58657759`, 0.18)** and **v19 (ref `58383347`, 0.17)** explicitly (`2/2` live-verified `2026-11-25 14:28 UTC`).
- [x] Both show `COMPLETE` (`Succeeded`) with a public score.
- [x] Tie-break awareness: earliest timestamp only breaks exact score ties (`v19` Nov 15 beats later
      `0.17`s such as `v24` Nov 20; `v25` `0.18` leads on score).
- [ ] Re-validate both zips; unpacked < 3 GiB; only `.yaml .yml .md .txt .py .json .safetensors`.
- [ ] Update `PLAN.md` §1 and `notes/experiments.md` with the final refs.
- [ ] Save a leaderboard snapshot (CSV) into `reports/`.

---

## 11. Storage and cleanup

Footprint now **3.0 GB** (was 24 GB). On 2026-11-21 the 21 GB `data/snapshots|embeddings|graphs|
wheels` were deleted: only the Kaggle eval kernel consumes them and it mounts the competition data
itself. `data/` keeps `tasks.jsonl` (1.9 MB, needed by `tools/make_dev37.py` and
`scripts/inspect_tasks.py`) plus `essentials/`.

| Path | Size | Keep? | Rebuild |
|---|---|---|---|
| `data/` | 5.8 MB | keep (tasks.jsonl only) | `make data` if snapshots are ever needed (21 GB) |
| `demo/` | 2.0 GB | delete after the competition; keep `demo/*.py` + `demo/README.md` | `bash demo/run_all.sh` |
| `research/` | ~470 MB | keep `kernels/*/dump.md`; eval_run* can go once summarised | re-run the kernel |
| `submissions/` | 234 MB | keep the finals only | rebuild from `dist/` zips |
| `training/` | 202 MB | keep `smoke/` as evidence; drop adapter artefacts | re-run the kernel |
| `dist/` | 182 MB | keep the final zips | `scripts/make_submission.py` |
| `~/.gemma4-agent/` | ~300 KB | bench-app state; delete with the app | `python3 app/server.py` |

Post-competition order: (1) archive the two final zips + `notes/` + `research/kernels/*/dump.md`,
(2) `bash tools/cleanup.sh --apply`, (3) verify the archive opens, (4) leave the repo < 200 MB.

---

## 12. Open questions

- [x] **`v30` (`58798939`) result:** Hit **`Notebook Timeout`** (`KERNEL_RUN_TIMEOUT`); prompt pushed `29.46` calls/task vs `v25`'s `26.06` without early `submit_patch` exit, tipping `4×L4` 120-task wall time past 12 h.
- [ ] **`v25` redraw #2 (`58892603`) result:** Awaiting Public LB score (`2026-11-26`).
- [ ] Next step after `58892603`: spend `~7–14` of our remaining `23h 11m` Kaggle GPU quota (`~11.5 h` `4×L4` wall before Nov 28) on a `4×L4` paired timing + accuracy check (either `v25` + 6 clean tools / edit-fallback or `v30` with `max_tool_calls: 28` + early exit to ensure `< 10h` runtime margin), or keep submitting clean `v25` redraws?
- [x] `23:04 UTC` upload error (`58798776`) diagnosed as transient Kaggle `KERNEL_RUN_UNKNOWN_ERROR`
      (did not consume slot; CLI `tools/submit.sh` succeeded as `58798939`).
- [x] Re-read pinned threads `760471` (queue), `761004` (faulty GPU quarantined Nov 24), and `747519` before `2026-11-25 23:59 UTC`.
