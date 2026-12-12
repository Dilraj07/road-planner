# tests/test_drivability.py
import math
import geopandas as gpd
import networkx as nx
import numpy as np
import pytest
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union

from src import geometry_audit
from src.medial_graph import (
    _merge_degree2_chains,
    _unit_tangent,
    add_clearance_curves,
    add_clearance_shortcuts,
    build_medial_axis_gap_graph,
    compute_building_frontage_groups,
    compute_junction_turn_penalties,
    prepare_solver_payload,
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
    extract_corridor_polylines,
    make_flat_road_buffer,
    reconstruct_corridor_graph,
    resample_polyline,
    smooth_and_audit_plan,
    smooth_corridor_elastic_band,
)


def test_vehicle_alignment_measures_dead_ends_beyond_forks():
    graph = nx.Graph()
    coords = {0: (0, 0), 1: (34, 0), 2: (49, 0), 3: (34, 8)}
    for node, pos in coords.items():
        graph.add_node(node, pos=pos)
    for u, v in [(0, 1), (1, 2), (1, 3)]:
        line = LineString([coords[u], coords[v]])
        graph.add_edge(u, v, geometry=line, length_m=line.length)
    street = MultiLineString([[(-10, 10), (0, 10)], [(-10, 0), (0, 0)]])
    audit = geometry_audit.audit_vehicle_alignment(
        graph, None, VEHICLE_PROFILES["mini_fire_tender"], {0}, [street],
    )
    assert audit["screened_dead_ends"] == 1
    assert audit["junction_turn_failures"] == 2
    assert audit["unrooted_components"] == 0


def test_shortcut_requires_width_and_does_not_create_an_unmodelled_crossing():
    graph = nx.Graph()
    for node, pos in {"start": (0, 0), "corner": (0, 8), "end": (8, 8)}.items():
        graph.add_node(node, pos=pos)
    for u, v in [("start", "corner"), ("corner", "end")]:
        graph.add_edge(u, v, geometry=LineString([graph.nodes[u]["pos"], graph.nodes[v]["pos"]]))
    envelope = Polygon([(-5, -5), (13, -5), (13, 13), (-5, 13)])
    expanded = add_clearance_shortcuts(graph, envelope, Polygon(), 4.0)
    assert expanded["start"]["end"]["edge_type"] == "clearance_shortcut"
    assert not graph.has_edge("start", "end")

    obstacle = Point(3, 5).buffer(0.5)
    assert not expanded["start"]["end"]["geometry"].intersects(obstacle)
    assert not add_clearance_shortcuts(graph, envelope, obstacle, 4.0).has_edge("start", "end")

    graph.add_node("cross-a", pos=(3, 5))
    graph.add_node("cross-b", pos=(5, 3))
    graph.add_edge("cross-a", "cross-b", geometry=LineString([(3, 5), (5, 3)]))
    assert not add_clearance_shortcuts(graph, envelope, Polygon(), 4.0).has_edge("start", "end")

    graph.remove_edge("cross-a", "cross-b")
    graph.nodes["cross-a"]["pos"] = (8, 7)
    graph.nodes["cross-b"]["pos"] = (8, 9)
    graph.add_edge("cross-a", "cross-b", geometry=LineString([(8, 7), (8, 9)]))
    assert not add_clearance_shortcuts(graph, envelope, Polygon(), 4.0).has_edge("start", "end")


def test_curved_alignment_retains_competing_shortcut_and_passes_turn_screen():
    graph = nx.Graph()
    for node, pos in {"start": (0, 0), "corner": (0, 10), "end": (10, 10)}.items():
        graph.add_node(node, pos=pos)
    for u, v in [("start", "corner"), ("corner", "end"), ("start", "end")]:
        line = LineString([graph.nodes[u]["pos"], graph.nodes[v]["pos"]])
        graph.add_edge(u, v, geometry=line, length_m=line.length,
                       edge_type="clearance_shortcut" if v == "end" and u == "start" else "void_medial")
    envelope = Polygon([(-5, -5), (15, -5), (15, 15), (-5, 15)])
    expanded = add_clearance_curves(graph, envelope, Polygon(), 4.0)
    curved_edges = [(u, v) for u, v, data in expanded.edges(data=True) if data["edge_type"] == "clearance_curve"]
    assert len(curved_edges) == 2
    assert expanded["start"]["end"]["edge_type"] == "clearance_shortcut"
    curve = expanded.edge_subgraph(curved_edges)
    street = LineString([(0, -10), (0, 0)])
    original_corner = graph.edge_subgraph([("start", "corner"), ("corner", "end")])
    original = geometry_audit.audit_vehicle_alignment(
        original_corner, None, VEHICLE_PROFILES["mini_fire_tender"], {"start"}, [street],
    )
    result = geometry_audit.audit_vehicle_alignment(
        curve, None, VEHICLE_PROFILES["mini_fire_tender"], {"start"}, [street],
    )
    assert original["noncompliant_bends"] > 0
    assert result["noncompliant_bends"] == 0
    assert result["junction_turn_failures"] == 0
    obstacle = Point(4, 7.5).buffer(0.3)
    assert add_clearance_curves(graph, envelope, obstacle, 4.0).number_of_edges() == graph.number_of_edges()


def test_curve_search_can_follow_short_connected_approach_sections():
    positions = [(0, 0), (0, 4), (0, 8), (0, 12), (4, 12), (8, 12), (12, 12)]
    graph = nx.path_graph(len(positions))
    nx.set_node_attributes(graph, dict(enumerate(positions)), "pos")
    for u, v in graph.edges:
        graph[u][v]["geometry"] = LineString([positions[u], positions[v]])
    envelope = Polygon([(-5, -5), (17, -5), (17, 17), (-5, 17)])
    immediate = add_clearance_curves(graph, envelope, Polygon(), 4.0, extend_approaches=False)
    assert immediate.number_of_edges() == graph.number_of_edges()

    extended = add_clearance_curves(graph, envelope, Polygon(), 4.0)
    curves = [(u, v, data["geometry"]) for u, v, data in extended.edges(data=True)
              if data.get("edge_type") == "clearance_curve"]
    assert curves
    assert all(u < 2 and v > 4 for u, v, _ in curves)
    assert all(not geometry_audit.has_tight_internal_bend(line, VEHICLE_PROFILES["mini_fire_tender"])
               for _, _, line in curves)

    graph.remove_edge(1, 2)
    assert add_clearance_curves(graph, envelope, Polygon(), 4.0).number_of_edges() == graph.number_of_edges()


def test_medial_axis_never_cuts_through_building_interiors():
    """Core invariant: void_medial edges stay strictly outside building walls."""
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    large_house = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    small_shack = Polygon([(29, 15), (35, 15), (35, 21), (29, 21)])
    bldgs = gpd.GeoDataFrame(geometry=[large_house, small_shack])

    G = build_medial_axis_gap_graph(block, bldgs, sample_step_m=1.5)
    for u, v, edge in G.edges(data=True):
        coords = edge["geometry"].coords
        assert {coords[0], coords[-1]} == {G.nodes[u]["pos"], G.nodes[v]["pos"]}
        assert block.covers(edge["geometry"])
    assert G.number_of_edges() > 0

    for _, _, d in G.edges(data=True):
        if d["edge_type"] == "void_medial":
            assert not d["geometry"].intersects(large_house)
            assert not d["geometry"].intersects(small_shack)
            assert d["w_gap_m"] >= 0.0


def test_touching_buildings_stay_connected_via_bridge_fallback():
    """Stress test: touching roofs creating a sealed courtyard must remain 100% connected."""
    block = Polygon([(0, 0), (50, 0), (50, 50), (0, 50)])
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
    assert overlap_frac < 0.25


def test_smoothed_corridor_improves_menger_turning_radius():
    """Elastic smoothing on an open 90-degree bend must improve turning-radius compliance."""
    raw_line = LineString([(0, 0), (18, 0), (18, 18)])
    empty_bldgs = gpd.GeoDataFrame(geometry=[])
    vehicle = VEHICLE_PROFILES["mini_fire_tender"]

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
    G.add_edge(0, 1, length_m=10.0, is_gateway_edge=True)
    G.add_edge(1, 2, length_m=60.0, is_gateway_edge=False)
    G.add_edge(1, 3, length_m=30.0, is_gateway_edge=False)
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
    bldg = Polygon([(5, 11), (15, 11), (15, 16), (5, 16)])
    bldgs = gpd.GeoDataFrame(geometry=[bldg])
    G = nx.Graph()
    G.add_edge(0, 1, geometry=line, length_m=20.0, is_gateway_edge=True)

    res = audit_corridor_drivability([line], G, bldgs, VEHICLE_PROFILES["mini_fire_tender"])
    assert abs(res["destroyed_area_m2"] - 10.0) < 0.25


def test_sample_polygon_adaptive_preserves_corners_and_adapts():
    """Verifies that all polygon vertices are retained and small shacks sample finer."""
    small_poly = Polygon([(0, 0), (2, 0), (2, 2), (0, 2)])
    pts_small, owners_small = sample_polygon_adaptive(small_poly, owner_id=1, base_step_m=1.5, min_step_m=0.6)
    for corner in [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]:
        assert any(math.isclose(p[0], corner[0], abs_tol=1e-4) and math.isclose(p[1], corner[1], abs_tol=1e-4) for p in pts_small)
    assert all(o == 1 for o in owners_small)
    assert len(pts_small) > 4


def test_classify_impact_tier_thresholds():
    """Verifies exact 4-tier damage classification thresholds."""
    assert classify_impact_tier(0.0, 50.0) == "none"
    assert classify_impact_tier(1e-6, 50.0) == "none"
    assert classify_impact_tier(0.15, 30.0) == "facade_clip"
    assert classify_impact_tier(0.25, 20.0) == "partial_retrofit"
    assert classify_impact_tier(0.55, 20.0) == "severe_demolition"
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


# =============================================================================
# Inter-Team Integration Tests: Frontage Mapping, Payload & Post-Solve Auditing
# =============================================================================

def test_compute_building_frontage_groups():
    """Verifies each building is mapped to accessible graph nodes within reach."""
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    large_house = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    small_shack = Polygon([(29, 15), (35, 15), (35, 21), (29, 21)])
    bldgs = gpd.GeoDataFrame(geometry=[large_house, small_shack])

    G = build_medial_axis_gap_graph(block, bldgs)
    groups = compute_building_frontage_groups(G, bldgs, max_frontage_m=10.0)

    assert len(groups) == 2
    # Both buildings must have at least one terminal node
    assert len(groups[0]) > 0
    assert len(groups[1]) > 0

    # Terminal nodes must be close to the building footprint
    for nid in groups[0]:
        pt = Point(G.nodes[nid]["pos"])
        assert large_house.distance(pt) <= 10.0


def test_compute_junction_turn_penalties():
    """Verifies that sharp turns (>45 deg) receive correct linearized penalties."""
    G = nx.Graph()
    G.add_node(0, pos=(0.0, 0.0))
    G.add_node(1, pos=(10.0, 0.0))
    G.add_node(2, pos=(10.0, 10.0))  # 90-degree turn at node 1

    e1 = LineString([(0.0, 0.0), (10.0, 0.0)])
    e2 = LineString([(10.0, 0.0), (10.0, 10.0)])
    G.add_edge(0, 1, geometry=e1)
    G.add_edge(1, 2, geometry=e2)

    edge_index_map = {(0, 1): 0, (1, 2): 1}
    penalties = compute_junction_turn_penalties(G, edge_index_map, min_deflection_deg=45.0)

    assert len(penalties) == 1
    assert penalties[0]["junction_node"] == 1
    assert math.isclose(penalties[0]["deflection_deg"], 90.0, abs_tol=1.0)
    assert math.isclose(penalties[0]["penalty"], 1.0, abs_tol=0.05)


def test_prepare_solver_payload_completeness():
    """Verifies the complete handoff payload for Akshar's MILP solver."""
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    large_house = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    small_shack = Polygon([(29, 15), (35, 15), (35, 21), (29, 21)])
    bldgs = gpd.GeoDataFrame(geometry=[large_house, small_shack])
    alley = LineString([(27.0, 0.0), (27.0, 40.0)])
    alleys = gpd.GeoDataFrame(geometry=[alley])

    payload = prepare_solver_payload(
        block_poly=block,
        buildings_gdf=bldgs,
        existing_alleys_gdf=alleys,
        road_width_m=4.0,
        alley_discount=0.50,
    )

    required_keys = [
        "G", "edges", "edge_index_map", "lengths", "raw_lengths",
        "roots", "groups", "edge_overlaps", "multi_offset_overlaps",
        "edge_hits", "bldg_areas", "civic_lockout_edges", "junction_turn_penalties",
    ]
    for key in required_keys:
        assert key in payload

    assert len(payload["edges"]) == len(payload["lengths"])
    assert len(payload["roots"]) > 0
    assert len(payload["groups"]) == 2
    # At least one edge along the alley must receive the 50% construction discount
    assert any(payload["lengths"][i] < payload["raw_lengths"][i] for i in range(len(payload["edges"])))


def test_extract_corridors_and_smooth_and_audit_plan():
    """Verifies post-solve corridor reconstruction, polyline extraction, and master audit."""
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    bldg = Polygon([(10, 10), (20, 10), (20, 20), (10, 20)])
    bldgs = gpd.GeoDataFrame(geometry=[bldg])

    G = build_medial_axis_gap_graph(block, bldgs)
    edges = list(G.edges())
    # Simulate Akshar choosing the first 4 edges
    chosen_idx = list(range(min(4, len(edges))))

    subgraph = reconstruct_corridor_graph(G, chosen_idx)
    assert subgraph.number_of_edges() == len(chosen_idx)

    corridors = extract_corridor_polylines(subgraph)
    assert len(corridors) > 0
    assert all(isinstance(c, LineString) for c in corridors)

    # Master audit execution
    vehicle = VEHICLE_PROFILES["mini_fire_tender"]
    audit = smooth_and_audit_plan(subgraph, bldgs, vehicle)

    assert "turn_compliance_pct" in audit
    assert "road_polygon" in audit
    assert "tier_counts" in audit
    assert "smoothed_corridors" in audit
    assert len(audit["smoothed_corridors"]) == len(corridors)


def test_corridor_extraction_preserves_mixed_node_gateway_and_closed_loop():
    graph = nx.Graph()
    positions = {1: (0, 0), (5, 2): (5, 2), 2: (10, 0), 3: (20, 0), 4: (25, 5), 5: (30, 0)}
    for node, pos in positions.items():
        graph.add_node(node, pos=pos, is_gateway=node == (5, 2))
    for u, v in [(1, (5, 2)), ((5, 2), 2), (3, 4), (4, 5), (5, 3)]:
        line = LineString([positions[v], positions[u]])
        graph.add_edge(u, v, geometry=line, length_m=line.length)

    corridors = extract_corridor_polylines(graph)
    assert len(corridors) == 3
    assert sum(Point(5, 2).intersects(line.boundary) for line in corridors) == 2
    assert sum(line.is_ring for line in corridors) == 1
    assert unary_union(corridors).equals(unary_union([data["geometry"] for _, _, data in graph.edges(data=True)]))


def test_turn_audit_counts_collinear_reversal_as_a_failed_bend():
    line = LineString([(0, 0), (6, 0), (0, 0)])
    audit = audit_corridor_drivability([line], nx.Graph(), None, VEHICLE_PROFILES["mini_fire_tender"])
    assert audit["total_bends"] == audit["sharp_turns_gt60"] == 1
    assert audit["turn_compliance_pct"] == 0.0


@pytest.mark.parametrize("constraint", ["building", "barrier", "envelope"])
def test_corridor_refinement_rolls_back_new_site_impacts(monkeypatch, constraint):
    graph = nx.Graph()
    raw = LineString([(0, 0), (20, 0)])
    graph.add_node(0, pos=raw.coords[0])
    graph.add_node(1, pos=raw.coords[-1])
    graph.add_edge(0, 1, geometry=raw, length_m=raw.length)
    shifted = LineString([(0, 0), (10, 5), (20, 0)])
    monkeypatch.setattr(geometry_audit, "smooth_corridor_elastic_band", lambda **kw: shifted)
    roof = Polygon([(9, 4), (11, 4), (11, 6), (9, 6)])
    roofs = gpd.GeoDataFrame(geometry=[roof] if constraint == "building" else [])
    barrier = roof if constraint == "barrier" else None
    envelope = raw.buffer(2.5) if constraint == "envelope" else None

    audit = smooth_and_audit_plan(graph, roofs, VEHICLE_PROFILES["mini_fire_tender"],
                                  allowed_area=envelope, protected_barriers=barrier)
    assert audit["n_reverted_corridors"] == 1
    assert audit["smoothed_corridors"] == [raw]
    assert audit["destroyed_area_m2"] == 0
    assert audit["corridor_screen_passed"] is (None if constraint == "building" else True)

    if constraint == "envelope":
        audit = smooth_and_audit_plan(graph, roofs, VEHICLE_PROFILES["mini_fire_tender"],
                                      allowed_area=raw.buffer(0.5))
        assert audit["smoothed_corridors"] == [raw]
        assert audit["corridor_screen_passed"] is False
