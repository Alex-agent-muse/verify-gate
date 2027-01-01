#!/bin/bash
# Usage: run_and_archive.sh claims.json [label]
# Runs verify-gate, archives claims+output+exit code with timestamp.
set -u
CLAIMS="$1"; LABEL="${2:-report}"
TS=$(date +%Y%m%d-%H%M%S)
DIR=${VERIFY_GATE_LOG:-~/workspace/verify-gate-log}; mkdir -p "$DIR"
OUT=$(python3 $(dirname "$0")/verify_gate.py check "$CLAIMS" 2>&1); CODE=$?
cp "$CLAIMS" "$DIR/$TS-$LABEL-claims.json"
printf '%s\nexit=%s\n' "$OUT" "$CODE" > "$DIR/$TS-$LABEL-output.txt"
echo "$OUT"; echo "archived: $DIR/$TS-$LABEL-* exit=$CODE"
exit $CODE
