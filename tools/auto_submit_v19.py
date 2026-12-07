#!/usr/bin/env python3
"""Submit v19 once the pending v18 submission clears."""
from __future__ import annotations

import datetime as dt
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist/submission_v19_0_22_3tweaks.zip"
SUBMIT = ROOT / "tools/submit.sh"
LOG = ROOT / "notes/auto_submit_v19.log"
COMP = "gemma-4-developer-agent"
V18 = "58355551"
MESSAGE = "v19 public 0.22 setup: 9 tools, 40 calls/8min, issue pinned at end, fast exit"


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    line = f"{utcnow().strftime('%Y-%m-%d %H:%M:%S')}Z {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def status() -> str:
    cp = subprocess.run(["kaggle", "competitions", "submissions", "-c", COMP],
                        capture_output=True, text=True)
    for line in cp.stdout.splitlines():
        if V18 in line:
            return line
    return ""


def main() -> int:
    log("v19 auto-submit armed; waiting for v18 to clear")
    for _ in range(144):  # 24h at 10 min
        row = status()
        if row and "PENDING" not in row:
            log(f"v18 cleared: {row.strip()}")
            break
        time.sleep(600)
    else:
        log("v18 still pending after 24h; aborting")
        return 1

    for attempt in range(1, 4):
        cp = subprocess.run(["bash", str(SUBMIT), str(TARGET), MESSAGE],
                            capture_output=True, text=True)
        out = (cp.stdout + cp.stderr).strip()
        log(f"submit attempt {attempt}: rc={cp.returncode} {out[-800:]}")
        if "Successfully submitted" in out:
            log("v19 SUBMITTED")
            return 0
        if "pending submissions" in out:
            log("pending limit still active; retrying in 10 min")
        time.sleep(600)
    log("v19 submit failed; leaving it for a human")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
