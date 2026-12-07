#!/usr/bin/env bash
# Unzip the already-downloaded competition zip and remove it to reclaim space.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="${ROOT}/data"
ZIP="${DATA}/gemma-4-developer-agent.zip"
MARKER="${ZIP}.kaggle-partial"

[ -f "${ZIP}" ] || { echo "zip not found: ${ZIP}" >&2; exit 1; }
if [ -f "${MARKER}" ]; then
  echo "WARNING: ${MARKER} exists -> download may be incomplete." >&2
  echo "Re-run: kaggle competitions download -c gemma-4-developer-agent -p data" >&2
  exit 1
fi

echo "== Unzipping (needs ~22 GB; peak zip+extracted ~43 GB) =="
unzip -o -q "${ZIP}" -d "${DATA}"

# Nested archives, if any.
while IFS= read -r inner; do
  echo "== Unzipping nested ${inner} =="
  unzip -o -q "${inner}" -d "$(dirname "${inner}")"
  rm -f "${inner}"
done < <(find "${DATA}" -maxdepth 2 -name '*.zip' ! -path "${ZIP}")

rm -f "${ZIP}"
echo "== Done =="
ls -la "${DATA}"
echo "Next: python scripts/inspect_tasks.py"
