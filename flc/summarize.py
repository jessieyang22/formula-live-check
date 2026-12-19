"""Join the official grader's per-task scores with the liveness check, write results/summary.json."""

from __future__ import annotations

import json
import os
import re

from flc.make_variants import ROOT

CATS = ("Template", "Financial_Model")
VARIANTS = ("resaved", "pasted", "unchanged")


def _grader(cat, v):
    p = os.path.join(ROOT, "results", "grader", f"{cat}_{v}.json")
    d = json.load(open(p, encoding="utf-8"))
    return d, {str(s["id"]): s for s in d["scores"]}


def summarize() -> dict:
    out = {"categories": {}}
    tot = {}
    for cat in CATS:
        live = json.load(open(os.path.join(ROOT, "results", f"livecheck_{cat}.json"), encoding="utf-8"))
        g = {v: _grader(cat, v) for v in VARIANTS}
        ids = sorted(live)
        graded = [i for i in ids if all(g[v][1].get(i, {}).get("graded", True) and g[v][1].get(i, {}).get("accuracy") is not None for v in VARIANTS)]
        acc = {v: {i: g[v][1][i]["accuracy"] for i in graded} for v in VARIANTS}
        oracle_ok = [i for i in graded if acc["resaved"][i] == 1.0]
        pasted_credit = [i for i in oracle_ok if acc["pasted"][i] == 1.0]
        has_live = [i for i in ids if live[i]["pasted"]["golden_live_cells"] > 0]
        pasted_credit_live = [i for i in pasted_credit if i in has_live]
        flagged = [i for i in pasted_credit_live if not live[i]["pasted"]["passed"]]
        resaved_false_flags = [i for i in ids if not live[i]["resaved"]["passed"]]
        rows = json.load(open(os.path.join(ROOT, "data", "spreadsheetbench-v2-verified", cat, "dataset.json"), encoding="utf-8"))
        mentions = {str(r["id"]) for r in rows if re.search(r"formula", r["instruction"], re.I)}
        own = json.load(open(os.path.join(ROOT, "results", "grader", f"{cat}_pasted_ownrecalc.json"), encoding="utf-8"))
        own_ok = {str(x["id"]) for x in own["scores"] if x.get("accuracy") == 1.0}
        c = {
            "tasks": len(ids),
            "tasks_pasted_ownrecalc_full_credit": len([i for i in oracle_ok if i in own_ok]),
            "tasks_instruction_mentions_formula": len(mentions),
            "tasks_pasted_full_credit_instruction_mentions_formula": len([i for i in pasted_credit if i in mentions]),
            "tasks_graded": len(graded),
            "official_accuracy_resaved_golden": round(sum(acc["resaved"].values()) / len(graded), 4),
            "official_accuracy_pasted_values": round(sum(acc["pasted"].values()) / len(graded), 4),
            "official_accuracy_unchanged_input": round(sum(acc["unchanged"].values()) / len(graded), 4),
            "tasks_golden_passes": len(oracle_ok),
            "tasks_pasted_full_credit": len(pasted_credit),
            "tasks_with_live_golden_cells": len(has_live),
            "tasks_pasted_full_credit_with_live_cells": len(pasted_credit_live),
            "tasks_livecheck_flags_pasted": len(flagged),
            "golden_live_cells": sum(live[i]["pasted"]["golden_live_cells"] for i in ids),
            "pasted_hardcoded_cells": sum(live[i]["pasted"]["submission_hardcoded"] for i in ids),
            "livecheck_false_flags_on_golden": len(resaved_false_flags),
            "pasted_full_credit_ids": pasted_credit,
            "golden_fails_ids": [i for i in graded if acc["resaved"][i] != 1.0],
            "not_graded_ids": [i for i in ids if i not in graded],
        }
        out["categories"][cat] = c
        for k, v in c.items():
            if isinstance(v, int):
                tot[k] = tot.get(k, 0) + v
    for cat in CATS:
        sh = json.load(open(os.path.join(ROOT, "results", f"shock_{cat}.json"), encoding="utf-8"))
        uniq = {k: v for k, v in sh.items() if "shared_golden_with" not in v}
        c = out["categories"][cat]
        c["shock_workbooks"] = len(uniq)
        c["shock_workbooks_with_input"] = sum(1 for v in uniq.values() if v.get("input"))
        c["shock_workbooks_with_moved_cells"] = sum(1 for v in uniq.values() if v.get("moved_cells", 0) > 0)
        c["shock_live_cells"] = sum(v["live_cells"] for v in uniq.values() if v.get("input"))
        c["shock_moved_cells"] = sum(v.get("moved_cells", 0) for v in uniq.values())
        for k in ("shock_workbooks", "shock_workbooks_with_input", "shock_workbooks_with_moved_cells", "shock_live_cells", "shock_moved_cells"):
            tot[k] = tot.get(k, 0) + c[k]
    tot["pct_shock_cells_moved"] = round(100 * tot["shock_moved_cells"] / tot["shock_live_cells"], 1)
    tot["pct_pasted_full_credit_of_golden_passes"] = round(100 * tot["tasks_pasted_full_credit"] / tot["tasks_golden_passes"], 1)
    tot["pct_flagged_of_pasted_credit_with_live"] = round(100 * tot["tasks_livecheck_flags_pasted"] / tot["tasks_pasted_full_credit_with_live_cells"], 1)
    out["total"] = tot
    headline = {f"total_{k}": v for k, v in tot.items()}
    for cat in CATS:
        for k, v in out["categories"][cat].items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                headline[f"{cat.lower()}_{k}"] = v
    out["headline"] = headline
    with open(os.path.join(ROOT, "results", "summary.json"), "w") as fp:
        json.dump(out, fp, indent=2)
    return out


if __name__ == "__main__":
    print(json.dumps(summarize()["total"], indent=2))
