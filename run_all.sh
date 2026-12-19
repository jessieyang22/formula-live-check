#!/bin/bash
# Full reproduction. Needs Python 3.12, LibreOffice (soffice), git, curl. About 1 to 2 hours on a laptop.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3.12 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
bash scripts/fetch.sh
for CAT in Template Financial_Model; do
  .venv/bin/python -m flc.make_variants --category "$CAT"
  .venv/bin/python -m flc.run_livecheck --category "$CAT"
  .venv/bin/python -m flc.shock --category "$CAT"
  bash scripts/grade.sh "$CAT"
done
.venv/bin/python -m flc.summarize
.venv/bin/python -m pytest -q tests
