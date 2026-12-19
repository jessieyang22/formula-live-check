"""Why a dead copy matters: change one input and see what the live model does that the pasted copy can't.

For each task, pick the numeric constant (outside the graded cells) that the most graded
formulas reference directly, raise it 10%, and recalculate a copy of the golden workbook.
Count graded cells whose value moves by more than the grader's 1% tolerance. The pasted
copy has no formulas, so every one of those cells is stale in it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter

import openpyxl
from openpyxl.formula import Tokenizer
from openpyxl.formula.tokenizer import Token
from openpyxl.utils.cell import range_boundaries, get_column_letter

from flc.livecheck import answer_cells, classify, formula_text, _find_sheet
from flc.make_variants import DATA, ROOT, WORK, _recalc_copy

SHOCK = 1.10
TOL = 0.01


def _refs(formula: str, here: str):
    """(sheet, cell) for single-cell references in a formula."""
    try:
        items = Tokenizer(formula).items
    except Exception:
        return
    for t in items:
        if t.type != Token.OPERAND or t.subtype != Token.RANGE:
            continue
        v = t.value.replace("$", "")
        if "!" in v:
            sh, ref = v.rsplit("!", 1)
            sh = sh.strip("'")
        else:
            sh, ref = here, v
        if re.fullmatch(r"[A-Za-z]{1,3}\d+", ref):
            yield sh, ref.upper()


def pick_input(wb, cells) -> tuple[str, str] | None:
    graded = set(cells)
    count = Counter()
    for sh, c in cells:
        ws = _find_sheet(wb, sh)
        if ws is None:
            continue
        f = formula_text(ws[c].value)
        if f is None:
            continue
        for ref in set(_refs(f, ws.title)):
            if ref in graded:
                continue
            rws = _find_sheet(wb, ref[0])
            if rws is None:
                continue
            v = rws[ref[1]].value
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v != 0:
                count[(rws.title, ref[1])] += 1
    return count.most_common(1)[0][0] if count else None


def _values(path, cells):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    out = {}
    for sh, c in cells:
        ws = _find_sheet(wb, sh)
        out[(sh, c)] = ws[c].value if ws is not None else None
    wb.close()
    return out


def _moved(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if a == b:
            return False
        if max(abs(a), abs(b)) < 1e-6:
            return False
        return abs(a - b) / max(abs(a), abs(b)) > TOL
    return a != b


def run(category: str) -> dict:
    cat_dir = os.path.join(DATA, category)
    rows = json.load(open(os.path.join(cat_dir, "dataset.json"), encoding="utf-8"))
    done_golden = {}
    out = {}
    for r in rows:
        tid = str(r["id"])
        golden = os.path.join(cat_dir, r["golden_response_path"])
        if golden in done_golden and done_golden[golden]["answer_position"] == r["answer_position"]:
            out[tid] = dict(done_golden[golden]["result"], shared_golden_with=done_golden[golden]["id"])
            continue
        wb = openpyxl.load_workbook(golden, data_only=False)
        cells = answer_cells(r["answer_position"], wb.sheetnames[0])
        live_cells = []
        for sh, c in cells:
            ws = _find_sheet(wb, sh)
            if ws is not None and classify(ws[c].value) == "live":
                live_cells.append((sh, c))
        pick = pick_input(wb, live_cells)
        res = {"live_cells": len(live_cells), "input": None, "moved_cells": 0}
        if pick:
            base = os.path.join(WORK, "shock", category, f"{tid}_base.xlsx")
            shocked = os.path.join(WORK, "shock", category, f"{tid}_shock.xlsx")
            ok1 = _recalc_copy(golden, base)
            ws = wb[pick[0]]
            old = ws[pick[1]].value
            ws[pick[1]].value = old * SHOCK
            os.makedirs(os.path.dirname(shocked), exist_ok=True)
            tmp = shocked + ".src.xlsx"
            wb.save(tmp)
            ok2 = _recalc_copy(tmp, shocked)
            os.remove(tmp)
            if ok1 and ok2:
                a, b = _values(base, live_cells), _values(shocked, live_cells)
                res.update(input=f"'{pick[0]}'!{pick[1]}", input_value=old,
                           moved_cells=sum(1 for k in live_cells if _moved(a[k], b[k])))
            else:
                res["error"] = "recalc failed"
        wb.close()
        out[tid] = res
        done_golden[golden] = {"id": tid, "answer_position": r["answer_position"], "result": res}
        print(category, tid, res, flush=True)
    with open(os.path.join(ROOT, "results", f"shock_{category}.json"), "w") as fp:
        json.dump(out, fp, indent=1, default=str)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    run(ap.parse_args().category)
