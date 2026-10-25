"""R3 Freetown: city-scale universal access benchmark (extending Soman et al. 2020).

    python scripts/r3_freetown.py --max-k 1 --buffer-mode centred --out results/r3/freetown_k1_centred.csv

Following Soman et al. 2020:
- Covers all street blocks in the Freetown urban area (OSM drive network, country_iso="SLE").
- Evaluates widths 3.0, 3.7, 4.0, 6.0, 6.1 m across lambda in {0, 1, 10, 100}.
- Evaluates both full access (k = 1) and Soman et al.'s looser target (k <= 2).
"""
import argparse
import math
import os
import pathlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import geopandas as gpd
import pandas as pd
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_area
from reblock_core import tradeoff_front

# Freetown urban extent (Western Area Urban peninsula, Sierra Leone)
# OSM admin relation 2862803 (Freetown City Council) approx bbox:
FREETOWN_BBOX = (-13.295, 8.420, -13.170, 8.510)
WIDTHS = [3.0, 3.7, 4.0, 6.0, 6.1]
LAMS = [0.0, 1.0, 10.0, 100.0]
COLUMNS = ["city", "block_id", "block_area_m2", "width_m", "lam",
           "length_m", "buildings_hit", "hit_any", "hit_10pct", "hit_50pct", "hit_share", "n_buildings",
           "n_inaccessible", "max_k", "block_k", "n_k1", "share_reach_before", "share_reach", "penalty",
           "buffer_mode", "all_terminals_connected", "error", "note"]


def append(out, rows):
    pd.DataFrame(rows).reindex(columns=COLUMNS).to_csv(out, mode="a", header=not out.exists(), index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", nargs=4, type=float, default=list(FREETOWN_BBOX),
                    help="min_lon min_lat max_lon max_lat")
    ap.add_argument("--limit-blocks", type=int, default=0, help="0 = all blocks, N = first N blocks")
    ap.add_argument("--min-buildings", type=int, default=3, help="minimum buildings in block to consider")
    ap.add_argument("--max-buildings", type=int, default=600, help="skip huge unpartitioned blocks")
    ap.add_argument("--max-k", type=int, default=1, help="1 = full frontage; 2 = k <= 2 (Soman et al.)")
    ap.add_argument("--buffer-mode", choices=["best", "centred"], default="centred")
    ap.add_argument("--shard", default="0/1", help="i/n: parallel worker shard")
    ap.add_argument("--stop-file", default="", help="stop file path for graceful shutdown")
    ap.add_argument("--out", default=str(ROOT / "results" / "r3" / "freetown_r3_blocks.csv"))
    a = ap.parse_args()

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    done_blocks = set()
    if out.exists():
        try:
            prev = pd.read_csv(out)
            if "block_id" in prev.columns:
                done_blocks = set(prev.block_id.dropna().astype(str))
            print(f"Resuming: found {len(done_blocks)} finished blocks in {out.name}")
        except Exception:
            pass

    si, sn = (int(x) for x in a.shard.split("/"))
    print(f"Loading Freetown area (bbox={a.bbox}, country_iso=SLE)...")
    t0 = time.time()
    blocks, buildings = load_area(tuple(a.bbox), iso="SLE", network_type="drive")
    print(f"Loaded {len(blocks)} street blocks, {len(buildings)} buildings in {time.time() - t0:.1f} s")

    # Drop edge blocks that touch the artificial bbox border
    if "edge_block" in blocks.columns:
        blocks = blocks[~blocks.edge_block].copy()

    # Filter by building count
    bindex = buildings.sindex
    block_records = []
    for bid, b_geom in enumerate(blocks.geometry):
        b_id_str = str(bid)
        if b_id_str in done_blocks:
            continue
        cands = buildings.iloc[bindex.query(b_geom, predicate="intersects")]
        in_b = cands[cands.representative_point().within(b_geom)]
        nb = len(in_b)
        if a.min_buildings <= nb <= a.max_buildings:
            block_records.append((bid, b_geom, in_b, nb))

    # Shard across parallel workers
    block_records = [r for i, r in enumerate(block_records) if i % sn == si]
    if a.limit_blocks:
        block_records = block_records[:a.limit_blocks]

    print(f"Shard {si}/{sn}: processing {len(block_records)} eligible blocks...")

    rows_buffer = []
    for count, (bid, b_geom, in_b, nb) in enumerate(block_records, start=1):
        if a.stop_file and os.path.exists(a.stop_file):
            print(f"Stop file {a.stop_file} detected. Exiting cleanly.")
            break

        b_gdf = gpd.GeoDataFrame([{"geometry": b_geom}], crs=blocks.crs)
        t_block = time.time()

        try:
            front = tradeoff_front(b_gdf, in_b, widths=WIDTHS, lams=LAMS, max_k=a.max_k,
                                   buffer_mode=a.buffer_mode)
            if front.empty:
                continue

            for _, fr in front.iterrows():
                r = fr.to_dict()
                r.update(city="Freetown", block_id=bid, block_area_m2=round(b_geom.area, 1),
                         buffer_mode=a.buffer_mode, error="", note="")
                rows_buffer.append(r)

            dt = time.time() - t_block
            n_inacc = front.n_inaccessible.iloc[0] if "n_inaccessible" in front else 0
            print(f"[{count}/{len(block_records)}] Block {bid}: {nb} bldgs ({n_inacc} landlocked) -> "
                  f"{len(front)} front pts in {dt:.2f} s")

        except Exception as e:
            print(f"[{count}/{len(block_records)}] Block {bid} ERROR: {e}")
            rows_buffer.append({
                "city": "Freetown", "block_id": bid, "block_area_m2": round(b_geom.area, 1),
                "width_m": 4.0, "lam": 0.0, "length_m": 0.0, "buildings_hit": 0, "hit_any": 0,
                "hit_10pct": 0, "hit_50pct": 0, "hit_share": 0.0, "n_buildings": nb,
                "n_inaccessible": 0, "max_k": a.max_k, "block_k": 0, "n_k1": 0,
                "share_reach_before": 0.0, "share_reach": 0.0, "penalty": "distinct",
                "buffer_mode": a.buffer_mode, "all_terminals_connected": False,
                "error": str(e), "note": "exception during tradeoff_front"
            })

        # Flush buffer every 10 blocks
        if len(rows_buffer) >= 50:
            append(out, rows_buffer)
            rows_buffer = []

    if rows_buffer:
        append(out, rows_buffer)

    print(f"Shard {si}/{sn} complete. Saved to {out}")


if __name__ == "__main__":
    main()
