#!/usr/bin/env python3
"""Guarded auto-submit for the Gemma 4 competition.

Waits for the anchor submission to finish, applies the approved rule:
  public score >= 0.22 -> submit v10 (main lane)
  otherwise            -> submit the E4B max scaffold ($10k hedge)
Then waits for the UTC daily reset if the anchor was submitted today, submits
once, and logs every step. Exits without submitting on an unrecognised error.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "notes/auto_submit.log"
ANCHOR_REF = "58156947"
THRESHOLD = 0.22
V10 = ROOT / "dist/submission_v10_31b_hardgate.zip"
E4B = ROOT / "dist/submission_e4b_max_scaffold.zip"
SUBMIT = ROOT / "tools/submit.sh"
COMP = "gemma-4-developer-agent"
MAX_WAIT_HOURS = 14


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    line = f"{utcnow().strftime('%Y-%m-%d %H:%M:%S')}Z {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def anchor_row():
    cp = run(["kaggle", "competitions", "submissions", "-c", COMP])
    for line in cp.stdout.splitlines():
        if ANCHOR_REF in line:
            parts = re.split(r"\s{2,}", line.strip())
            # ref | fileName | date | description | status | publicScore | privateScore
            return parts
    return None


def wait_for_anchor():
    deadline = utcnow() + dt.timedelta(hours=MAX_WAIT_HOURS)
    last = None
    while utcnow() < deadline:
        row = anchor_row()
        if row and len(row) >= 5:
            status = row[4]
            score = row[5] if len(row) > 5 else ""
            if (status, score) != last:
                log(f"anchor status={status} score={score or '-'}")
                last = (status, score)
            if "PENDING" not in status:
                return row
        time.sleep(600)
    log("timed out waiting for the anchor")
    return None


def next_midnight(now: dt.datetime) -> dt.datetime:
    tomorrow = now.date() + dt.timedelta(days=1)
    return dt.datetime.combine(tomorrow, dt.time(0, 0, 5), tzinfo=dt.timezone.utc)


def parse_score(text: str) -> float | None:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def main() -> int:
    dry = "--dry-run" in sys.argv
    log(f"auto-submit armed (dry_run={dry})")
    row = anchor_row()
    if dry:
        log(f"dry-run parsed row: {row}")
        return 0

    row = wait_for_anchor()
    if row is None:
        return 1

    status, score_text = row[4], (row[5] if len(row) > 5 else "")
    score = parse_score(score_text)
    submitted_date = row[2].split()[0] if len(row) > 2 else ""

    if "COMPLETE" in status and score is not None and score >= THRESHOLD:
        target, label = V10, f"v10 hard-gate (anchor {score:.2f} >= {THRESHOLD})"
    else:
        target, label = E4B, f"E4B max scaffold (anchor {status} score={score_text or '-'})"
    log(f"decision: {label} -> {target.name}")

    if not target.is_file():
        log(f"missing target {target}; aborting")
        return 1

    now = utcnow()
    if submitted_date and str(now.date()) == submitted_date:
        wake = next_midnight(now)
        log(f"daily slot used on {submitted_date}; waiting until {wake.isoformat()}")
        while utcnow() < wake:
            time.sleep(600)

    for attempt in range(1, 4):
        cp = run(["bash", str(SUBMIT), str(target), label])
        out = (cp.stdout + cp.stderr).strip()
        log(f"submit attempt {attempt}: rc={cp.returncode} {out[-800:]}")
        if "Successfully submitted" in out:
            log(f"SUBMITTED {target.name}")
            return 0
        time.sleep(600)

    log("all submit attempts failed; leaving it for a human")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
