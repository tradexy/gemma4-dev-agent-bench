# Gemma 4 Developer Agent — Competition Showcase & Local Bench

**Live Web Demo:** https://gemma4.lumislist.com

An interactive, sandboxed workbench showcasing clean top-performing autonomous SWE-agent engines from Kaggle & Google DeepMind's **[The Gemma 4 Developer Agent Competition](https://www.kaggle.com/competitions/gemma-4-developer-agent)**, alongside our team's participation archive and engineering post-mortem.

---

## Competition Highlights (`sudo grep`)

| Metric | Result |
|---|---|
| **Final Private Leaderboard** | **#985 / 7,142** (**Top 14%**, **`+1,087` rank climb** vs. Public LB) |
| **Selected Finalists** | **`v25`** (`0.18` Public / `0.17` Private) + **`v19`** (`0.17` Public / `0.15` Private) |
| **Best Private Score (Unselected)** | **`0.18` Private** (`v27_clean6_hygiene` — matched Silver `#100`'s score, 1 task above `#985`) |
| **Clean Top Private Field** | **`0.20–0.22`** (`#2–#3` at `0.22`, `#10–#43` at `0.20` — ~3 tasks above our selected finalist) |
| **Graded Model & Hardware** | `gemma-4-31b-it-qat-w4a16-ct` (W4A16 INT4 on 4× NVIDIA L4, vLLM, 32k context, 12h cap) |

Read the full, candid post-mortem of all 21 submissions (Public vs. Private scores, variance analysis, and reusable playbook) in [LESSONS_LEARNED-gemma4-dev-agent-2026-12.md](LESSONS_LEARNED-gemma4-dev-agent-2026-12.md).

---

## Interactive Showcase App (`app/`)

The workbench lets you test competition-proven **clean top engines** on practical Python engineering tasks or your own local repositories — safely isolated in a throw-away scratch copy with zero third-party Python dependencies.

### Featured Engines
1. **Clean Top Baseline (`#2 / #13` style, `0.20–0.22` Private):** Single-agent 6-tool loop (`T=0.2`, 40 calls / 8 min, `120s` cmd cap).
2. **Budget-Aware Engineer (`#19 Chandru` style, `0.20` Private):** Strict 5-minute workflow (locate → `/tmp` repro → minimal fix → max 2 repairs → `submit_patch`).
3. **Our Best Finalist (`v25`, `0.18` Public / `0.17` Private):** Early-edit (`Call <= 6`) and submit-by-20 pacing.
4. **Our Top Private (`v27_clean6_hygiene`, `0.18` Private):** Lean 6-tool config with `90s` command cap and `/tmp` anti-pollution hygiene.

### Bundled Practical Use Cases (One-Click in UI)
- **Bug Fix & Regression Repair** (`app/examples/bugfix_calc/`) — diagnose and fix checkout math bugs.
- **API Payload & Edge-Case Guard** (`app/examples/api_validator/`) — add strict type/range validation and email normalization.
- **Data Pipeline Crash Prevention** (`app/examples/log_parser/`) — prevent `ZeroDivisionError` / `ValueError` on malformed telemetry logs.
- **Custom Local Repository** — point the runner at any local project directory (copied to a scratch workspace; originals are never modified).

---

## Quickstart (Zero Pip Installs)

```bash
python3 app/server.py
```

1. **Try immediately with no API key:** Select **Offline Demo (No API key)** and click **Run Bug-Fix Demo Now** to watch the real 6-tool loop, macOS `sandbox-exec` isolation, live unified diff viewer, and `pytest` verification.
2. **Run with real Local Gemma 4 (free, private):**
   - **Ollama:** `ollama pull gemma4:e4b` → choose **Local Gemma 4**, set Base URL `http://127.0.0.1:11434/v1` and model `gemma4:e4b`.
   - **vLLM:** Serve `gemma-4-31b-it-qat-w4a16-ct` on `http://127.0.0.1:8000/v1` → choose **Local Gemma 4**.
3. **Or use your own Cloud API key:** Click **API Keys** in the top bar to store a Google Gemini, DeepSeek, or OpenAI key locally in `~/.gemma4-agent/providers.json` (`chmod 0600`). **No API keys are included in this repository**, and keys are never echoed back to the browser or passed into agent subprocesses.

---

## Repository Structure

```text
.
├── app/                                      # Zero-dependency web UI & sandboxed SWE-agent runner
│   ├── server.py                             # HTTP + SSE server, 6-tool runtime, engine presets
│   ├── static/index.html                     # Modern single-page UI (accessible tabs, dialogs, diff viewer)
│   └── examples/                             # 3 ready-to-run Python use-case repos with pytest suites
├── submissions/                              # Finalist & key competition YAML configs (v19, v25, v27)
├── notes/experiments.md                      # Full chronological experiment log
├── LESSONS_LEARNED-gemma4-dev-agent-2026-12.md  # Finalized Public vs. Private post-mortem
├── PLAN.md & RULES.md                        # Competition rules & strategy archive
├── scripts/                                  # Submission validator & packager
└── tools/                                    # Hardened 4xL4 Kaggle eval notebook & submit helpers
```
