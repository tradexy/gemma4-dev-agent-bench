#!/usr/bin/env python3
"""Print the last five submissions and whether any is PENDING. Exit 1 if PENDING or on error."""
import csv, subprocess, sys

try:
    out = subprocess.run(
        ["kaggle", "competitions", "submissions", "gemma-4-developer-agent", "--csv"],
        capture_output=True, text=True, timeout=60,
    )
except Exception as exc:  # noqa: BLE001
    print(f"slot check failed: {exc}")
    sys.exit(2)
if out.returncode != 0:
    print("slot check failed: " + (out.stderr or "")[:200])
    sys.exit(2)

rows = list(csv.DictReader(out.stdout.splitlines()))
if not rows:
    print("slot check failed: empty response")
    sys.exit(2)

pending = False
for r in rows[:5]:
    status = (r.get("status") or "").split(".")[-1]
    if status == "PENDING":
        pending = True
    print("    {ref}  {st:<9} {sc:<6} {d}".format(
        ref=r.get("ref", ""), st=status, sc=r.get("publicScore") or "-",
        d=(r.get("description") or "")[:52]))
sys.exit(1 if pending else 0)
