#!/usr/bin/env python3
"""Build an SFT dataset from the 129 public tasks.

For each task we produce a chat example:
  system: SWE patch-writing instructions
  user:   repo + issue + hints + contents of the files touched by the gold patch
  assistant: the gold unified diff

The file contents come from data/snapshots/<instance_id>.tgz at base_commit, so the
model sees realistic pre-patch context (closer to what the agent sees after read_file).

Output: train/sft.jsonl (one JSON object per line, `messages` format).
"""
from __future__ import annotations

import argparse
import json
import re
import tarfile
from pathlib import Path

SYSTEM = (
    "You are an expert software engineer. You are given a repository, an issue, and the "
    "current contents of the relevant files. Produce a minimal unified git diff patch that "
    "resolves the issue. Match the project's existing conventions and exact error messages. "
    "Output ONLY the patch."
)

MAX_FILE_CHARS = 6000
MAX_TOTAL_FILE_CHARS = 24000


def patch_paths(patch: str) -> list[str]:
    paths: list[str] = []
    for line in patch.splitlines():
        m = re.match(r"^\+\+\+ b/(.+)$", line)
        if m and m.group(1) != "/dev/null":
            p = m.group(1).strip()
            if p not in paths:
                paths.append(p)
    return paths


def read_from_snapshot(tgz: Path, rel: str) -> str | None:
    """Read a repo-relative file from the snapshot tar."""
    try:
        with tarfile.open(tgz, "r:gz") as tf:
            want = "/" + rel.lstrip("./")
            for m in tf:
                name = "/" + m.name.lstrip("./")
                if name == want and m.isfile():
                    f = tf.extractfile(m)
                    if f is None:
                        return None
                    return f.read().decode("utf-8", errors="replace")
    except (tarfile.TarError, OSError):
        return None
    return None


def build(tasks_path: Path, snapshots_dir: Path, out_path: Path, max_patch_chars: int = 24000) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    skipped = 0
    with tasks_path.open() as fh, out_path.open("w") as out:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            iid = r["instance_id"]
            gold = r.get("patch", "")
            if not gold:
                continue
            if len(gold) > max_patch_chars:
                skipped += 1
                continue

            tgz = snapshots_dir / f"{iid}.tgz"
            chunks: list[str] = []
            used = 0
            for rel in patch_paths(gold):
                if used >= MAX_TOTAL_FILE_CHARS:
                    break
                content = read_from_snapshot(tgz, rel) if tgz.exists() else None
                if content is None:
                    continue
                content = content[:MAX_FILE_CHARS]
                chunks.append(f"### File: {rel}\n```python\n{content}\n```")
                used += len(content)
            context = "\n\n".join(chunks) if chunks else "(file contents unavailable)"

            user = (
                f"Repository: {r['repo']}\n"
                f"Base commit: {r.get('base_commit','')}\n\n"
                f"Issue:\n{r.get('problem_statement','')}\n\n"
                f"Hints:\n{(r.get('hints_text') or '').strip() or '(none)'}\n\n"
                f"Relevant files:\n{context}\n"
            )
            example = {
                "instance_id": iid,
                "repo": r["repo"],
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": gold},
                ],
            }
            out.write(json.dumps(example, ensure_ascii=False) + "\n")
            n += 1
    print(f"wrote {n} examples to {out_path} (skipped {skipped} oversized patches)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", default="data/tasks.jsonl")
    ap.add_argument("--snapshots", default="data/snapshots")
    ap.add_argument("--out", default="train/sft.jsonl")
    ap.add_argument("--max-patch-chars", type=int, default=24000)
    args = ap.parse_args()
    build(Path(args.tasks), Path(args.snapshots), Path(args.out), args.max_patch_chars)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
