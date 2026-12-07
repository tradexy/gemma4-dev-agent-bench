"""Run in a Kaggle Notebook attached to the Gemma 4 Developer Agent competition.

Prereqs in the notebook:
  - Accelerator: GPU L4x4 (4x L4, 96 GB)
  - Internet: OFF (competition rule for L4 sessions)
  - Add the competition dataset to the notebook (it mounts under /kaggle/input/...)

The Kaggle image provides the `swegemma` harness. This script locates the dataset,
points at your submission dir, and evaluates a shard of the public tasks.

Usage (paste as one notebook cell, or run as a script):
  SUBMISSION_DIR = "/kaggle/working/submission"   # unzip dist/submission.zip here
  TASK_IDS = ["fastapi_11194", "rich_3454"]        # or leave None for a shard

Notes:
  - Docker may be unavailable in Kaggle notebooks -> use --sandbox subprocess.
  - The model is served locally by the harness on 4x L4; nothing else should use the GPUs.
"""

from __future__ import annotations

import glob
import os
import subprocess
import sys

SUBMISSION_DIR = os.environ.get("SUBMISSION_DIR", "/kaggle/working/submission")
TASK_IDS = [t.strip() for t in os.environ.get("TASK_IDS", "").split(",") if t.strip()] or None
SHARD_INDEX = int(os.environ.get("SHARD_INDEX", "0"))
NUM_SHARDS = int(os.environ.get("NUM_SHARDS", "4"))
MAX_TOOL_CALLS = int(os.environ.get("MAX_TOOL_CALLS", "60"))
MAX_TIME_MINUTES = int(os.environ.get("MAX_TIME_MINUTES", "5"))
CONCURRENCY = int(os.environ.get("CONCURRENCY", "1"))
RESULTS_DIR = os.environ.get("RESULTS_DIR", "/kaggle/working/results/run")


def find_data_root() -> str:
    """Locate the competition dataset root (contains tasks.jsonl + snapshots/)."""
    candidates = []
    for pattern in ("/kaggle/input/**/tasks.jsonl", "/kaggle/working/**/tasks.jsonl"):
        candidates += glob.glob(pattern, recursive=True)
    if not candidates:
        sys.exit("tasks.jsonl not found. Attach the competition dataset to this notebook.")
    # Prefer a dir that also has snapshots/.
    for t in candidates:
        root = os.path.dirname(t)
        if os.path.isdir(os.path.join(root, "snapshots")):
            return root
    return os.path.dirname(candidates[0])


def main() -> None:
    data_root = find_data_root()
    print("data root:", data_root)
    print("submission:", SUBMISSION_DIR)

    cmd = [
        "swegemma", "eval",
        "--tasks", os.path.join(data_root, "tasks.jsonl"),
        "--snapshots-dir", os.path.join(data_root, "snapshots"),
        "--submission-dir", SUBMISSION_DIR,
        "--results-dir", RESULTS_DIR,
        "--sandbox", "subprocess",
        "--max-tool-calls", str(MAX_TOOL_CALLS),
        "--max-time-minutes", str(MAX_TIME_MINUTES),
        "--concurrency", str(CONCURRENCY),
        "--display", "auto",
    ]
    if TASK_IDS:
        cmd += ["--task-ids", *TASK_IDS]
    else:
        cmd += ["--shard-index", str(SHARD_INDEX), "--num-shards", str(NUM_SHARDS)]

    print("running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print("results in /kaggle/working/results/run (summary.json, patches/, test_outputs/, traces/)")


if __name__ == "__main__":
    main()
