#!/usr/bin/env bash
# Poll a submission ref until it leaves PENDING, then report. ~1 tiny API call / 10 min.
# Usage: bash tools/watch_submission.sh <ref>
set -uo pipefail
REF="${1:?usage: watch_submission.sh <ref>}"
while true; do
  line=$(kaggle competitions submissions gemma-4-developer-agent 2>/dev/null | grep -E "^\s*${REF}\b" | tr -s ' ')
  if [ -z "$line" ]; then sleep 600; continue; fi
  if ! grep -q "PENDING" <<<"$line"; then
    echo "SCORED: $line"
    exit 0
  fi
  sleep 600
done
