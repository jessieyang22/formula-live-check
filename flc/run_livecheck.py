"""Run the liveness check on every task and variant, write results/livecheck_<Category>.json."""

from __future__ import annotations

import argparse
import json
import os

from flc.livecheck import check
from flc.make_variants import DATA, ROOT, WORK

VARIANTS = ("resaved", "pasted", "unchanged")


def run(category: str) -> dict:
    cat_dir = os.path.join(DATA, category)
    rows = json.load(open(os.path.join(cat_dir, "dataset.json"), encoding="utf-8"))
    out = {}
    for r in rows:
        tid = str(r["id"])
        golden = os.path.join(cat_dir, r["golden_response_path"])
        out[tid] = {}
        for v in VARIANTS:
            sub = os.path.join(WORK, "submissions", category, v, f"{tid}_output.xlsx")
            if not os.path.exists(sub):
                out[tid][v] = None
                continue
            out[tid][v] = check(golden, sub, r["answer_position"]).to_dict()
        print(category, tid, {v: (out[tid][v] or {}).get("passed") for v in VARIANTS}, flush=True)
    with open(os.path.join(ROOT, "results", f"livecheck_{category}.json"), "w") as fp:
        json.dump(out, fp, indent=1, default=str)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    run(ap.parse_args().category)
