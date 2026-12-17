"""Freetown R3 coverage by blocks AND by footprints, from a finished Kaggle results folder.

    python scripts/04_analyze_freetown.py [--dir results/r3/kaggle_2026-11-02]

Block coverage alone ("1,200 of 1,203 eligible blocks") hides that eligible blocks hold only part of the
footprints: edge blocks and blocks outside 3..600 footprints are skipped. This script reports both, from the
committed CSVs and run logs only, and writes <dir>/freetown_coverage.json.

Footprint counts:
  * in_bbox:            footprints downloaded for the bbox (logs/city_cache.txt, "footprints N")
  * in_blocks:          footprints assigned to a street block (logs/*.txt, "Loaded B blocks, N buildings")
  * in_eligible_blocks: sum of n_buildings over the eligible blocks in the config CSV (solved + unresolved)
  * in_solved_blocks:   sum of n_buildings over the blocks with status "ok"
"""
import argparse
import json
import pathlib
import re

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIGS = ("k1_centred", "k2_centred", "k1_best")
WIDTH_NAMES = {
    3.0: "3.0 m (Minimum path)",
    3.7: "3.7 m (Intermediate)",
    4.0: "4.0 m (Cape Town By-law s.12)",
    6.0: "6.0 m (Indian NBC 2016 Fire)",
    6.1: "6.1 m (IFC 503.2.1 Emergency)",
}


def log_count(path: pathlib.Path, pattern: str):
    """First integer captured by `pattern` in a log file, or None."""
    if not path.exists():
        return None
    m = re.search(pattern, path.read_text(encoding="utf-8", errors="replace"))
    return int(m.group(1)) if m else None


def coverage(df: pd.DataFrame) -> dict:
    """Block and footprint coverage of one config CSV (one n_buildings value per block)."""
    per_block = df.groupby("block_id").agg(n_buildings=("n_buildings", "first"))
    per_block["status"] = df.groupby("block_id").status.agg(       # a block is solved only if every row is "ok"
        lambda s: "ok" if (s == "ok").all() else ("error" if (s == "error").any() else s.iloc[0]))
    solved = per_block[per_block.status == "ok"]
    return dict(blocks_eligible=int(len(per_block)), blocks_solved=int(len(solved)),
                blocks_unresolved=sorted(int(b) for b in per_block.index[per_block.status != "ok"]),
                footprints_in_eligible_blocks=int(per_block.n_buildings.sum()),
                footprints_in_solved_blocks=int(solved.n_buildings.sum()))


def generate_city_summary(d: pathlib.Path):
    """Generate freetown_city_summary.csv and freetown_city_summary.tex from solved blocks."""
    regimes = [
        ("Full Access (k=1, Centred)", "k1_centred"),
        ("Full Access (k=1, Offset/Best)", "k1_best"),
        ("Looser Access (k<=2, Centred)", "k2_centred"),
    ]
    rows = []
    for label, cfg in regimes:
        p = d / f"freetown_{cfg}.csv"
        if not p.exists():
            continue
        df = pd.read_csv(p)
        df_ok = df[df.status == "ok"]
        for w in sorted(df_ok.width_m.unique()):
            for lam in [0.0, 10.0]:
                sub = df_ok[(df_ok.width_m == w) & (df_ok.lam == lam)]
                if len(sub) == 0:
                    continue
                rows.append({
                    "Regime": label,
                    "Width (m)": w,
                    "Policy Width": WIDTH_NAMES.get(w, f"{w}m"),
                    "Lambda (Penalty)": lam,
                    "Routing Strategy": "Length-only (Shortest)" if lam == 0 else "Displacement-aware (λ=10)",
                    "Blocks Solved": int(sub.block_id.nunique()),
                    "New Road (km)": round(sub.length_m.sum() / 1000.0, 1),
                    "Structures Affected (Any)": int(sub.hit_any.sum()),
                    "Structures Inside (≥50%)": int(sub.hit_50pct.sum()),
                    "Reach 45m (%)": round(float(sub.share_reach.mean() * 100.0), 2),
                })
    summary_df = pd.DataFrame(rows)
    csv_out = d / "freetown_city_summary.csv"
    summary_df.to_csv(csv_out, index=False)
    print(f"wrote {csv_out}")

    # LaTeX summary
    tex_lines = [
        "% Freetown City-Wide Reblocking Infrastructure and Displacement Summary",
        r"\begin{table*}[t]",
        r"\centering\small",
        r"\caption{City-wide new road length and structures affected in Freetown across eligible OSM street blocks in the municipal bounding box.}",
        r"\label{tab:freetown_city_r3}",
        r"\begin{tabular}{llrcccc}",
        r"\toprule",
        r"Access Target & Road Standard & Width & Routing Mode & New Road & Affected & Inside $\ge 50\%$ \\",
        r" & & (m) & & (km) & (Any Overlap) & (Demolished) \\",
        r"\midrule",
    ]
    for r in rows:
        strat = "Shortest" if r["Lambda (Penalty)"] == 0 else "Displacement-aware"
        target = r["Regime"].split(" (")[0]
        std = r["Policy Width"].split(" (")[1].replace(")", "") if "(" in r["Policy Width"] else r["Policy Width"]
        tex_lines.append(f"{target} & {std} & {r['Width (m)']:.1f} & {strat} & {r['New Road (km)']:.1f} & {r['Structures Affected (Any)']:,} & {r['Structures Inside (≥50%)']:,} \\\\")
    tex_lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table*}"])
    tex_out = d / "freetown_city_summary.tex"
    tex_out.write_text("\n".join(tex_lines) + "\n", encoding="utf-8")
    print(f"wrote {tex_out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "results" / "r3" / "kaggle_2026-11-02"))
    a = ap.parse_args()
    d = pathlib.Path(a.dir)
    logs = d / "logs"
    in_bbox = log_count(logs / "city_cache.txt", r"footprints\s+(\d+)")
    in_blocks = None
    for f in sorted(logs.glob("*.txt")):
        in_blocks = log_count(f, r"Loaded\s+\d+\s+blocks,\s+(\d+)\s+buildings")
        if in_blocks is not None:
            break
    out = dict(footprints_in_bbox=in_bbox, footprints_in_blocks=in_blocks, configs={})
    for cfg in CONFIGS:
        path = d / f"freetown_{cfg}.csv"
        if not path.exists():
            continue
        c = coverage(pd.read_csv(path))
        if in_blocks:
            c["share_of_block_footprints_solved"] = round(c["footprints_in_solved_blocks"] / in_blocks, 4)
        out["configs"][cfg] = c
        print(f"{cfg}: {c['blocks_solved']:,} of {c['blocks_eligible']:,} eligible blocks solved; "
              f"{c['footprints_in_solved_blocks']:,} footprints in solved blocks"
              + (f" of {in_blocks:,} in blocks ({c['share_of_block_footprints_solved']:.1%})" if in_blocks else ""))
    target = d / "freetown_coverage.json"
    target.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("wrote", target)
    generate_city_summary(d)


if __name__ == "__main__":
    main()
