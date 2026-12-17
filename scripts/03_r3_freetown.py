"""R3 Freetown: every eligible street block in the Freetown bbox at widths 3, 3.7, 4, 6, 6.1 m (extends Soman et al. 2020).

    python scripts/03_r3_freetown.py --max-k 1 --buffer-mode centred --out results/r3/freetown_k1_centred.csv

Blocks come from the OSM drive network inside a bbox (country_iso = SLE for the VIDA footprints). The bbox is
approximate; it is not the verified Freetown City Council boundary. Edge blocks (touching the bbox border) and blocks
with fewer than --min-buildings or more than --max-buildings footprints are skipped; say "all eligible blocks in the
bbox", never "all of Freetown".

One row per (block, width, lambda). `status` is one of
  ok          planned, every terminal connected
  unconnected at least one terminal has no path to the street (n_cut_off > 0): reported as unresolved, not solved,
              no connector edges added
  ok + connector  with --connect-cut-off (METHOD CHANGE, needs team sign-off): cut-off components were linked to the
              street by one straight candidate edge; n_connectors / connector_m say how many and how long
  error       an exception; `error` holds the text. Errors are retried on resume.
Rows are written after every block. Resume works per (block_id, width); shard ownership is block_id % n, so it does
not move when blocks finish or the cache changes.
"""
import argparse
import os
import pathlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_area  # noqa: E402
from reblock_core import tradeoff_front  # noqa: E402

FREETOWN_BBOX = (-13.295, 8.420, -13.170, 8.510)       # approximate urban extent, not a verified boundary
WIDTHS = [3.0, 3.7, 4.0, 6.0, 6.1]
LAMS = [0.0, 1.0, 10.0, 100.0]
COLUMNS = ["city", "block_id", "block_area_m2", "status", "width_m", "lam",
           "length_m", "buildings_hit", "hit_any", "hit_10pct", "hit_50pct", "hit_share", "n_buildings",
           "n_inaccessible", "n_cut_off", "n_connectors", "connector_m", "max_k", "block_k", "n_k1", "share_reach_before", "share_reach", "penalty",
           "buffer_mode", "all_terminals_connected", "error", "note"]
DONE_STATUS = ("ok", "unconnected")


def append(out, rows):
    out = pathlib.Path(out)
    header = not out.exists() or out.stat().st_size == 0
    pd.DataFrame(rows).reindex(columns=COLUMNS).to_csv(out, mode="a", header=header, index=False)


def load_done(out) -> set:
    """(block_id, width) pairs already solved or classified unconnected. Error rows are not done."""
    out = pathlib.Path(out)
    if not out.exists() or out.stat().st_size == 0:
        return set()
    try:
        d = pd.read_csv(out, usecols=["block_id", "width_m", "status"], on_bad_lines="skip")
    except Exception:
        return set()
    d = d[d.status.isin(DONE_STATUS)]
    return set(zip(d.block_id.astype(int), d.width_m.astype(float)))


def owns(block_id: int, shard: str) -> bool:
    si, sn = (int(x) for x in shard.split("/"))
    return int(block_id) % sn == si


def solve_block(bid, blk_geom, b, widths, lams, max_k, buffer_mode, done, block_area, connect=False):
    """Rows for one block, every width not in `done`. Never raises; never fabricates metrics for failures."""
    base = dict(city="Freetown", block_id=int(bid), block_area_m2=round(block_area, 1), buffer_mode=buffer_mode)
    rows = []
    for w in widths:
        if (int(bid), float(w)) in done:
            continue
        try:
            front = tradeoff_front(b, blk_geom, width=w, lams=lams, max_k=max_k, buffer_mode=buffer_mode,
                                   skip_cut_off=True, connect_cut_off=connect)
        except Exception as e:
            rows.append(dict(base, status="error", width_m=w, n_buildings=len(b), max_k=max_k,
                             error=f"{type(e).__name__}: {e}", note="exception in tradeoff_front"))
            continue
        for r in front:
            cut = r.get("n_cut_off", 0)
            note = "terminal(s) cut off from the street; unresolved, not solved" if cut else (
                "connector edge(s) added (method change)" if r.get("n_connectors") else "")
            rows.append(dict(base, **r, status="unconnected" if cut else "ok", error="", note=note))
    return rows


def load_with_retry(bbox, attempts=3, wait=60):
    for i in range(attempts):
        try:
            return load_area(tuple(bbox), iso="SLE", network_type="drive")
        except Exception as e:                           # Overpass 502 / VIDA hiccups
            print(f"load attempt {i + 1}/{attempts} failed: {type(e).__name__}: {e}", flush=True)
            if i == attempts - 1:
                raise
            time.sleep(wait)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", nargs=4, type=float, default=list(FREETOWN_BBOX), help="min_lon min_lat max_lon max_lat")
    ap.add_argument("--limit-blocks", type=int, default=0, help="0 = all blocks, N = first N owned blocks")
    ap.add_argument("--min-buildings", type=int, default=3)
    ap.add_argument("--max-buildings", type=int, default=600)
    ap.add_argument("--max-k", type=int, default=1, help="1 = full frontage; 2 = k <= 2 (Soman et al.)")
    ap.add_argument("--buffer-mode", choices=["best", "centred"], default="centred")
    ap.add_argument("--connect-cut-off", action="store_true",
                    help="METHOD CHANGE: link cut-off components to the street with one straight candidate edge")
    ap.add_argument("--only-blocks", default="", help="comma list of block_ids to run (e.g. the unconnected ones)")
    ap.add_argument("--shard", default="0/1", help="i/n: this worker owns blocks with block_id %% n == i")
    ap.add_argument("--stop-file", default="", help="exit cleanly before the next block once this file exists")
    ap.add_argument("--out", default=str(ROOT / "results" / "r3" / "freetown_r3_blocks.csv"))
    a = ap.parse_args()

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out)
    print(f"Resuming: {len(done)} (block, width) pairs already finished in {out.name}", flush=True)

    t0 = time.time()
    blocks, bld = load_with_retry(a.bbox)
    print(f"Loaded {len(blocks)} blocks, {len(bld)} buildings in {time.time() - t0:.1f} s", flush=True)

    eligible = blocks[(~blocks.edge_block) & (blocks.n_buildings >= a.min_buildings)
                      & (blocks.n_buildings <= a.max_buildings)]
    only = {int(x) for x in a.only_blocks.split(",") if x.strip()}
    mine = [bid for bid in eligible.index if owns(bid, a.shard) and (not only or bid in only)]
    if a.limit_blocks:
        mine = mine[:a.limit_blocks]
    print(f"Shard {a.shard}: {len(mine)} of {len(eligible)} eligible blocks "
          f"({len(blocks) - len(eligible)} skipped as edge / too small / too large)", flush=True)

    for n, bid in enumerate(mine, start=1):
        if a.stop_file and os.path.exists(a.stop_file):
            print("stop file found; exiting cleanly", flush=True)
            break
        blk = eligible.loc[bid]
        b = bld[bld.block_id == bid].reset_index(drop=True)
        t_block = time.time()
        rows = solve_block(bid, blk.geometry, b, WIDTHS, LAMS, a.max_k, a.buffer_mode, done, blk.area_m2,
                           connect=a.connect_cut_off)
        if rows:
            append(out, rows)
        st = pd.Series([r["status"] for r in rows]).value_counts().to_dict() if rows else "all done earlier"
        print(f"[{n}/{len(mine)}] block {bid}: {len(b)} bldgs -> {st} in {time.time() - t_block:.1f} s", flush=True)
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
