#!/bin/bash
# Usage: run_and_archive.sh claims.json [label]
set -u
[ $# -ge 1 ] || { echo "用法: run_and_archive.sh claims.json [label]" >&2; exit 2; }
CLAIMS="$1"; LABEL="${2:-report}"
case "$LABEL" in *[!A-Za-z0-9._-]*) echo "ERROR label 只允许 [A-Za-z0-9._-]" >&2; exit 3;; esac
TS=$(date +%Y%m%d-%H%M%S%z)-$$
DIR=${VERIFY_GATE_LOG:-~/workspace/verify-gate-log}
mkdir -p "$DIR" || { echo "ERROR 存档目录建不了: $DIR" >&2; exit 3; }
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
OUT=$(python3 "$SCRIPT_DIR/verify_gate.py" check "$CLAIMS" 2>&1); CODE=$?
cp -- "$CLAIMS" "$DIR/$TS-$LABEL-claims.json" || { echo "ERROR claims 存档失败" >&2; exit 3; }
{ printf '%s\nexit=%s\nclaims_sha256=%s\nclaims_path=%s\n' "$OUT" "$CODE" "$(sha256sum -- "$CLAIMS" | cut -d' ' -f1)" "$(readlink -f -- "$CLAIMS")"; } > "$DIR/$TS-$LABEL-output.txt" || { echo "ERROR output 存档失败" >&2; exit 3; }
echo "$OUT"; echo "archived: $DIR/$TS-$LABEL-* exit=$CODE"
exit $CODE
