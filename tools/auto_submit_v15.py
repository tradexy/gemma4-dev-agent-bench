#!/usr/bin/env python3
"""Submit v15 (31B, 7-min cap) at the next UTC daily reset and log the result."""
from __future__ import annotations

import datetime as dt
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist/submission_v15_31b_7min.zip"
SUBMIT = ROOT / "tools/submit.sh"
LOG = ROOT / "notes/auto_submit_v15.log"
MESSAGE = "v15 31B 7-min cap (safe frontier test)"


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    line = f"{utcnow().strftime('%Y-%m-%d %H:%M:%S')}Z {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def next_reset(now: dt.datetime) -> dt.datetime:
    return dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(0, 0, 10), tzinfo=dt.timezone.utc)


def main() -> int:
    log(f"v15 auto-submit armed; target={TARGET.name}")
    if not TARGET.is_file():
        log("target missing; aborting")
        return 1
    wake = next_reset(utcnow())
    log(f"waiting for UTC daily reset at {wake.isoformat()}")
    while utcnow() < wake:
        time.sleep(300)

    for attempt in range(1, 4):
        cp = subprocess.run(["bash", str(SUBMIT), str(TARGET), MESSAGE], capture_output=True, text=True)
        out = (cp.stdout + cp.stderr).strip()
        log(f"submit attempt {attempt}: rc={cp.returncode} {out[-600:]}")
        if "Successfully submitted" in out:
            log("v15 SUBMITTED")
            return 0
        time.sleep(600)
    log("v15 submit failed; leaving it for a human")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
