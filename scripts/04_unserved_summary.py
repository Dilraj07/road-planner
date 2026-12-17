"""Why are the last ~0.8 % of buildings not fronting a road after the two-tier plan? (Review of PR #11.)

    python scripts/04_unserved_summary.py   # -> results/hierarchical/unserved_summary.json

Reads the re-runs of every eligible block that had unserved buildings (results/hierarchical/unserved_medial/,
unserved_tess/, run with --blocks at commit cc4d2ca, which records hierarchical_plan.unserved_reasons per row) and
checks each against the benchmark row it re-solves (eligible_medial/, eligible_tess/): same plan length and share
served, so the reasons describe the published plans.
"""
import importlib
import json
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
_he = importlib.import_module("03_hierarchical_eval")  # noqa: E402
is_pooled, load_rows = _he.is_pooled, _he.load_rows

R = ROOT / "results" / "hierarchical"
REASONS = ["unserved_no_cell", "unserved_no_frontage_edge", "unserved_vertex_rule", "unserved_other"]


def main():
    summ = {}
    for graph in ("medial", "tess"):
        bench = load_rows(R / f"eligible_{graph}" / "hier_blocks.csv")
        bench = bench[is_pooled(bench)]
        rerun = load_rows(R / f"unserved_{graph}" / "hier_blocks.csv")
        rerun = rerun[is_pooled(rerun)]
        j = bench.merge(rerun, on=["slum_name", "block_id"], suffixes=("", "_re"))
        mism = j[((j.spine_m - j.spine_m_re).abs() > 0.05) | ((j.spur_m - j.spur_m_re).abs() > 0.05)
                 | ((j.share_k1 - j.share_k1_re).abs() > 1e-4)]
        n_bld = int(bench.n_buildings.sum())
        n_un_bench = int(round((bench.n_buildings * (1 - bench.share_k1)).sum()))
        summ[graph] = dict(
            n_blocks=len(bench), n_buildings=n_bld, n_unserved_benchmark=n_un_bench,
            share_served=round(1 - n_un_bench / n_bld, 4),
            n_blocks_rerun=len(rerun), n_blocks_matched=len(j), n_blocks_plan_differs=len(mism),
            plan_differs=[f"{n} {b:g}" for n, b in zip(mism.slum_name, mism.block_id)],
            n_unserved_rerun=int(rerun.n_unserved_k1.sum()),
            reasons={c.replace("unserved_", ""): int(rerun[c].sum()) for c in REASONS},
            frontage_fallback_rerun=int(rerun.n_frontage_fallback.sum()),
            commits=sorted(set(rerun.commit.astype(str))),
        )
    (R / "unserved_summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps(summ, indent=2))


if __name__ == "__main__":
    main()
