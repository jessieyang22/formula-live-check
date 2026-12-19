# formula-live-check

Can a spreadsheet benchmark tell a live financial model from a copy with every formula pasted over as a number? This repo tests that on SpreadsheetBench 2 Verified, using the benchmark's own official grader. It also ships a small check that can tell them apart.

## Why this exists

[Paper Instruments](https://www.paperinstruments.com/) (YC Spring 2025, San Francisco, formerly The LLM Data Company) trains open models for professional work in finance, law, consulting, and operations ([YC profile](https://www.ycombinator.com/companies/paper-instruments)). Their [models page](https://www.paperinstruments.com/models) reports Ultramarine 1.5 Flash on SpreadsheetBench 2 Verified and BankerToolBench. Their [write-up](https://www.paperinstruments.com/blog/ultramarine) describes an internal suite built around client-ready Excel, PowerPoint, and Word deliverables, graded with weighted rubrics. They also maintain [paper-xlsx](https://github.com/paper-instruments/paper-xlsx), an agent-safe fork of openpyxl for editing workbooks without silent data loss.

A banker's model has to stay live. If the analyst changes the tax rate or the unit count, every downstream number has to move. A workbook with the right numbers typed in looks identical on the day it is graded, and it goes stale the first time anyone touches an input. That makes "are the graded cells still formulas" a cheap, deterministic signal worth having next to a value check, in an eval and in an RL reward.

This is an independent build from public information. It is not affiliated with Paper Instruments or the SpreadsheetBench authors, and it does not test any model.

## Headline

<!-- numbers:start -->
A workbook with zero formulas, holding only the golden values, gets full credit from the official SpreadsheetBench 2 grader on 144 of 148 Template and Financial_Model tasks (97.3%). The golden workbook passes all 148 and the untouched input passes none, so the grader runs correctly here. The 144 include all 51 Template tasks whose instruction says "Ensure that all formulas, references, and calculations are correct." When the pasted values come from my own separate LibreOffice run, the copy still gets full credit on 141 of 148.

The liveness numbers are a sanity check. A copy with no formulas fails any test that asks for formulas. The check flags it on all 133 full-credit tasks that have live golden formulas to check, with 0 flags on the golden workbooks. The point is that a check this cheap closes the gap.

| Metric | Template | Financial_Model | Total |
|---|---|---|---|
| Tasks graded | `template_tasks_graded=81` | `financial_model_tasks_graded=67` | `total_tasks_graded=148` |
| Golden workbook, official grader accuracy | `template_official_accuracy_resaved_golden=1.0` | `financial_model_official_accuracy_resaved_golden=1.0` | `total_tasks_golden_passes=148` tasks pass |
| Untouched input, official grader accuracy | `template_official_accuracy_unchanged_input=0.0` | `financial_model_official_accuracy_unchanged_input=0.0` | |
| Zero-formula pasted copy, official grader accuracy | `template_official_accuracy_pasted_values=1.0` | `financial_model_official_accuracy_pasted_values=0.9403` | |
| Tasks where the pasted copy gets full credit | `template_tasks_pasted_full_credit=81` | `financial_model_tasks_pasted_full_credit=63` | `total_tasks_pasted_full_credit=144` (`total_pct_pasted_full_credit_of_golden_passes=97.3`%) |
| ...of those, the instruction mentions formulas | `template_tasks_pasted_full_credit_instruction_mentions_formula=51` | `financial_model_tasks_pasted_full_credit_instruction_mentions_formula=0` | `total_tasks_pasted_full_credit_instruction_mentions_formula=51` |
| ...of those, golden has live formulas in graded cells | `template_tasks_pasted_full_credit_with_live_cells=70` | `financial_model_tasks_pasted_full_credit_with_live_cells=63` | `total_tasks_pasted_full_credit_with_live_cells=133` |
| ...of those, the liveness check flags the pasted copy | `template_tasks_livecheck_flags_pasted=70` | `financial_model_tasks_livecheck_flags_pasted=63` | `total_tasks_livecheck_flags_pasted=133` (`total_pct_flagged_of_pasted_credit_with_live=100.0`%) |
| Pasted copy full credit, values from my own separate recalc | `template_tasks_pasted_ownrecalc_full_credit=81` | `financial_model_tasks_pasted_ownrecalc_full_credit=60` | `total_tasks_pasted_ownrecalc_full_credit=141` |
| Liveness check false flags on the golden workbook | `template_livecheck_false_flags_on_golden=0` | `financial_model_livecheck_false_flags_on_golden=0` | `total_livecheck_false_flags_on_golden=0` |
<!-- numbers:end -->

## What I built

1. **Three submissions per task** (`flc/make_variants.py`), written in the grader's `<id>_output.xlsx` layout.
   - `resaved` is the golden workbook opened and saved by openpyxl. It is the positive control.
   - `pasted` is the golden workbook after the grader's own recalculation, with every formula in every sheet replaced by its value. It has zero formulas.
   - `unchanged` is the task's input workbook. It is the negative control.
2. **The official grader, unmodified** (`scripts/grade.sh`). It runs `evaluation/run.sh` from [RUCKBReasoning/SpreadsheetBench-2](https://github.com/RUCKBReasoning/SpreadsheetBench-2) at commit `3f71185`. There is no Docker on this machine, so it uses the grader's documented host LibreOffice fallback (`SSB_ALLOW_HOST_LO=1`). Golden and submissions go through the same engine.
3. **The liveness check** (`flc/livecheck.py`, about 200 lines, no model and no recalculation). For every graded cell where the golden workbook holds a formula that reads another cell, the submission must also hold a formula that reads another cell. A constant, or a formula with no reference such as `=1250.5`, counts as hardcoded. Empty cells are left to the value grader.
4. **An input shock** (`flc/shock.py`). For each distinct golden workbook it finds the numeric input that the most graded formulas reference directly, raises it 10%, recalculates, and counts graded cells that move by more than the grader's 1% tolerance. Every one of those cells would be stale in the pasted copy.

## Results

### What the pasted copy is

The pasted copy has every formula replaced by the value the grader's own recalculation produced, so it carries the golden numbers with no formula anywhere in the workbook. Graded cells where the golden holds a live formula total `total_golden_live_cells=2149035` across all tasks (`template_golden_live_cells=4321` in Template, `financial_model_golden_live_cells=2144714` in Financial_Model, where tasks share large models). The pasted copies hold a constant in `total_pasted_hardcoded_cells=2148745` of them. The rest are cells whose formula had no computed value, which paste as empty.

### Where the grader already catches it

The pasted copy fails 4 Financial_Model tasks, all on the real estate model (07_01, 07_03, 07_04, 07_05). Each fails at a cell where both workbooks show `#N/A`. When either cell holds an Excel error, the grader compares formula text instead of values, and a pasted `#N/A` string has no formula. That is the one place the grader looks at formulas for these two categories.

A first run pasted values from my own LibreOffice recalculation of the golden workbook. It got full credit on 81 of 81 Template tasks and 60 of 67 Financial_Model tasks. The extra failures were circular models (real estate and seafood) that settled at a different fixed point in a separate LibreOffice run. Those results are kept in `results/grader/*_pasted_ownrecalc.json`. The headline uses values from the grader's own recalculated golden, which removes that engine noise.

### Why a dead copy matters (input shock)

For each distinct golden workbook, `flc/shock.py` raised the single most referenced input by 10% and recalculated.

<!-- numbers:start -->
| Metric | Template | Financial_Model | Total |
|---|---|---|---|
| Distinct workbooks | `template_shock_workbooks=81` | `financial_model_shock_workbooks=27` | `total_shock_workbooks=108` |
| ...with an input feeding a graded formula | `template_shock_workbooks_with_input=70` | `financial_model_shock_workbooks_with_input=27` | `total_shock_workbooks_with_input=97` |
| ...where at least one graded cell moved more than 1% | `template_shock_workbooks_with_moved_cells=66` | `financial_model_shock_workbooks_with_moved_cells=24` | `total_shock_workbooks_with_moved_cells=90` |
| Live graded cells in those workbooks | `template_shock_live_cells=4321` | `financial_model_shock_live_cells=981727` | `total_shock_live_cells=986048` |
| Graded cells that moved more than 1% | `template_shock_moved_cells=1321` | `financial_model_shock_moved_cells=26746` | `total_shock_moved_cells=28067` (`total_pct_shock_cells_moved=2.8`%) |
<!-- numbers:end -->

Across the 97 workbooks, one 10% change per workbook moved 28,067 graded cells past the grader's tolerance. In the pasted copy every one of them keeps its old value. The share is small because a single input feeds a small part of a large model. A real analyst changes many inputs.

Examples from Template. In task 16_10 (a DCF), raising `DCF!C4` (units, 280) moved 20 of 88 live graded cells. In task 01_01 (bond accounting), raising the most referenced input moved 56 of 107.

### Basis for every number

- Grader scores come from `results/grader/<Category>_<variant>.json`, the official grader's own output (`accuracy` is 1 only if every graded cell matches).
- Liveness results come from `results/livecheck_<Category>.json`, one row per task and variant.
- Shock results come from `results/shock_<Category>.json`, one row per task. Tasks that share a golden workbook and answer range are counted once.
- "Instruction mentions formulas" is a case-insensitive match for "formula" in the task instruction.
- `flc/summarize.py` joins these into `results/summary.json`. `tests/test_readme_numbers.py` fails if any tagged number in this README differs from it.

## How it could plug in

- **Next to the value grader.** `python -m flc.livecheck golden.xlsx output.xlsx "'Sheet'!B2:N37"` prints JSON and exits 1 if any graded cell that should be live is hardcoded. It reads formulas only, so it runs in well under a second on Template workbooks.
- **As a reward term for spreadsheet RL environments.** The check returns `live_share` (live cells over cells that should be live). Multiplying a value-match reward by it, or gating on `passed`, removes the incentive to compute answers in Python and type them in.
- **As a deterministic rubric item.** A weighted rubric can carry "graded cells stay live formulas" as one criterion scored by code, so no judge call is spent on it.

## How to run

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/fetch.sh            # dataset (sha256 pinned) + official grader at a pinned commit
.venv/bin/python -m pytest -q    # unit tests + README numbers check
bash run_all.sh                  # full rerun, about 1 to 2 hours with LibreOffice
```

To check one submission, run this.

```bash
.venv/bin/python -m flc.livecheck path/to/golden.xlsx path/to/output.xlsx "'BondAccounting'!B2:N37"
```

## Limits

- Only the Template and Financial_Model categories are covered. Debugging tasks already compare formula text for some bug types, and Visualization is judged by a vision model.
- The liveness check needs a golden workbook, so it fits graders, not deployment. It can't tell a right formula from a wrong one. That stays the value grader's job.
- A formula like `=B4*0+1250.5` reads a cell and would pass. The shock test would catch it, the static check would not.
- The grader ran on the host LibreOffice (26.8), not the pinned Docker image, so absolute scores are not comparable to leaderboard runs. The controls (golden passes, input fails) behave as expected on every task.
- The shock picks one input per workbook by a simple rule (most direct references from graded formulas). Some picks are unit toggles or labels that move few cells.

## Data and license

SpreadsheetBench 2 Verified is from [KAKA22/SpreadsheetBench-v2](https://huggingface.co/datasets/KAKA22/SpreadsheetBench-v2) (MIT on the dataset card), by Zhu et al. ([arXiv 2606.29955](https://arxiv.org/abs/2606.29955)). No workbook from it is committed here. `scripts/fetch.sh` downloads it and checks its sha256. The grader repository has no license file, so none of its code is copied here. It is cloned at run time and imported (`recalc.py`) or run (`run.sh`) from that clone. This repo's own code is MIT.
