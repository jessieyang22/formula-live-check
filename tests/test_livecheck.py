import openpyxl
import pytest

from flc.livecheck import answer_cells, check, classify, reads_a_cell, split_answer_position


def _book(path, cells, sheet="Model"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet
    for k, v in cells.items():
        ws[k] = v
    wb.save(path)
    return str(path)


def test_split_keeps_quoted_commas():
    assert split_answer_position("'ACC,Dil'!B2:C3,'P&L'!D4") == ["'ACC,Dil'!B2:C3", "'P&L'!D4"]


def test_answer_cells_expand_and_dedupe():
    cells = answer_cells("'S'!A1:B2,'S'!B2", "S")
    assert cells == [("S", "A1"), ("S", "A2"), ("S", "B1"), ("S", "B2")]


@pytest.mark.parametrize("f,expected", [
    ("=B2*(1+B1)", True),
    ("=SUM(A1:A9)", True),
    ("='Key Assumptions'!C7", True),
    ("=Revenue*0.25", True),       # defined name counts as a reference
    ("=1250.5", False),
    ("=ROUND(3.14159,2)", False),
    ("=TRUE", False),
])
def test_reads_a_cell(f, expected):
    assert reads_a_cell(f) is expected


def test_classify():
    assert classify("=A1+1") == "live"
    assert classify("=100*1.05") == "frozen"
    assert classify(1050) == "const"
    assert classify(None) == "empty"
    assert classify("  ") == "empty"


def test_live_submission_passes(tmp_path):
    g = _book(tmp_path / "g.xlsx", {"B1": 0.05, "B2": 1000, "B3": "=B2*(1+B1)"})
    s = _book(tmp_path / "s.xlsx", {"B1": 0.05, "B2": 1000, "B3": "=B2+B2*B1"})
    r = check(g, s, "'Model'!B3")
    assert r.passed and r.golden_live_cells == 1 and r.submission_live == 1


def test_pasted_value_is_flagged(tmp_path):
    g = _book(tmp_path / "g.xlsx", {"B1": 0.05, "B2": 1000, "B3": "=B2*(1+B1)"})
    s = _book(tmp_path / "s.xlsx", {"B1": 0.05, "B2": 1000, "B3": 1050})
    r = check(g, s, "'Model'!B3")
    assert not r.passed and r.submission_hardcoded == 1
    assert r.examples[0][:3] == ["Model", "B3", "=B2*(1+B1)"]


def test_frozen_formula_is_flagged(tmp_path):
    g = _book(tmp_path / "g.xlsx", {"B2": 1000, "B3": "=B2*1.05"})
    s = _book(tmp_path / "s.xlsx", {"B2": 1000, "B3": "=1000*1.05"})
    assert not check(g, s, "'Model'!B3").passed


def test_golden_constants_are_not_required_to_be_formulas(tmp_path):
    g = _book(tmp_path / "g.xlsx", {"B1": "Revenue", "B2": 1000})
    s = _book(tmp_path / "s.xlsx", {"B1": "Revenue", "B2": 1000})
    r = check(g, s, "'Model'!B1:B2")
    assert r.passed and r.golden_live_cells == 0


def test_missing_sheet_fails(tmp_path):
    g = _book(tmp_path / "g.xlsx", {"B3": "=B2"})
    s = _book(tmp_path / "s.xlsx", {"B3": "=B2"}, sheet="Other")
    assert not check(g, s, "'Model'!B3").passed
