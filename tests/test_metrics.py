"""Deterministic unit tests for src/metrics.py (Unified 6-metric scorecard)."""
from __future__ import annotations

import math
import pathlib
import sys

import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import LineString, Point, Polygon, box

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from geometry_audit import VEHICLE_PROFILES, make_flat_road_buffer  # noqa: E402
import metrics  # noqa: E402
from metrics import (  # noqa: E402
    DEFAULT_NETWORK_REACH_M,
    LEGACY_EMERGENCY_REACH_M,
    TAU_DEMO,
    TAU_DEMO_LEGACY,
    TIER_COLORS,
    classify_building_tier,
    common_pareto_bounds,
    compute_marginal_cost,
    compute_mip_gap_pct,
    compute_network_access_metrics,
    compute_optimality_gap_pct,
    compute_pareto_hypervolume,
    compute_pareto_summary,
    evaluate_polygon_human_impact,
    extract_nondominated_front,
    score_plan,
    validate_matching_crs,
    validate_metric_crs,
)

CRS = "EPSG:32643"


def test_score_plan_preserves_street_and_walking_attachments(monkeypatch):
    graph = nx.Graph()
    positions = {0: (0, 0), (5, 2): (5, 2), 1: (10, -2), 2: (15, 0)}
    for key, pos in positions.items():
        graph.add_node(key, pos=pos)
    nodes = list(positions)
    for u, v in zip(nodes, nodes[1:]):
        line = LineString([positions[u], positions[v]])
        graph.add_edge(u, v, geometry=line, length_m=line.length)
    street = LineString([(5, 2), (5, 10)])
    path = LineString([(10, -2), (10, -10)])
    envelope = box(-10, -20, 25, 20)
    original = metrics.smooth_and_audit_plan

    def check_refinement(**kwargs):
        assert kwargs["allowed_area"] is envelope
        audit = original(**kwargs)
        for junction in (street.coords[0], path.coords[0]):
            assert sum(Point(junction).distance(line) < 1e-8 for line in audit["smoothed_corridors"]) == 2
        return audit

    monkeypatch.setattr(metrics, "smooth_and_audit_plan", check_refinement)
    score = score_plan("test", gpd.GeoDataFrame(geometry=[], crs=CRS), vehicular_graph=graph,
                       pedestrian_lines=[path], existing_vehicular_lines=[street], allowed_area=envelope)
    assert score.corridor_screen_passed is True


def test_standardized_palette_and_constants():
    assert TIER_COLORS == {
        "none": "#1B9E77",
        "facade_clip": "#FDB462",
        "partial_retrofit": "#E6550D",
        "severe_demolition": "#CB181D",
    }
    assert TAU_DEMO == 0.50
    assert TAU_DEMO_LEGACY == 0.45
    assert DEFAULT_NETWORK_REACH_M == 30.0
    assert LEGACY_EMERGENCY_REACH_M == 45.0


@pytest.mark.parametrize(
    "overlap_frac, remaining_m2, tau_demo, expected",
    [
        (0.0, 50.0, TAU_DEMO, "none"),
        (0.199, 40.0, TAU_DEMO, "facade_clip"),
        (0.20, 40.0, TAU_DEMO, "partial_retrofit"),
        (0.45, 40.0, TAU_DEMO, "partial_retrofit"),
        (0.45, 40.0, TAU_DEMO_LEGACY, "severe_demolition"),
        (0.50, 40.0, TAU_DEMO, "severe_demolition"),
        (0.10, 12.0, TAU_DEMO, "facade_clip"),
        (0.10, 11.99, TAU_DEMO, "severe_demolition"),
    ],
)
def test_threshold_boundaries(overlap_frac, remaining_m2, tau_demo, expected):
    assert classify_building_tier(overlap_frac, remaining_m2, tau_demo=tau_demo) == expected


def test_human_impact_union_prevents_double_counting_and_conserves_area():
    # 10x10 (100 m^2) house clipped by two overlapping 4 m corridors on the same strip
    bldg = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS)
    p1 = make_flat_road_buffer(LineString([(0, 2), (10, 2)]), 4.0)
    p2 = make_flat_road_buffer(LineString([(0, 2), (10, 2)]), 4.0)
    combined = p1.union(p2)

    res = evaluate_polygon_human_impact(
        combined,
        bldg,
        pre_smoothing_buffers=[p1, p2],
    )
    assert res.n_buildings == 1
    assert res.total_building_area_m2 == pytest.approx(100.0, abs=1e-6)
    assert res.destroyed_area_m2 == pytest.approx(40.0, abs=1e-3)
    assert res.remaining_area_m2 == pytest.approx(60.0, abs=1e-3)
    assert res.destroyed_area_m2 + res.remaining_area_m2 == pytest.approx(res.total_building_area_m2, abs=1e-6)
    assert res.pre_smoothing_destroyed_area_m2 == pytest.approx(40.0, abs=1e-3)
    assert res.pre_smoothing_remaining_area_m2 == pytest.approx(60.0, abs=1e-3)
    assert res.tier_counts == {"none": 0, "facade_clip": 0, "partial_retrofit": 1, "severe_demolition": 0}


def test_crs_validation_rejects_geographic_missing_and_mismatched():
    wgs84 = gpd.GeoDataFrame(geometry=[box(77.5, 12.9, 77.501, 12.901)], crs=4326)
    with pytest.raises(ValueError, match="projected metric CRS"):
        validate_metric_crs(wgs84)

    no_crs = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)])
    with pytest.raises(ValueError, match="projected metric CRS"):
        validate_metric_crs(no_crs)

    utm_a = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs="EPSG:32643")
    utm_b = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs="EPSG:32628")
    with pytest.raises(ValueError, match="CRS mismatch"):
        validate_matching_crs((utm_a, "a"), (utm_b, "b"))


def test_pareto_metrics_fixed_bounds_and_edge_cases():
    # Duplicate and dominated points are filtered; hypervolume uses fixed shared bounds
    pts_a = [(100.0, 50.0), (100.0, 50.0), (120.0, 60.0), (140.0, 20.0)]
    pts_b = [(110.0, 40.0), (130.0, 10.0)]
    ideal, ref = common_pareto_bounds([pts_a, pts_b])

    front_a = extract_nondominated_front(pts_a)
    assert front_a == [(100.0, 50.0), (140.0, 20.0)]

    # Marginal cost = (140 - 100) / (50 - 20) = 40 / 30
    assert compute_marginal_cost(pts_a) == pytest.approx(40.0 / 30.0, rel=1e-6)

    hv_a = compute_pareto_hypervolume(pts_a, ref_point=ref, ideal_point=ideal, normalize=True)
    hv_b = compute_pareto_hypervolume(pts_b, ref_point=ref, ideal_point=ideal, normalize=True)
    assert 0.0 < hv_a < 1.0 and 0.0 < hv_b < 1.0

    # Adding a strictly dominating point increases hypervolume under the same fixed bounds
    hv_a_improved = compute_pareto_hypervolume(pts_a + [(90.0, 15.0)], ref_point=ref, ideal_point=ideal, normalize=True)
    assert hv_a_improved > hv_a

    # Empty and single-point fronts
    empty_summary = compute_pareto_summary([], ref_point=ref, ideal_point=ideal)
    assert empty_summary.n_points == 0 and empty_summary.hypervolume == 0.0 and empty_summary.marginal_cost_m_per_unit is None

    single_summary = compute_pareto_summary([(100.0, 20.0)], ref_point=(200.0, 100.0), ideal_point=(0.0, 0.0), normalize=False)
    assert single_summary.n_nondominated == 1
    assert single_summary.hypervolume == pytest.approx(100.0 * 80.0, abs=1e-6)
    assert single_summary.marginal_cost_m_per_unit is None


def test_service_access_30m_network_vs_45m_euclidean_and_disconnected_buildings():
    # Building 0 sits 10 m Euclidean from vehicular road, but must walk 46 m along pedestrian spur (> 30 m).
    # Building 1 sits on a disconnected pedestrian island with no path to any vehicular road (unreachable).
    bld = gpd.GeoDataFrame(
        geometry=[box(8, 10, 12, 14), box(200, 200, 205, 205)],
        crs=CRS,
    )
    veh_road = [LineString([(0, 0), (30, 0)])]
    ped_spur_long = [LineString([(30, 0), (30, 20), (10, 20), (10, 14)])]  # 20 + 20 + 6 = 46 m
    isolated_spur = [LineString([(200, 199), (205, 199)])]

    sa = compute_network_access_metrics(
        bld,
        existing_vehicular_lines=veh_road,
        planned_pedestrian_lines=ped_spur_long + isolated_spur,
        vehicular_width_m=4.0,
        reach_m=30.0,
        legacy_reach_m=45.0,
    )
    assert sa.n_unreachable_buildings == 1
    assert sa.network_reach_share == 0.0  # bldg 0 is 46 m > 30 m along network; bldg 1 is unreachable
    assert sa.mean_network_dist_to_vehicular_m == pytest.approx(46.0, abs=1e-2)
    # Legacy Euclidean 45 m sees bldg 0 within 14 m (1 of 2 = 0.5)
    assert sa.legacy_emergency_reach_45m_share == pytest.approx(0.5, abs=1e-6)

    # A 3.0 m road must NOT count as a >= 4.0 m vehicular target
    sa_narrow = compute_network_access_metrics(
        gpd.GeoDataFrame(geometry=[box(0, 1, 4, 5)], crs=CRS),
        existing_vehicular_lines=[],
        planned_vehicular_lines=[LineString([(0, 0), (10, 0)])],
        vehicular_width_m=3.0,
    )
    assert sa_narrow.n_unreachable_buildings == 1
    assert sa_narrow.network_reach_share == 0.0
    assert sa_narrow.mean_network_dist_to_vehicular_m is None


def test_service_access_requires_vehicle_connection_and_nodes_street_crossing():
    street = LineString([(0, 0), (40, 0)])
    orphan = LineString([(0, 50), (40, 50)])
    bld = gpd.GeoDataFrame(geometry=[box(19, 48, 21, 49)], crs=CRS)
    result = compute_network_access_metrics(bld, [street], [orphan], [LineString([(20, 0), (20, 50)])])
    assert result.network_reach_share == 0
    assert result.legacy_emergency_reach_45m_share == 0
    assert 48 <= result.mean_network_dist_to_vehicular_m <= 49

    bld = gpd.GeoDataFrame(geometry=[box(19, 11, 21, 12)], crs=CRS)
    result = compute_network_access_metrics(
        bld, [street], planned_pedestrian_lines=[LineString([(20, 0), (20, 20)])],
    )
    assert result.network_reach_share == 1
    assert 11 <= result.mean_network_dist_to_vehicular_m <= 12

    bld = gpd.GeoDataFrame(geometry=[box(19, 48, 21, 49)], crs=CRS)
    result = compute_network_access_metrics(bld, [street], [orphan, LineString([(20, 0), (20, 50)])])
    assert result.network_reach_share == 1
    assert result.mean_network_dist_to_vehicular_m == pytest.approx(0)


def test_surveyed_access_counts_blocked_and_unknown_entrances_separately():
    buildings = gpd.GeoDataFrame(geometry=[box(4, 4, 6, 6), box(12, 4, 14, 6), box(20, 4, 22, 6)], crs=CRS)
    street = LineString([(0, 0), (30, 0)])
    survey = [LineString([(5, 4), (5, 0)]), LineString([(13, 4), (13, 0)])]
    barrier = LineString([(12, 2), (14, 2)])
    result = compute_network_access_metrics(buildings, [street], entrance_approaches=survey,
                                            protected_barriers=barrier)
    assert result.access_basis == "entrance_approaches"
    assert result.network_reach_share == pytest.approx(1 / 3)
    assert result.mean_network_dist_to_vehicular_m == pytest.approx(4)
    assert result.n_unreachable_buildings == 1
    assert result.n_buildings_without_entrance_evidence == 1

    missing = compute_network_access_metrics(buildings, [street], entrance_approaches=[])
    assert missing.network_reach_share == 0
    assert missing.n_unreachable_buildings == 0
    assert missing.n_buildings_without_entrance_evidence == 3


def test_final_scorecard_checks_corridor_polygon_not_only_centreline():
    bld = gpd.GeoDataFrame(geometry=[box(5, 4, 8, 8)], crs=CRS)
    road = LineString([(0, 0), (20, 0)])
    score = score_plan("envelope", bld, vehicular_lines=[road], smooth_corridors=False,
                       allowed_area=box(-1, -1, 21, 1))
    assert score.to_flat_dict()["corridor_screen_passed"] is False


def test_optimisation_gap_edge_cases():
    assert compute_mip_gap_pct(0.05, "Optimal") == pytest.approx(5.0)
    assert compute_mip_gap_pct(0.1431, "Time limit reached") == pytest.approx(14.31)
    assert compute_mip_gap_pct(0.0, "Infeasible") is None
    assert compute_mip_gap_pct(float("nan"), "Optimal") is None
    assert compute_mip_gap_pct(None, "Optimal") is None

    assert compute_optimality_gap_pct(110.0, 100.0) == pytest.approx(10.0)
    assert compute_optimality_gap_pct(100.0, 0.0) is None
    assert compute_optimality_gap_pct(None, 100.0) is None
    assert compute_optimality_gap_pct(float("nan"), 100.0) is None


def test_score_plan_end_to_end_with_graph_and_hierarchical_spurs():
    bld = gpd.GeoDataFrame(
        geometry=[box(10, 10, 16, 16), box(10, 26, 16, 32)],
        crs=CRS,
    )
    G = nx.Graph()
    G.add_node(0, pos=(0.0, 21.0))
    G.add_node(1, pos=(13.0, 21.0))
    G.add_edge(0, 1, geometry=LineString([(0.0, 21.0), (13.0, 21.0)]), length_m=13.0, is_gateway_edge=True)

    pre_buf = make_flat_road_buffer(LineString([(0.0, 21.0), (13.0, 21.0)]), 4.0)
    spur = LineString([(13.0, 21.0), (13.0, 26.0)])

    sc = score_plan(
        "M4_test",
        bld,
        vehicular_graph=G,
        pedestrian_lines=[spur],
        existing_vehicular_lines=[LineString([(0.0, 0.0), (0.0, 40.0)])],
        vehicle=VEHICLE_PROFILES["mini_fire_tender"],
        vehicular_width_m=4.0,
        pedestrian_width_m=1.5,
        smooth_corridors=True,
        pre_smoothing_buffers=[pre_buf],
        status="Optimal",
        mip_gap=0.0,
        optimality_gap_pct=0.0,
        solve_time_s=0.42,
    )
    flat = sc.to_flat_dict()
    assert flat["model_id"] == "M4_test"
    assert flat["status"] == "Optimal"
    assert flat["mip_gap_pct"] == 0.0
    assert flat["n_buildings"] == 2
    assert flat["destroyed_area_m2"] + flat["remaining_area_m2"] == pytest.approx(flat["total_building_area_m2"], abs=1e-2)
    assert flat["pre_smoothing_destroyed_area_m2"] == pytest.approx(0.0, abs=1e-3)
    assert flat["network_reach_30m_share"] == 1.0
    assert flat["solve_time_s"] == pytest.approx(0.42, abs=1e-3)
