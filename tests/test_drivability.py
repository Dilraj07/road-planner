# tests/test_drivability.py
import math
import geopandas as gpd
import networkx as nx
import numpy as np
import pytest
from shapely.geometry import LineString, MultiPolygon, Point, Polygon

from src.medial_graph import (
    _merge_degree2_chains,
    _unit_tangent,
    build_medial_axis_gap_graph,
    sample_polygon_adaptive,
)
from src.geometry_audit import (
    VEHICLE_PROFILES,
    VehicleProfile,
    audit_corridor_drivability,
    audit_dead_ends,
    build_swept_path_polygon,
    classify_impact_tier,
    compute_edge_building_overlaps,
    make_flat_road_buffer,
    resample_polyline,
    smooth_corridor_elastic_band,
)


def test_medial_axis_never_cuts_through_building_interiors():
    """Core invariant: void_medial edges stay strictly outside building walls."""
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    large_house = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    small_shack = Polygon([(29, 15), (35, 15), (35, 21), (29, 21)])
    bldgs = gpd.GeoDataFrame(geometry=[large_house, small_shack])

    G = build_medial_axis_gap_graph(block, bldgs, sample_step_m=1.5)
    assert G.number_of_edges() > 0

    for _, _, d in G.edges(data=True):
        if d["edge_type"] == "void_medial":
            assert not d["geometry"].intersects(large_house)
            assert not d["geometry"].intersects(small_shack)
            assert d["w_gap_m"] >= 0.0


def test_touching_buildings_stay_connected_via_bridge_fallback():
    """Stress test: touching roofs creating a sealed courtyard must remain 100% connected."""
    block = Polygon([(0, 0), (50, 0), (50, 50), (0, 50)])
    # Four touching buildings enclosing a central courtyard (15..35, 15..35)
    b1 = Polygon([(10, 10), (40, 10), (40, 15), (10, 15)])
    b2 = Polygon([(10, 35), (40, 35), (40, 40), (10, 40)])
    b3 = Polygon([(10, 15), (15, 15), (15, 35), (10, 35)])
    b4 = Polygon([(35, 15), (40, 15), (40, 35), (35, 35)])
    bldgs = gpd.GeoDataFrame(geometry=[b1, b2, b3, b4])

    G = build_medial_axis_gap_graph(block, bldgs, enable_bridge_fallback=True)
    assert nx.is_connected(G)
    edge_types = {d["edge_type"] for _, _, d in G.edges(data=True)}
    assert "demolition_bridge" in edge_types


def test_flat_cap_prevents_endpoint_overlap_bleed():
    """Flat-cap buffers must not clip a building sitting 0.5m past the road endpoint."""
    road = LineString([(0, 10), (10, 10)])
    # Building starts at x=10.5 (0.5m beyond road end); a 4m round cap extends 2.0m to x=12.0!
    bldg = Polygon([(10.5, 8), (16, 8), (16, 12), (10.5, 12)])
    bldgs = gpd.GeoDataFrame(geometry=[bldg])

    overlaps, _ = compute_edge_building_overlaps([road], bldgs, road_width_m=4.0, offset_mode="center")
    assert len(overlaps[0]) == 0


def test_elastic_band_protects_inside_corner_house_vs_blind_smoothing():
    """
    A 90-degree alley with a house sitting directly on the inside corner:
    Elastic Band must deflect away from the corner house instead of blindly slicing it.
    """
    raw_alley = LineString([(0, 0), (15, 0), (15, 15)])
    corner_house = Polygon([(7.5, 2.2), (12.8, 2.2), (12.8, 7.5), (7.5, 7.5)])
    bldgs = gpd.GeoDataFrame(geometry=[corner_house])

    smoothed = smooth_corridor_elastic_band(raw_alley, bldgs, road_width_m=4.0, n_iters=30)
    road_buf = smoothed.buffer(2.0, cap_style=2, join_style=1)
    overlap_frac = road_buf.intersection(corner_house).area / corner_house.area

    # Must avoid severe demolition of the corner house
    assert overlap_frac < 0.25


def test_smoothed_corridor_improves_menger_turning_radius():
    """Elastic smoothing on an open 90-degree bend must improve turning-radius compliance."""
    raw_line = LineString([(0, 0), (18, 0), (18, 18)])
    empty_bldgs = gpd.GeoDataFrame(geometry=[])
    vehicle = VEHICLE_PROFILES["mini_fire_tender"]  # R_min = 5.5m

    G_dummy = nx.Graph()
    G_dummy.add_edge(0, 1, geometry=raw_line, length_m=raw_line.length, is_gateway_edge=True)

    raw_audit = audit_corridor_drivability([raw_line], G_dummy, empty_bldgs, vehicle)
    smoothed = smooth_corridor_elastic_band(raw_line, empty_bldgs, road_width_m=4.0, n_iters=35)
    smooth_audit = audit_corridor_drivability([smoothed], G_dummy, empty_bldgs, vehicle)

    assert smooth_audit["turn_compliance_pct"] >= raw_audit["turn_compliance_pct"]
    assert smooth_audit["sharp_turns_gt60"] <= raw_audit["sharp_turns_gt60"]


def test_dead_end_turnaround_audit_flags_long_spurs_only():
    """IFC 503.2.5 check: 60m dead-end spur flagged; 30m spur and 60m loop pass."""
    G = nx.Graph()
    # Gateway at node 0 -> junction at node 1 -> 60m dead-end leaf at node 2
    G.add_edge(0, 1, length_m=10.0, is_gateway_edge=True)
    G.add_edge(1, 2, length_m=60.0, is_gateway_edge=False)
    # Short 30m spur at node 3 (should pass)
    G.add_edge(1, 3, length_m=30.0, is_gateway_edge=False)
    # Closed loop 1 -> 4 -> 5 -> 1 (60m perimeter, zero dead ends)
    G.add_edge(1, 4, length_m=20.0, is_gateway_edge=False)
    G.add_edge(4, 5, length_m=20.0, is_gateway_edge=False)
    G.add_edge(5, 1, length_m=20.0, is_gateway_edge=False)

    violations = audit_dead_ends(G, max_dead_end_m=45.0)
    assert len(violations) == 1
    assert violations[0]["leaf_node"] == 2
    assert violations[0]["spur_length_m"] == 60.0


def test_post_smoothing_audit_matches_true_union_geometry():
    """Honesty invariant: reported destroyed_area_m2 must equal exact union overlap."""
    line = LineString([(0, 10), (20, 10)])
    bldg = Polygon([(5, 11), (15, 11), (15, 16), (5, 16)])  # 1m inside a 4m centered road
    bldgs = gpd.GeoDataFrame(geometry=[bldg])
    G = nx.Graph()
    G.add_edge(0, 1, geometry=line, length_m=20.0, is_gateway_edge=True)

    res = audit_corridor_drivability([line], G, bldgs, VEHICLE_PROFILES["mini_fire_tender"])
    # Road covers y in [8, 12]; building covers x in [5, 15], y in [11, 16] -> 10m x 1m = 10.0 m2
    assert abs(res["destroyed_area_m2"] - 10.0) < 0.25


# --- Deep Edge-Case and Stress Tests ---

def test_sample_polygon_adaptive_preserves_corners_and_adapts():
    """Verifies that all polygon vertices are retained and small shacks sample finer."""
    small_poly = Polygon([(0, 0), (2, 0), (2, 2), (0, 2)])  # area = 4 m2 -> step ~ 0.6m
    pts_small, owners_small = sample_polygon_adaptive(small_poly, owner_id=1, base_step_m=1.5, min_step_m=0.6)
    
    # Original 4 corners must be in sampled points
    for corner in [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]:
        assert any(math.isclose(p[0], corner[0], abs_tol=1e-4) and math.isclose(p[1], corner[1], abs_tol=1e-4) for p in pts_small)
    assert all(o == 1 for o in owners_small)
    assert len(pts_small) > 4  # must have subdivided perimeter


def test_classify_impact_tier_thresholds():
    """Verifies exact 4-tier damage classification thresholds."""
    assert classify_impact_tier(0.0, 50.0) == "none"
    assert classify_impact_tier(1e-6, 50.0) == "none"
    assert classify_impact_tier(0.15, 30.0) == "facade_clip"
    assert classify_impact_tier(0.25, 20.0) == "partial_retrofit"
    assert classify_impact_tier(0.55, 20.0) == "severe_demolition"
    # Even if overlap < 20%, if remaining area is < 12m2, it's severe demolition (uninhabitable)
    assert classify_impact_tier(0.10, 10.0) == "severe_demolition"


def test_multi_offset_buffers():
    """Verifies center, left, and right flat-cap offsets and ValueError on invalid mode."""
    line = LineString([(0, 0), (10, 0)])
    buf_center = make_flat_road_buffer(line, 4.0, offset_mode="center")
    buf_left = make_flat_road_buffer(line, 4.0, offset_mode="left")
    buf_right = make_flat_road_buffer(line, 4.0, offset_mode="right")

    assert math.isclose(buf_center.area, 40.0, rel_tol=1e-2)
    assert math.isclose(buf_left.area, 40.0, rel_tol=1e-2)
    assert math.isclose(buf_right.area, 40.0, rel_tol=1e-2)

    with pytest.raises(ValueError):
        make_flat_road_buffer(line, 4.0, offset_mode="invalid")


def test_multipolygon_building_handling():
    """Verifies that MultiPolygon buildings are sampled and handled seamlessly."""
    p1 = Polygon([(5, 5), (10, 5), (10, 10), (5, 10)])
    p2 = Polygon([(15, 5), (20, 5), (20, 10), (15, 10)])
    mp = MultiPolygon([p1, p2])
    block = Polygon([(0, 0), (30, 0), (30, 20), (0, 20)])
    bldgs = gpd.GeoDataFrame(geometry=[mp])

    G = build_medial_axis_gap_graph(block, bldgs)
    assert G.number_of_edges() > 0
    for _, _, d in G.edges(data=True):
        if d["edge_type"] == "void_medial":
            assert not d["geometry"].intersects(mp)


def test_empty_buildings_gdf():
    """Verifies build_medial_axis_gap_graph handles empty buildings gracefully without crash."""
    block = Polygon([(0, 0), (20, 0), (20, 20), (0, 20)])
    G_empty = build_medial_axis_gap_graph(block, gpd.GeoDataFrame(geometry=[]))
    assert isinstance(G_empty, nx.Graph)
    assert G_empty.number_of_nodes() == 0


def test_unit_tangent_direction_and_normalization():
    """Verifies unit tangent vectors are normalized to length 1."""
    t1 = _unit_tangent((0.0, 0.0), (3.0, 4.0))
    assert math.isclose(t1[0], 0.6, abs_tol=1e-4)
    assert math.isclose(t1[1], 0.8, abs_tol=1e-4)

    t_zero = _unit_tangent((5.0, 5.0), (5.0, 5.0))
    assert t_zero == (1.0, 0.0)
