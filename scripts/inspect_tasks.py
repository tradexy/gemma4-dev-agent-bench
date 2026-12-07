#!/usr/bin/env python3
"""Summarize data/tasks.jsonl (the 129 public dev tasks)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def find_tasks(root: Path) -> Path | None:
    top = root / "tasks.jsonl"
    if top.exists():
        return top
    for p in root.rglob("tasks.jsonl"):
        return p
    return None


def main() -> int:
    root = Path("data")
    tasks_path = find_tasks(root) if root.exists() else None
    if not tasks_path:
        print("data/tasks.jsonl not found. Run `make data` first.", file=sys.stderr)
        return 1

    rows = [json.loads(line) for line in tasks_path.read_text().splitlines() if line.strip()]
    print(f"tasks: {len(rows)}   ({tasks_path})")

    repos = Counter(r.get("repo", "?") for r in rows)
    print("\nper repo:")
    for repo, n in repos.most_common():
        print(f"  {repo:<28} {n}")

    has_hints = sum(1 for r in rows if r.get("hints_text"))
    print(f"\nwith hints_text: {has_hints}/{len(rows)}")

    def lines(patch: str) -> int:
        return patch.count("\n") if patch else 0

    avg_patch = sum(lines(r.get("patch", "")) for r in rows) / max(len(rows), 1)
    avg_test = sum(lines(r.get("test_patch", "")) for r in rows) / max(len(rows), 1)
    print(f"avg reference patch lines: {avg_patch:.1f}")
    print(f"avg test_patch lines:      {avg_test:.1f}")

    print("\nfirst 5 instance ids:")
    for r in rows[:5]:
        print(f"  {r.get('instance_id')}  {r.get('repo')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
