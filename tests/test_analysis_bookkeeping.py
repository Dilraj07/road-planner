"""Bookkeeping in the R3 analysis scripts: duplicate rows, slum-type spellings, unconnected blocks, coverage."""
import importlib
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
af = importlib.import_module("04_analyze_freetown")  # noqa: E402
ar = importlib.import_module("04_analyze_r3")  # noqa: E402


def _rows(code, name, block, stype="Notified", connected=True, lams=(0.0, 10.0)):
    return [dict(slum_code=code, slum_name=name, slum_type=stype, block_id=block, width_m=4.0, lam=lam,
                 length_m=10.0 + lam, hit_any=3, hit_50pct=1, n_buildings=7,
                 all_terminals_connected=connected, error=np.nan, note=np.nan) for lam in lams]


def test_slum_type_spellings():
    assert ar.slum_type("Notified") == ar.slum_type("Notofied") == "Notified"
    for s in ("Non-Notified", "Non_Notified", "Non Notified", "Non_Notofied"):
        assert ar.slum_type(s) == "Non-Notified"
    assert ar.slum_type(np.nan) == "Unknown"


def test_clean_drops_exact_duplicates_and_counts():
    rows = (_rows(1.0, "A", 1) + _rows(1.0, "A", 1)            # one slum written twice (REDDY_PALYA case)
            + _rows(2.0, "B", 5, stype="Non_Notofied", connected=False)
            + _rows(0.0, "C", 1, stype=np.nan)                  # missing code in the source, different name
            + _rows(0.0, "D", 1, stype=np.nan)
            + [dict(slum_code=3.0, slum_name="E", note="no runnable block", error=np.nan)])
    solved, c = ar.clean(pd.DataFrame(rows))
    assert c["exact_duplicate_rows_dropped"] == 2
    assert c["conflicting_duplicate_rows_dropped"] == 0
    assert c["blocks_solved"] == 4                              # (code, name, block): A1, B5, C1, D1
    assert c["slums_with_solved_blocks"] == 4                   # C and D share code 0 but are different slums
    assert c["slums_with_rows"] == 5
    assert c["slums_with_solved_blocks_by_type"] == {"Notified": 1, "Non-Notified": 1, "Unknown": 2}
    assert c["blocks_not_fully_connected"] == [dict(slum_code="2", slum_name="B", block_id=5)]
    assert len(solved) == 8 and solved.lam.notna().all()


def test_freetown_coverage_counts_footprints_per_block_once():
    df = pd.DataFrame(
        [dict(block_id=1, status="ok", n_buildings=10)] * 3
        + [dict(block_id=2, status="ok", n_buildings=20)] * 3
        + [dict(block_id=3, status="unconnected", n_buildings=5)])
    c = af.coverage(df)
    assert c == dict(blocks_eligible=3, blocks_solved=2, blocks_unresolved=[3],
                     footprints_in_eligible_blocks=35, footprints_in_solved_blocks=30)


def test_freetown_city_summary_generation(tmp_path):
    rows = []
    for w in [3.0, 4.0]:
        for lam in [0.0, 10.0]:
            rows.append(dict(block_id=1, status="ok", width_m=w, lam=lam,
                             length_m=100.0, hit_any=5, hit_50pct=1, share_reach=0.95))
    df = pd.DataFrame(rows)
    df.to_csv(tmp_path / "freetown_k1_centred.csv", index=False)
    af.generate_city_summary(tmp_path)
    out_csv = tmp_path / "freetown_city_summary.csv"
    assert out_csv.exists()
    res = pd.read_csv(out_csv)
    assert len(res) == 4
    assert "New Road (km)" in res.columns
    assert (tmp_path / "freetown_city_summary.tex").exists()


# ---------------------------------------------------------------------------
# R2, Hierarchical, and src/metrics.py Bookkeeping Tests
# ---------------------------------------------------------------------------

def test_r2_exact_fronts_bookkeeping_counts():
    """Verify 160 exact blocks, 165 heuristic blocks, 503 exact points, and no fabricated gaps."""
    import json

    r2_csv = ROOT / "results" / "r2" / "exact_fronts.csv"
    r2_json = ROOT / "results" / "r2" / "r2_summary.json"
    df = pd.read_csv(r2_csv)
    exact = df[df.frontier_type == "exact_epsilon"]
    heur = df[df.frontier_type == "heuristic_lambda"]

    assert exact.groupby(["slum_name", "block_id"]).ngroups == 160
    assert len(exact) == 503
    assert (exact.status == "Optimal").all()
    assert heur.groupby(["slum_name", "block_id"]).ngroups == 165

    exact_keys = set(zip(exact.slum_name, exact.block_id))
    heur_only = heur[~heur.apply(lambda r: (r.slum_name, r.block_id) in exact_keys, axis=1)]
    assert heur_only.groupby(["slum_name", "block_id"]).ngroups == 5
    assert heur_only.opt_gap_pct.isna().all()

    summary = json.loads(r2_json.read_text(encoding="utf-8"))
    assert summary["n_blocks_evaluated"] == 160
    assert summary["n_exact_points"] == 503


def test_duplicate_and_missing_block_ids_bookkeeping(tmp_path):
    """Duplicate and missing block_ids are handled deterministically without silent corruption."""
    he = importlib.import_module("03_hierarchical_eval")

    # 1. R3 clean() with duplicate block_id and missing block_id
    rows = _rows(1.0, "SLUM_A", 10) + _rows(1.0, "SLUM_A", 10) + [
        dict(slum_code=2.0, slum_name="SLUM_B", slum_type="Notified", block_id=np.nan,
             width_m=4.0, lam=np.nan, length_m=np.nan, hit_any=np.nan, hit_50pct=np.nan,
             n_buildings=5, all_terminals_connected=True, error="missing block_id", note=np.nan),
    ]
    solved, checks = ar.clean(pd.DataFrame(rows))
    assert checks["exact_duplicate_rows_dropped"] == 2
    assert checks["error_rows_dropped"] == 1
    assert checks["blocks_solved"] == 1
    assert len(solved) == 2

    # 2. 03_hierarchical_eval.load_rows() keeps solved & longest time_limit_s over failed/shorter retries
    h1 = pd.DataFrame([
        dict(slum_name="S1", slum_code="1", block_id=5.0, status="FEASIBLE", flat_status="Time limit reached", time_limit_s=60.0),
        dict(slum_name="S2", slum_code="2", block_id=np.nan, status=np.nan, flat_status=np.nan, time_limit_s=60.0),
    ])
    h2 = pd.DataFrame([
        dict(slum_name="S1", slum_code="1", block_id=5.0, status="OPTIMAL", flat_status="Optimal", time_limit_s=1800.0),
    ])
    h1.to_csv(tmp_path / "hier_blocks_s0of2.csv", index=False)
    h2.to_csv(tmp_path / "hier_blocks_retry.csv", index=False)
    loaded = he.load_rows(tmp_path / "hier_blocks.csv")
    s1 = loaded[loaded.slum_name == "S1"]
    assert len(s1) == 1
    assert s1.iloc[0]["status"] == "OPTIMAL"
    assert s1.iloc[0]["time_limit_s"] == 1800.0


def test_solver_failures_and_incomplete_results_preserved():
    """Failed/timed-out/zero-objective solves never report fabricated 0.0% gaps."""
    sys.path.insert(0, str(ROOT / "src"))
    import geopandas as gpd
    from shapely.geometry import box
    from metrics import compute_mip_gap_pct, compute_optimality_gap_pct, score_plan

    assert compute_mip_gap_pct(0.0, status="Infeasible") is None
    assert compute_mip_gap_pct(0.0, status="ModelError") is None
    assert compute_mip_gap_pct(0.125, status="Time limit reached") == 12.5
    assert compute_mip_gap_pct(None, status="Optimal") is None
    assert compute_optimality_gap_pct(50.0, 0.0) is None
    assert compute_optimality_gap_pct(None, 50.0) is None

    bld = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs="EPSG:32643")
    sc = score_plan("M_fail", bld, status="Infeasible", mip_gap=0.0, solve_time_s=60.0, notes="timeout")
    assert sc.status == "Infeasible"
    assert sc.mip_gap_pct is None
    assert sc.solve_time_s == 60.0
    assert sc.notes == "timeout"


def test_four_impact_tiers_and_50pct_12m2_thresholds():
    """Verify all 4 architectural tiers, 50% / <12 m^2 thresholds, and standardized hex palette."""
    sys.path.insert(0, str(ROOT / "src"))
    import geopandas as gpd
    from shapely.geometry import box
    from metrics import MIN_HABITABLE_M2, TAU_DEMO, TIER_COLORS, evaluate_polygon_human_impact

    assert TAU_DEMO == 0.50
    assert MIN_HABITABLE_M2 == 12.0
    assert TIER_COLORS == {
        "none": "#1B9E77",
        "facade_clip": "#FDB462",
        "partial_retrofit": "#E6550D",
        "severe_demolition": "#CB181D",
    }

    # 5 buildings of 10x10 (100 m^2) + 1 small 4x4 (16 m^2) building:
    # b0: 0% overlap -> none
    # b1: 10% overlap -> facade_clip
    # b2: 45% overlap -> partial_retrofit (NOT severe under 50% threshold)
    # b3: 50% overlap -> severe_demolition
    # b4: 16 m^2 with 5 m^2 hit (31.25% overlap, 11 m^2 < 12 m^2 left) -> severe_demolition
    bld = gpd.GeoDataFrame(
        geometry=[
            box(0, 20, 10, 30),
            box(20, 0, 30, 10),
            box(40, 0, 50, 10),
            box(60, 0, 70, 10),
            box(80, 0, 84, 4),
        ],
        crs="EPSG:32643",
    )
    road_poly = (
        box(20, 0, 30, 1.0)
        .union(box(40, 0, 50, 4.5))
        .union(box(60, 0, 70, 5.0))
        .union(box(80, 0, 84, 1.25))
    )
    hi = evaluate_polygon_human_impact(road_poly, bld)
    assert hi.tier_counts == {
        "none": 1,
        "facade_clip": 1,
        "partial_retrofit": 1,
        "severe_demolition": 2,
    }
    assert [b["color_hex"] for b in hi.building_impacts] == [
        "#1B9E77", "#FDB462", "#E6550D", "#CB181D", "#CB181D"
    ]


def test_metric_output_schema_and_non_negative_area_loss():
    """score_plan().to_flat_dict() emits complete schema with non-negative, conserved areas."""
    sys.path.insert(0, str(ROOT / "src"))
    import geopandas as gpd
    from shapely.geometry import LineString, box
    from metrics import score_plan

    bld = gpd.GeoDataFrame(geometry=[box(0, 0, 8, 8), box(15, 0, 23, 8)], crs="EPSG:32643")
    sc = score_plan(
        "M3_schema",
        bld,
        vehicular_lines=[LineString([(0, 10), (25, 10)])],
        existing_vehicular_lines=[LineString([(0, 0), (0, 12)])],
        vehicular_width_m=4.0,
        smooth_corridors=False,
        solve_time_s=0.15,
    )
    d = sc.to_flat_dict()
    required = {
        "model_id", "status", "width_m", "mip_gap_pct", "optimality_gap_pct",
        "length_m", "vehicular_length_m", "pedestrian_length_m", "n_buildings",
        "total_building_area_m2", "destroyed_area_m2", "remaining_area_m2",
        "n_touched", "n_severe", "n_none", "n_facade_clip",
        "n_partial_retrofit", "n_severe_demolition", "network_reach_30m_share",
        "legacy_emergency_reach_45m_share", "tortuosity", "turn_compliance_pct",
        "solve_time_s",
    }
    assert required.issubset(d.keys())
    assert d["destroyed_area_m2"] >= 0.0
    assert d["remaining_area_m2"] >= 0.0
    assert d["destroyed_area_m2"] + d["remaining_area_m2"] == pytest.approx(d["total_building_area_m2"], abs=1e-2)
    assert d["n_none"] + d["n_facade_clip"] + d["n_partial_retrofit"] + d["n_severe_demolition"] == d["n_buildings"]


def test_hierarchical_result_consistency():
    """Verify eligible_medial hierarchical CSVs match summary.json and physical invariants."""
    import json
    he = importlib.import_module("03_hierarchical_eval")

    summary_path = ROOT / "results" / "hierarchical" / "eligible_medial" / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    df = he.load_rows(ROOT / "results" / "hierarchical" / "eligible_medial" / "hier_blocks.csv")
    ok = df[df.status.notna() & he.is_pooled(df)]

    assert len(ok) == summary["n_blocks_optimal"] == 48
    assert int(ok.detached_edges.fillna(0).sum()) == 0
    assert summary["tau_demo"] == [0.5]
    assert round(float(ok.spine_m.sum()), 1) == summary["vehicular_m_hier"]
    assert round(float(ok.spur_m.sum()), 1) == summary["pedestrian_m_hier"]
    assert round(float(ok.lost_m2.sum()), 1) == summary["lost_m2_hier"]
    assert int(ok.severe.sum()) == summary["severe_hier"]
    assert (ok.k_after_spine <= 2).all()
    assert (ok.k_after_spurs <= ok.k_after_spine).all()
