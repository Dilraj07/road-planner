"""Run the reblocking pipeline on every block of a real area (machinery for R2/R3).

    python scripts/03_run_area.py --bbox 77.615 12.935 77.622 12.942 --widths 3 4 6 --out results/area_test.csv

One row per (block, width, lambda). Edge blocks (cut by the bbox) and blocks where every building
already has street frontage are skipped; blocks above --max-buildings are skipped and counted.
"""
import argparse
import pathlib
import time
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from data_loader import load_area  # noqa: E402
from reblock_core import tradeoff_front  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", type=float, nargs=4, required=True, metavar=("MIN_LON", "MIN_LAT", "MAX_LON", "MAX_LAT"))
    ap.add_argument("--iso", default="IND", help="VIDA country code (IND, SLE for Freetown, ...)")
    ap.add_argument("--widths", type=float, nargs="+", default=[4.0])
    ap.add_argument("--network-type", default="drive", help="osmnx network_type bounding blocks")
    ap.add_argument("--max-buildings", type=int, default=500)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    t0 = time.perf_counter()
    blocks, bld = load_area(tuple(a.bbox), iso=a.iso, network_type=a.network_type)
    todo = blocks[(~blocks.edge_block) & (blocks.n_buildings >= 2) & (blocks.n_buildings <= a.max_buildings)]
    print(f"{len(blocks)} blocks ({(~blocks.edge_block).sum()} interior), {len(bld)} buildings, "
          f"{len(todo)} to run, {int((blocks.n_buildings > a.max_buildings).sum())} skipped as too large")
    rows = []
    for bid, blk in todo.iterrows():
        b = bld[bld.block_id == bid].reset_index(drop=True)
        for w in a.widths:
            try:
                for r in tradeoff_front(b, blk.geometry, width=w):
                    rows.append(dict(block_id=bid, block_area_m2=round(blk.area_m2, 1), **r))
            except Exception as e:  # keep going; report failures instead of hiding them
                rows.append(dict(block_id=bid, width_m=w, error=f"{type(e).__name__}: {e}"))
    df = pd.DataFrame(rows)
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    n_err = int(df["error"].notna().sum()) if "error" in df else 0
    print(f"wrote {out}: {len(df)} rows, {n_err} errors, {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
