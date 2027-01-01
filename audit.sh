#!/bin/bash
# List archived gate runs; flag FAIL records. Missing-record detection
# needs a report list to compare against, so this is for manual audit.
DIR=${VERIFY_GATE_LOG:-~/workspace/verify-gate-log}
[ -d "$DIR" ] || { echo "ERROR 存档目录不存在: $DIR" >&2; exit 3; }
total=0; fails=0
for f in "$DIR"/*-output.txt; do
  [ -e "$f" ] || continue
  total=$((total+1))
  code=$(grep -o '^exit=[0-9]*' "$f" | cut -d= -f2)
  if [ "$code" != "0" ]; then fails=$((fails+1)); echo "FAIL-RECORD $f exit=$code"; else echo "ok $f"; fi
done
echo "合计 $total 条存档，其中非0退出 $fails 条"
