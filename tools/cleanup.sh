#!/usr/bin/env bash
# Trim the workspace. Dry run by default; pass --apply to delete.
# See PLAN.md §11 for what each path is and how to rebuild it.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
APPLY="${1:-}"
TARGETS=(
  "data"                                   # 21 GB, rebuild: make data
  "demo/results"                           # ~2 GB, rebuild: bash demo/run_all.sh
  "research/eval_run1" "research/eval_run2" # superseded local eval sessions
  "research/eval_run3" "research/eval_run4" "research/eval_run5"
  "research/mobius" "research/small_lb"
)
echo "workspace: $(du -sh . | cut -f1)"
for t in "${TARGETS[@]}"; do
  [ -e "$t" ] || continue
  printf "  %-22s %s\n" "$t" "$(du -sh "$t" 2>/dev/null | cut -f1)"
  [ "$APPLY" = "--apply" ] && rm -rf "$t"
done
echo
echo "keep: submissions/v19_* submissions/v24_* submissions/v25_* dist/*v19* dist/*v24* notes/ PLAN.md README.md"
[ "$APPLY" = "--apply" ] || echo "(dry run — pass --apply to delete)"
