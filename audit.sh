#!/bin/bash
# List archived gate runs, flag any with exit!=0 reported anyway (manual check)
DIR=${VERIFY_GATE_LOG:-~/workspace/verify-gate-log}
ls "$DIR"/*-output.txt 2>/dev/null | while read f; do
  echo "== $f"; tail -2 "$f"
done
