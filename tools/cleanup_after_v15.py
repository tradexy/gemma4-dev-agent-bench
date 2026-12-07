#!/usr/bin/env python3
"""After v15 is confirmed on Kaggle, stop our caffeinate processes so the Mac can sleep.

Only acts when the v15 submission entry is actually visible. If it never appears,
it leaves caffeinate running for a human to investigate.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "notes/cleanup_v15.log"
COMP = "gemma-4-developer-agent"
MARK = "v15 31B 7-min"
WAIT_MINUTES = 120


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def log(msg: str) -> None:
    line = f"{utcnow().strftime('%Y-%m-%d %H:%M:%S')}Z {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


def find_v15() -> str | None:
    cp = subprocess.run(["kaggle", "competitions", "submissions", "-c", COMP],
                        capture_output=True, text=True)
    for line in cp.stdout.splitlines():
        if MARK in line:
            return line.strip()
    return None


def our_caffeinates() -> list[int]:
    cp = subprocess.run(["ps", "-ax", "-o", "pid=,command="], capture_output=True, text=True)
    pids = []
    for line in cp.stdout.splitlines():
        line = line.strip()
        m = re.match(r"(\d+)\s+(.*)", line)
        if not m:
            continue
        pid, cmd = int(m.group(1)), m.group(2)
        if "caffeinate" in cmd and ("auto_submit_v15" in cmd or "watch_v15" in cmd):
            pids.append(pid)
    return pids


def main() -> int:
    log("cleanup armed: waiting for the v15 submission entry")
    deadline = utcnow() + dt.timedelta(minutes=WAIT_MINUTES)
    row = None
    while utcnow() < deadline:
        row = find_v15()
        if row:
            break
        time.sleep(60)

    if not row:
        log(f"v15 not seen within {WAIT_MINUTES} min; leaving caffeinate on")
        return 2

    log(f"CONFIRMED: {row}")
    # Let the auto-submit/watchdog finish their own exits.
    time.sleep(120)
    pids = our_caffeinates()
    log(f"stopping caffeinate pid(s): {pids}")
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except Exception as exc:
            log(f"kill {pid} failed: {exc}")
    log("caffeinate stopped; the Mac may sleep. Submission is on Kaggle.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
