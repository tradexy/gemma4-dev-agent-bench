#!/usr/bin/env bash
# Download + unpack the competition dataset into ./data
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="${ROOT}/data"
COMP="gemma-4-developer-agent"
mkdir -p "${DATA}"

if ! command -v kaggle >/dev/null 2>&1; then
  echo "kaggle CLI not found. Run: make setup" >&2
  exit 1
fi

# Preflight: catch a malformed ~/.kaggle/access_token before the CLI throws.
TOKDIR="${HOME}/.kaggle"
if [ -f "${TOKDIR}/access_token" ] && [ ! -f "${TOKDIR}/kaggle.json" ]; then
  python3 - "${TOKDIR}/access_token" <<'PY' || exit 1
import sys
s = open(sys.argv[1]).read().strip()
problems = []
if not s:
    problems.append("file is empty")
if len(s.splitlines()) > 1 or any(c.isspace() for c in s):
    problems.append(f"contains whitespace/newlines ({len(s.splitlines())} line(s)) - did you paste the wrong thing?")
if not s.startswith("KGAT_"):
    problems.append("does not start with 'KGAT_'")
if problems:
    print("ERROR: ~/.kaggle/access_token is malformed:", file=sys.stderr)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    print("Re-copy ONLY the token (starts with KGAT_) from https://www.kaggle.com/settings/api", file=sys.stderr)
    print("or run: kaggle auth login", file=sys.stderr)
    raise SystemExit(3)
print(f"Token preflight OK ({len(s)} chars)")
PY
fi

echo "== Downloading ${COMP} =="
kaggle competitions download -c "${COMP}" -p "${DATA}" || {
  echo "Download failed. Most common causes:" >&2
  echo "  - rules not accepted (join the competition first)" >&2
  echo "  - identity not verified" >&2
  echo "  - empty/bad token in ~/.kaggle/access_token or ~/.kaggle/kaggle.json" >&2
  echo "    check: wc -c ~/.kaggle/access_token   (must be > 1 byte)" >&2
  exit 1
}

ZIP="${DATA}/${COMP}.zip"
if [ -f "${ZIP}" ]; then
  echo "== Unzipping =="
  unzip -o -q "${ZIP}" -d "${DATA}"
  rm -f "${ZIP}"
fi

# Some dataset archives arrive nested; unpack one more level if needed.
while IFS= read -r inner; do
  echo "== Unzipping nested ${inner} =="
  unzip -o -q "${inner}" -d "$(dirname "${inner}")"
  rm -f "${inner}"
done < <(find "${DATA}" -maxdepth 2 -name '*.zip')

echo "== Done =="
ls -la "${DATA}"
echo "Next: less data/HARNESS_README.md"
