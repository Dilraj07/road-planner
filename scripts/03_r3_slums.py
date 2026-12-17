"""R3: universal street access in Bengaluru's BBMP slums at widths 3, 3.7, 4, 6, 6.1 m.

    python scripts/03_r3_slums.py --limit 20 --out results/r3/bengaluru_r3_blocks.csv

For each slum polygon: OSM drive-street blocks around it (src/data_loader.py), keep blocks lying mostly
inside the slum (>= --min-inside of the block's area), then run the planner on each kept block at every
width (length-only lambda = 0 and displacement-aware, distinct penalty). One row per (slum, block, width,
lambda). Access target --max-k: 1 = every structure gets street frontage; 2 = Soman et al. (2020) k <= 2.
Footprints come from the city-wide VIDA cache (data_loader.download_area) when present.
"""
import argparse
import pathlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_area  # noqa: E402
from reblock_core import tradeoff_front  # noqa: E402

WIDTHS = [3.0, 3.7, 4.0, 6.0, 6.1]
LAMS = [0.0, 1.0, 10.0, 100.0]
COLUMNS = ["slum_code", "slum_name", "slum_type", "slum_cover", "block_id", "block_area_m2", "width_m", "lam",
           "length_m", "buildings_hit", "hit_any", "hit_10pct", "hit_50pct", "hit_share", "n_buildings",
           "n_inaccessible", "max_k", "block_k", "n_k1", "share_reach_before", "share_reach", "penalty",
           "buffer_mode", "all_terminals_connected",
           "error", "note"]


def append(out, rows):
    pd.DataFrame(rows).reindex(columns=COLUMNS).to_csv(out, mode="a", header=not out.exists(), index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slums", default=str(ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson"))
    ap.add_argument("--limit", type=int, default=0, help="N largest slums (0 = all)")
    ap.add_argument("--min-inside", type=float, default=0.5, help="share of block area inside the slum")
    ap.add_argument("--pad", type=float, default=0.003, help="degrees added around the slum for whole blocks")
    ap.add_argument("--max-buildings", type=int, default=600)
    ap.add_argument("--max-k", type=int, default=1, help="access target: 1 = frontage for all; 2 = k <= 2 (Soman et al.)")
    ap.add_argument("--buffer-mode", choices=["best", "centred"], default="best",
                    help="right-of-way placement (reblock_core.edge_displacement); recorded in every row")
    ap.add_argument("--shard", default="0/1", help="i/n: run only slums whose rank %% n == i (parallel workers)")
    ap.add_argument("--stop-file", default="", help="exit cleanly before the next slum once this file exists")
    ap.add_argument("--out", default=str(ROOT / "results" / "r3" / "bengaluru_r3_blocks.csv"))
    a = ap.parse_args()

    slums = gpd.read_file(a.slums).sort_values("Slum_Area_Hectares", ascending=False)
    if a.limit:
        slums = slums.head(a.limit)
    si, sn = (int(x) for x in a.shard.split("/"))
    slums = slums.iloc[si::sn]
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists() and out.stat().st_size > 0:
        try:
            d_done = pd.read_csv(out, usecols=["slum_name", "slum_code"], dtype=str, on_bad_lines="skip")
            done = set(zip(d_done.slum_name.fillna(""), d_done.slum_code.fillna("")))
        except Exception:
            pass
    t0 = time.time()
    for _, s in slums.iterrows():
        s_code = "" if pd.isna(s.Slum_Code) else str(s.Slum_Code)
        if (str(s.Slum_Name or ""), s_code) in done:          # resumable: skip slums already written
            continue
        if a.stop_file and pathlib.Path(a.stop_file).exists():  # time budget reached: stop between slums
            print("stop file found; exiting cleanly", flush=True)
            break
        rows = []
        x0, y0, x1, y1 = s.geometry.bounds
        try:
            blocks, bld = load_area((x0 - a.pad, y0 - a.pad, x1 + a.pad, y1 + a.pad))
        except Exception as e:
            append(out, [dict(slum_code=s.Slum_Code, slum_name=s.Slum_Name, error=f"load: {e}")])
            continue
        poly = gpd.GeoSeries([s.geometry], crs=4326).to_crs(blocks.crs).iloc[0]
        inside = blocks.geometry.intersection(poly).area / blocks.area_m2
        keep = blocks[(~blocks.edge_block) & (inside >= a.min_inside) & (blocks.n_buildings >= 2)
                      & (blocks.n_buildings <= a.max_buildings)]
        cover = keep.geometry.intersection(poly).area.sum() / poly.area if len(keep) else 0.0
        for bid, blk in keep.iterrows():
            b = bld[bld.block_id == bid].reset_index(drop=True)
            for w in WIDTHS:
                try:
                    for r in tradeoff_front(b, blk.geometry, width=w, lams=LAMS, max_k=a.max_k,
                                            buffer_mode=a.buffer_mode):
                        rows.append(dict(slum_code=s.Slum_Code, slum_name=s.Slum_Name, slum_type=s.Slum_Type,
                                         slum_cover=round(cover, 3), block_id=bid,
                                         block_area_m2=round(blk.area_m2, 1), **r))
                except Exception as e:
                    rows.append(dict(slum_code=s.Slum_Code, slum_name=s.Slum_Name, block_id=bid, width_m=w,
                                     error=f"{type(e).__name__}: {e}"))
        if not rows:                                           # record slums with no runnable block too
            rows = [dict(slum_code=s.Slum_Code, slum_name=s.Slum_Name, slum_type=s.Slum_Type,
                         slum_cover=round(cover, 3), note="no runnable block")]
        append(out, rows)
        print(f"{s.Slum_Name[:28]:28s} blocks kept {len(keep):3d}, slum area covered {cover:5.1%}  "
              f"({time.time() - t0:.0f}s)", flush=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
