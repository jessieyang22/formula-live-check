#!/bin/bash
# Grade each submission variant with the OFFICIAL SpreadsheetBench 2 grader (pinned commit, see fetch.sh).
# No Docker here, so the grader's documented host-LibreOffice fallback is used (SSB_ALLOW_HOST_LO=1).
# Usage: bash scripts/grade.sh <Category> [variant ...]
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
CAT="$1"; shift
VARIANTS=("$@"); [ ${#VARIANTS[@]} -eq 0 ] && VARIANTS=(resaved pasted unchanged)
export SSB_DATA_ROOT="$ROOT/data/spreadsheetbench-v2-verified"
export SSB_ALLOW_HOST_LO=1
export SSB_RECALC_DIR="$ROOT/work/recalc"
PY="$ROOT/.venv/bin/python"
mkdir -p "$ROOT/work/grader_runs" "$ROOT/results/grader"
REUSE="${REUSE_DATASET:+--skip-dataset-recalc}"
for V in "${VARIANTS[@]}"; do
  OUT="$ROOT/work/submissions/$CAT/$V"
  ( cd "$ROOT/work/grader_runs" && PATH="$ROOT/.venv/bin:$PATH" bash "$ROOT/vendor/SpreadsheetBench-2/evaluation/run.sh" \
      --model "$V" --dataset "$CAT" --outputs-dir "$OUT" --workers 1 $REUSE --no-emit-cells )
  cp "$ROOT/work/grader_runs/results/$CAT/${V}_${CAT}__regression.json" "$ROOT/results/grader/${CAT}_${V}${SUFFIX:-}.json"
  REUSE="--skip-dataset-recalc"
done
