# READY TO SHIP — final week (2026-11-26 → 2026-12-02)

Everything below is built, validated and packed. **Nothing is uploaded.** One press after
operator approval, by one owner only.

---

## 1. The two candidates, ready now

| # | Candidate | Bytes | What it is | Why this one |
|---|---|---|---|---|
| **A** | `dist/submission_v32_win.zip`<br>sha256 `a64de1b6…40ff1` | 6.8 KB | v25 (0.18) **plus only fail-safe rules**: 3 dead graph tools removed, `docs_src`+`docs/en/docs` dual search, one-strike `edit_file` fallback to a Python replace, `/tmp`-only scratch, `py_compile` + `git status` before submit | Same dynamics that scored 0.18 (T=0.2, think 4096, 40 calls, 8 min, 120 s cmd, edit-by-6, submit-by-20). Every added rule **removes wasted calls** rather than adding work — the opposite of v30, which died at 12 h |
| **B** | `dist/submission_v33_v25_redraw.zip`<br>sha256 `d739df5d…a12e` | 3.2 KB | byte-identical redraw of v25 (0.18) | Pure variance ticket. A second independent draw of the only build that has both completed and scored 0.18 |

Source dirs: `submissions/v32_win/`, `submissions/v25_early_edit/`.
Both pass `scripts/validate_submission.py`. Both unpack to 4 files, well under 3 GiB.

**Projected runtime** (from measured v25 behaviour: 26 calls/task, ~4.0 min/task):
120 tasks ≈ **8.0–9.5 h**, inside the 12 h cliff with margin. v30 added ~3.4 calls/task and hit
12 h; v32 adds **zero** calls and removes failure loops.

---

## 2. Strategy — win on max-of-two, not on one lucky draw

Score = best of the two **selected** finals on the private half (~62 tasks, disjoint from public).

- Two independent draws of the same build beat one by **E[max of 2] ≈ μ + 0.56σ ≈ +1.5–2 tasks**
  at σ ≈ 3 tasks. That is most of the 0.18 → 0.24 gap.
- So the plan is: **accumulate completed draws of the strongest build, then select the two highest
  public scores.** Every submission must complete — a timeout is 0.00 and burns a day.
- A is the upside candidate (it can only help or be neutral). B is the lottery ticket.

Target: 0.26–0.30 on a good private draw. Floor: 0.18.

---

## 3. Schedule (UTC) — the clock is the constraint

Queue is 8–9 h, scoring 2–2.5 h, worst observed 29 h. One pending blocks the slot.

| Slot | Action | Why this order |
|---|---|---|
| **Now** | v25 redraw #2 (`58892603`) pending since Nov 25 14:27. Wait, do not queue. | Slot is blocked anyway |
| Nov 26, when it lands | Record score. **Submit A (v32).** | A is the only real upgrade left; earlier = more time to react |
| Nov 27 | If A pending, wait. If scored: submit B (redraw). | Keeps a second draw in flight |
| Nov 28 | Redraw of whichever of A/B is higher. | Third draw |
| **Nov 29** | **Last submission.** Redraw of the best build. | A Nov 29 run scores by Dec 1 |
| Nov 30 | Freeze. No submissions. | 20–29 h tail risk against Dec 2 23:59 |
| Dec 1–2 | Select the two highest-scoring COMPLETE submissions as finals. | Ties break by submission date |

Rule: **never queue while a run is PENDING.** If a run is pending past 24 h, the next slot is lost —
so A goes first (highest information), B second.

---

## 4. One-command ship (after approval)

```bash
bash tools/ship.sh dist/submission_v32_win.zip "v32 = v25 + fail-safe hygiene (6 tools, T=0.2, think 4096)"
```

The script: re-validates the unpacked contents, checks the literal filename `submission.zip`,
refuses if a submission is PENDING, prints the sha256 and the exact description, asks for typed
`yes`, then submits. Nothing else to remember.

---

## 5. What changes if the pending redraw scores badly

Nothing about A. A is built on v25's *configuration*, not on the redraw's number. A redraw landing
0.15 tells us about draw variance, not about the config — the private half is a separate draw, and
the finals are chosen on the best of them. Ship A as planned.

Only abort A if the pending run **fails** (`ERROR` / timeout): that would mean the v25 family has a
runtime risk on hidden repos, and then the move is pure redraws of the last completed build.

---

## 6. Fallbacks, pre-built

- `dist/submission_v25_early_edit.zip` — exact 0.18 build, unchanged.
- `dist/submission_v24_v19_timeout120.zip` — 0.17, v19 + 120 s cap.
- `dist/submission_v19_0_22_3tweaks.zip` — 0.17, earliest, wins any tie at equal score.

---

## 7. Owner split (one presser)

- **CLI owner (this agent):** build → validate → pack → `tools/ship.sh` after approval.
- **Browser owner (other agent):** live-verify status, the 2/2 finals checkboxes, and any Kaggle-side
  error text before and after each press.
- Neither uploads without the operator's explicit go-ahead, and never both on the same day.
