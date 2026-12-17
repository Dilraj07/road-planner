"""Merge R1 runs into the paper table: for each (window, method, width) keep the best-certified row.

    python scripts/04_r1_merge.py results/r1/r1_windows_local.csv results/r1/kaggle_2026-10-06/r1_windows_kaggle.csv

Inputs are CSVs written by scripts/03_r1_windows.py (any machine, any time limit). A row wins if it is proven optimal
and the other is not; otherwise the better plan wins (fewer structures first for steiner_min_hit, then shorter road),
then the smaller gap. Each output row records its `source` (input file + its README/commit note), so every number in
results/r1/r1_windows.csv traces to a script, a commit and a run (CLAUDE.md rule 2).
"""
import argparse
import csv
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCES = {  # provenance labels for known runs; anything else is labelled by its path
    "r1_windows_local.csv": "laptop run, current commit (see git log of results/r1/r1_windows_local.csv)",
    "r1_windows_kaggle.csv": "Kaggle 6 Oct 2026, 10 h limit, undirected formulation, code 17f14c1 "
                             "(results/r1/kaggle_2026-10-06/README.md)",
}


def num(x, default=math.inf):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def rank(r):
    """Smaller is better."""
    optimal = r.get("status") == "Optimal"
    hits = num(r.get("structures_hit")) if r["method"] == "steiner_min_hit" else 0.0
    return (0 if optimal else 1, hits, num(r.get("length_m")), num(r.get("gap")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", default=str(ROOT / "results" / "r1" / "r1_windows.csv"))
    a = ap.parse_args()
    best, order, fields = {}, [], []
    for path in a.inputs:
        p = pathlib.Path(path)
        label = SOURCES.get(p.name, str(p))
        rows = list(csv.DictReader(open(p, newline="")))
        fields += [k for k in (rows[0].keys() if rows else []) if k not in fields]
        for r in rows:
            r["source"] = label
            key = (r["window"], r["method"], float(r["width_m"]))
            if key not in best:
                order.append(key)
                best[key] = r
            elif r["method"].startswith("steiner") and rank(r) < rank(best[key]):
                best[key] = r
    fields += [k for k in ("note", "source") if k not in fields]
    out = pathlib.Path(a.out)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(best[k] for k in order)
    print(f"wrote {out}: {len(order)} rows")
    for k in order:
        r = best[k]
        if r["method"].startswith("steiner"):
            print(f"  {k[0]:12s} {k[1]:18s} {k[2]:>4} m  {num(r['length_m']):7.1f} m  hit {r.get('structures_hit') or '-':>3}"
                  f"  {r.get('status', ''):18s} gap {r.get('gap', '')}  <- {r['source'][:28]}")


if __name__ == "__main__":
    main()
