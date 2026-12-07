#!/usr/bin/env python3
"""Build fixed dev-task lists for the eval notebook / local A/B runs.

Usage:
  python3 tools/build_dev_sets.py

Writes JSON files under eval_bundles/:
  dev20.json     - the fixed 20-task A/B set (current default, named dev_tasks.json)
  dev12_quick.json - 12-task quick set for quota-tight runs
  solvable_all.json - every public task minus the 27 known-broken fastapi ids
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "data/tasks.jsonl"
OUT = ROOT / "eval_bundles"

BROKEN_FASTAPI = {
    "fastapi_11355", "fastapi_12942", "fastapi_13713", "fastapi_13786", "fastapi_14099",
    "fastapi_14246", "fastapi_14262", "fastapi_14297", "fastapi_14303", "fastapi_14349",
    "fastapi_14356", "fastapi_14360", "fastapi_14361", "fastapi_14371", "fastapi_14430",
    "fastapi_14455", "fastapi_14459", "fastapi_14482", "fastapi_14485", "fastapi_14512",
    "fastapi_14583", "fastapi_14605", "fastapi_14791", "fastapi_14953", "fastapi_14962",
    "fastapi_14964", "fastapi_15023",
}

DEV20 = [
    "fastapi_14492", "fastapi_13537", "fastapi_15589", "fastapi_9753",
    "fastapi_5077", "fastapi_14873", "fastapi_9555", "fastapi_15785",
    "rich_3278", "rich_2943", "rich_3296", "rich_3472",
    "rich_3063", "rich_4076", "rich_2725", "rich_3777",
    "requests_6589", "requests_7205", "requests_7315", "httpx_3672",
]

DEV12 = [
    "fastapi_14492", "fastapi_13537", "fastapi_15589", "fastapi_9753",
    "rich_3278", "rich_2943", "rich_3296", "rich_3472",
    "rich_3063", "rich_4076",
    "requests_6589", "requests_7205",
]


def main() -> int:
    tasks = {}
    for line in TASKS.open():
        if not line.strip():
            continue
        r = json.loads(line)
        tasks[r["instance_id"]] = {"repo": r["repo"], "patch_len": len(r["patch"])}

    solvable = [i for i in tasks if i not in BROKEN_FASTAPI]

    OUT.mkdir(exist_ok=True)
    for name, ids in (("dev_tasks.json", DEV20), ("dev12_quick.json", DEV12), ("solvable_all.json", solvable)):
        payload = {
            "name": name.replace(".json", ""),
            "note": "fixed A/B sets; 27 known-broken fastapi tasks excluded",
            "task_ids": ids,
            "meta": {i: tasks[i] for i in ids if i in tasks},
        }
        (OUT / name).write_text(json.dumps(payload, indent=1))
        print(name, len(ids), "tasks")
    print("solvable_all:", len(solvable), "of", len(tasks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
