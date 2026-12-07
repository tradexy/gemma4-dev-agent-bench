#!/usr/bin/env python3
"""Build dist/submission.zip from the submission/ directory."""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

SKIP_NAMES = {".DS_Store", ".gitkeep"}
SKIP_SUFFIXES = {".example", ".pyc"}
SKIP_DIRS = {"__pycache__", ".git"}


def build(src: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(src.rglob("*")):
            if path.is_dir():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES:
                continue
            arcname = path.relative_to(src).as_posix()
            zf.write(path, arcname)
            count += 1

    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"Wrote {out} ({count} files, {size_mb:.2f} MB)")
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
    if "agent.yaml" not in names:
        print("WARNING: agent.yaml is NOT at the archive root")
    print("Top-level entries:")
    for n in sorted({n.split('/')[0] for n in names}):
        print(f"  {n}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default="submission")
    ap.add_argument("--out", default="dist/submission.zip")
    args = ap.parse_args()

    src = Path(args.src)
    if not (src / "agent.yaml").exists():
        raise SystemExit(f"{src}/agent.yaml not found")
    build(src, Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
