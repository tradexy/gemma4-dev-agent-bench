#!/usr/bin/env bash
# Guarded submit for the final week. One candidate, one press, operator approval assumed.
#   bash tools/ship.sh dist/<zip> "<description>"
# Refuses when a submission is already PENDING, prints what will be sent, asks for typed confirmation.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

ZIP="${1:-}"; DESC="${2:-}"
[ -n "$ZIP" ] && [ -f "$ZIP" ] || { echo "usage: bash tools/ship.sh dist/<zip> \"<description>\""; exit 2; }
[ -n "$DESC" ] || { echo "refusing: a description is required (it is the run label)"; exit 2; }

echo "== kaggle slot"
if ! python3 tools/_slot.py; then
  rc=$?
  echo "REFUSING: slot not free (pending submission, or the check itself failed)."
  exit 3
fi

echo
echo "== candidate"
echo "  file:   $ZIP"
shasum -a 256 "$ZIP" | sed 's/^/  sha256: /'
unzip -l "$ZIP" | awk 'NR>3 && $4 {printf "    %8s  %s\n", $1, $4}'
ROOTCFG=$(unzip -l "$ZIP" | awk '{print $4}' | grep -cE '^(agent|root_agent)\.(ya?ml)$')
[ "$ROOTCFG" -ge 1 ] || { echo "REFUSING: no root agent.yaml inside the zip"; exit 4; }

echo
echo "== about to submit"
echo "  desc: $DESC"
printf 'type "yes" to submit: '
read -r ANSWER
[ "$ANSWER" = "yes" ] || { echo "aborted"; exit 1; }

bash tools/submit.sh "$ZIP" "$DESC"
echo
echo "== after submit"
python3 tools/_slot.py || true
echo "Now: confirm both finals are still selected on My Submissions."
