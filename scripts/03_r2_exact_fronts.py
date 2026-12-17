"""R2: Exact bi-objective Pareto fronts via the epsilon-constraint method.

    python scripts/03_r2_exact_fronts.py --sample 50 --out results/r2/exact_fronts.csv

For a stratified sample of real Bengaluru blocks:
1. Shortest Steiner tree (lambda = 0) -> gives H_max (hits of shortest plan).
2. Fewest-structures Steiner tree (large lambda) -> gives H_min (minimum possible hits).
3. For each hit target H in [H_min, ..., H_max]:
     minimise length subject to structures hit <= H (via exact_steiner.solve_group_steiner).
4. Evaluates the heuristic lambda-sweep front on the same block and computes the exact
   optimality gap (how much extra length the heuristic needs at the same hit count).

Output schema:
    slum_name, slum_code, block_id, n_buildings, n_inaccessible, width_m, buffer_mode,
    frontier_type, H_target, lam, length_m, n_hit, status, mip_gap, solve_s, opt_gap_pct
"""
import argparse
import csv
import pathlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_area  # noqa: E402
from exact_steiner import solve_group_steiner  # noqa: E402
from reblock_core import ROAD, build_graph, edge_displacement, tessellate, tradeoff_front  # noqa: E402

COLUMNS = [
    "slum_name", "slum_code", "block_id", "n_buildings", "n_inaccessible",
    "width_m", "buffer_mode", "frontier_type", "H_target", "lam",
    "length_m", "n_hit", "status", "mip_gap", "solve_s", "opt_gap_pct", "note"
]


def extract_block_graph(bld, block_geom, width: float, buffer_mode: str = "best"):
    """Prepare graph, edge lengths, roots, groups, and edge_hits for solve_group_steiner."""
    tess = tessellate(bld, block_geom)
    G, terms = build_graph(bld, tess, block_geom, max_k=1)
    if len(terms) <= 1:
        return None, None, None, None, None, 0

    non_road_edges = [(u, v) for u, v in G.edges if ROAD not in (u, v)]
    lengths = [G[u][v]["weight"] for u, v in non_road_edges]
    edges, ei, bi, share = edge_displacement(G, bld, width, with_share=True, buffer_mode=buffer_mode)

    edge_map = {e: i for i, e in enumerate(non_road_edges)}
    edge_map.update({(v, u): i for i, (u, v) in enumerate(non_road_edges)})
    hits_per_edge = [[] for _ in non_road_edges]
    for e_idx, b_idx in zip(ei, bi):
        e = edges[e_idx]
        if e in edge_map:
            hits_per_edge[edge_map[e]].append(int(b_idx))

    all_edges = list(non_road_edges)
    all_lengths = list(lengths)
    all_hits = list(hits_per_edge)
    for u, v in G.edges(ROAD):
        other = v if u == ROAD else u
        all_edges.append((ROAD, other))
        all_lengths.append(0.0)
        all_hits.append([])

    groups = [{t} for t in terms if t != ROAD]
    return all_edges, all_lengths, [ROAD], groups, all_hits, len(groups)


def sample_blocks(r3_csv: str, n_sample: int, max_inaccessible: int = 35,
                  max_buildings: int = 80, seed: int = 42):
    """Sample blocks stratified by building count across low/medium/high density."""
    df = pd.read_csv(r3_csv)
    df = df[df.error.isna() & df.note.isna() & (df.width_m == 4.0) & (df.lam == 0.0)]
    # Focus on blocks with genuine routing decisions (>= 2 inaccessible buildings)
    df = df[(df.n_inaccessible >= 2) & (df.n_inaccessible <= max_inaccessible) &
            (df.n_buildings >= 6) & (df.n_buildings <= max_buildings)]
    if len(df) == 0:
        raise RuntimeError("No candidate blocks found matching criteria in " + r3_csv)

    # Stratify into 3 bins: small (6-15), medium (16-30), large (31-max)
    df["stratum"] = pd.cut(df.n_buildings, bins=[5, 15, 30, max_buildings], labels=["small", "medium", "large"])
    sampled = []
    per_stratum = max(1, n_sample // 3)
    rng = np.random.default_rng(seed)

    for stratum in ["small", "medium", "large"]:
        sub = df[df.stratum == stratum]
        if len(sub) > 0:
            k = min(len(sub), per_stratum)
            chosen_indices = rng.choice(sub.index, size=k, replace=False)
            sampled.append(sub.loc[chosen_indices])

    out = pd.concat(sampled).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    if len(out) > n_sample:
        out = out.iloc[:n_sample]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=str(ROOT / "data" / "raw" / "bengaluru" / "r2_sample_blocks.csv"),
                    help="path to pre-sampled candidate blocks CSV")
    ap.add_argument("--r3-csv", default=str(ROOT / "results" / "r3" / "bengaluru_r3_k1_best.csv"))
    ap.add_argument("--slums", default=str(ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson"))
    ap.add_argument("--sample", type=int, default=0, help="number of blocks (0 = all in targets file)")
    ap.add_argument("--max-inaccessible", type=int, default=35, help="maximum inaccessible terminals per block")
    ap.add_argument("--max-buildings", type=int, default=80, help="maximum buildings per block")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--width", type=float, default=4.0)
    ap.add_argument("--buffer-mode", choices=["best", "centred"], default="best")
    ap.add_argument("--shard", default="0/1", help="i/n: parallel worker shard")
    ap.add_argument("--stop-file", default="", help="exit cleanly before next block once this file exists")
    ap.add_argument("--time-limit", type=float, default=60.0, help="seconds per MILP solve")
    ap.add_argument("--out", default=str(ROOT / "results" / "r2" / "exact_fronts.csv"))
    a = ap.parse_args()

    out_path = pathlib.Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    done_blocks = set()
    if out_path.exists() and out_path.stat().st_size > 0:
        try:
            d_done = pd.read_csv(out_path, usecols=["slum_name", "block_id"], dtype=str)
            done_blocks = set(zip(d_done.slum_name.fillna(""), d_done.block_id.fillna("")))
        except Exception:
            pass

    if a.targets and pathlib.Path(a.targets).exists():
        targets = pd.read_csv(a.targets)
        if a.sample and a.sample < len(targets):
            targets = targets.head(a.sample)
    else:
        sample_n = a.sample or 30
        targets = sample_blocks(a.r3_csv, sample_n, a.max_inaccessible, a.max_buildings, a.seed)

    si, sn = (int(x) for x in a.shard.split("/"))
    targets = targets.iloc[si::sn].reset_index(drop=True)
    slums_gdf = gpd.read_file(a.slums).set_index("Slum_Name")

    print(f"R2 exact fronts (shard {a.shard}): {len(targets)} blocks to evaluate. Output: {out_path}")

    # Open CSV in append mode
    write_header = not out_path.exists() or out_path.stat().st_size == 0
    fh = open(out_path, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=COLUMNS)
    if write_header:
        writer.writeheader()
        fh.flush()

    for idx, row in targets.iterrows():
        if a.stop_file and pathlib.Path(a.stop_file).exists():
            print("stop file found; exiting cleanly", flush=True)
            break

        sname = str(row.slum_name)
        bid = str(row.block_id)
        if (sname, bid) in done_blocks:
            continue

        if sname not in slums_gdf.index:
            continue

        s = slums_gdf.loc[sname]
        geom = s.geometry.iloc[0] if isinstance(s.geometry, gpd.GeoSeries) else s.geometry
        x0, y0, x1, y1 = geom.bounds
        try:
            blocks, bld = load_area((x0 - 0.003, y0 - 0.003, x1 + 0.003, y1 + 0.003))
        except Exception as e:
            print(f"Skipping {sname} due to load error: {e}")
            continue

        # Find matching block
        # Match by block_id or closest area
        target_bid = float(row.block_id)
        if target_bid in blocks.index:
            blk_geom = blocks.loc[target_bid].geometry
            b = bld[bld.block_id == target_bid].reset_index(drop=True)
        else:
            # Fallback match by area
            areas = np.abs(blocks.area_m2.values - float(row.block_area_m2))
            best_idx = blocks.index[np.argmin(areas)]
            blk_geom = blocks.loc[best_idx].geometry
            b = bld[bld.block_id == best_idx].reset_index(drop=True)

        if len(b) == 0:
            continue

        res = extract_block_graph(b, blk_geom, a.width, buffer_mode=a.buffer_mode)
        all_edges, all_lengths, roots, groups, all_hits, n_inacc = res
        if all_edges is None:
            continue

        print(f"\n[{idx+1}/{len(targets)}] {sname} block {bid}: {len(b)} buildings, {n_inacc} inaccessible, {len(all_edges)} edges")

        # 1. Shortest solve (H_max)
        t0 = time.time()
        s_short = solve_group_steiner(all_edges, all_lengths, roots, groups, lam=0.0,
                                     edge_hits=all_hits, time_limit=a.time_limit)
        t_short = time.time() - t0
        if s_short["status"] != "Optimal":
            continue

        H_max = s_short["n_hit"]
        L_short = s_short["length"]

        # 2. Min-hits solve (H_min)
        t0 = time.time()
        s_minhit = solve_group_steiner(all_edges, all_lengths, roots, groups, lam=1000.0,
                                      edge_hits=all_hits, time_limit=a.time_limit)
        t_minhit = time.time() - t0
        H_min = s_minhit["n_hit"]

        # 3. Exact epsilon-constraint front
        exact_front = {}  # H -> optimal length
        block_rows = []

        for H in range(H_min, H_max + 1):
            t0 = time.time()
            s_eps = solve_group_steiner(all_edges, all_lengths, roots, groups, lam=0.0,
                                        edge_hits=all_hits, max_hits=H, time_limit=a.time_limit)
            solve_dur = time.time() - t0
            if s_eps["status"] in ("Optimal", "TimeLimit") and not np.isnan(s_eps["length"]):
                actual_hits = s_eps["n_hit"]
                exact_front[actual_hits] = min(exact_front.get(actual_hits, np.inf), s_eps["length"])
                block_rows.append(dict(
                    slum_name=sname, slum_code=row.slum_code, block_id=bid,
                    n_buildings=len(b), n_inaccessible=n_inacc, width_m=a.width,
                    buffer_mode=a.buffer_mode, frontier_type="exact_epsilon",
                    H_target=H, lam=np.nan, length_m=round(s_eps["length"], 2),
                    n_hit=actual_hits, status=s_eps["status"],
                    mip_gap=round(s_eps.get("gap", 0.0), 4), solve_s=round(solve_dur, 2),
                    opt_gap_pct=0.0, note="optimal_pareto_point"
                ))
                print(f"  Exact H<={H}: length={s_eps['length']:.1f}m, hits={actual_hits}, status={s_eps['status']} ({solve_dur:.1f}s)")

        # 4. Heuristic lambda-sweep front on the same block
        heur_lams = [0.0, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]
        heur_results = tradeoff_front(b, blk_geom, width=a.width, lams=heur_lams,
                                      buffer_mode=a.buffer_mode)

        for hr in heur_results:
            h_hit = int(hr["hit_any"])
            h_len = float(hr["length_m"])
            # Compare with exact frontier: find closest H >= h_hit with known exact length
            valid_exact_lengths = [L for H_ex, L in exact_front.items() if H_ex <= h_hit]
            if valid_exact_lengths:
                L_opt = min(valid_exact_lengths)
                gap_pct = max(0.0, round(100.0 * (h_len - L_opt) / L_opt, 2)) if L_opt > 0 else 0.0
            else:
                gap_pct = np.nan

            block_rows.append(dict(
                slum_name=sname, slum_code=row.slum_code, block_id=bid,
                n_buildings=len(b), n_inaccessible=n_inacc, width_m=a.width,
                buffer_mode=a.buffer_mode, frontier_type="heuristic_lambda",
                H_target=np.nan, lam=hr["lam"], length_m=round(h_len, 2),
                n_hit=h_hit, status="Heuristic", mip_gap=np.nan,
                solve_s=np.nan, opt_gap_pct=gap_pct, note="plan_distinct_heuristic"
            ))

        for r_dict in block_rows:
            writer.writerow(r_dict)
        fh.flush()

    fh.close()
    print(f"\nR2 exact fronts complete. Wrote {out_path}")


if __name__ == "__main__":
    main()
