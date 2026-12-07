#!/usr/bin/env python3
"""Harden and patch the Kaggle 4xL4 eval notebook.

Idempotent: replaces all 5 code cells (indices 2, 4, 6, 8, 10) in
tools/gemma4-eval-loop.ipynb and mirrors it into
tools/eval_kernel/gemma4-eval-loop.ipynb.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NB = ROOT / "gemma4-eval-loop.ipynb"
KERNEL_NB = ROOT / "eval_kernel" / "gemma4-eval-loop.ipynb"

CELL2 = r'''import glob
import importlib
import importlib.util
import inspect
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Configure environment variables for offline vLLM serving, LiteLLM routing, and clean logs
os.environ['TRANSFORMERS_NO_TF'] = '1'
os.environ['TRANSFORMERS_NO_FLAX'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['VLLM_NO_USAGE_STATS'] = '1'
os.environ['VLLM_WORKER_MULTIPROC_METHOD'] = 'spawn'
os.environ['VLLM_ENGINE_READY_TIMEOUT_S'] = '1200'
os.environ['VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS'] = '1'
os.environ['NCCL_DEBUG'] = 'WARN'
os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
os.environ['LITELLM_TELEMETRY'] = 'False'
os.environ['LITELLM_LOG'] = 'WARNING'
os.environ['OPENAI_API_KEY'] = os.environ.get('OPENAI_API_KEY', 'EMPTY')
os.environ['LOCAL_API_KEY'] = os.environ.get('LOCAL_API_KEY', 'EMPTY')
os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'
os.environ['OTEL_SDK_DISABLED'] = 'true'
os.environ['OTEL_PYTHON_DISABLED'] = 'true'
os.environ['TERM'] = 'dumb'
os.environ['NO_COLOR'] = '1'
os.environ['RICH_FORCE_TERMINAL'] = '0'
os.environ['TTY_INTERACTIVE'] = '0'


def configure_logging() -> None:
    """Silence verbose third-party loggers."""
    for name in (
        'LiteLLM',
        'LiteLLM Router',
        'LiteLLM Proxy',
        'litellm',
        'httpx',
        'httpcore',
        'openai',
        'urllib3',
        'opentelemetry',
        'opentelemetry.context',
    ):
        lg = logging.getLogger(name)
        lg.setLevel(logging.WARNING)
        if 'litellm' in name.lower():
            lg.propagate = False
            lg.handlers.clear()


configure_logging()

INPUT_ROOT = Path(os.environ.get('KAGGLE_INPUT_ROOT', '/kaggle/input'))
WHEELHOUSE_DIR = INPUT_ROOT / 'datasets/metric/gemma-4-developer-agent-wheelhouse'
if not WHEELHOUSE_DIR.is_dir():
    WHEELHOUSE_DIR = INPUT_ROOT / 'gemma-4-developer-agent-wheelhouse'
assert WHEELHOUSE_DIR.is_dir(), f'Wheelhouse not found at {WHEELHOUSE_DIR}'

# Remove broken cutlass .pth hooks if present
for pth_pattern in (
    '/usr/local/lib/python*/dist-packages/*cutlass*.pth',
    '/usr/local/lib/python*/site-packages/*cutlass*.pth',
):
    for pth in glob.glob(pth_pattern):
        try:
            os.unlink(pth)
        except OSError:
            pass

# Restore PEP 440 '+cu128' wheel filenames stripped by Kaggle dataset uploads
tmp_whl = Path('/tmp/wheelhouse')
shutil.rmtree(tmp_whl, ignore_errors=True)
tmp_whl.mkdir(parents=True, exist_ok=True)
for w in WHEELHOUSE_DIR.glob('*.whl'):
    if 'cutlass' in w.name.lower():
        continue
    target_name = (
        w.name.replace('cu128', '+cu128')
        if ('cu128' in w.name and '+' not in w.name)
        else w.name
    )
    target = tmp_whl / target_name
    if not target.exists():
        try:
            os.symlink(w, target)
        except OSError:
            shutil.copyfile(w, target)

wheels = sorted(str(w) for w in tmp_whl.glob('*.whl'))
assert wheels, f'No installable wheels found under {WHEELHOUSE_DIR}'
print(f'Installing {len(wheels)} wheels from {WHEELHOUSE_DIR}...', flush=True)
subprocess.run(
    [sys.executable, '-m', 'pip', 'install', '-q', '--no-deps', '--force-reinstall', *wheels],
    check=True,
)
importlib.invalidate_caches()
configure_logging()

# Fail-fast GPU & harness import preflight (costs ~1s before spending GPU boot minutes)
import torch

assert torch.cuda.is_available(), 'CUDA GPU not available — enable Kaggle L4x4 accelerator before running.'
gpu_count = torch.cuda.device_count()
gpu_info = []
total_vram_gb = 0.0
for idx in range(gpu_count):
    props = torch.cuda.get_device_properties(idx)
    gb = props.total_memory / (1024 ** 3)
    total_vram_gb += gb
    gpu_info.append(f'{idx}:{props.name} ({gb:.1f} GB)')
print(f'GPUs detected ({gpu_count}, total {total_vram_gb:.1f} GB): ' + ', '.join(gpu_info), flush=True)
assert total_vram_gb >= 15.0, f'Insufficient GPU VRAM ({total_vram_gb:.1f} GB)'

for mod_name in ('yaml', 'pandas', 'litellm', 'vllm', 'adk_submission', 'swegemma'):
    assert importlib.util.find_spec(mod_name) is not None, f'Required package {mod_name!r} missing after wheelhouse install'

if importlib.util.find_spec('starlette') is not None:
    import starlette
    from starlette.routing import Router
    assert 'on_startup' in inspect.signature(Router.__init__).parameters, (
        f'Incompatible starlette {getattr(starlette, "__version__", "?")} missing Router.__init__(on_startup)'
    )
    print(f'Host starlette check OK: {getattr(starlette, "__version__", "?")}', flush=True)

print('Wheelhouse installation and preflight complete.', flush=True)
'''

CELL4 = r'''import json
import os
import re
import shutil
import zipfile
from pathlib import Path
import torch
import yaml
from adk_submission.discovery import discover_declared_models
from swegemma.models import load_tasks

WORKING_DIR = Path(os.environ.get('WORKING_DIR', '/kaggle/working'))
WORKING_DIR.mkdir(parents=True, exist_ok=True)
INPUT_ROOT = Path(os.environ.get('KAGGLE_INPUT_ROOT', '/kaggle/input'))

_data_cands = [
    INPUT_ROOT / 'competitions/gemma-4-developer-agent',
    INPUT_ROOT / 'gemma-4-developer-agent',
]
DATA_DIR = next((p for p in _data_cands if (p / 'tasks.jsonl').is_file()), None)
if DATA_DIR is None:
    DATA_DIR = next(INPUT_ROOT.rglob('tasks.jsonl')).parent
assert (DATA_DIR / 'tasks.jsonl').is_file(), f'tasks.jsonl missing under {DATA_DIR}'

# Locate bundle directory first so run_config.json can set DEV_SET / MAX_TASKS / MAX_WALL_HOURS defaults
_bundle_cands = [
    INPUT_ROOT / 'gemma4-eval-bundles',
    INPUT_ROOT / 'datasets/sudogrep/gemma4-eval-bundles',
]
_probe_files = ('run_config.json', 'variants.json', os.environ.get('DEV_SET', 'dev37.json'), 'dev_tasks.json')
BUNDLE_DIR = next(
    (p for p in _bundle_cands if any((p / f).is_file() for f in _probe_files)),
    None,
)
if BUNDLE_DIR is None:
    found = list(INPUT_ROOT.rglob('variants.json')) or list(INPUT_ROOT.rglob('dev_tasks.json'))
    assert found, f'Bundle directory not found under {INPUT_ROOT}'
    BUNDLE_DIR = found[0].parent

_rc_file = BUNDLE_DIR / 'run_config.json'
RUN_CONFIG = json.loads(_rc_file.read_text(encoding='utf-8')) if _rc_file.is_file() else {}
if RUN_CONFIG:
    print(f'run_config.json: {RUN_CONFIG}', flush=True)

# DEV SET SELECTION (patched): env vars override run_config.json; fail loudly if missing
DEV_SET = os.environ.get('DEV_SET') or str(RUN_CONFIG.get('dev_set') or 'dev37.json')
MAX_TASKS = int(os.environ['MAX_TASKS']) if 'MAX_TASKS' in os.environ else int(RUN_CONFIG.get('max_tasks', 0))  # 0 = whole set

dev_file = BUNDLE_DIR / DEV_SET
assert dev_file.is_file(), (
    f'Requested DEV_SET {DEV_SET!r} not found in {BUNDLE_DIR}. '
    f'Available json files: {sorted(p.name for p in BUNDLE_DIR.glob("*.json"))}'
)
dev = json.loads(dev_file.read_text(encoding='utf-8'))
tasks = load_tasks(DATA_DIR / 'tasks.jsonl')
by_id = {t.instance_id: t for t in tasks}
DEV_TASKS = [by_id[i] for i in dev['task_ids'] if i in by_id]
if MAX_TASKS:
    DEV_TASKS = DEV_TASKS[:MAX_TASKS]
missing_ids = [i for i in dev['task_ids'] if i not in by_id]
assert DEV_TASKS, f'No tasks matched from {dev_file.name}'
print(f'dev set: {dev_file.name} | {len(DEV_TASKS)} tasks | missing ids: {len(missing_ids)}', flush=True)

ROOT_CONFIG_NAMES = ('agent.yaml', 'agent.yml', 'root_agent.yaml', 'root_agent.yml')
ALLOWED_MODEL_NAMES = frozenset({
    'gemma-4-31b-it-qat-w4a16-ct',
    'gemma-4-12b-it-qat-w4a16-ct',
    'gemma-4-e4b-it-qat-w4a16-ct',
    'gemma-4-e2b-it-qat-w4a16-ct',
})
ALLOWED_EXTENSIONS = {'.yaml', '.yml', '.md', '.txt', '.py', '.json', '.safetensors'}
INCLUDE_RE = re.compile(r'!include\s+([^\s#]+)')


class _PreviewIncludeLoader(yaml.SafeLoader):
    def __init__(self, stream):
        self._root = os.path.dirname(stream.name)
        super().__init__(stream)


def _preview_include(loader, node):
    rel_path = loader.construct_scalar(node)
    target = (Path(loader._root) / rel_path).resolve()
    if str(target).endswith(('.yaml', '.yml')):
        with open(target, 'r', encoding='utf-8') as f:
            return yaml.load(f, _PreviewIncludeLoader)
    with open(target, 'r', encoding='utf-8') as f:
        return f.read()


_PreviewIncludeLoader.add_constructor('!include', _preview_include)


def _has_root_config(d: Path) -> bool:
    return any((d / name).is_file() for name in ROOT_CONFIG_NAMES)


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


# Read variants.json first so unused bundles in the dataset aren't unpacked/copied unnecessarily
_sel = BUNDLE_DIR / 'variants.json'
_want_list = None
if _sel.is_file():
    _want_list = json.loads(_sel.read_text(encoding='utf-8'))
    assert isinstance(_want_list, list) and _want_list, f'variants.json must be a non-empty list, got {_want_list!r}'
_want_set = set(_want_list) if _want_list is not None else None

# Unpack candidate directories / zips once and normalize any wrapped submission/ subfolder
VARIANT_DIRS = {}
for src in sorted(p for p in BUNDLE_DIR.iterdir() if p.is_dir() or p.suffix.lower() == '.zip'):
    name = src.stem if src.suffix.lower() == '.zip' else src.name
    if _want_set is not None and name not in _want_set:
        continue
    out = WORKING_DIR / 'variants' / name
    shutil.rmtree(out, ignore_errors=True)
    if src.suffix.lower() == '.zip':
        out.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(src) as zf:
            zf.extractall(out)
    else:
        shutil.copytree(src, out)
    if _has_root_config(out):
        VARIANT_DIRS[name] = out
    elif (out / 'submission').is_dir() and _has_root_config(out / 'submission'):
        VARIANT_DIRS[name] = out / 'submission'

if _want_list is not None:
    missing_vars = [v for v in _want_list if v not in VARIANT_DIRS]
    assert not missing_vars, (
        f'variants.json requests missing bundle(s): {missing_vars}. Discovered: {sorted(VARIANT_DIRS)}'
    )
    VARIANT_DIRS = {v: VARIANT_DIRS[v] for v in _want_list}
    SELECTED_VARIANTS = list(_want_list)
else:
    SELECTED_VARIANTS = sorted(VARIANT_DIRS)
assert SELECTED_VARIANTS, f'No valid submission bundles found under {BUNDLE_DIR}'

# Pre-vLLM validation across EVERY selected variant so config defects never waste GPU minutes
all_models = set()
print('\n===== Pre-Flight Variant Validation & Quota Estimate =====', flush=True)
for vname in SELECTED_VARIANTS:
    vdir = VARIANT_DIRS[vname]
    vroot = vdir.resolve()
    roots = [n for n in ROOT_CONFIG_NAMES if (vdir / n).is_file()]
    assert len(roots) == 1, f'{vname}: expected 1 root config, found {roots}'

    for fp in vdir.rglob('*'):
        if fp.is_symlink():
            assert _is_within(fp.resolve(), vroot), f'{vname}: symlink escapes root: {fp}'
        if not fp.is_file() or fp.name in {'.DS_Store', '.gitkeep'}:
            continue
        assert fp.suffix in ALLOWED_EXTENSIONS, f'{vname}: disallowed extension: {fp.relative_to(vdir)}'
        if fp.suffix in {'.yaml', '.yml'}:
            txt = fp.read_text(encoding='utf-8')
            for inc in INCLUDE_RE.findall(txt):
                target = (fp.parent / inc).resolve()
                assert _is_within(target, vroot), f'{vname}: !include escapes root: {fp.name} -> {inc}'
                assert target.exists(), f'{vname}: missing !include target: {fp.name} -> {inc}'

    dmodels = set(discover_declared_models(vdir))
    assert len(dmodels) == 1, f'{vname}: expected 1 declared model, got {sorted(dmodels)}'
    dm = next(iter(dmodels))
    assert dm in ALLOWED_MODEL_NAMES, f'{vname}: unsupported model {dm!r}'
    all_models.add(dm)

    eval_path = next((vdir / n for n in ('eval_config.yaml', 'eval_config.yml') if (vdir / n).is_file()), None)
    eval_sec = {}
    if eval_path is not None:
        raw_ev = yaml.safe_load(eval_path.read_text(encoding='utf-8')) or {}
        eval_sec = raw_ev.get('evaluation', raw_ev)
        bad_nulls = [k for k, v in eval_sec.items() if v is None]
        assert not bad_nulls, f'{vname}: null values in {eval_path.name}: {bad_nulls}'

    with open(vdir / roots[0], 'r', encoding='utf-8') as f:
        root_doc = yaml.load(f, _PreviewIncludeLoader) or {}

    # Validate sub_agents[*].config_path and tools[*].agent_tool.config_path + collect all agent configs
    agent_cfgs = []
    for yfp in sorted(vdir.rglob('*')):
        if not yfp.is_file() or yfp.suffix not in {'.yaml', '.yml'}:
            continue
        with open(yfp, 'r', encoding='utf-8') as yf:
            ydoc = yaml.load(yf, _PreviewIncludeLoader) or {}
        if not isinstance(ydoc, dict):
            continue
        for sa in ydoc.get('sub_agents') or []:
            if isinstance(sa, dict) and sa.get('config_path'):
                sa_t = (yfp.parent / sa['config_path']).resolve()
                assert _is_within(sa_t, vroot), f'{vname}: sub_agents.config_path escapes root: {yfp.name} -> {sa["config_path"]}'
                assert sa_t.is_file(), f'{vname}: missing sub_agents.config_path: {yfp.name} -> {sa["config_path"]}'
        for tl in ydoc.get('tools') or []:
            if isinstance(tl, dict) and isinstance(tl.get('agent_tool'), dict) and tl['agent_tool'].get('config_path'):
                at_cp = tl['agent_tool']['config_path']
                at_t = (yfp.parent / at_cp).resolve()
                assert _is_within(at_t, vroot), f'{vname}: agent_tool.config_path escapes root: {yfp.name} -> {at_cp}'
                assert at_t.is_file(), f'{vname}: missing agent_tool.config_path: {yfp.name} -> {at_cp}'
        if 'model' in ydoc or 'generate_content_config' in ydoc or 'instruction' in ydoc:
            agent_cfgs.append((yfp.relative_to(vdir).as_posix(), ydoc))

    max_outs = []
    temps = []
    thinks = []
    inc_thoughts = []
    for rel_y, acfg in agent_cfgs:
        gen_cfg = acfg.get('generate_content_config') or {}
        tcfg = gen_cfg.get('thinking_config') or {}
        max_out = gen_cfg.get('max_output_tokens')
        if max_out is not None:
            max_outs.append(int(max_out))
            if int(max_out) > 8192:
                print(
                    f'WARNING [{vname}:{rel_y}]: max_output_tokens={max_out} > 8192 risks ContextWindowExceededError under 32768 max_model_len!',
                    flush=True,
                )
        if 'temperature' in gen_cfg:
            temps.append(gen_cfg['temperature'])
        if 'thinking_budget' in tcfg:
            thinks.append(tcfg['thinking_budget'])
        if 'include_thoughts' in tcfg:
            inc_thoughts.append(tcfg['include_thoughts'])

    arch = root_doc.get('agent_class', 'LlmAgent')
    if root_doc.get('sub_agents'):
        arch = f"{arch}({len(root_doc['sub_agents'])})"
    tool_desc = f"{len(root_doc.get('tools') or [])}" if not root_doc.get('sub_agents') else '/'.join(
        str(len(c.get('tools') or [])) for r_p, c in agent_cfgs if r_p != roots[0] and ('tools' in c)
    ) or str(len(root_doc.get('tools') or []))
    print(
        f'  {vname}: arch={arch} model={dm} tools={tool_desc} '
        f'calls={eval_sec.get("max_tool_calls", "?")} min={eval_sec.get("max_time_minutes", "?")} '
        f'cmd={eval_sec.get("timeout_seconds", "?")}s '
        f'T={temps[0] if len(set(temps)) == 1 else (temps or "?")} '
        f'max_out={max_outs[0] if len(set(max_outs)) == 1 else (max_outs or "?")} '
        f'think={thinks[0] if len(set(thinks)) == 1 else (thinks or "?")} '
        f'inc_thoughts={inc_thoughts[0] if len(set(inc_thoughts)) == 1 else (inc_thoughts or "?")}',
        flush=True,
    )

assert len(all_models) == 1, f'All selected variants must share one base model, got {sorted(all_models)}'
base_model = next(iter(all_models))
total_vram_gb = sum(torch.cuda.get_device_properties(i).total_memory / (1024 ** 3) for i in range(torch.cuda.device_count()))
if '31b' in base_model:
    assert total_vram_gb >= 45.0, (
        f'{base_model} requires >= 45 GB VRAM (Kaggle 4xL4 has ~96 GB), only {total_vram_gb:.1f} GB detected!'
    )

est_wall_per_var_h = round(len(DEV_TASKS) * 330.0 / 3600.0 + 0.15, 2)
est_total_wall_h = round(0.15 + len(SELECTED_VARIANTS) * (len(DEV_TASKS) * 330.0 / 3600.0), 2)
est_quota_2x_h = round(est_total_wall_h * 2.0, 2)
print(
    f'Estimated 4xL4 runtime for {len(SELECTED_VARIANTS)} variant(s) × {len(DEV_TASKS)} tasks: '
    f'~{est_total_wall_h}h wall (~{est_quota_2x_h}h Kaggle 2x GPU quota; single-var ~{est_wall_per_var_h}h wall)',
    flush=True,
)
AGENT_DIR = VARIANT_DIRS[SELECTED_VARIANTS[0]]
print('variants:', SELECTED_VARIANTS, flush=True)
print('boot variant:', AGENT_DIR, flush=True)
'''

CELL6 = r'''import os
import re
import time
from pathlib import Path
import litellm
import torch
from adk_submission import VllmConfig, VllmServer, discover_adapters
from adk_submission.discovery import discover_declared_models
from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS

litellm.drop_params = True

ALLOWED_MODEL_NAMES = frozenset({
    'gemma-4-31b-it-qat-w4a16-ct',
    'gemma-4-12b-it-qat-w4a16-ct',
    'gemma-4-e4b-it-qat-w4a16-ct',
    'gemma-4-e2b-it-qat-w4a16-ct',
})
MODEL_VLLM_EXTRA_ARGS = {
    'gemma-4-12b-it-qat-w4a16-ct': (
        '--hf-overrides',
        '{"architectures": ["Gemma4ForCausalLM"], "model_type": "gemma4"}',
    ),
}
_SAFE_PATH_COMPONENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*')
INFERENCE_API_KEY = os.environ.get('LOCAL_API_KEY', 'EMPTY')

declared_models = discover_declared_models(AGENT_DIR)
assert len(declared_models) == 1, f'Expected exactly 1 declared model, got: {sorted(declared_models)}'
declared_model = next(iter(declared_models))
assert declared_model in ALLOWED_MODEL_NAMES, f'Unsupported model {declared_model!r}. Allowed: {sorted(ALLOWED_MODEL_NAMES)}'

_in_root = Path(os.environ.get('KAGGLE_INPUT_ROOT', '/kaggle/input'))
_model_cands = [
    _in_root / f'models/google/gemma-4/other/{declared_model}/2',
    _in_root / f'gemma-4/other/{declared_model}/2',
]
MODEL_PATH = next((p for p in _model_cands if p.exists()), _model_cands[0])
assert MODEL_PATH.exists(), f'Model weights not found at {MODEL_PATH}. Ensure the model input is attached.'

adapters = discover_adapters(str(AGENT_DIR), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
adapter_map = getattr(adapters, 'adapters', None) or {}
for vname in SELECTED_VARIANTS:
    ad_v = discover_adapters(str(VARIANT_DIRS[vname]), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
    ad_v_map = getattr(ad_v, 'adapters', None) or {}
    for ad_name in ad_v_map:
        assert _SAFE_PATH_COMPONENT.fullmatch(ad_name), (
            f'Unsafe adapter name {ad_name!r} in {vname}: must match [A-Za-z0-9][A-Za-z0-9._-]*'
        )
    missing_ad = set(ad_v_map) - set(adapter_map)
    assert not missing_ad, f'Variant {vname} references adapters {sorted(missing_ad)} absent from boot variant'

detected_ranks = [
    r for info in adapter_map.values() if (r := getattr(info, 'rank', None)) is not None and r > 0
]

gpu_count = torch.cuda.device_count() if torch.cuda.is_available() else 1
tp_size = 4 if gpu_count >= 4 else (2 if gpu_count >= 2 else 1)

if 'server_instance' in globals() and server_instance is not None:
    server_instance.stop()

t_vllm = time.time()
vllm_cfg = VllmConfig(
    model=str(MODEL_PATH),
    port=8000,
    host='127.0.0.1',
    tool_call_parser='gemma4',
    reasoning_parser='gemma4',
    max_model_len=32768,
    dtype='bfloat16' if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else 'auto',
    gpu_memory_utilization=0.90,
    enable_auto_tool_choice=True,
    enable_lora=bool(adapter_map),
    max_loras=max(1, len(adapter_map)),
    max_lora_rank=max(detected_ranks) if detected_ranks else 128,
    scheduler_reserve_full_isl=False,
    tensor_parallel_size=tp_size,
    startup_timeout=60 * 20,
    extra_args=MODEL_VLLM_EXTRA_ARGS.get(declared_model, ()),
)
server_instance = VllmServer(vllm_cfg, adapter_manifest=adapters)
server_instance.start()
vllm_boot_s = round(time.time() - t_vllm, 1)
print(f'vLLM server started on {server_instance.base_url} (tp={tp_size}) in {vllm_boot_s}s', flush=True)

# Register model and LoRA adapter aliases for Google ADK
models = server_instance.create_model_registry(
    aliases=[declared_model],
    model_prefix='openai/',
    api_key=INFERENCE_API_KEY,
)
'''

CELL8 = r'''import asyncio
import concurrent.futures
import os
import time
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
        (c for n in ('eval_config.yaml', 'eval_config.yml') if (c := agent_dir / n).is_file()),
        None,
    )
    if cfg_file is None:
        return {}
    raw = yaml.safe_load(cfg_file.read_text(encoding='utf-8')) or {}
    return raw.get('evaluation', raw)


def _clean_str(val) -> str:
    """Normalize NaN/None values from resumed CSVs cleanly to empty string."""
    if val is None or bool(pd.isna(val)):
        return ''
    s = str(val).strip()
    return '' if s.lower() == 'nan' else s


# EVAL LOOP (hardened): isolated per-variant CSVs, MAX_WALL_HOURS guard (env > run_config.json > 7.8), guaranteed vLLM stop
_rc = globals().get('RUN_CONFIG') or {}
MAX_WALL_HOURS = float(os.environ['MAX_WALL_HOURS']) if 'MAX_WALL_HOURS' in os.environ else float(_rc.get('max_wall_hours', 7.8))
RESUME = os.environ.get('RESUME', '1') == '1'

all_rows = []
started = time.time()
wall_hit = False

try:
    for name in SELECTED_VARIANTS:
        agent_dir = VARIANT_DIRS[name]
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

        var_rows = []
        done = set()
        if RESUME and out_csv.is_file():
            prev = pd.read_csv(out_csv)
            if 'task' in prev.columns and len(prev):
                if 'variant' in prev.columns:
                    prev = prev[prev['variant'].astype(str) == name].copy()
                if 'error' in prev.columns:
                    prev['error'] = prev['error'].apply(_clean_str)
                done = set(prev['task'].astype(str))
                var_rows = prev.to_dict('records')
                print(f'[{name}] resume: {len(done)} rows already in {out_csv.name}', flush=True)

        print(
            f'\n===== variant {name} | {len(DEV_TASKS)} tasks | '
            f"{section.get('max_tool_calls', 28)} calls / "
            f"{section.get('max_time_minutes', 8.0)} min / "
            f"cmd {section.get('timeout_seconds', 240)}s =====",
            flush=True,
        )

        try:
            for idx, task in enumerate(DEV_TASKS, start=1):
                if task.instance_id in done:
                    continue
                if (time.time() - started) / 3600.0 > MAX_WALL_HOURS:
                    print('wall-clock guard hit; breaking cleanly (re-run to resume)', flush=True)
                    wall_hit = True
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
                        'error': _clean_str(getattr(result, 'error', '')),
                    }
                except Exception as exc:  # keep the loop alive; record the failure
                    row = {
                        'variant': name,
                        'task': task.instance_id,
                        'repo': task.repo,
                        'resolved': False,
                        'exit_code': None,
                        'patch_chars': 0,
                        'tool_calls': None,
                        'turns': None,
                        'agent_seconds': None,
                        'wall_seconds': round(time.time() - t0, 1),
                        'error': f'{type(exc).__name__}: {exc}',
                    }
                var_rows.append(row)
                pd.DataFrame(var_rows).to_csv(out_csv, index=False)
                elapsed_h = (time.time() - started) / 3600.0
                print(
                    f"[{name} {idx}/{len(DEV_TASKS)}] {task.instance_id} "
                    f"resolved={row['resolved']} patch={row['patch_chars']} "
                    f"calls={row['tool_calls']} agent={row['agent_seconds']}s "
                    f"wall={row['wall_seconds']}s quota_2x~{elapsed_h * 2.0:.2f}h err={row['error'][:80]}",
                    flush=True,
                )
        finally:
            all_rows.extend(var_rows)
            if all_rows:
                pd.DataFrame(all_rows).to_csv(WORKING_DIR / 'eval_all_rows.csv', index=False)

        if wall_hit:
            break
finally:
    if 'server_instance' in globals() and server_instance is not None:
        server_instance.stop()
        print('vLLM server stopped cleanly.', flush=True)

rows = all_rows
print('\ndone', flush=True)
'''

CELL10 = r'''import pandas as pd


def _clean_str_col(val) -> str:
    if val is None or bool(pd.isna(val)):
        return ''
    s = str(val).strip()
    return '' if s.lower() == 'nan' else s


_rows_src = globals().get('all_rows') or globals().get('rows') or []
df = pd.DataFrame(_rows_src)
if not len(df) and (WORKING_DIR / 'eval_all_rows.csv').is_file():
    df = pd.read_csv(WORKING_DIR / 'eval_all_rows.csv')

if len(df):
    df['resolved'] = df['resolved'].astype(bool)
    df['error'] = df['error'].apply(_clean_str_col) if 'error' in df.columns else ''

    def status(r):
        if r['resolved']:
            return 'resolved'
        if not int(r.get('patch_chars') or 0):
            return 'error' if _clean_str_col(r.get('error', '')) else 'no_patch'
        return 'tests_failed'

    df['status'] = df.apply(status, axis=1)
    df['empty_patch'] = df['patch_chars'].fillna(0).astype(int) == 0
    df['has_error'] = df['error'] != ''
    df['ctx_error'] = df['error'].str.contains('ContextWindow', case=False, na=False)
    df['timeout_err'] = df['error'].str.contains('timeout|exceeded session timeout', case=False, na=False)
    df['exit2'] = pd.to_numeric(df['exit_code'], errors='coerce') == 2

    summary = df.groupby('variant', sort=False).agg(
        tasks=('task', 'count'),
        resolved=('resolved', 'sum'),
        resolve_rate=('resolved', 'mean'),
        mean_calls=('tool_calls', 'mean'),
        mean_agent_s=('agent_seconds', 'mean'),
        mean_wall_s=('wall_seconds', 'mean'),
        median_wall_s=('wall_seconds', 'median'),
        empty_patches=('empty_patch', 'sum'),
        timeouts=('timeout_err', 'sum'),
        ctx_errors=('ctx_error', 'sum'),
        exit_code_2=('exit2', 'sum'),
    ).reset_index()
    summary['proj_120_h'] = (summary['mean_agent_s'] * 120.0 / 3600.0).round(2)
    summary['proj_120_wall_h'] = (summary['mean_wall_s'] * 120.0 / 3600.0 + 0.25).round(2)
    summary['safe_12h'] = summary['proj_120_wall_h'] <= 10.5

    if 'display' in globals():
        display(summary)
        display(df.groupby(['variant', 'status']).size().unstack(fill_value=0))
        display(df[['variant', 'task', 'status', 'exit_code', 'patch_chars', 'tool_calls',
                    'agent_seconds', 'wall_seconds', 'error']])
    else:
        print(summary.to_string(index=False))

    # Paired win/loss matrix across shared tasks when >= 2 variants ran
    variants_seen = list(summary['variant'])
    if len(variants_seen) >= 2:
        piv = df.pivot(index='task', columns='variant', values='resolved')
        print('\n===== Paired Variant Diffs (shared tasks) =====', flush=True)
        for i in range(len(variants_seen)):
            for j in range(i + 1, len(variants_seen)):
                va, vb = variants_seen[i], variants_seen[j]
                both = piv[[va, vb]].dropna()
                if not len(both):
                    continue
                gained = sorted(both.index[(~both[va].astype(bool)) & both[vb].astype(bool)].tolist())
                lost = sorted(both.index[both[va].astype(bool) & (~both[vb].astype(bool))].tolist())
                print(f'{vb} vs {va} ({len(both)} shared): +{len(gained)} {gained} | -{len(lost)} {lost}', flush=True)

    df.to_csv(WORKING_DIR / 'eval_all_rows.csv', index=False)
    summary.to_csv(WORKING_DIR / 'eval_summary.csv', index=False)
    df[df['status'] != 'resolved'].to_csv(WORKING_DIR / 'failures.csv', index=False)
'''

REPLACEMENTS = {2: CELL2, 4: CELL4, 6: CELL6, 8: CELL8, 10: CELL10}


def patch_notebook(nb_path: Path, mirror_path: Path | None = None) -> int:
    nb = json.loads(nb_path.read_text(encoding='utf-8'))
    for idx, src in REPLACEMENTS.items():
        cell = nb['cells'][idx]
        assert cell['cell_type'] == 'code', (idx, cell['cell_type'])
        lines = src.rstrip('\n').split('\n')
        cell['source'] = [ln + '\n' for ln in lines[:-1]] + [lines[-1]]
    nb_path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    if mirror_path is not None and mirror_path != nb_path:
        mirror_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(nb_path, mirror_path)
    return 0


def main() -> int:
    patch_notebook(NB, KERNEL_NB)
    print(f'patched cells {sorted(REPLACEMENTS)} -> {NB} and {KERNEL_NB}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
