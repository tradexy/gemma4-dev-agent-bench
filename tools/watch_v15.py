#!/usr/bin/env python3
"""Independently verify that v15 was submitted after the UTC reset.

The auto-submit script does the actual submission at 00:00:10Z. This watchdog
waits until 00:01Z, polls for the v15 entry, and only falls back to a manual
submission if the automatic one did not land. It never submits twice.
"""
from __future__ import annotations

import datetime as dt
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist/submission_v15_31b_7min.zip"
SUBMIT = ROOT / "tools/submit.sh"
AUTO_LOG = ROOT / "notes/auto_submit_v15.log"
LOG = ROOT / "notes/watch_v15.log"
COMP = "gemma-4-developer-agent"
MARK = "v15 31B 7-min"


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    line = f"{utcnow().strftime('%Y-%m-%d %H:%M:%S')}Z {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def find_v15() -> str | None:
    cp = subprocess.run(
        ["kaggle", "competitions", "submissions", "-c", COMP],
        capture_output=True, text=True,
    )
    for line in cp.stdout.splitlines():
        if MARK in line:
            return line.strip()
    return None


def auto_submitted() -> bool:
    try:
        return "v15 SUBMITTED" in AUTO_LOG.read_text()
    except OSError:
        return False


def manual_submit() -> bool:
    cp = subprocess.run(["bash", str(SUBMIT), str(TARGET), "v15 31B 7-min cap (watchdog fallback)"],
                        capture_output=True, text=True)
    out = (cp.stdout + cp.stderr).strip()
    log(f"manual submit rc={cp.returncode} {out[-600:]}")
    return "Successfully submitted" in out


def main() -> int:
    now = utcnow()
    wake = (now + dt.timedelta(days=1)).replace(hour=0, minute=1, second=0, microsecond=0) \
        if now.hour >= 0 else now
    # If it is already past 00:01 UTC, start immediately.
    if now.hour == 0 and now.minute >= 1:
        wake = now
    log(f"v15 watchdog armed; wake={wake.isoformat()}")

    while utcnow() < wake:
        time.sleep(30)

    # Give the auto-submit 30 minutes to land (it retries at +10 and +20 min).
    for i in range(1, 31):
        row = find_v15()
        if row:
            log(f"FOUND: {row}")
            return 0
        if i in (1, 10, 20, 25, 30):
            log(f"check {i}: not yet (auto_submitted={auto_submitted()})")
        if i == 25 and not auto_submitted():
            log("auto-submit has not confirmed; attempting fallback")
            if manual_submit():
                time.sleep(30)
                row = find_v15()
                if row:
                    log(f"FOUND after fallback: {row}")
                    return 0
        time.sleep(60)

    log("v15 NOT found after 30 minutes; needs a human")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
