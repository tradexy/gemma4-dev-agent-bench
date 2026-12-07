#!/usr/bin/env python3
"""Generate the private Kaggle eval-loop notebook from the official starter cells."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STARTER = ROOT / "research/kernels/getting-started-gemma-4-developer-agent/getting-started-gemma-4-developer-agent.ipynb"
OUT = Path(__file__).resolve().parent / "gemma4-eval-loop.ipynb"

starter = json.loads(STARTER.read_text())
env_cell = "".join(starter["cells"][2]["source"])
vllm_cell = "".join(starter["cells"][8]["source"])

setup_cell = r'''
import json, os, re, shutil, zipfile
from pathlib import Path
from swegemma.models import load_tasks

WORKING_DIR = Path('/kaggle/working')
WORKING_DIR.mkdir(parents=True, exist_ok=True)

_data_cands = [Path('/kaggle/input/competitions/gemma-4-developer-agent'),
               Path('/kaggle/input/gemma-4-developer-agent')]
DATA_DIR = next((p for p in _data_cands if (p / 'tasks.jsonl').is_file()), None)
if DATA_DIR is None:
    DATA_DIR = next(Path('/kaggle/input').rglob('tasks.jsonl')).parent

_bundle_cands = [Path('/kaggle/input/gemma4-eval-bundles'),
                 Path('/kaggle/input/datasets/sudogrep/gemma4-eval-bundles')]
BUNDLE_DIR = next((p for p in _bundle_cands if (p / 'dev_tasks.json').is_file()), None)
if BUNDLE_DIR is None:
    BUNDLE_DIR = next(Path('/kaggle/input').rglob('dev_tasks.json')).parent

dev = json.loads((BUNDLE_DIR / 'dev_tasks.json').read_text())
tasks = load_tasks(DATA_DIR / 'tasks.jsonl')
by_id = {t.instance_id: t for t in tasks}
DEV_TASKS = [by_id[i] for i in dev['task_ids'] if i in by_id]
# Kaggle may keep the uploaded zip or auto-extract it into a folder; handle both.
VARIANT_SOURCES = sorted(
    p for p in BUNDLE_DIR.iterdir()
    if p.is_dir() or p.suffix.lower() == '.zip'
)

# Unpack every variant once; the first one is used to boot vLLM.
VARIANT_DIRS = {}
for src in VARIANT_SOURCES:
    name = src.stem if src.suffix.lower() == '.zip' else src.name
    out = WORKING_DIR / 'variants' / name
    shutil.rmtree(out, ignore_errors=True)
    if src.suffix.lower() == '.zip':
        out.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(src) as zf:
            zf.extractall(out)
    else:
        shutil.copytree(src, out)
    VARIANT_DIRS[name] = out

# Optional allow-list so one dataset can hold many variants without running all of them.
_sel = BUNDLE_DIR / 'variants.json'
if _sel.is_file():
    _want = set(json.loads(_sel.read_text()))
    VARIANT_DIRS = {k: v for k, v in VARIANT_DIRS.items() if k in _want}

AGENT_DIR = VARIANT_DIRS[sorted(VARIANT_DIRS)[0]]
print('dev tasks:', len(DEV_TASKS), [t.instance_id for t in DEV_TASKS])
print('variants:', list(VARIANT_DIRS))
print('boot variant:', AGENT_DIR)
'''

eval_cell = r'''
import asyncio, concurrent.futures, time
import pandas as pd
import yaml
from adk_submission import discover_adapters
from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS, EvalConfig, build_submission_limits
from swegemma.evaluate import Evaluator


def run_sync(coro_or_fn, *args, **kwargs):
    """Run an async coroutine synchronously inside a notebook event loop."""
    if callable(coro_or_fn) and not asyncio.iscoroutine(coro_or_fn):
        fn = lambda: coro_or_fn(*args, **kwargs)
    else:
        fn = lambda: coro_or_fn
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(fn())).result()
    return asyncio.run(fn())


def read_eval_section(agent_dir: Path) -> dict:
    cfg_file = next(
        (c for name in ('eval_config.yaml', 'eval_config.yml') if (c := agent_dir / name).is_file()),
        None,
    )
    if cfg_file is None:
        return {}
    raw = yaml.safe_load(cfg_file.read_text(encoding='utf-8')) or {}
    return raw.get('evaluation', raw)


rows = []
started = time.time()
MAX_WALL_HOURS = 10.0

for name, agent_dir in sorted(VARIANT_DIRS.items()):
    section = read_eval_section(agent_dir)
    adapters = discover_adapters(str(agent_dir), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
    limits, gen_constraints = build_submission_limits()
    cfg = EvalConfig(
        tasks_path=DATA_DIR / 'tasks.jsonl',
        snapshots_dir=DATA_DIR / 'snapshots',
        results_dir=WORKING_DIR / 'results' / name,
        submission_dir=agent_dir,
        models=models,
        sandbox='subprocess',
        timeout_seconds=int(section.get('timeout_seconds', 240)),
        verification_timeout_seconds=int(section.get('verification_timeout_seconds', 300)),
        max_time_minutes=float(section.get('max_time_minutes', 8.0)),
        max_tool_calls=int(section.get('max_tool_calls', 28)),
        max_turns=int(section.get('max_turns', 80)),
        limits=limits,
        generation_constraints=gen_constraints,
        adapter_manifest=adapters,
        context_cache_config={
            'min_tokens': 2048,
            'ttl_seconds': 1800,
            'cache_intervals': 10,
        },
        events_compaction_config={
            'compaction_interval': 15,
            'overlap_size': 2,
            'token_threshold': 14336,
            'event_retention_size': 5,
        },
        graph_dir=DATA_DIR / 'graphs',
        embeddings_dir=DATA_DIR / 'embeddings',
        wheels_dir=DATA_DIR / 'wheels',
        verbose=False,
    )
    evaluator = Evaluator(cfg)
    out_csv = WORKING_DIR / f'results_{name}.csv'
    print(f'\n===== variant {name} | {len(DEV_TASKS)} tasks | '
          f"{section.get('max_tool_calls', 28)} calls / "
          f"{section.get('max_time_minutes', 8.0)} min =====", flush=True)

    for idx, task in enumerate(DEV_TASKS, start=1):
        if (time.time() - started) / 3600.0 > MAX_WALL_HOURS:
            print('wall-clock guard hit, stopping', flush=True)
            break
        t0 = time.time()
        try:
            result = run_sync(evaluator.evaluate_task, task=task, task_index=idx, total_tasks=len(DEV_TASKS))
            row = {
                'variant': name,
                'task': task.instance_id,
                'repo': task.repo,
                'resolved': bool(getattr(result, 'resolved', False)),
                'exit_code': getattr(result, 'test_exit_code', None),
                'patch_chars': len((getattr(result, 'agent_patch', '') or '').strip()),
                'tool_calls': getattr(result, 'tool_calls', None),
                'turns': getattr(result, 'turns', None),
                'agent_seconds': getattr(result, 'duration_seconds', None),
                'wall_seconds': round(time.time() - t0, 1),
                'error': str(getattr(result, 'error', '') or ''),
            }
        except Exception as exc:  # keep the loop alive; record the failure
            row = {
                'variant': name, 'task': task.instance_id, 'repo': task.repo,
                'resolved': False, 'exit_code': None, 'patch_chars': 0,
                'tool_calls': None, 'turns': None, 'agent_seconds': None,
                'wall_seconds': round(time.time() - t0, 1),
                'error': f'{type(exc).__name__}: {exc}',
            }
        rows.append(row)
        pd.DataFrame(rows).to_csv(out_csv, index=False)
        print(f"[{name} {idx}/{len(DEV_TASKS)}] {task.instance_id} "
              f"resolved={row['resolved']} patch={row['patch_chars']} "
              f"calls={row['tool_calls']} agent={row['agent_seconds']}s "
              f"wall={row['wall_seconds']}s err={row['error'][:80]}", flush=True)

print('\ndone', flush=True)
'''

summary_cell = r'''
import pandas as pd
df = pd.DataFrame(rows)
if len(df):
    summary = df.groupby('variant').agg(
        tasks=('task', 'count'),
        resolved=('resolved', 'sum'),
        resolve_rate=('resolved', 'mean'),
        mean_calls=('tool_calls', 'mean'),
        mean_agent_s=('agent_seconds', 'mean'),
        mean_wall_s=('wall_seconds', 'mean'),
        median_wall_s=('wall_seconds', 'median'),
    ).reset_index()
    display(summary)
    display(df[['variant', 'task', 'resolved', 'patch_chars', 'tool_calls', 'agent_seconds', 'wall_seconds', 'error']])
    df.to_csv('/kaggle/working/eval_all_rows.csv', index=False)
    summary.to_csv('/kaggle/working/eval_summary.csv', index=False)
'''


def code_cell(src: str) -> dict:
    return {
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": src.strip("\n").splitlines(keepends=True),
    }


def md_cell(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


nb = {
    "cells": [
        md_cell("# Gemma 4 eval loop — fixed dev set, several submission variants, one vLLM boot\n"),
        md_cell("## 1. Environment + wheelhouse\n"),
        code_cell(env_cell),
        md_cell("## 2. Competition data, fixed dev set, variant bundles\n"),
        code_cell(setup_cell),
        md_cell("## 3. Boot vLLM (31B) once\n"),
        code_cell(vllm_cell),
        md_cell("## 4. Evaluate every variant on the same dev set\n"),
        code_cell(eval_cell),
        md_cell("## 5. Summary\n"),
        code_cell(summary_cell),
    ],
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.13"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

OUT.write_text(json.dumps(nb, indent=1))
print("wrote", OUT, "cells", len(nb["cells"]))
