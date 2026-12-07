#!/usr/bin/env python3
"""Build the fixed 37-task paired dev set used for every A/B from now on.

Why 37: a full 129-task local run needs ~11 h of 4xL4 wall clock (cap-bound at
6-8 min/task), which does not fit one Kaggle session. 37 tasks at ~7 min is
~4 h, and a paired comparison (same tasks, same seed) is far tighter than two
independent public-LB draws.

Stratified by repo to mirror the 129 public tasks (fastapi 52 %, rich 37 %,
requests 10 %, httpx 1 %), excluding the 27 known-broken fastapi ids.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

from build_dev_sets import BROKEN_FASTAPI

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "eval_bundles" / "dev37.json"
N = 37
SEED = 20261118
SHARES = {"fastapi": 0.52, "rich": 0.37, "requests": 0.10, "httpx": 0.01}


def main() -> int:
    rows = []
    for line in (ROOT / "data/tasks.jsonl").open():
        if line.strip():
            rows.append(json.loads(line))

    by_repo: dict[str, list[str]] = defaultdict(list)
    meta = {}
    for r in rows:
        repo = r["repo"].split("/")[-1]
        if r["instance_id"] in BROKEN_FASTAPI:
            continue
        by_repo[repo].append(r["instance_id"])
        meta[r["instance_id"]] = {"repo": r["repo"], "patch_len": len(r["patch"])}

    rng = random.Random(SEED)
    picked: list[str] = []
    # Largest-remainder apportionment so the quotas sum to exactly N.
    repos = [k for k in SHARES if by_repo.get(k)]
    raw = {k: N * SHARES[k] for k in repos}
    quotas = {k: max(1, int(raw[k])) for k in repos}
    while sum(quotas.values()) > N:
        quotas[max(quotas, key=lambda k: quotas[k] - raw[k])] -= 1
    for repo in sorted(repos, key=lambda k: -(raw[k] - int(raw[k]))):
        if sum(quotas.values()) >= N:
            break
        quotas[repo] += 1
    assert sum(quotas.values()) == N, quotas
    for repo, q in quotas.items():
        ids = sorted(by_repo[repo])
        rng.shuffle(ids)
        picked.extend(ids[:q])
    # Top up to N from the largest repo so the count is exact.
    short = N - len(picked)
    if short > 0:
        rest = sorted(set(by_repo["fastapi"]) - set(picked))
        rng.shuffle(rest)
        picked.extend(rest[:short])

    picked = sorted(picked)
    payload = {
        "name": "dev37",
        "note": "fixed paired dev set, stratified by repo, 27 broken fastapi ids excluded",
        "seed": SEED,
        "task_ids": picked,
        "meta": {i: meta[i] for i in picked},
    }
    OUT.write_text(json.dumps(payload, indent=1))
    counts = defaultdict(int)
    for i in picked:
        counts[i.split("_")[0]] += 1
    print(f"{OUT.name}: {len(picked)} tasks {dict(counts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
