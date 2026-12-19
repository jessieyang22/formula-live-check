#!/bin/bash
# Download SpreadsheetBench 2 Verified (MIT, Hugging Face) and the official grader at a pinned commit.
# Nothing from either is committed to this repo.
set -euo pipefail
cd "$(dirname "$0")/.."
DATA_URL="https://huggingface.co/datasets/KAKA22/SpreadsheetBench-v2/resolve/main/spreadsheetbench-v2-verified.zip"
DATA_SHA="217f73179be93137f0c56e33c926e2ac9501398b6db506d2f14c017912d06d1c"
GRADER_REPO="https://github.com/RUCKBReasoning/SpreadsheetBench-2"
GRADER_COMMIT="3f71185636520f659f1edf303bd1b4d5451bb46b"

mkdir -p data vendor
if [ ! -d data/spreadsheetbench-v2-verified ]; then
  curl -sL -o data/verified.zip "$DATA_URL"
  echo "$DATA_SHA  data/verified.zip" | shasum -a 256 -c -
  unzip -q data/verified.zip -d data -x '__MACOSX/*'
fi
if [ ! -d vendor/SpreadsheetBench-2 ]; then
  git clone -q "$GRADER_REPO" vendor/SpreadsheetBench-2
fi
git -C vendor/SpreadsheetBench-2 checkout -q "$GRADER_COMMIT"
echo "data: $(pwd)/data/spreadsheetbench-v2-verified"
echo "grader: $(git -C vendor/SpreadsheetBench-2 rev-parse HEAD)"
