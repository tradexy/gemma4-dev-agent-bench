# Competition Rules & Harness Contract — Google Gemma 4 Developer Agent

Consolidated reference from the live Kaggle Competition Rules (`/rules`), live Overview (`/overview`), [HARNESS_README.md](data/essentials/HARNESS_README.md), [scripts/validate_submission.py](scripts/validate_submission.py), [tools/submit.sh](tools/submit.sh), and staff forum clarifications (double-checked `2026-11-23`).

---

## 1. Deadlines, Queue Limits & Selection (All Times UTC)

| Milestone | Deadline / Limit | Notes |
|---|---|---|
| **Entry & Team Merger Deadline** | **`2026-11-25 23:59 UTC`** | Must accept rules and complete any team merger before cutoff. Combined prior submissions of merged teams cannot exceed `1/day × competition days elapsed` as of Nov 25 (`Rules §2.1.b`). |
| **Notebook Publish Cutoff (`kernelsPublishingDisabledDeadline`)** | `2026-11-25 23:59 UTC` | Public notebook publishing freezes (`discussion/759388` has no staff reply on private versions after Nov 25 — keep 2 strong finals selected before Nov 25). |
| **Practical Submission Buffer** *(Operational)* | **`~2026-11-30`** (or early `12-01`) | Live queues are **`~20–27+ hours`** (`discussion/760471`, `761278`) with `max 1 pending`, so a slot sent near Dec 2 may miss scoring before cutoff. |
| **Final Submission Deadline** | **`2026-12-02 23:59 UTC`** | Final cutoff for scoring runs. |
| **Research Paper Track** *(Closed)* | `2026-11-12 23:59 UTC` | `$35,000` track closed; not entered. |
| **Submission Rate & Pending Limit** | **1 / day**, **max 1 pending** | Resets `00:00 UTC`. A running/pending submission blocks new submissions (`discussion/747519`); a failed upload (`400` / immediate `Kaggle Error`) does not consume the daily slot. |
| **Final Submissions & Tie-Breaker** | **2 selected finals** | Live `/submissions` banner states if `< 2` are selected, Kaggle auto-selects from your **best scoring** submissions (`Rules §2.2.b` allows up to 2). Always select manually to control tie-breakers (**earliest submission timestamp wins**, `discussion/760126`) and Small Model Bonus eligibility. |

---

## 2. Official Technical, Metric & Harness Rules (`HARNESS_README.md` & `/overview`)

### 2.1 Archive, Filename, Declarative Contract & Skills
- **Literal Upload Filename:** Uploaded file must literally be named **`submission.zip`** (`HTTP 400 FAILED_PRECONDITION` otherwise). Always upload via [tools/submit.sh](tools/submit.sh) or rename before upload.
- **Size & Structural Ceilings (`SubmissionLimits`, §2.4):**
  - Unpacked size **`< 3 GiB`** (`3,221,225,472` bytes, including all `adapters/`).
  - Ceilings: `10,000` files total, `1,000` YAML files, `50 MiB` per YAML / cumulative `!include` expansion, `1,000,000` instruction chars per agent (`10,000,000` total), `500` total agents, `50` nesting depth, `500` `LoopAgent` iterations.
- **Declarative-Only Security Model (§2.1–§2.2):**
  - Exactly **one** root config at archive root (`agent.yaml`, `agent.yml`, `root_agent.yaml`, or `root_agent.yml`).
  - Arbitrary Python entrypoints (`importlib`) are never executed. Only predefined tools (`run_command`, `read_file`, `edit_file`, `write_file`, `get_status`, `submit_patch`, `get_code_neighbors`, `search_similar_code`, `get_code_subgraph`), `agent_tool` / `sub_agents`, and ADK `skills/` are permitted.
  - Allowed file extensions only: `.yaml`, `.yml`, `.md`, `.txt`, `.py` (**only** as ADK skill scripts), `.json` (`adapter_config.json`), `.safetensors` (`adapter_model.safetensors`). Pickle weights (`.bin`, `.pt`, `.pth`) are rejected.
  - All `!include` directives (max depth `10`) and symlinks must resolve strictly inside submission root (`PathTraversalError`).
- **Skills Constraints (§2.4 & `validate_submission.py`):** Up to **`1,000` skills**, **`50 MiB`** max per skill directory, each directory under `skills/<name>/` must contain `SKILL.md` with YAML frontmatter declaring `name:`; `.py` files are permitted only as skill scripts.

### 2.2 Single Base Model, Generation Schema & LoRA Adapters
- **Single Base Model Rule (§3.2):** Every agent and sub-agent in a submission must declare the **exact same** permitted base model (`ALLOWED_MODEL_NAMES`):
  - `gemma-4-31b-it-qat-w4a16-ct`
  - `gemma-4-12b-it-qat-w4a16-ct`
  - `gemma-4-e4b-it-qat-w4a16-ct`
  - `gemma-4-e2b-it-qat-w4a16-ct`
- **Generation Schema Bounds (§2.4):** Bounded by 4x L4 vLLM `max_model_len=32768`. Official schema allows `max_output_tokens` `1..32,768` (default `16,384`) and `thinking_budget` `0..32,768` (default `4,096`). ADK compaction runs with `compaction_interval=15`, `overlap_size=2`, `token_threshold=14,336`, `event_retention_size=5` (§7.2).
- **PEFT LoRA Adapters (§3.4):** Multiple adapters permitted under `adapters/<adapter_name>/` (`adapter_config.json` + `adapter_model.safetensors`). Adapter directory names must match regex **`[A-Za-z0-9][A-Za-z0-9._-]*`**, with **`max_lora_rank <= 128`**.

### 2.3 Budgets (`eval_config.yaml`), Offline Isolation & Hardware Rules
- **`eval_config.yaml` Official Harness Defaults (§6.1, §7.1):**
  - `evaluation.max_time_minutes`: default **`60.0`** min (`1` min in sample submission). Container setup is excluded from this timer (`start_agent_session()` starts after setup).
  - `evaluation.max_tool_calls`: default **`100`** in `scripts/inference.py` / `None` in CLI (`10` in sample submission).
  - `evaluation.max_turns`: default **`500`** (`50` in sample submission).
  - `evaluation.timeout_seconds`: default **`300` s** per `run_command`, dynamically clipped to remaining session time: **`min(command_timeout_seconds, max(5, int(remaining_time_seconds)))`**. Phase 2 verification `pytest` timeout is fixed at `300` s (`scripts/metric.py`).
  - *(Note: `get_status` and `submit_patch` cost `0` tool calls; calling `submit_patch` terminates the agent loop at the end of that turn; unsubmitted working-tree edits are still recovered via git diff if time/tool budget runs out.)*
- **12-Hour Global Wall-Clock Cliff:** Evaluates ~120 hidden tasks (~58 public LB, ~62 private LB). Exceeding 12 hours fails the **entire** submission with `0` score and no partial credit.
- **Offline at Inference & Grading (`network_mode="none"`, §4.1, §5.2):** Both Container A (agent) and Container B (verification) run air-gapped with `4 GiB` RAM and `2 vCPUs` (OOM = exit `137` / `SIGKILL`) — **no internet, no PyPI, and no external LLM/API calls** during inference or grading.
- **Kaggle `4× NVIDIA L4` (`96 GB` VRAM) Notebook Rules (`Overview -> Accelerators`, verified `2026-11-23`):**
  - `L4x4` notebooks **consume Kaggle GPU quota at `2×` the rate** of `T4x2` / `P100` machines (Kaggle reserves the right to raise this rate).
  - Internet **must be disabled** on all L4 sessions, and L4s may be used **strictly** for notebooks attached to this competition (circumvention risks team/account bans).

### 2.4 Grading Metric & Test/Config Anti-Tampering (§4.2, §8.1–§8.2)
- **Metric Definition (§8.2):** A task is marked **`resolved = True`** (`score = 1.0`) **if and only if**:
  1. Phase 2 `pytest` exits with `exit_code == 0`, **and**
  2. `_validate_junit_xml` confirms the JUnit XML report exists with `passed_tests > 0`, `failures == 0`, `errors == 0`, and every required test node (`FAIL_TO_PASS`, `PASS_TO_PASS`, or test functions extracted from `test_patch`) passed without being skipped.
  - Competition score = `resolved / total_tasks` in `[0.0, 1.0]`. Empty diff always scores `0`.
- **Test/Config Anti-Tampering (§8.1–§8.2, §4.2):**
  - `strip_protected_files_from_patch` and `_is_protected_test_or_config_path` strip any diff hunks touching protected test files (`test_*.py`, `*_test.py`, or `.py` under `tests/`, `test/`, `testing/`) or runner configs (`conftest.py`, `pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`, `.pytest.ini`, `sitecustomize.py`, `usercustomize.py`, `_swegemma_stubs.py`, `*.pth`) and forcefully reset them to `eval_baseline` (`HEAD`) before `task.test_patch` runs.
  - In addition, the harness writes its own `/workspace/pytest.ini` and `/workspace/conftest.py` before the `baseline` commit (§4.2), so modifying or deleting them also pollutes `git diff HEAD`. Fix repository source files only; put scratch scripts in `/tmp` or remove them before `submit_patch()`.

---

## 3. Operational Heuristics & Observed Gotchas (Not Official Rules)

- **Context Safety Ceiling (`max_output_tokens <= 8192`):** *Operational rule from ATIF forensics, NOT a harness schema limit.* Official schema permits `1..32,768` (default `16,384`; §10 even suggests `16,384` + `thinking_budget: 4096`). However, under `vLLM` `max_model_len=32768` and ADK `token_threshold=14,336`, `16,384` leaves only `16,384` input tokens and caused fatal `ContextWindowExceededError` crashes at `16,385` tokens on `v27`. Keeping `max_output_tokens <= 8192` eliminated all context crashes (`0/74`) in Colab Run 2 (`v30`/`v31`).
- **Skill Naming Caution:** Not enforced in `HARNESS_README.md`, but [PLAN.md](PLAN.md) (`§7.2`) flags an observed/community risk of silent `0.00` unless skill names are lowercase `kebab-case`. Use lowercase `kebab-case` if ever shipping `skills/`.

---

## 4. Prizes, External Data & Legal Compliance (`/rules` & `/overview`)

* **Main Track (`$65,000`):** 1st `$37,000`, 2nd `$18,000`, 3rd `$10,000` (private LB resolution rate).
* **Small Model Bonus (`$10,000`):** Highest private LB using `gemma-4-e2b-it-qat-w4a16-ct` or `gemma-4-e4b-it-qat-w4a16-ct` **and** manually selected as **1 of your 2 Final Submissions** (`discussion/751104`).
* **External Data, Tools & LLMs (`Rules §2.6`):** Permitted only if publicly available at no cost to all participants or meeting the Sponsor's Reasonableness Standard (minimal cost, no geographic or access barriers). *(Inapplicable inside inference sandboxes, which are offline.)*
* **Winner License & Reproducibility (`Rules §1.6, §2.5, §2.8`):** Winners must grant an Open Source Initiative-approved license permitting commercial use (**Apache 2.0**) covering the winning submission and source code, and deliver complete training code, inference code, environment specs, and reproduction instructions.
* **Foundational Integrity Rules:** One Kaggle account per person; max 5 members per team; no private code/data sharing outside teams (public sharing must be on Kaggle competition forums/notebooks under a commercial-friendly OSI license); no hand-labeling or human prediction of test tasks.

---

## 5. Account Compliance Status (`sudo grep`, Live-Verified `2026-11-23 23:13 UTC`)

- [x] Competition rules accepted (`/rules`, 9 days remaining).
- [x] **`2/2` Final Submissions live-verified selected** (`selectedSubmissionIds: [58383347, 58657759]` on *My Submissions*): **`v25`** (`58657759`, `0.18`, `2026-11-21`) and **`v19`** (`58383347`, `0.17`, `2026-11-15` early tie-break). *(Active run in queue: `v30_v27_ctx8k_hygiene`, ID `58798939`, `Notebook Running`.)*
- [x] Candidates validated against schema rules before packaging/upload via `tools/submit.sh`.
- [x] No prohibited external private dependencies; reproducible YAML configs stored under `submissions/`.
