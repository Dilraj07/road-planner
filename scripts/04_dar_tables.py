"""Dar es Salaam (Tandale) paper tables: every block accounted for, the main result (--civic structures) with its
engineering works, and the lockout diagnostic (--civic all | structures | none).

    python scripts/04_dar_tables.py      # -> results/hierarchical/dar_paper/{main,diagnostic}.csv, summary.json, tables.md

Inputs (all committed, each row with its commit):
  results/hierarchical/dar_tandale_medial_structures/  main result (laptop; block 0 from Kaggle, hier_blocks_kaggle_block0.csv)
  results/hierarchical/dar_tandale_structures_impacts/  same plans re-solved with civic_impacts (culverts, taps, toilets);
                                                       their lengths must match the main rows (checked here)
  results/hierarchical/dar_tandale_medial/             --civic all (diagnostic)
  results/hierarchical/dar_tandale_medial_none/        --civic none (diagnostic)
Block 2's infeasibility under --civic structures is explained by scripts/03_diagnose_lockout.py (logged in
results/hierarchical/dar_paper/block2_lockout.txt).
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
OUT = R / "dar_paper"
MODES = {"all": "dar_tandale_medial", "structures": "dar_tandale_medial_structures", "none": "dar_tandale_medial_none"}
WORKS = ["culvert_sites", "drains_crossed", "taps_in_row", "toilets_in_row", "locked_in_row"]


def rows(folder):
    d = load_rows(R / folder / "hier_blocks.csv")
    d["block_id"] = d.block_id.astype(float)
    return d.set_index("block_id")


def outcome(r) -> str:
    """One label per block: optimal (all three solves proven), feasible_not_proven, infeasible, error."""
    if pd.isna(r.get("status")):
        return "error: " + str(r.get("note"))[:60]
    if is_pooled(pd.DataFrame([r])).iloc[0]:
        return "optimal"
    if r.status == "INFEASIBLE":
        return "infeasible"
    gaps = [g for g in (r.stage1_gap, r.flat_gap) if pd.notna(g) and g > 0]
    return f"feasible, gap {100 * max(gaps):.1f} %" if gaps else "feasible, not proven"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    by_mode = {m: rows(f) for m, f in MODES.items()}
    main_rows = by_mode["structures"]
    imp = rows("dar_tandale_structures_impacts")
    blocks = sorted(set().union(*[d.index for d in by_mode.values()]))

    out = []
    for b in blocks:
        r = main_rows.loc[b]
        rec = dict(block_id=b, n_buildings=r.n_buildings, block_k=r.block_k, outcome=outcome(r),
                   solved_on="Kaggle CPU" if "Kaggle" in str(r.note) else "laptop", commit=r.commit)
        if rec["outcome"] == "optimal":
            rec.update(spine_m=r.spine_m, spur_m=r.spur_m, flat_m=r.flat_m, lost_m2=r.lost_m2,
                       flat_lost_m2=r.flat_lost_m2, severe=r.severe, flat_severe=r.flat_severe, share_k1=r.share_k1)
            if b in imp.index and outcome(imp.loc[b]) == "optimal":
                i = imp.loc[b]
                for c in ("spine_m", "spur_m", "flat_m"):     # the counts must describe the same plan
                    assert abs(i[c] - r[c]) < 0.05, (b, c, i[c], r[c])
                rec.update({c: int(i[c]) for c in WORKS}, impacts_commit=i.commit)
        out.append(rec)
    main_t = pd.DataFrame(out)
    main_t.to_csv(OUT / "main.csv", index=False)

    diag = pd.DataFrame({m: [outcome(d.loc[b]) if b in d.index else "not run" for b in blocks]
                         for m, d in by_mode.items()}, index=pd.Index(blocks, name="block_id"))
    diag["n_locked_structures"] = [main_rows.loc[b].get("n_civic") for b in blocks]   # the 'all' run predates n_civic
    diag.to_csv(OUT / "diagnostic.csv")

    opt = main_t[main_t.outcome == "optimal"]
    summ = dict(
        site="dar_tandale", graph="medial", main_civic_mode="structures", n_blocks=len(blocks),
        outcomes=main_t.outcome.value_counts().to_dict(),
        optimal_blocks=[int(b) for b in opt.block_id],
        pooled_optimal=dict(spine_m=round(opt.spine_m.sum(), 1), spur_m=round(opt.spur_m.sum(), 1),
                            flat_m=round(opt.flat_m.sum(), 1), lost_m2=round(opt.lost_m2.sum(), 1),
                            flat_lost_m2=round(opt.flat_lost_m2.sum(), 1), severe=int(opt.severe.sum()),
                            flat_severe=int(opt.flat_severe.sum()),
                            **({c: int(opt[c].sum()) for c in WORKS} if set(WORKS) <= set(opt) else {})),
        diagnostic_optimal_counts={m: int((diag[m] == "optimal").sum()) for m in MODES},
        diagnostic_infeasible_counts={m: int((diag[m] == "infeasible").sum()) for m in MODES},
        commits=sorted(set(main_t.commit.astype(str)) | set(main_t.get("impacts_commit", pd.Series()).dropna().astype(str))),
    )
    (OUT / "summary.json").write_text(json.dumps(summ, indent=2))
    md = ["# Dar es Salaam (Tandale): every block, --civic structures (main)", "",
          main_t.to_markdown(index=False), "", "# Lockout diagnostic (outcome per civic mode)", "",
          diag.to_markdown(), ""]
    (OUT / "tables.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summ, indent=2))


if __name__ == "__main__":
    main()
