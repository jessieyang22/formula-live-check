"""Formula liveness check for spreadsheet-agent graders.

A value-only grader recalculates the submitted workbook and compares cell values
to the golden workbook. A workbook whose formulas were pasted over with their
values gives the same numbers, so it scores the same, even though it is dead the
moment an assumption changes.

This check looks at the cells a task grades. Wherever the golden workbook holds
a formula that reads at least one other cell, the submission must also hold a
formula that reads at least one other cell. Constants, and formulas with no cell
reference (for example "=1250.5"), count as hardcoded.

It needs no recalculation and no model. It reads formulas with openpyxl.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict

import openpyxl
from openpyxl.formula import Tokenizer
from openpyxl.formula.tokenizer import Token, TokenizerError
from openpyxl.utils.cell import column_index_from_string, get_column_letter, coordinate_from_string


# ---------- answer_position parsing ----------

def split_answer_position(answer_position: str) -> list[str]:
    """Split "'A,B'!B2:C3,'Other'!D4" on commas outside single quotes."""
    parts, cur, in_quote = [], "", False
    for ch in answer_position:
        if ch == "'":
            in_quote = not in_quote
        if ch == "," and not in_quote:
            if cur.strip():
                parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def expand_range(rng: str) -> list[str]:
    rng = rng.replace("$", "").strip().strip("'")
    if ":" not in rng:
        return [rng.upper()]
    a, b = rng.split(":")
    ca, ra = coordinate_from_string(a.upper())
    cb, rb = coordinate_from_string(b.upper())
    c1, c2 = sorted((column_index_from_string(ca), column_index_from_string(cb)))
    r1, r2 = sorted((ra, rb))
    return [f"{get_column_letter(c)}{r}" for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)]


def answer_cells(answer_position: str, default_sheet: str) -> list[tuple[str, str]]:
    """List of (sheet, cell) pairs, de-duplicated, in order."""
    out, seen = [], set()
    for part in split_answer_position(answer_position):
        if "!" in part:
            sheet, rng = part.rsplit("!", 1)
            sheet = sheet.strip().strip("'")
        else:
            sheet, rng = default_sheet, part
        for c in expand_range(rng):
            key = (sheet, c)
            if key not in seen:
                seen.add(key)
                out.append(key)
    return out


# ---------- formula classification ----------

_REF_RE = re.compile(r"^(?:'[^']+'!|[^!]+!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?$|^(?:'[^']+'!|[^!]+!)?\$?[A-Z]{1,3}:\$?[A-Z]{1,3}$|^(?:'[^']+'!|[^!]+!)?\$?\d+:\$?\d+$", re.I)


def formula_text(value) -> str | None:
    """Formula string for a cell value, or None for a constant."""
    if value is None:
        return None
    if hasattr(value, "text"):  # ArrayFormula
        t = value.text or ""
        return t if t.startswith("=") else "=" + t
    if isinstance(value, str) and value.startswith("=") and len(value) > 1:
        return value
    if type(value).__name__ == "DataTableFormula":
        return "=TABLE()"
    return None


def reads_a_cell(formula: str) -> bool:
    """True if the formula references any cell, range, or defined name."""
    if formula.upper().startswith("=TABLE("):
        return True
    try:
        items = Tokenizer(formula).items
    except TokenizerError:
        return True  # unparseable: give the benefit of the doubt
    for tok in items:
        if tok.type == Token.OPERAND and tok.subtype == Token.RANGE:
            # RANGE operands are cell refs, ranges, or defined names (TRUE/FALSE are LOGICAL)
            return True
    return False


def classify(value) -> str:
    """'live' (formula reading a cell), 'frozen' (formula with no reference), 'const', or 'empty'."""
    f = formula_text(value)
    if f is not None:
        return "live" if reads_a_cell(f) else "frozen"
    if value is None or (isinstance(value, str) and not value.strip()):
        return "empty"
    return "const"


# ---------- the check ----------

@dataclass
class LiveResult:
    golden_live_cells: int = 0          # graded cells where golden has a live formula
    submission_live: int = 0            # ...and the submission also has a live formula
    submission_hardcoded: int = 0       # ...but the submission has a constant or frozen formula
    submission_empty: int = 0           # ...but the submission cell is empty
    missing_sheets: list = field(default_factory=list)
    examples: list = field(default_factory=list)  # up to 5 (sheet, cell, golden_formula, submission_value)

    @property
    def live_share(self) -> float:
        return self.submission_live / self.golden_live_cells if self.golden_live_cells else 1.0

    @property
    def passed(self) -> bool:
        return self.submission_hardcoded == 0 and not self.missing_sheets

    def to_dict(self):
        d = asdict(self)
        d["live_share"] = round(self.live_share, 4)
        d["passed"] = self.passed
        return d


def _find_sheet(wb, name):
    if name in wb.sheetnames:
        return wb[name]
    norm = name.strip().lower()
    for s in wb.sheetnames:
        if s.strip().lower() == norm:
            return wb[s]
    return None


def check(golden_path: str, submission_path: str, answer_position: str, max_examples: int = 5) -> LiveResult:
    wb_g = openpyxl.load_workbook(golden_path, data_only=False, read_only=False)
    wb_s = openpyxl.load_workbook(submission_path, data_only=False, read_only=False)
    res = LiveResult()
    by_sheet: dict[str, list[str]] = {}
    for sheet, cell in answer_cells(answer_position, wb_g.sheetnames[0]):
        by_sheet.setdefault(sheet, []).append(cell)
    for sheet, cells in by_sheet.items():
        ws_g = _find_sheet(wb_g, sheet)
        if ws_g is None:
            continue
        ws_s = _find_sheet(wb_s, sheet)
        for c in cells:
            gv = ws_g[c].value
            if classify(gv) != "live":
                continue
            res.golden_live_cells += 1
            if ws_s is None:
                if sheet not in res.missing_sheets:
                    res.missing_sheets.append(sheet)
                continue
            sv = ws_s[c].value
            k = classify(sv)
            if k == "live":
                res.submission_live += 1
            elif k == "empty":
                res.submission_empty += 1
            else:
                res.submission_hardcoded += 1
                if len(res.examples) < max_examples:
                    res.examples.append([sheet, c, formula_text(gv), sv if not hasattr(sv, "text") else sv.text])
    wb_g.close()
    wb_s.close()
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flag graded cells that should be live formulas but are hardcoded.")
    ap.add_argument("golden")
    ap.add_argument("submission")
    ap.add_argument("answer_position")
    a = ap.parse_args(argv)
    r = check(a.golden, a.submission, a.answer_position)
    print(json.dumps(r.to_dict(), default=str, indent=2))
    return 0 if r.passed else 1


if __name__ == "__main__":
    sys.exit(main())
