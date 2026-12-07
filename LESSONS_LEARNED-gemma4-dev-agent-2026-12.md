# Lessons learned — Google Gemma 4 Developer Agent Competition

Written after finalization (**2026-12-07 11:25 UTC**) by **GA2** (Gemini/Antigravity) auditing the finalized Kaggle Private Leaderboard (`7,142` teams), all `21` submissions (`Public` vs `Private`), and post-close winner/top-20 writeups.

---

## 1. What actually happened

| fact | value |
|---|---|
| **Final private rank** | **#985 / 7,142** (`+1,087` vs Public `#2072–2105`, outside medals; `#527` Bronze) |
| **Final private score** | **0.17** (`v25`, ref `58657759`, submitted Nov 21) |
| **Best public score** | **0.18** (`v25`, ref `58657759`) |
| **Our submissions** | **21** total (`17` scored, `3` `Notebook Timeout`, `1` `Kaggle Error`) |
| **#1 Private (finalized)** | **0.34** (`Yurnero`, 30 entries — controversial pytest/verification exploit, unpenalized by hosts) |
| **#2–#3 Private (clean top)** | **0.22** (`zegggg`, `Frank G.`) |
| **#10 Private** | **0.20** |
| **#100 Private (Silver)** | **0.18** — **only 1 task (`0.01`) above our `0.17`** |

### Full Public vs Private Trajectory (All 21 Submissions Audited)

| date | build | notes | public | private | selected? |
|---|---|---|---|---|---|
| Nov 7 | `baseline sample v1` | starter kit | 0.10 | 0.15 | |
| Nov 9 | `v1 anchor` | 31B public-0.24 config (28 calls / 8 min) | 0.12 | 0.12 | |
| Nov 10 | `E4B max scaffold` | Small Model track probe (`58180540`) | 0.05 | 0.03 | |
| Nov 11 | `v15` | 31B, 7-min cap (`58217850`) | 0.12 | 0.15 | |
| Nov 12 | `v14 generic 31B` | Mobius prompt + analyzer, 50 calls / 6 min | 0.15 | 0.10 | |
| Nov 13 | `v16 generic 31B` | + `thinking_budget: 2048` | 0.12 | 0.12 | |
| Nov 14 | `v18` | 31B, 7-min cap (`58355551`) | timeout | — | |
| Nov 15 | **`v19`** (`58383347`) | public 0.22 setup: 9 tools, 40 calls / 8 min | **0.17** | **0.15** | **Pick #2** |
| Nov 16 | `v20 A1 + Scott LoRA` | public 6-min + LoRA (`58431841`) | 0.13 | 0.13 | |
| Nov 17 | `v21` | `v19` at 6 min / 32 calls (`58479027`) | 0.15 | 0.12 | |
| Nov 19 | `v23` | byte-exact public 0.24 bundle (`58546007`) | 0.15 | 0.12 | |
| Nov 20 | `v24` | `v19` + `120s` command cap (`58600617`) | **0.17** | **0.17** | |
| Nov 21 | **`v25`** (`58657759`) | `v24` + edit-by-6 + submit-by-20 | **0.18** | **0.17** | **Pick #1** |
| Nov 22 | `v27_clean6_hygiene` | 6 tools, `T=0.4`, `think=3072`, `out=16384`, `90s` cmd | 0.13 | **0.18** | *(unselected)* |
| Nov 23 | `v30` (web `58798776`) | transient `KERNEL_RUN_UNKNOWN_ERROR` | error | — | |
| Nov 23 | `v30_v27_ctx8k_hygiene` | `v27` + `out=8192` + `submit_patch` last (`58798939`) | timeout | — | |
| Nov 25 | `v25 redraw #2` (`58892603`) | byte-identical to `v25` | 0.17 | 0.15 | |
| Nov 27 | `v32` (`58998501`) | `v25` + 6 tools + `py_compile`/1-strike | 0.12 | 0.13 | |
| Nov 29 | `v25 redraw #3` (`59108914`) | byte-identical to `v25` | 0.15 | 0.13 | |
| Nov 30 | `v25 redraw #4` (`59175909`) | byte-identical to `v25` | timeout | — | |
| Dec 1 | `v25 redraw #5` | *Succeeded (after deadline)* | 0.15 | 0.15 | |

**Key numerical reality check:**
1. **Why 984 teams beat `#985` is mostly quantization + tie-breaks + 1 task:** With ~62 private tasks, 1 task = `~0.016`. Almost the entire top 1,000 sits between **`0.17` and `0.22`** (only **~3 tasks** separate `#985` at `0.17` from clean `#2` at `0.22`, and **1 single task** separates `#985` from `#100` Silver at `0.18`).
2. **Unselected `v27_clean6_hygiene` (`0.18` Private / `0.13` Public) actually matched Silver (`#100`) on Private**, whereas `v25` (`0.18` Public) landed `0.17` Private and its 4 redraws scored `0.15, 0.13, timeout, 0.15`. We never picked `v27` because we selected finals strictly on Public LB (`0.13` looked bad, even though `v27` beat `v25` `9/37` vs `8/37` locally!).

---

## 2. Where and why we failed (answered directly)

### 1. Not understanding the true ceiling & misreading Public LB noise as signal
- On `~58` public tasks, one submission has `±0.05–0.08` (`±3–4` tasks) binomial noise.
- Clean top teams (**#13 `Korokke3`** at `0.20` Private, **#2 `zegggg`** at `0.22` Private) realized early that **unmodified `v19`/public-baseline 31B sits at `~0.18` true rate**, ran **multiple identical or near-identical draws early** (`Korokke3`: `0.18, 0.18, 0.20, 0.17`), and **killed ablations fast**.
- We burned **11+ of our 21 daily slots** on unproven prompt/budget variations (`v14`, `v16`, `v18`, `v20`, `v21`, `v23`, `v30`, `v32`) whose real delta was 0 or negative, instead of locking a clean `0.17–0.18` early (for tie-break priority!) and accumulating clean draws or testing genuinely different architectures.

### 2. Rule interpretation: `#1` (`0.34`) vs clean field (`0.22`)
- **Yes — `#1` (`Yurnero`, `0.34`) interpreted the rules / harness boundary far more aggressively:** they published `[1st place solution] On the Robustness and Integrity of SWE Benchmarks`, which exploited/spoofed test-pass reporting rather than genuinely fixing repository bugs, triggering formal review requests (`764490`, `764437`) that Kaggle never penalized.
- Staying strictly inside the rules (`HARNESS_README.md` §8.2, never touching `tests/`/`pytest.ini`/`conftest.py`) was **ethically and prize-compliance right** — we should not copy rule-gaming — **but** it explains why `#1` sat at `0.34` while every clean team topped out at `0.22`.

### 3. Too conservative on *real* changes, too reckless on *untested* late submissions
- **Wasted Colab Pro & late `dev37` discipline:** For the first 9 days (`Nov 7–16`) we used tiny uninformative sets (`dev20`, `hard17`, `failure6`), then burned our entire monthly Colab Pro allowance on two `dev37` runs testing minor tweaks (`T=0.4`, `T=1.0`, `think=2048/3072`) inside the same `include_thoughts: true` single-agent loop.
- **Shipped unverified / risky bundles to the LB:** `v30` was never timed on Kaggle `4×L4` before submitting -> hit `Notebook Timeout` and burned a crucial late slot (`Nov 23–25`). `v32` was shipped on Nov 27 *before* its `dev37` run finished -> scored `0.12` (confirmed `8/37` vs `12/37` regression afterward).
- **Meanwhile, clean `#19 Chandru` (`0.20` Private)** used **`5 min / 40 calls / 60 turns / 120s`, `thinking=2048`, `top_k=64`** — a tighter 5-min cap with zero 12h timeout risk. We ruled out `<8 min` too early after single bad draws on `v15`/`v21` (`v15` actually scored `0.15` Private, tying `v19`).

### 4. Missed the Small Model Bonus (`$10,000`) & tie-break timing
- Because `0.17`–`0.20` had hundreds of tied teams (`7,142` total), **submission date was a massive tie-breaker** (`#100` at `0.18` vs `#527` Bronze vs `#985` at `0.17`). Getting to `0.18+` in Week 1 instead of Week 3 was worth hundreds of ranks.
- With the main 31B track saturated around `0.18–0.22`, we only ran **one** quick un-tuned E4B (`58180540` = `0.05 Public / 0.03 Private`) on Nov 10 and gave up on the **$10,000 Small Model Bonus** (`751104`) instead of dedicating a real fine-tuning/prompting lane to E4B/E2B.

### 5. Process & multi-agent friction
- Two agents duplicating/reversing plans (`v30` vs `v25`, `v32_win` vs `v32_v25_nothought_clean6`), missed slots (`Nov 28` approval/wait deadlock), and slow reaction to `30–36h` end-of-competition queues (`v25 redraw #5` finished after deadline).

---

## 3. What worked — keep doing these

| decision | evidence |
|---|---|
| **Two independent-lineage finals (`v25` + `v19`)** | Protected our `0.17` floor (`v25` Public `0.18` / Private `0.17`) while `v25` redraws #2–#5 rolled `0.15 / 0.13 / timeout / 0.15`. |
| **Killing dead lanes on real evidence** | Dropped LoRA SFT (`v20 = 0.13 / 0.13`), `v33_coder_reviewer` (`eval_run8`: `2/12`, `12.6h` proj), and `v35_nothought` (`eval_run10`: `9/37`, `11` timeouts) once `dev37`/`dev12` proved they didn't clear the bar. |
| **Hardening the eval notebook (`safe_12h` + preflight)** | Caught `starlette==1.0.0`, `max_output_tokens=16384` context crashes, and `12h` wall-time risks before wasting more LB slots. |
| **Written `RULES.md`, `PLAN.md`, `notes/experiments.md`** | Preserved exact hashes, submission IDs, and failure forensics across agent restarts. |

---

## 4. Playbook for the next competition

1. **Week 1 = Leaderboard Physics & Tie-Break Lock:**
   - Measure run-to-run variance on the **strongest public baseline immediately** (2–3 clean draws in Week 1 to lock an early tie-break timestamp) instead of spending Week 1 on micro-tweaks.
   - Check prize tracks early (e.g., Small Model Bonus): if the main track is variance-compressed among 7,000 teams, evaluate whether a secondary track has much higher EV.
2. **Never burn paid external GPU (`Colab Pro`) on minor tweaks:**
   - Use free competition-attached GPU (`4×L4`) for `n >= 37` paired regression gates **before** submitting any new prompt/architecture to the LB, and reserve paid compute for real training/model swings only.
3. **Require `safe_12h` (or runtime margin) BEFORE every LB submission:**
   - Never ship a config whose projected full-eval wall time exceeds ~85% of the hard grading cliff (`<= 10.5h` for a 12h cap).
4. **One hypothesis per slot, pre-approved conditional queue, and single submit owner:**
   - Pre-approve fallback actions (*"if gate >= +4 tasks, ship X; else ship redraw Y"*) so approval round-trips never burn a daily slot.
5. **Know when Public LB cannot rank two close builds:**
   - At `n ~ 58–62`, a single draw has `±0.05` noise — don't discard a locally stronger build (`v27`: `9/37` local, `0.18` Private!) purely from one low `0.13` Public draw.
