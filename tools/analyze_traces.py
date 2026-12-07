#!/usr/bin/env python3
"""Summarize swegemma ATIF traces produced by the eval notebook.

Usage:
  python3 tools/analyze_traces.py <results_dir> [<results_dir> ...]

Each results dir contains traces/trace_<task>.json (and possibly per-task logs).
Prints per-task tool usage, edit failures, truncation and termination hints.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ERROR_RE = re.compile(r'"status":\s*"error"|old_string not found|Failed to replace|TimeoutExceeded', re.I)
TRUNC_RE = re.compile(r'"is_truncated":\s*true', re.I)


def load_steps(trace: Path) -> list[dict]:
    try:
        return json.loads(trace.read_text()).get("steps", [])
    except Exception:
        return []


def summarize(trace: Path) -> dict:
    steps = load_steps(trace)
    tool_counts: Counter[str] = Counter()
    errors: Counter[str] = Counter()
    truncated = 0
    elapsed = 0.0
    prompt_tokens = 0
    completion_tokens = 0

    for step in steps:
        for call in step.get("tool_calls") or []:
            name = call.get("function_name") or call.get("name") or "?"
            tool_counts[name] += 1
            obs = step.get("observation") or {}
            content = obs.get("content") or ""
            if ERROR_RE.search(content):
                errors[name] += 1
            if TRUNC_RE.search(content):
                truncated += 1
            extra = obs.get("extra") or {}
            elapsed += float(extra.get("elapsed_s") or 0.0)
        m = step.get("metrics") or {}
        prompt_tokens += int(m.get("prompt_tokens") or 0)
        completion_tokens += int(m.get("completion_tokens") or 0)

    last = steps[-1].get("message", "") if steps else ""
    return {
        "task": trace.stem.replace("trace_", ""),
        "steps": len(steps),
        "tool_calls": sum(tool_counts.values()),
        "tool_counts": dict(tool_counts),
        "tool_errors": dict(errors),
        "error_calls": sum(errors.values()),
        "truncated_obs": truncated,
        "tool_seconds": round(elapsed, 1),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "last_message": (last or "").replace("\n", " ")[:160],
    }


def main(paths: list[str]) -> int:
    for raw in paths:
        root = Path(raw)
        traces = sorted(root.glob("traces/trace_*.json")) or sorted(root.glob("trace_*.json"))
        rows = [summarize(t) for t in traces]
        if not rows:
            print(f"{root}: no traces")
            continue
        print(f"\n===== {root} ({len(rows)} tasks) =====")
        print(f"{'task':24s} {'steps':>5} {'calls':>5} {'errs':>4} {'trunc':>5} {'tool_s':>7} {'ptok':>7} {'ctok':>6}")
        for r in rows:
            print(f"{r['task']:24s} {r['steps']:5d} {r['tool_calls']:5d} {r['error_calls']:4d} "
                  f"{r['truncated_obs']:5d} {r['tool_seconds']:7.1f} {r['prompt_tokens']:7d} {r['completion_tokens']:6d}")
        tool_totals: Counter[str] = Counter()
        err_totals: Counter[str] = Counter()
        for r in rows:
            tool_totals.update(r["tool_counts"])
            err_totals.update(r["tool_errors"])
        print("tools:", dict(tool_totals))
        print("errors:", dict(err_totals))
        avg_calls = sum(r["tool_calls"] for r in rows) / len(rows)
        avg_sec = sum(r["tool_seconds"] for r in rows) / len(rows)
        avg_err = sum(r["error_calls"] for r in rows) / len(rows)
        print(f"avg calls {avg_calls:.1f} | avg tool time {avg_sec:.0f}s | avg errors {avg_err:.1f}")
        for r in rows:
            if r["error_calls"] or not r["tool_calls"]:
                print(f"  ! {r['task']}: calls={r['tool_calls']} errors={r['tool_errors']} last={r['last_message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
