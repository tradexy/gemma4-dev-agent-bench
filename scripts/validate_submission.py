#!/usr/bin/env python3
"""Validate a submission directory or submission.zip against the competition format.

Rules implemented from data/HARNESS_README.md:
- exactly one root config (agent.yaml/.yml or root_agent.yaml/.yml)
- single base model from ALLOWED_MODELS
- !include targets resolve inside the root
- no symlinks escaping the root
- adapters/<name>/ has adapter_config.json + adapter_model.safetensors
- skills/<name>/SKILL.md has YAML frontmatter with `name:`
- every file has an allowed extension
- referenced adapters + sub_agent/agent_tool config_paths exist
- total unpacked size < 3 GiB
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml

ALLOWED_MODELS = {
    "gemma-4-31b-it-qat-w4a16-ct",
    "gemma-4-12b-it-qat-w4a16-ct",
    "gemma-4-e4b-it-qat-w4a16-ct",
    "gemma-4-e2b-it-qat-w4a16-ct",
}
ALLOWED_EXTENSIONS = {".yaml", ".yml", ".md", ".txt", ".py", ".json", ".safetensors"}
ROOT_CONFIG_NAMES = ("agent.yaml", "agent.yml", "root_agent.yaml", "root_agent.yml")
MAX_TOTAL_BYTES = 3 * 1024**3
INCLUDE_RE = re.compile(r"!include\s+([^\s#]+)")


class IncludeLoader(yaml.SafeLoader):
    pass


def _include(loader: IncludeLoader, node: yaml.Node) -> dict:
    return {"__include__": loader.construct_scalar(node)}


IncludeLoader.add_constructor("!include", _include)


def locate_root(path: Path) -> tuple[Path, Path | None]:
    if path.is_file():
        if not zipfile.is_zipfile(path):
            raise SystemExit(f"not a directory or zip: {path}")
        tmp = Path(tempfile.mkdtemp(prefix="sub-check-"))
        with zipfile.ZipFile(path) as zf:
            zf.extractall(tmp)
        path = tmp
        cleanup = tmp
    else:
        cleanup = None
    if (path / "agent.yaml").exists() or (path / "root_agent.yaml").exists():
        return path, cleanup
    if (path / "submission" / "agent.yaml").exists():
        return path / "submission", cleanup
    return path, cleanup


def parse_yaml(p: Path) -> dict | None:
    try:
        return yaml.load(p.read_text(), Loader=IncludeLoader) or {}
    except Exception:  # noqa: BLE001
        return None


def validate(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    root_r = root.resolve()

    roots = [n for n in ROOT_CONFIG_NAMES if (root / n).exists()]
    if not roots:
        errors.append("no root config (agent.yaml/.yml or root_agent.yaml/.yml)")
    elif len(roots) > 1:
        errors.append(f"multiple root configs present: {roots}")

    # All agent YAMLs we can parse (root + sub_agents + any standalone yaml).
    agent_docs: list[tuple[Path, dict]] = []
    for f in root.rglob("*"):
        if f.is_file() and f.suffix in {".yaml", ".yml"}:
            doc = parse_yaml(f)
            if doc is not None:
                agent_docs.append((f, doc))

    models = set()
    for f, doc in agent_docs:
        if isinstance(doc, dict) and doc.get("model"):
            models.add(str(doc["model"]))
    if not models:
        errors.append("no 'model' declared in any agent YAML")
    else:
        bad = {m for m in models if m not in ALLOWED_MODELS}
        if bad:
            errors.append(f"model(s) not allowed: {sorted(bad)}")
        if len(models) > 1:
            errors.append(f"multiple base models declared (single-model rule): {sorted(models)}")

    # !include resolution + symlink containment.
    for f in root.rglob("*"):
        if f.is_file() and f.suffix in {".yaml", ".yml"}:
            try:
                text = f.read_text()
            except Exception:  # noqa: BLE001
                continue
            for inc in INCLUDE_RE.findall(text):
                target = (f.parent / inc).resolve()
                if not _is_within(target, root_r):
                    errors.append(f"!include escapes root: {f.relative_to(root)} -> {inc}")
                elif not target.exists():
                    errors.append(f"!include target missing: {f.relative_to(root)} -> {inc}")
        if f.is_symlink() and not _is_within(f.resolve(), root_r):
            errors.append(f"symlink escapes root: {f.relative_to(root)} -> {f.resolve()}")

    # Extension + total size.
    total = 0
    for f in root.rglob("*"):
        if not f.is_file():
            continue
        if f.name in {".gitkeep", ".DS_Store"}:
            continue
        total += f.stat().st_size
        if f.suffix not in ALLOWED_EXTENSIONS:
            errors.append(f"disallowed extension: {f.relative_to(root)}")
    if total > MAX_TOTAL_BYTES:
        errors.append(f"unpacked size {total/1024**3:.2f} GiB exceeds 3 GiB")

    # Adapters referenced by any agent must exist and be complete.
    adapters_dir = root / "adapters"
    available = {p.name for p in adapters_dir.iterdir() if p.is_dir()} if adapters_dir.exists() else set()
    for f, doc in agent_docs:
        if isinstance(doc, dict) and doc.get("adapter"):
            name = str(doc["adapter"])
            if name not in available:
                errors.append(f"adapter '{name}' referenced in {f.relative_to(root)} but adapters/{name} missing")
    for d in sorted(p for p in adapters_dir.iterdir() if p.is_dir()) if adapters_dir.exists() else []:
        if not (d / "adapter_config.json").exists():
            errors.append(f"adapter '{d.name}' missing adapter_config.json")
        if not (d / "adapter_model.safetensors").exists():
            errors.append(f"adapter '{d.name}' missing adapter_model.safetensors")

    # Referenced sub-agent / agent_tool config paths must exist.
    for f, doc in agent_docs:
        if not isinstance(doc, dict):
            continue
        for sa in doc.get("sub_agents") or []:
            if isinstance(sa, dict) and sa.get("config_path"):
                _check_ref(root, f, sa["config_path"], errors, "sub_agents.config_path")
        for tool in doc.get("tools") or []:
            if isinstance(tool, dict) and isinstance(tool.get("agent_tool"), dict):
                cp = tool["agent_tool"].get("config_path")
                if cp:
                    _check_ref(root, f, cp, errors, "agent_tool.config_path")

    skills = root / "skills"
    if skills.exists():
        for d in sorted(p for p in skills.iterdir() if p.is_dir()):
            manifest = d / "SKILL.md"
            if not manifest.exists():
                errors.append(f"skill '{d.name}' missing SKILL.md")
                continue
            head = manifest.read_text()[:1000]
            if not head.lstrip().startswith("---") or "name:" not in head:
                errors.append(f"skill '{d.name}' SKILL.md missing YAML frontmatter with 'name:'")

    return errors, warnings


def _check_ref(root: Path, src: Path, ref: str, errors: list[str], label: str) -> None:
    target = (src.parent / ref).resolve()
    if not _is_within(target, root.resolve()):
        errors.append(f"{label} escapes root in {src.relative_to(root)}: {ref}")
    elif not target.exists():
        errors.append(f"{label} target missing in {src.relative_to(root)}: {ref}")


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", default="submission", help="submission dir or submission.zip")
    args = ap.parse_args()

    path = Path(args.path)
    if not path.exists():
        print(f"ERROR: {path} does not exist", file=sys.stderr)
        return 2

    root, cleanup = locate_root(path)
    try:
        errors, warnings = validate(root)
    finally:
        if cleanup:
            shutil.rmtree(cleanup, ignore_errors=True)

    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if errors:
        print(f"\nFAILED with {len(errors)} error(s).")
        return 1
    print(f"OK: {path} looks valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
