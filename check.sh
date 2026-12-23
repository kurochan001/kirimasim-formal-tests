#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == --self-test && $# == 1 ]]; then
  exec python3 -m unittest discover -v
fi
args=()
runner=run.py
case "${1:-}" in
  --all)
    runner=regression.py
    shift
    ;;
  --budget)
    runner=budget.py
    shift
    ;;
  --extended|--fifo|--bus|--burst|--reset|--bounds|--prefix|--vectors|--vectors-both|--operators|--properties)
    args+=("$1")
    shift
    ;;
esac
if [[ $# -gt 1 || "${1:-}" == -* ]]; then
  echo "Usage: ./check.sh [--all|--extended|--fifo|--bus|--burst|--reset|--bounds|--prefix|--vectors|--vectors-both|--operators|--properties|--budget] [NEW_DIR] | ./check.sh --self-test" >&2
  exit 2
fi
args+=(--informal "${INFORMAL:-../kirimasim-formal/target/release/kirimasim-formal}"
       --native "${NATIVE:-../kirimasim-formal-native/build/kirimasim-formal-native}"
       --out "${1:-runs/$(date -u +%Y%m%dT%H%M%SZ)-$$}")
if [[ -n "${KIRIMASIM:-}" ]]; then args+=(--sim "$KIRIMASIM"); fi
python3 -m unittest discover -q
exec python3 "$runner" "${args[@]}"
