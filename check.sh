#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
args=(--informal "${INFORMAL:-../kirimasim-formal/target/release/kirimasim-formal}"
      --native "${NATIVE:-../kirimasim-formal-native/build/kirimasim-formal-native}"
      --out "${1:-runs/$(date -u +%Y%m%dT%H%M%SZ)-$$}")
if [[ -n "${KIRIMASIM:-}" ]]; then args+=(--sim "$KIRIMASIM"); fi
python3 -m unittest -q test_runner
python3 run.py "${args[@]}"
