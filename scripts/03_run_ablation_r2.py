"""Five-model ablation framework (M1–M4 on R2 160-block cohort; M0 DRL is R1-only).

Runs M1 (Shortest Steiner), M2 (Binary displacement-aware Steiner), M3 (Area-weighted
+ turn-penalized Steiner + drivability audit), and M4 (Hierarchical 4 m vehicular spine
+ 1.5 m pedestrian spurs) on the common 160-block exact R2 cohort, scoring every plan
with the unified 6-metric scorecard in `src/metrics.py`.

M0 (Zheng et al. KDD 2023 DRL) is R1-only and is never fabricated for Bengaluru R2 blocks.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import math
import pathlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from shapely.geometry import LineString

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from data_loader import load_area  # noqa: E402
from exact_steiner import (  # noqa: E402
    TAU_DEMO,
    _node_xy,
    block_v2_inputs,
    edge_length,
    edge_line,
    solve_group_steiner,
    v2_kwargs,
)
from geometry_audit import VEHICLE_PROFILES, make_flat_road_buffer  # noqa: E402
mapped_street_lines = importlib.import_module("03_hierarchical_eval").mapped_street_lines  # noqa: E402
from hierarchical_plan import solve_hierarchical_reblocking  # noqa: E402
from medial_graph import build_medial_axis_gap_graph  # noqa: E402
from metrics import (  # noqa: E402
    common_pareto_bounds,
    compute_optimality_gap_pct,
    compute_pareto_summary,
    score_plan,
)
from reblock_core import ROAD, build_graph, synth_block, tessellate  # noqa: E402

DEFAULT_R2_FRONTS = ROOT / "results" / "r2" / "exact_fronts.csv"
DEFAULT_MANIFEST = ROOT / "data" / "raw" / "bengaluru" / "r2_sample_blocks.csv"
DEFAULT_SLUMS = ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson"
DEFAULT_OUT = ROOT / "results" / "r2" / "ablation_mapped_access.csv"

MODELS = ("M1", "M2", "M3", "M4")

COLUMNS = [
    "cohort", "slum_name", "slum_code", "block_id", "graph_type", "buffer_mode",
    "config_id", "model_id", "status", "width_m", "pedestrian_width_m",
    "mip_gap_pct", "optimality_gap_pct", "length_m", "vehicular_length_m",
    "pedestrian_length_m", "n_buildings", "total_building_area_m2",
    "destroyed_area_m2", "remaining_area_m2", "pre_smoothing_destroyed_area_m2",
    "pre_smoothing_remaining_area_m2", "n_touched", "n_severe", "n_none",
    "n_facade_clip", "n_partial_retrofit", "n_severe_demolition",
    "impact_geometry_source", "tau_demo", "network_reach_m",
    "network_reach_30m_share", "mean_network_dist_to_vehicular_m",
    "median_network_dist_to_vehicular_m", "max_network_dist_to_vehicular_m",
    "n_unreachable_buildings", "access_basis", "n_buildings_without_entrance_evidence",
    "corridor_screen_passed", "legacy_emergency_reach_45m_share",
    "vehicle_profile", "tortuosity", "turn_compliance_pct", "total_bends",
    "sharp_turns_gt60", "dead_end_violations", "solve_time_s", "notes", "error",
]


def _vehicle_for_width(width_m: float):
    for prof in VEHICLE_PROFILES.values():
        if math.isclose(prof.width_m, width_m, abs_tol=0.05):
            return prof
    return VEHICLE_PROFILES["mini_fire_tender"]


def _build_audit_graph(
    G: nx.Graph,
    edges: list[tuple],
    chosen: list[int],
    block_poly,
) -> nx.Graph:
    """Convert chosen edges into a NetworkX graph with `pos`, `geometry`, `length_m`."""
    H = nx.Graph()
    bnd = block_poly.exterior
    for k in chosen:
        u, v = edges[k]
        if ROAD in (u, v):
            continue
        pu, pv = _node_xy(G, u), _node_xy(G, v)
        if not H.has_node(u):
            H.add_node(u, pos=pu, x=pu[0], y=pu[1])
        if not H.has_node(v):
            H.add_node(v, pos=pv, x=pv[0], y=pv[1])
        geom = edge_line(G, u, v)
        length_m = edge_length(G, u, v)
        is_gw = (
            bnd.distance(geom.boundary) < 1.5
            if hasattr(geom, "boundary")
            else False
        )
        H.add_edge(u, v, geometry=geom, length_m=length_m, is_gateway_edge=is_gw)
    return H


def load_r2_cohort(
    r2_fronts_csv: pathlib.Path,
    include_supplementary: bool = False,
) -> pd.DataFrame:
    """Load the 160 exact R2 blocks (and optionally the 5 heuristic-only blocks)."""
    df = pd.read_csv(r2_fronts_csv)
    exact = df[df.frontier_type == "exact_epsilon"].copy()
    exact_blocks = (
        exact.groupby(["slum_name", "block_id"], as_index=False)
        .agg(
            slum_code=("slum_code", "first"),
            n_buildings=("n_buildings", "first"),
            n_inaccessible=("n_inaccessible", "first"),
            exact_min_length_m=("length_m", "min"),
        )
    )
    exact_blocks["cohort"] = "primary_160"

    if not include_supplementary:
        return exact_blocks.sort_values(["slum_name", "block_id"]).reset_index(drop=True)

    heur = df[df.frontier_type == "heuristic_lambda"].copy()
    heur_blocks = (
        heur.groupby(["slum_name", "block_id"], as_index=False)
        .agg(
            slum_code=("slum_code", "first"),
            n_buildings=("n_buildings", "first"),
            n_inaccessible=("n_inaccessible", "first"),
        )
    )
    exact_keys = set(zip(exact_blocks.slum_name, exact_blocks.block_id))
    supp = heur_blocks[
        ~heur_blocks.apply(lambda r: (r.slum_name, r.block_id) in exact_keys, axis=1)
    ].copy()
    supp["exact_min_length_m"] = np.nan
    supp["cohort"] = "supplementary_incomplete"
    out = pd.concat([exact_blocks, supp], ignore_index=True)
    return out.sort_values(["cohort", "slum_name", "block_id"]).reset_index(drop=True)


def find_matching_block(blocks: gpd.GeoDataFrame, bld: gpd.GeoDataFrame, row: pd.Series, area_tol: float = 0.02):
    """Match a block by ID or unique (area, building count) fallback."""
    bid = float(row.block_id)
    if bid in blocks.index:
        b = bld[bld.block_id == bid].reset_index(drop=True)
        if len(b) > 0:
            return bid, blocks.loc[bid].geometry, b

    counts = bld.groupby("block_id").size()
    target_n = int(row.n_buildings)
    exact_n = [i for i in blocks.index if int(counts.get(i, 0)) == target_n]
    if len(exact_n) == 1:
        idx = exact_n[0]
        return float(idx), blocks.loc[idx].geometry, bld[bld.block_id == idx].reset_index(drop=True)
    if exact_n and "block_area_m2" in row and pd.notna(row.block_area_m2):
        idx = min(exact_n, key=lambda i: abs(float(blocks.loc[i].area_m2) - float(row.block_area_m2)))
        return float(idx), blocks.loc[idx].geometry, bld[bld.block_id == idx].reset_index(drop=True)
    return None, None, None


def _failure_row(base: dict, model_id: str, width_m: float, ped_width_m: float, status: str, solve_s: float | None, error: str) -> dict:
    row = {c: np.nan for c in COLUMNS}
    row.update(base)
    row.update(
        model_id=model_id,
        status=status,
        width_m=width_m,
        pedestrian_width_m=ped_width_m,
        tau_demo=TAU_DEMO,
        solve_time_s=round(solve_s, 3) if solve_s is not None else np.nan,
        error=error[:240] if error else "",
    )
    return row


def run_block_models(
    block_poly,
    bld: gpd.GeoDataFrame,
    base_meta: dict,
    *,
    graph_type: str = "tess",
    buffer_mode: str = "centred",
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
    lam_binary: float = 10.0,
    lambda_area: float = 5.0,
    lambda_demo: float = 50.0,
    beta_turn: float = 8.0,
    time_limit: float = 120.0,
    threads: int = 0,
    existing_vehicular_lines=(),
) -> list[dict]:
    """Run M1, M2, M3, M4 on a single block and score each with `src/metrics.py`."""
    vehicle = _vehicle_for_width(vehicular_width_m)
    tess = tessellate(bld, block_poly)

    if graph_type == "medial":
        corridor_G = build_medial_axis_gap_graph(block_poly, bld, sample_step_m=1.5)
        from hierarchical_plan import frontage_groups, link_street

        G = link_street(corridor_G, block_poly)
        depth0 = np.full(len(bld), np.inf)
        from reblock_core import parcel_depth

        depth0 = parcel_depth(tess, block_poly)
        need_k1 = np.flatnonzero(depth0 > 1)
        groups_k1 = frontage_groups(G, bld, need_k1, reach_m=3.0)
    else:
        corridor_G = None
        G, terms_k1 = build_graph(bld, tess, block_poly, max_k=1)
        groups_k1 = [{t} for t in terms_k1 if t != ROAD and t in G]

    inp = block_v2_inputs(G, bld, vehicular_width_m, buffer_mode=buffer_mode)
    edges = inp["edges"]
    edge_hits = [[b for b, _ in ov] for ov in inp["edge_overlaps"]]
    rows: list[dict] = []

    # Helper to score M1–M3 uniformly
    def _eval_single_tier(model_id: str, sol: dict, solve_s: float) -> dict:
        st = str(sol.get("status", "FAILED"))
        if st in ("Infeasible", "Unbounded", "ModelError", "FAILED") or (not sol.get("chosen") and st not in ("Optimal", "trivial")):
            return _failure_row(base_meta, model_id, vehicular_width_m, 0.0, st, solve_s, f"solver status: {st}")
        H = _build_audit_graph(G, edges, sol["chosen"], block_poly)
        pre_bufs = [inp["buffers"][k] for k in sol["chosen"] if inp["buffers"][k] is not None]
        sc = score_plan(
            model_id,
            bld,
            vehicular_graph=H,
            existing_vehicular_lines=existing_vehicular_lines,
            vehicle=vehicle,
            vehicular_width_m=vehicular_width_m,
            pedestrian_width_m=0.0,
            smooth_corridors=True,
            pre_smoothing_buffers=pre_bufs,
            status=st,
            mip_gap=sol.get("gap"),
            optimality_gap_pct=None,
            solve_time_s=solve_s,
            notes=f"graph={graph_type},buffer={buffer_mode}",
        )
        out = {**base_meta, **sc.to_flat_dict(), "error": ""}
        return out

    # M1: Shortest Steiner (k=1)
    t0 = time.perf_counter()
    try:
        s1 = solve_group_steiner(
            edges, inp["lengths"], inp["roots"], groups_k1,
            lam=0.0, time_limit=time_limit, threads=threads,
        )
        m1_row = _eval_single_tier("M1", s1, time.perf_counter() - t0)
    except Exception as exc:
        s1 = {}
        m1_row = _failure_row(base_meta, "M1", vehicular_width_m, 0.0, "error", time.perf_counter() - t0, f"{type(exc).__name__}: {exc}")
    rows.append(m1_row)

    # M2: Binary displacement-aware Steiner (k=1)
    t0 = time.perf_counter()
    try:
        s2 = solve_group_steiner(
            edges, inp["lengths"], inp["roots"], groups_k1,
            lam=lam_binary, edge_hits=edge_hits, time_limit=time_limit, threads=threads,
        )
        m2_row = _eval_single_tier("M2", s2, time.perf_counter() - t0)
    except Exception as exc:
        m2_row = _failure_row(base_meta, "M2", vehicular_width_m, 0.0, "error", time.perf_counter() - t0, f"{type(exc).__name__}: {exc}")
    rows.append(m2_row)

    # M3: Area-weighted + turn-penalized Steiner + drivability audit (k=1)
    t0 = time.perf_counter()
    try:
        s3 = solve_group_steiner(
            edges, inp["lengths"], inp["roots"], groups_k1,
            lambda_area=lambda_area, lambda_demo=lambda_demo, beta_turn=beta_turn,
            time_limit=time_limit, threads=threads, **v2_kwargs(inp),
        )
        m3_row = _eval_single_tier("M3", s3, time.perf_counter() - t0)
    except Exception as exc:
        m3_row = _failure_row(base_meta, "M3", vehicular_width_m, 0.0, "error", time.perf_counter() - t0, f"{type(exc).__name__}: {exc}")
    rows.append(m3_row)

    # M4: Hierarchical 4 m vehicular spine (k <= 2) + 1.5 m pedestrian spurs (k = 1)
    t0 = time.perf_counter()
    try:
        r4 = solve_hierarchical_reblocking(
            block_poly,
            bld,
            corridor_graph=corridor_G,
            vehicular_width_m=vehicular_width_m,
            pedestrian_width_m=pedestrian_width_m,
            lambda_area=lambda_area,
            lambda_demo=lambda_demo,
            beta_turn=beta_turn,
            buffer_mode=buffer_mode,
            time_limit=time_limit,
            threads=threads,
            compare_flat=False,
        )
        dt4 = float(r4["stage1"]["solve_s"] + r4["stage2"]["solve_s"])
        if r4["status"] in ("INFEASIBLE", "FAILED"):
            rows.append(_failure_row(base_meta, "M4", vehicular_width_m, pedestrian_width_m, r4["status"], dt4, f"hierarchical status: {r4['status']}"))
        else:
            spine_graph = _build_audit_graph(G, r4["edges"], r4["spine_edges"], block_poly)
            pre_bufs = (
                [make_flat_road_buffer(ln, vehicular_width_m, "center") for ln in r4["spine_lines"]]
                + [make_flat_road_buffer(ln, pedestrian_width_m, "center") for ln in r4["spur_lines"]]
            )
            gaps = [g for g in (r4["stage1"].get("gap"), r4["stage2"].get("gap")) if g is not None and math.isfinite(g)]
            sc4 = score_plan(
                "M4",
                bld,
                vehicular_graph=spine_graph,
                pedestrian_lines=r4["spur_lines"],
                existing_vehicular_lines=existing_vehicular_lines,
                vehicle=vehicle,
                vehicular_width_m=vehicular_width_m,
                pedestrian_width_m=pedestrian_width_m,
                smooth_corridors=True,
                pre_smoothing_buffers=pre_bufs,
                status=r4["status"],
                mip_gap=max(gaps) if gaps else None,
                optimality_gap_pct=None,
                solve_time_s=dt4,
                notes=f"graph={graph_type},buffer={buffer_mode},k_after_spine={r4['k_after_spine']},k_after_spurs={r4['k_after_spurs']}",
            )
            rows.append({**base_meta, **sc4.to_flat_dict(), "error": ""})
    except Exception as exc:
        rows.append(_failure_row(base_meta, "M4", vehicular_width_m, pedestrian_width_m, "error", time.perf_counter() - t0, f"{type(exc).__name__}: {exc}"))

    # Fill optimality gap relative to M1 shortest length when both are valid
    m1_len = m1_row.get("length_m") if m1_row.get("status") in ("Optimal", "OPTIMAL", "trivial") else None
    for r in rows:
        r["optimality_gap_pct"] = compute_optimality_gap_pct(r.get("length_m"), m1_len)
    return rows


def build_summary(df: pd.DataFrame, manifest_count: int | None, cohort_counts: dict[str, int], config: dict) -> dict:
    """Aggregate auditable ablation summary JSON with shared-bound Pareto metrics."""
    df = df.drop_duplicates(subset=["slum_name", "block_id", "model_id"], keep="last")
    primary = df[df.cohort == "primary_160"] if "cohort" in df else df
    fronts = []
    for mid in MODELS:
        sub = primary[(primary.model_id == mid) & primary.length_m.notna() & primary.destroyed_area_m2.notna()]
        fronts.append(list(zip(sub.length_m.astype(float), sub.destroyed_area_m2.astype(float))))
    ideal, ref = common_pareto_bounds(fronts)

    by_model = {}
    for mid, pts in zip(MODELS, fronts):
        sub = primary[primary.model_id == mid]
        ok = sub[sub.status.isin(["Optimal", "OPTIMAL", "trivial", "Feasible", "FEASIBLE"])]
        ps = compute_pareto_summary(pts, ref_point=ref, ideal_point=ideal, normalize=True)
        by_model[mid] = {
            "n_rows": int(len(sub)),
            "n_solved": int(len(ok)),
            "n_failed": int(len(sub) - len(ok)),
            "mean_length_m": round(float(ok.length_m.mean()), 2) if len(ok) else None,
            "mean_destroyed_area_m2": round(float(ok.destroyed_area_m2.mean()), 2) if len(ok) else None,
            "mean_remaining_area_m2": round(float(ok.remaining_area_m2.mean()), 2) if len(ok) else None,
            "total_severe_demolitions": int(ok.n_severe.sum()) if len(ok) else None,
            "mean_network_reach_30m_share": round(float(ok.network_reach_30m_share.mean()), 4) if len(ok) else None,
            "mean_legacy_45m_reach_share": round(float(ok.legacy_emergency_reach_45m_share.mean()), 4) if len(ok) else None,
            "mean_tortuosity": round(float(ok.tortuosity.mean()), 3) if len(ok) else None,
            "mean_turn_compliance_pct": round(float(ok.turn_compliance_pct.mean()), 1) if len(ok) else None,
            "median_solve_time_s": round(float(sub.solve_time_s.dropna().median()), 3) if sub.solve_time_s.notna().any() else None,
            "pareto_hypervolume_shared": ps.hypervolume,
            "pareto_marginal_cost_m_per_m2": ps.marginal_cost_m_per_unit,
        }

    return {
        "config": config,
        "manifest_candidate_blocks": manifest_count,
        "cohort_counts": cohort_counts,
        "m0_drl_note": "M0 DRL is R1-only; not fabricated on Bengaluru R2 blocks.",
        "shared_pareto_ideal": list(ideal),
        "shared_pareto_ref": list(ref),
        "models": by_model,
    }


def main():
    ap = argparse.ArgumentParser(description="Run M1–M4 ablation on the 160-block exact R2 cohort.")
    ap.add_argument("--r2-fronts", default=str(DEFAULT_R2_FRONTS))
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--slums", default=str(DEFAULT_SLUMS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--graph", choices=["tess", "medial"], default="tess")
    ap.add_argument("--buffer-mode", choices=["centred", "best"], default="centred")
    ap.add_argument("--width", type=float, default=4.0)
    ap.add_argument("--ped-width", type=float, default=1.5)
    ap.add_argument("--lam-binary", type=float, default=10.0)
    ap.add_argument("--lambda-area", type=float, default=5.0)
    ap.add_argument("--lambda-demo", type=float, default=50.0)
    ap.add_argument("--beta-turn", type=float, default=8.0)
    ap.add_argument("--time-limit", type=float, default=120.0)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--include-supplementary", action="store_true", help="also run the 5 heuristic-only blocks")
    ap.add_argument("--limit", type=int, default=0, help="run at most N blocks (0 = all)")
    ap.add_argument("--smoke-synthetic", type=int, default=0, help="run N synthetic blocks for fast smoke testing")
    a = ap.parse_args()

    out_path = pathlib.Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    source = "synthetic" if a.smoke_synthetic else "mapped_access"
    config_id = f"{a.graph}_{a.buffer_mode}_w{a.width:g}_ped{a.ped_width:g}_{source}_v2"

    done_blocks: set[tuple[str, str]] = set()
    if out_path.exists() and out_path.stat().st_size > 0:
        prev = pd.read_csv(out_path, usecols=["slum_name", "block_id", "model_id", "config_id"], dtype=str)
        if set(prev.config_id.dropna()) - {config_id}:
            ap.error(f"{out_path} contains results for a different configuration; choose a new --out")
        counts = prev.groupby(["slum_name", "block_id"])["model_id"].nunique()
        done_blocks = {k for k, cnt in counts.items() if cnt >= len(MODELS)}

    write_header = not out_path.exists() or out_path.stat().st_size == 0
    fh = open(out_path, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=COLUMNS)
    if write_header:
        writer.writeheader()
        fh.flush()

    manifest_count = None
    if pathlib.Path(a.manifest).exists():
        manifest_count = max(0, len(pathlib.Path(a.manifest).read_text(encoding="utf-8").splitlines()) - 1)

    if a.smoke_synthetic > 0:
        cohort_counts = {"synthetic_smoke": a.smoke_synthetic}
        for i in range(a.smoke_synthetic):
            sname, bid = "SYNTH_SMOKE", str(i)
            if (sname, bid) in done_blocks:
                continue
            bld, poly = synth_block(36, seed=10 + i, pitch=7.0, crs=32643)
            base_meta = dict(
                cohort="primary_160",
                slum_name=sname,
                slum_code="SYNTH",
                block_id=bid,
                graph_type=a.graph,
                buffer_mode=a.buffer_mode,
                config_id=config_id,
            )
            block_rows = run_block_models(
                poly, bld, base_meta,
                existing_vehicular_lines=[LineString(poly.exterior.coords)],
                graph_type=a.graph, buffer_mode=a.buffer_mode,
                vehicular_width_m=a.width, pedestrian_width_m=a.ped_width,
                lam_binary=a.lam_binary, lambda_area=a.lambda_area,
                lambda_demo=a.lambda_demo, beta_turn=a.beta_turn,
                time_limit=a.time_limit, threads=a.threads,
            )
            for r in block_rows:
                writer.writerow(r)
            fh.flush()
    else:
        cohort_df = load_r2_cohort(pathlib.Path(a.r2_fronts), include_supplementary=a.include_supplementary)
        cohort_counts = cohort_df.cohort.value_counts().to_dict()
        if a.limit > 0:
            cohort_df = cohort_df.head(a.limit)
        slums_path = pathlib.Path(a.slums)
        if not slums_path.exists():
            fh.close()
            raise FileNotFoundError(
                f"Slum boundaries file not found: {slums_path}. "
                "Populate data/raw/bengaluru/ or pass --smoke-synthetic N for local verification."
            )
        slums = gpd.read_file(slums_path).set_index("Slum_Name")
        area_cache: dict = {}

        for _, row in cohort_df.iterrows():
            sname, bid = str(row.slum_name), str(row.block_id)
            if (sname, bid) in done_blocks:
                continue
            base_meta = dict(
                cohort=str(row.cohort),
                slum_name=sname,
                slum_code=str(row.slum_code),
                block_id=bid,
                graph_type=a.graph,
                buffer_mode=a.buffer_mode,
                config_id=config_id,
            )
            try:
                if sname not in slums.index:
                    raise KeyError(f"Slum {sname} not found in {slums_path}")
                if sname not in area_cache:
                    s = slums.loc[sname]
                    geom = s.geometry.iloc[0] if isinstance(s.geometry, gpd.GeoSeries) else s.geometry
                    x0, y0, x1, y1 = geom.bounds
                    area_cache = {sname: load_area((x0 - 0.003, y0 - 0.003, x1 + 0.003, y1 + 0.003),
                                                  include_streets=True)}
                blocks, bld, streets = area_cache[sname]
                matched_id, poly, b = find_matching_block(blocks, bld, row)
                if poly is None or b is None or len(b) == 0:
                    for mid in MODELS:
                        writer.writerow(_failure_row(base_meta, mid, a.width, a.ped_width if mid == "M4" else 0.0, "block_not_matched", None, "block_id/area/count mismatch"))
                    fh.flush()
                    continue
                block_rows = run_block_models(
                    poly, b, base_meta,
                    existing_vehicular_lines=mapped_street_lines(streets, poly),
                    graph_type=a.graph, buffer_mode=a.buffer_mode,
                    vehicular_width_m=a.width, pedestrian_width_m=a.ped_width,
                    lam_binary=a.lam_binary, lambda_area=a.lambda_area,
                    lambda_demo=a.lambda_demo, beta_turn=a.beta_turn,
                    time_limit=a.time_limit, threads=a.threads,
                )
            except Exception as exc:
                block_rows = [
                    _failure_row(base_meta, mid, a.width, a.ped_width if mid == "M4" else 0.0, "error", None, f"{type(exc).__name__}: {exc}")
                    for mid in MODELS
                ]
            for r in block_rows:
                writer.writerow(r)
            fh.flush()

    fh.close()
    res_df = pd.read_csv(out_path)
    summary = build_summary(
        res_df,
        manifest_count=manifest_count,
        cohort_counts=cohort_counts,
        config=dict(
            graph=a.graph,
            buffer_mode=a.buffer_mode,
            vehicular_width_m=a.width,
            pedestrian_width_m=a.ped_width,
            lam_binary=a.lam_binary,
            lambda_area=a.lambda_area,
            lambda_demo=a.lambda_demo,
            beta_turn=a.beta_turn,
            time_limit_s=a.time_limit,
        ),
    )
    summary_path = out_path.with_name(f"{out_path.stem}_summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(res_df)} rows) and {summary_path}")


if __name__ == "__main__":
    main()
