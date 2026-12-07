#!/usr/bin/env bash
# Install tooling and check Kaggle credentials. Does NOT upload anything.
set -euo pipefail

echo "== Installing kaggle CLI + PyYAML =="
python3 -m pip install --upgrade --quiet kaggle PyYAML

echo "== Checking credentials =="
found=""
for f in "${HOME}/.kaggle/access_token" "${HOME}/.kaggle/access_token.txt" "${HOME}/.kaggle/kaggle.json"; do
  if [ -f "$f" ]; then found="$f"; fi
done

if [ -n "$found" ]; then
  chmod 600 "$found"
  if [ -z "$(tr -d '[:space:]' < "$found")" ]; then
    echo "WARNING: $found exists but is EMPTY. Re-save your token."
  else
    echo "Found credentials at $found"
  fi
else
  cat <<'EOF'
No Kaggle credentials found. Use ONE of these:

  Option A - new token (starts with KGAT_): copy it, then
    mkdir -p ~/.kaggle && chmod 700 ~/.kaggle
    pbpaste > ~/.kaggle/access_token
    chmod 600 ~/.kaggle/access_token

  Option B - classic token: download kaggle.json, then
    mkdir -p ~/.kaggle && mv ~/Downloads/kaggle.json ~/.kaggle/kaggle.json
    chmod 600 ~/.kaggle/kaggle.json

  Option C - browser OAuth flow:
    kaggle auth login

Before `make data` you must also:
  - verify your identity on Kaggle, and
  - accept the competition rules on the competition page.
EOF
fi
