#!/usr/bin/env bash
# Submit a built zip. Kaggle requires the uploaded file to be named submission.zip.
set -euo pipefail
zip="${1:?usage: submit.sh <dist/foo.zip> [message]}"
msg="${2:-$(basename "$zip" .zip)}"
[[ -f "$zip" ]] || { echo "no such file: $zip" >&2; exit 1; }
tmp="$(mktemp -d)"
cp "$zip" "$tmp/submission.zip"
kaggle competitions submit -c gemma-4-developer-agent -f "$tmp/submission.zip" -m "$msg"
