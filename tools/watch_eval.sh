#!/usr/bin/env bash
# Wait for the eval kernel to finish, then pull its output locally.
# Usage: bash tools/watch_eval.sh [outdir]
set -uo pipefail
OUT="${1:-research/eval_run4}"
K="sudogrep/gemma4-eval-loop"
mkdir -p "$OUT"
while true; do
  st=$(kaggle kernels status "$K" 2>&1 | tail -1)
  case "$st" in
    *RUNNING*|*PENDING*|*QUEUED*) sleep 300 ;;
    *) echo "final: $st"; break ;;
  esac
done
kaggle kernels output "$K" -p "$OUT" -o >/dev/null 2>&1
ls -la "$OUT" | head -20
[ -f "$OUT/eval_summary.csv" ] && cat "$OUT/eval_summary.csv"
