"""Build three kinds of submission for every task, in the grader's <id>_output.xlsx layout.

  resaved    the golden workbook, opened and saved by openpyxl (control for the save path)
  pasted     the golden workbook after recalculation, with EVERY formula replaced by its value
  unchanged  the task's input workbook, untouched (negative control)

The pasted copy is what an agent produces if it computes the answers somewhere else
(Python, its head, a scratch sheet) and types the numbers in.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys

import openpyxl

from flc.livecheck import formula_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "spreadsheetbench-v2-verified")
WORK = os.path.join(ROOT, "work")
GRADER_EVAL = os.path.join(ROOT, "vendor", "SpreadsheetBench-2", "evaluation")


def _recalc_copy(src: str, dst: str) -> bool:
    """Recalculate a copy of src with the host LibreOffice, using the grader's own recalc code."""
    sys.path.insert(0, GRADER_EVAL)
    os.environ.setdefault("SSB_ALLOW_HOST_LO", "1")
    import recalc  # noqa: E402  (the official grader's module)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    try:
        recalc._convert_recalc_inplace([dst])
        return True
    except Exception as e:  # pragma: no cover - engine failure is recorded, not hidden
        print(f"[recalc failed] {src}: {e}", file=sys.stderr)
        return False


def paste_values(recalced_path: str, out_path: str) -> dict:
    """Replace every formula in the workbook by its cached value. Returns counts."""
    wb_f = openpyxl.load_workbook(recalced_path, data_only=False)
    wb_v = openpyxl.load_workbook(recalced_path, data_only=True)
    n_formulas = n_none = 0
    for ws in wb_f.worksheets:
        wv = wb_v[ws.title]
        for row in ws.iter_rows():
            for cell in row:
                if formula_text(cell.value) is None:
                    continue
                n_formulas += 1
                v = wv[cell.coordinate].value
                if v is None:
                    n_none += 1
                cell.value = v
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb_f.save(out_path)
    return {"formulas_replaced": n_formulas, "formulas_without_cached_value": n_none}


def resave(src: str, out_path: str):
    wb = openpyxl.load_workbook(src, data_only=False)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb.save(out_path)


def mirror_path(category: str, rel: str) -> str:
    """The grader's own recalculated copy of a dataset file (written by scripts/grade.sh)."""
    return os.path.join(WORK, "recalc", f"dataset_spreadsheetbench-v2-verified_{category}", rel)


def build_pasted_from_mirror(category: str) -> dict:
    """Rebuild only the pasted variant, taking values from the grader's own recalculated golden.

    Circular (iterative) models can settle at slightly different fixed points in two separate
    LibreOffice runs. Using the grader's own recalculated golden removes that engine noise, so
    the pasted copy carries the very values the grader compares against.
    """
    cat_dir = os.path.join(DATA, category)
    rows = json.load(open(os.path.join(cat_dir, "dataset.json"), encoding="utf-8"))
    log = {}
    for r in rows:
        tid = str(r["id"])
        src = mirror_path(category, r["golden_response_path"])
        dst = os.path.join(WORK, "submissions", category, "pasted", f"{tid}_output.xlsx")
        log[tid] = {"id": tid, "source": "grader_recalc_mirror", **paste_values(src, dst)}
        print(category, tid, log[tid], flush=True)
    with open(os.path.join(ROOT, "results", f"variants_pasted_{category}.json"), "w") as fp:
        json.dump(log, fp, indent=2)
    return log


def build(category: str, limit: int | None = None) -> dict:
    cat_dir = os.path.join(DATA, category)
    rows = json.load(open(os.path.join(cat_dir, "dataset.json"), encoding="utf-8"))
    if limit:
        rows = rows[:limit]
    log = {}
    recalced_cache: dict[str, str | None] = {}
    for r in rows:
        tid = str(r["id"])
        golden = os.path.join(cat_dir, r["golden_response_path"])
        inp = os.path.join(cat_dir, r["spreadsheet_path"])
        out = {v: os.path.join(WORK, "submissions", category, v, f"{tid}_output.xlsx")
               for v in ("resaved", "pasted", "unchanged")}
        entry = {"id": tid}
        resave(golden, out["resaved"])
        os.makedirs(os.path.dirname(out["unchanged"]), exist_ok=True)
        shutil.copyfile(inp, out["unchanged"])
        if golden not in recalced_cache:
            key = hashlib.sha1(golden.encode()).hexdigest()[:12]
            dst = os.path.join(WORK, "golden_recalc", category, f"{key}.xlsx")
            recalced_cache[golden] = dst if _recalc_copy(golden, dst) else None
        rc = recalced_cache[golden]
        if rc is None:
            entry["pasted_error"] = "golden recalc failed"
        else:
            entry.update(paste_values(rc, out["pasted"]))
        log[tid] = entry
        print(category, tid, entry, flush=True)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", f"variants_{category}.json"), "w") as fp:
        json.dump(log, fp, indent=2)
    return log


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True, choices=["Template", "Financial_Model", "Debugging"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--pasted-from-mirror", action="store_true",
                    help="rebuild the pasted variant from the grader's recalculated golden (run after grade.sh)")
    a = ap.parse_args()
    if a.pasted_from_mirror:
        build_pasted_from_mirror(a.category)
    else:
        build(a.category, a.limit)
