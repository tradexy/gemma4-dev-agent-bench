#!/usr/bin/env python3
"""Gemma 4 Developer Agent — Interactive Showcase & Sandboxed Local Bench.

Runs competition-proven SWE-agent engines (clean top-20 Kaggle configs plus our
best finalist builds) against practical Python use-case repos or any local git
repository inside a scratch workspace.

Design & Security rules:
  * Python stdlib only — zero pip installs required to run the UI/server.
  * Never ships or embeds any API keys. Users add their own keys via the UI
    (stored locally at ~/.gemma4-agent/providers.json with mode 0600) or use
    Local Gemma 4 (vLLM/Ollama) or the zero-key Offline Demo mode.
  * API keys are never sent back to the browser and never injected into any
    shell command executed by the agent.
  * On macOS, agent shell commands run under sandbox-exec (no network, writes
    confined to the throw-away session workspace).

Usage:
  python3 app/server.py [--port 8765] [--no-sandbox] [--no-open]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
STATIC = ROOT / "static"
EXAMPLES = ROOT / "examples"
STATE = Path.home() / ".gemma4-agent"
KEYFILE = STATE / "providers.json"
SESSIONS = STATE / "sessions"

# --------------------------------------------------------------------------- providers
PROVIDERS = {
    "mock": {
        "label": "Offline Demo (No API key)",
        "base_url": "",
        "model": "gemma-4-demo-replay",
        "requires_key": False,
        "note": "Replays realistic multi-step tool traces on the 3 bundled use cases through the real sandbox & pytest.",
    },
    "local_gemma": {
        "label": "Local Gemma 4 (vLLM / Ollama)",
        "base_url": "http://127.0.0.1:8000/v1",
        "model": "gemma-4-31b-it-qat-w4a16-ct",
        "requires_key": False,
        "note": "Connect directly to local vLLM (:8000/v1) or Ollama (:11434/v1) running Gemma 4 31B, 12B, or E4B.",
    },
    "gemini": {
        "label": "Google Gemini / Gemma API",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
        "requires_key": True,
        "note": "Google OpenAI-compatible endpoint (add your own Google AI Studio key in API Keys).",
    },
    "deepseek": {
        "label": "DeepSeek (OpenAI-compatible)",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "requires_key": True,
        "note": "Strong, low-cost tool-calling model (add your own DeepSeek key in API Keys).",
    },
    "openai": {
        "label": "OpenAI / Custom Compatible",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "requires_key": True,
        "note": "Any OpenAI-compatible chat/tools endpoint (set optional Base URL in Run Setup).",
    },
}

# --------------------------------------------------------------------------- competition engines
ENGINES = {
    "clean_top_v19": {
        "name": "Clean Top Baseline (#2 / #13 style)",
        "badge": "0.20–0.22 Private LB",
        "summary": "Unmodified single-agent 6-tool loop (T=0.2, 40 calls / 8 min). Short, disciplined edit-and-verify cycles that led clean Private LB standings.",
        "max_calls": 40,
        "max_minutes": 8,
        "command_timeout": 120,
        "temperature": 0.2,
        "prompt": """You are an expert autonomous software engineer resolving an issue in /workspace cleanly and decisively.

## Core Objective: Minimal, Exact, Verified Fixes
1. **Locate immediately (Calls 1–4)**: Go directly to the files/symbols named in the issue using `git grep -n` and `read_file` with targeted line ranges.
2. **Edit source files only**: Apply the smallest exact change to fix the root cause. Adhere strictly to specified error messages, exception types, return formats, and edge cases.
3. **Verify cleanly**: Run one targeted test command (`pytest path/to/test_file.py -x -q`) or a quick `/tmp/repro.py` script. Never run bare `pytest` across the whole repo. Never modify test files.
4. **Submit early & cleanly**: Once tests pass, call `submit_patch`, confirm `patch_size > 0`, and reply Done.""",
    },
    "budget_aware_chandru": {
        "name": "Budget-Aware Engineer (#19 style)",
        "badge": "0.20 Private LB",
        "summary": "Tight 5-minute budget (40 calls, 120s cmd) with structured locate -> /tmp repro -> minimal edit -> max-2-repair workflow to guarantee zero timeouts.",
        "max_calls": 40,
        "max_minutes": 5,
        "command_timeout": 120,
        "temperature": 0.2,
        "prompt": """You are a budget-aware autonomous software engineer in /workspace (strict 5-minute window).

## 5-Step Workflow
1. **Locate (Calls 1–6)**: Inspect repo layout and read only the relevant source files with `read_file`.
2. **Reproduce**: Confirm the failure via one targeted test file or a `/tmp/repro.py` script (never create scratch files inside /workspace).
3. **Minimal Fix**: Edit the source file cleanly with `edit_file`. Never touch `tests/`, `pytest.ini`, or `conftest.py`.
4. **Verify (Max 2 Repairs)**: Re-run the targeted test. Fix at most twice if an edge case fails.
5. **Submit**: Call `submit_patch` as soon as the check passes, verify `patch_size > 0`, and finish with Done.""",
    },
    "our_v25_finalist": {
        "name": "Our Best Finalist (v25)",
        "badge": "0.18 Public / 0.17 Private",
        "summary": "Our #985/7,142 selected finalist (+1,087 rank climb): enforces first source edit by Call 6 and submit by Call 20 to eliminate empty-patch timeouts.",
        "max_calls": 40,
        "max_minutes": 8,
        "command_timeout": 120,
        "temperature": 0.2,
        "prompt": """You are an expert autonomous software engineer resolving an issue in /workspace efficiently.

## Budget Discipline (40 calls, 8 min, 120s/cmd)
- An empty patch always scores 0.
- Use at most 4 calls to locate and read the target file.
- **By Call 6**, commit your best-guess minimal edit to the source file.
- Verify with ONE targeted pytest file (`-x -q`). Never run bare `pytest` and never modify test files.
- **Call `submit_patch` by Call 20 at the latest**, verify `patch_size > 0`, and end with Done.""",
    },
    "our_v27_private": {
        "name": "Our Top Private (v27 Hygiene)",
        "badge": "0.18 Private (Silver-tier)",
        "summary": "Our highest-scoring Private run (matched Silver #100 at 0.18): 6 lean tools, T=0.4, 90s command cap, /tmp-only scratch & anti-loop guard.",
        "max_calls": 40,
        "max_minutes": 8,
        "command_timeout": 90,
        "temperature": 0.4,
        "prompt": """You are an expert autonomous software engineer resolving a Python issue in /workspace quickly and cleanly.

## Rules (40 calls, 8 min, 90s/cmd)
- Calls 1–4: Locate with `git grep -n` and bounded `read_file` slices.
- By Call 6–8: Edit the target source file. If `edit_file` fails twice, apply the edit with a short Python script via `run_command`.
- Never write scratch files into /workspace — put repro scripts in `/tmp/repro.py` and run with `PYTHONPATH=/workspace`.
- Run one targeted test file (`pytest path/to/test_file.py -x -q`). Never modify tests or configs.
- Confirm clean `git status --short`, call `submit_patch`, and reply Done.""",
    },
}

# --------------------------------------------------------------------------- practical use cases
USE_CASES = [
    {
        "id": "bugfix_calc",
        "title": "Bug Fix & Regression Repair",
        "tag": "Core Logic",
        "repo_path": str(EXAMPLES / "bugfix_calc"),
        "test_command": "python3 -m pytest -q tests/test_pricing.py",
        "issue": (
            "Order totals are coming out negative in `pricing.py`. `add(a, b)` appears to be "
            "subtracting instead of adding, breaking `order_total`. Fix `pricing.py` so all "
            "tests in `tests/test_pricing.py` pass."
        ),
        "mock_plan": [
            ("run_command", {"command": "git status --short; ls -la"}),
            ("read_file", {"filepath": "pricing.py", "start_line": 1, "end_line": 30}),
            ("edit_file", {"filepath": "pricing.py", "old_string": "return a - b  # BUG: subtracts instead of adding", "new_string": "return a + b"}),
            ("run_command", {"command": "python3 -m pytest -q tests/test_pricing.py"}),
            ("submit_patch", {}),
        ],
    },
    {
        "id": "api_validator",
        "title": "API Payload & Edge-Case Guard",
        "tag": "Backend / API",
        "repo_path": str(EXAMPLES / "api_validator"),
        "test_command": "python3 -m pytest -q tests/test_validator.py",
        "issue": (
            "`validate_signup` in `validator.py` needs stricter validation:\n"
            "1. Normalize `email` to lowercase after stripping whitespace.\n"
            "2. Require `age` to be an `int` (not `bool` or `str`) and `>= 18`, otherwise raise `ValueError('invalid age')`.\n"
            "Verify against `tests/test_validator.py`."
        ),
        "mock_plan": [
            ("read_file", {"filepath": "validator.py", "start_line": 1, "end_line": 30}),
            ("read_file", {"filepath": "tests/test_validator.py", "start_line": 1, "end_line": 30}),
            (
                "edit_file",
                {
                    "filepath": "validator.py",
                    "old_string": "    # BUG: allows negative/non-int ages and does not normalize email to lowercase\n    return {\"email\": email, \"age\": age, \"ok\": True}",
                    "new_string": (
                        "    if isinstance(age, bool) or not isinstance(age, int) or age < 18:\n"
                        "        raise ValueError(\"invalid age\")\n"
                        "    return {\"email\": email.lower(), \"age\": age, \"ok\": True}"
                    ),
                },
            ),
            ("run_command", {"command": "python3 -m pytest -q tests/test_validator.py"}),
            ("submit_patch", {}),
        ],
    },
    {
        "id": "log_parser",
        "title": "Data Pipeline Crash Prevention",
        "tag": "Observability",
        "repo_path": str(EXAMPLES / "log_parser"),
        "test_command": "python3 -m pytest -q tests/test_parser.py",
        "issue": (
            "`parse_latencies` in `parser.py` crashes with `ValueError` on malformed `ms=` tokens "
            "and `ZeroDivisionError` when no valid timings exist. Skip non-numeric `ms=` values "
            "and return `{'count': 0, 'avg_ms': 0.0, 'max_ms': 0.0}` when empty."
        ),
        "mock_plan": [
            ("read_file", {"filepath": "parser.py", "start_line": 1, "end_line": 30}),
            (
                "edit_file",
                {
                    "filepath": "parser.py",
                    "old_string": (
                        "            if token.startswith(\"ms=\"):\n"
                        "                values.append(float(token.split(\"=\")[1]))\n"
                        "    # BUG: crashes with ZeroDivisionError on empty/malformed input and doesn't skip invalid ms= values\n"
                        "    return {\n"
                        "        \"count\": len(values),\n"
                        "        \"avg_ms\": round(sum(values) / len(values), 2),\n"
                        "        \"max_ms\": max(values),\n"
                        "    }"
                    ),
                    "new_string": (
                        "            if token.startswith(\"ms=\"):\n"
                        "                try:\n"
                        "                    values.append(float(token.split(\"=\", 1)[1]))\n"
                        "                except ValueError:\n"
                        "                    continue\n"
                        "    if not values:\n"
                        "        return {\"count\": 0, \"avg_ms\": 0.0, \"max_ms\": 0.0}\n"
                        "    return {\n"
                        "        \"count\": len(values),\n"
                        "        \"avg_ms\": round(sum(values) / len(values), 2),\n"
                        "        \"max_ms\": max(values),\n"
                        "    }"
                    ),
                },
            ),
            ("run_command", {"command": "python3 -m pytest -q tests/test_parser.py"}),
            ("submit_patch", {}),
        ],
    },
]

USE_CASE_BY_ID = {u["id"]: u for u in USE_CASES}

COMPETITION_STATS = {
    "competition": "Google - The Gemma 4 Developer Agent Competition (Kaggle)",
    "final_rank": "#985 / 7,142 (Top 14%)",
    "rank_climb": "+1,087 places on Private LB shake-up",
    "selected_private": "0.17 (v25, 0.18 Public)",
    "best_private_unselected": "0.18 (v27_clean6_hygiene — matched Silver #100 score)",
    "clean_top_private": "0.22 (#2–#3 clean; #10–#43 at 0.20)",
    "model": "gemma-4-31b-it-qat-w4a16-ct (4× NVIDIA L4, vLLM, 32k context)",
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a shell command inside /workspace. Output is truncated.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file, optionally a line range (1-based, inclusive).",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string"},
                    "start_line": {"type": "integer"},
                    "end_line": {"type": "integer"},
                },
                "required": ["filepath"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace exactly one occurrence of old_string with new_string.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string"},
                    "old_string": {"type": "string"},
                    "new_string": {"type": "string"},
                },
                "required": ["filepath", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file with the given content.",
            "parameters": {
                "type": "object",
                "properties": {"filepath": {"type": "string"}, "content": {"type": "string"}},
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_status",
            "description": "Remaining tool calls and seconds, and the current diff size.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_patch",
            "description": "Finish the task: record the working tree as the graded patch.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SANDBOX_PROFILE = """(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (subpath "{ws}") (subpath "{tmp}"))
(allow file-write-data (literal "/dev/null") (literal "/dev/stdout") (literal "/dev/stderr"))
"""

IGNORE = shutil.ignore_patterns(
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
    ".pytest_cache", "*.pyc", ".mypy_cache", ".ruff_cache", ".tox",
)


# --------------------------------------------------------------------------- state
class Session:
    def __init__(self, sid: str, cfg: dict, workspace: Path, tmpdir: Path):
        self.id = sid
        self.cfg = cfg
        self.workspace = workspace
        self.tmpdir = tmpdir
        self.events: list[dict] = []
        self.cv = threading.Condition()
        self.status = "idle"
        self.stop_flag = False
        self.messages: list[dict] = []
        self.calls = 0
        self.started = time.time()
        self.patch = ""
        self.test_result: dict | None = None

    def emit(self, kind: str, **data):
        with self.cv:
            self.events.append({"seq": len(self.events) + 1, "kind": kind, "t": time.time(), **data})
            self.cv.notify_all()

    def snapshot(self, since: int) -> list[dict]:
        with self.cv:
            return [e for e in self.events if e["seq"] > since]


SESS: dict[str, Session] = {}
KEYS: dict[str, str] = {}
LOCK = threading.Lock()
TOKEN = uuid.uuid4().hex
SERVER_NO_SANDBOX = False


def load_keys():
    if KEYFILE.is_file():
        try:
            KEYS.update(json.loads(KEYFILE.read_text()))
        except Exception:
            pass


def save_keys():
    STATE.mkdir(parents=True, exist_ok=True)
    KEYFILE.write_text(json.dumps(KEYS))
    os.chmod(KEYFILE, 0o600)


# --------------------------------------------------------------------------- sandbox
def sandbox_cmd(profile_ws: Path, tmp: Path, command: str, no_sandbox: bool) -> list[str]:
    if no_sandbox or not Path("/usr/bin/sandbox-exec").exists():
        return ["/bin/bash", "-c", command]
    profile = SANDBOX_PROFILE.format(ws=profile_ws, tmp=tmp)
    return ["/usr/bin/sandbox-exec", "-p", profile, "/bin/bash", "-c", command]


def run(cmd: list[str], cwd: Path, timeout: int, limit: int = 8000,
        tmp: Path | None = None) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if not re.search(r"(KEY|TOKEN|SECRET|PASSWORD)", k, re.I)}
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1", "TERM": "dumb"})
    if tmp is not None:
        (tmp / "home").mkdir(parents=True, exist_ok=True)
        env["TMPDIR"] = str(tmp)
        env["HOME"] = str(tmp / "home")
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout, env=env, errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode, out[:limit] + ("\n...[truncated]" if len(out) > limit else "")
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or "") if isinstance(e.stdout, str) else "") + ((e.stderr or "") if isinstance(e.stderr, str) else "")
        return 124, (out[:limit] + f"\n...[killed after {timeout}s]")
    except Exception as e:  # noqa: BLE001
        return 1, f"{type(e).__name__}: {e}"


def safe_path(ws: Path, rel: str) -> Path:
    rel = rel.lstrip("/")
    if rel.startswith("workspace/"):
        rel = rel[len("workspace/"):]
    p = (ws / rel).resolve()
    if ws != p and ws not in p.parents:
        raise ValueError(f"path escapes workspace: {rel}")
    return p


# --------------------------------------------------------------------------- tools
def tool_run_command(s: Session, args: dict) -> str:
    command = str(args.get("command", "")).strip()
    if not command:
        return "error: empty command"
    if re.search(r"\b(sudo|shutdown|reboot|diskutil|killall)\b", command):
        return "error: refused by policy"
    budget = max(1, int(s.cfg.get("command_timeout", 120)))
    rc, out = run(sandbox_cmd(s.workspace, s.tmpdir, command, s.cfg["no_sandbox"]),
                  s.workspace, budget, tmp=s.tmpdir)
    return f"exit={rc}\n{out}"


def tool_read_file(s: Session, args: dict) -> str:
    path = safe_path(s.workspace, str(args.get("filepath", "")))
    if not path.is_file():
        return f"error: no such file {args.get('filepath')}"
    lines = path.read_text(errors="replace").splitlines()
    a = max(1, int(args.get("start_line") or 1))
    b = min(len(lines), max(a, int(args.get("end_line") or len(lines))))
    body = "\n".join(f"{i:>5}| {lines[i-1]}" for i in range(a, b + 1))
    return f"{args.get('filepath')} (lines {a}-{b} of {len(lines)})\n{body}"[:12000]


def _find(hay: str, needle: str) -> list[tuple[int, int]]:
    hits = []
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return hits
        hits.append((i, i + len(needle)))
        start = i + 1


def tool_edit_file(s: Session, args: dict) -> str:
    path = safe_path(s.workspace, str(args.get("filepath", "")))
    if not path.is_file():
        return f"error: no such file {args.get('filepath')}"
    old = str(args.get("old_string", ""))
    new = str(args.get("new_string", ""))
    if not old:
        return "error: old_string is empty"
    text = path.read_text(errors="replace")
    hits = _find(text, old)
    if len(hits) == 1:
        path.write_text(text[: hits[0][0]] + new + text[hits[0][1]:])
        return "ok: replaced 1 occurrence"
    if not hits:
        norm = lambda x: re.sub(r"[ \t]+", " ", x)
        idx = norm(text).find(norm(old))
        if idx >= 0:
            path.write_text(norm(text)[:idx] + new + norm(text)[idx + len(norm(old)):])
            return "ok: replaced using whitespace-tolerant match"
        return "error: old_string not found (0 matches) - re-read the file and retry"
    return f"error: old_string matched {len(hits)} times - include more context"


def tool_write_file(s: Session, args: dict) -> str:
    path = safe_path(s.workspace, str(args.get("filepath", "")))
    path.parent.mkdir(parents=True, exist_ok=True)
    content = str(args.get("content", ""))
    path.write_text(content)
    return f"ok: wrote {len(content)} bytes to {args.get('filepath')}"


def tool_status(s: Session) -> str:
    used = time.time() - s.started
    limit = float(s.cfg.get("max_minutes", 8)) * 60
    _, diff = run(["git", "diff", "--stat"], s.workspace, 20, limit=400)
    return (f"calls {s.calls}/{s.cfg.get('max_calls', 40)} | "
            f"seconds {used:.0f}/{limit:.0f} | changed: {diff.strip() or 'nothing yet'}")


def tool_submit(s: Session) -> str:
    run(["git", "add", "-A"], s.workspace, 30)
    _, patch = run(["git", "diff", "--cached", "--no-color"], s.workspace, 30, limit=400000)
    s.patch = patch
    _, stat = run(["git", "diff", "--cached", "--stat"], s.workspace, 30, limit=2000)
    s.emit("patch", stat=stat.strip(), diff=patch[:60000], chars=len(patch))
    return f"patch_size={len(patch)} files_changed~{max(0, stat.count(chr(10))-1)}\n{stat.strip()[:800]}"


def dispatch(s: Session, name: str, args: dict) -> str:
    if name == "run_command":
        return tool_run_command(s, args)
    if name == "read_file":
        return tool_read_file(s, args)
    if name == "edit_file":
        return tool_edit_file(s, args)
    if name == "write_file":
        return tool_write_file(s, args)
    if name == "get_status":
        return tool_status(s)
    if name == "submit_patch":
        return tool_submit(s)
    return f"error: unknown tool {name}"


# --------------------------------------------------------------------------- model
DEFAULT_MOCK_PLAN = [
    ("run_command", {"command": "git status --short; ls"}),
    ("read_file", {"filepath": "calc.py"}),
    ("edit_file", {"filepath": "calc.py", "old_string": "return a - b", "new_string": "return a + b"}),
    ("run_command", {"command": "python3 -m pytest -q tests/test_calc.py"}),
    ("submit_patch", {}),
]


def mock_model(cfg: dict, messages: list[dict]) -> dict:
    uc = USE_CASE_BY_ID.get(cfg.get("use_case_id", ""))
    plan = uc["mock_plan"] if uc else DEFAULT_MOCK_PLAN
    used = sum(1 for m in messages if m.get("role") == "tool")
    if used >= len(plan):
        return {"choices": [{"message": {"role": "assistant", "content": "Done — patch verified and submitted."}}]}
    name, args = plan[used]
    labels = {
        "run_command": "Inspecting workspace / running targeted verification.",
        "read_file": f"Reading {args.get('filepath', 'source file')} to isolate the root cause.",
        "edit_file": f"Applying minimal source fix to {args.get('filepath', 'target file')}.",
        "submit_patch": "Checks passed. Freezing clean git diff via submit_patch.",
    }
    return {"choices": [{"message": {
        "role": "assistant",
        "content": f"[Step {used + 1}/{len(plan)}] {labels.get(name, name)}",
        "tool_calls": [{"id": f"call_{used+1}", "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)}}],
    }}], "usage": {"total_tokens": 0}}


def call_model(cfg: dict, messages: list[dict]) -> dict:
    provider = cfg["provider"]
    if provider == "mock":
        time.sleep(0.35)
        return mock_model(cfg, messages)
    meta = PROVIDERS[provider]
    key = KEYS.get(provider, "")
    if meta.get("requires_key") and not key:
        raise RuntimeError(f"No API key stored for {meta['label']}. Open 'API Keys' to add your own key.")
    headers = {"Content-Type": "application/json"}
    headers["Authorization"] = f"Bearer {key or 'EMPTY'}"
    body = {
        "model": cfg["model"],
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "temperature": float(cfg.get("temperature", 0.2)),
        "max_tokens": int(cfg.get("max_tokens", 4096)),
    }
    req = urllib.request.Request(
        cfg["base_url"].rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"{provider} HTTP {e.code}: {detail}") from None


# --------------------------------------------------------------------------- loop
def agent_loop(s: Session):
    try:
        s.status = "running"
        s.emit("state", status="running")
        deadline = s.started + float(s.cfg.get("max_minutes", 8)) * 60
        max_calls = int(s.cfg.get("max_calls", 40))

        while True:
            if s.stop_flag:
                s.emit("state", status="stopped")
                return
            if s.calls >= max_calls:
                s.emit("note", text=f"Call budget exhausted ({max_calls}) — grading working tree as-is.")
                break
            if time.time() > deadline:
                s.emit("note", text="Wall-clock budget exhausted — grading working tree as-is.")
                break

            resp = call_model(s.cfg, s.messages)
            msg = resp["choices"][0]["message"]
            text = (msg.get("content") or "").strip()
            if text:
                s.emit("assistant", text=text)
            s.messages.append({"role": "assistant", **({"content": text} if text else {}),
                               **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})})
            calls = msg.get("tool_calls") or []
            if not calls:
                break

            submitted = False
            for tc in calls:
                if s.calls >= max_calls:
                    break
                name = tc["function"]["name"]
                if name not in ("get_status", "submit_patch"):
                    s.calls += 1
                try:
                    args = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                s.emit("tool", name=name, args=args, n=s.calls)
                out = dispatch(s, name, args)
                s.emit("result", name=name, output=out[:4000])
                s.messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                                   "content": out[:20000]})
                if name == "submit_patch":
                    submitted = True
            if submitted:
                break

        if not s.patch:
            tool_submit(s)

        if s.cfg.get("test_command"):
            s.emit("note", text=f"Running verification check: {s.cfg['test_command']}")
            rc, out = run(sandbox_cmd(s.workspace, s.tmpdir, s.cfg["test_command"], s.cfg["no_sandbox"]),
                          s.workspace, int(s.cfg.get("command_timeout", 120)) * 3, tmp=s.tmpdir)
            s.test_result = {"exit": rc, "output": out[-4000:]}
            s.emit("test", exit=rc, output=out[-4000:])

        s.status = "done"
        s.emit("state", status="done")
    except Exception as e:  # noqa: BLE001
        s.status = "error"
        s.emit("state", status="error", error=f"{type(e).__name__}: {e}")
    finally:
        with LOCK:
            save_session(s)


def save_session(s: Session):
    try:
        SESSIONS.mkdir(parents=True, exist_ok=True)
        (SESSIONS / f"{s.id}.json").write_text(json.dumps({
            "id": s.id, "cfg": {k: v for k, v in s.cfg.items() if k != "key"},
            "status": s.status, "calls": s.calls, "events": s.events,
            "test": s.test_result,
        }, indent=1)[:5_000_000])
    except Exception:
        pass


# --------------------------------------------------------------------------- http
def json_reply(h, code: int, payload):
    body = json.dumps(payload).encode()
    h.send_response(code)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(body)))
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    h.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    server_version = "gemma4-showcase"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _authed(self) -> bool:
        if self.path.split("?")[0].rstrip("/") in ("", "/", "/index.html", "/icon.svg"):
            return True
        return (self.headers.get("X-Token") or "") == TOKEN

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            body = (STATIC / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/icon.svg":
            body = (STATIC / "icon.svg").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if not self._authed():
            return json_reply(self, 401, {"error": "bad token"})
        if path == "/api/health":
            return json_reply(self, 200, {
                "ok": True,
                "sandbox": (not SERVER_NO_SANDBOX) and Path("/usr/bin/sandbox-exec").exists(),
                "providers": PROVIDERS,
                "has_key": {k: bool(KEYS.get(k)) for k in PROVIDERS},
            })
        if path == "/api/presets":
            engines_pub = {
                k: {kk: vv for kk, vv in v.items() if kk != "prompt"}
                for k, v in ENGINES.items()
            }
            use_cases_pub = [
                {k: v for k, v in u.items() if k != "mock_plan"}
                for u in USE_CASES
            ]
            return json_reply(self, 200, {
                "engines": engines_pub,
                "use_cases": use_cases_pub,
                "competition": COMPETITION_STATS,
            })
        if path == "/api/bundles":
            out = []
            if (REPO / "submissions").is_dir():
                for d in sorted((REPO / "submissions").glob("*/prompts/system.md")):
                    out.append(d.parent.parent.name)
            return json_reply(self, 200, {"bundles": out})
        if path.startswith("/api/session/") and path.endswith("/events"):
            sid = path.split("/")[3]
            since = int(re.search(r"since=(\d+)", self.path).group(1)) if "since=" in self.path else 0
            s = SESS.get(sid)
            if not s:
                return json_reply(self, 404, {"error": "no session"})
            return self.stream(s, since)
        if path.startswith("/api/session/") and path.endswith("/patch"):
            sid = path.split("/")[3]
            s = SESS.get(sid)
            return json_reply(self, 200, {"patch": s.patch if s else ""})
        return json_reply(self, 404, {"error": "not found"})

    def stream(self, s: Session, since: int):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        sent = since
        last_ping = time.time()
        try:
            while True:
                batch = s.snapshot(sent)
                for e in batch:
                    self.wfile.write(f"data: {json.dumps(e)}\n\n".encode())
                    sent = e["seq"]
                if batch:
                    self.wfile.flush()
                if s.status in ("done", "error", "stopped") and not batch:
                    self.wfile.write(b"data: {\"kind\":\"end\"}\n\n")
                    self.wfile.flush()
                    return
                if time.time() - last_ping > 15:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    last_ping = time.time()
                time.sleep(0.35)
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_POST(self):
        if not self._authed():
            return json_reply(self, 401, {"error": "bad token"})
        path = self.path.split("?")[0]
        try:
            data = self._body()
        except Exception:
            return json_reply(self, 400, {"error": "bad json"})

        if path == "/api/key":
            provider = data.get("provider", "")
            if provider not in PROVIDERS:
                return json_reply(self, 400, {"error": "unknown provider"})
            if data.get("clear"):
                KEYS.pop(provider, None)
                save_keys()
            else:
                key = str(data.get("key", "")).strip()
                if key:
                    KEYS[provider] = key
                    save_keys()
            return json_reply(self, 200, {"ok": True, "has_key": {k: bool(KEYS.get(k)) for k in PROVIDERS}})

        if path == "/api/run":
            provider = data.get("provider", "mock")
            if provider not in PROVIDERS:
                return json_reply(self, 400, {"error": "unknown provider"})
            if PROVIDERS[provider].get("requires_key") and not KEYS.get(provider):
                return json_reply(self, 400, {"error": f"No API key stored for {PROVIDERS[provider]['label']}. Click 'API Keys' to add yours."})

            raw_repo = str(data.get("repo_path", "")).strip()
            repo_path = Path(raw_repo).expanduser()
            if not repo_path.is_absolute():
                repo_path = (REPO / repo_path).resolve()
            if not repo_path.is_dir():
                return json_reply(self, 400, {"error": f"Repository not found: {raw_repo}"})

            engine_id = str(data.get("engine", "clean_top_v19"))
            engine = ENGINES.get(engine_id, ENGINES["clean_top_v19"])

            prompt_file = REPO / "submissions" / str(data.get("bundle", "")) / "prompts" / "system.md"
            if data.get("bundle") and prompt_file.is_file():
                system = prompt_file.read_text()
            else:
                system = engine["prompt"]

            sid = uuid.uuid4().hex[:12]
            ws = (STATE / "ws" / sid).resolve()
            tmp = Path(tempfile.mkdtemp(prefix="g4a-")).resolve()
            shutil.copytree(repo_path, ws, ignore=IGNORE)
            if not (ws / ".git").exists():
                run(["git", "init", "-q"], ws, 30)
                run(["git", "add", "-A"], ws, 60)
                run(["git", "-c", "user.email=bench@local", "-c", "user.name=gemma4-bench", "commit", "-qm", "base"], ws, 60)

            issue = str(data.get("issue", "")).strip() or "Fix the failing test."
            cfg = {
                "provider": provider,
                "base_url": str(data.get("base_url") or PROVIDERS[provider]["base_url"]).strip(),
                "model": str(data.get("model") or PROVIDERS[provider]["model"]).strip(),
                "engine": engine_id,
                "engine_name": engine["name"],
                "use_case_id": str(data.get("use_case_id", "")),
                "temperature": float(data.get("temperature", engine["temperature"])),
                "max_tokens": int(data.get("max_tokens", 4096)),
                "max_calls": int(data.get("max_calls") or engine["max_calls"]),
                "max_minutes": float(data.get("max_minutes") or engine["max_minutes"]),
                "command_timeout": int(data.get("command_timeout") or engine["command_timeout"]),
                "test_command": str(data.get("test_command", "")).strip(),
                "no_sandbox": bool(data.get("no_sandbox", SERVER_NO_SANDBOX)),
                "bundle": data.get("bundle", ""),
            }
            s = Session(sid, cfg, ws, tmp)
            s.messages = [{"role": "system", "content": system}, {"role": "user", "content": issue}]
            SESS[sid] = s
            threading.Thread(target=agent_loop, args=(s,), daemon=True).start()
            return json_reply(self, 200, {"id": sid, "workspace": str(ws), "engine_name": engine["name"]})

        if path.startswith("/api/session/") and path.endswith("/stop"):
            sid = path.split("/")[3]
            s = SESS.get(sid)
            if s:
                s.stop_flag = True
            return json_reply(self, 200, {"ok": True})

        return json_reply(self, 404, {"error": "not found"})


def main() -> int:
    global SERVER_NO_SANDBOX
    ap = argparse.ArgumentParser(description="Gemma 4 Developer Agent Showcase & Bench")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-sandbox", action="store_true", help="run commands without sandbox-exec (unsafe)")
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()
    SERVER_NO_SANDBOX = args.no_sandbox

    STATE.mkdir(parents=True, exist_ok=True)
    load_keys()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    srv.daemon_threads = True
    url = f"http://127.0.0.1:{args.port}/?t={TOKEN}"
    (STATE / "url").write_text(url + "\n")
    os.chmod(STATE / "url", 0o600)
    print(f"\n  Gemma 4 Developer Agent Bench  ->  {url}\n", flush=True)
    print(f"  state:   {STATE}\n  sandbox: {'OFF' if args.no_sandbox else 'ON (network denied, scratch workspace only)'}\n", flush=True)
    if not args.no_open:
        threading.Thread(target=lambda: (time.sleep(0.8), webbrowser.open(url)), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
