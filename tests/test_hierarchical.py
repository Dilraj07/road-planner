"""Two-tier hierarchical reblocking: 4 m vehicular spine to k <= 2, then 1.5 m spurs to k = 1."""
import pathlib
import sys

import geopandas as gpd
import networkx as nx
import numpy as np
import pytest
import shapely
from shapely.geometry import LineString, box

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from exact_steiner import block_v2_inputs, solve_group_steiner  # noqa: E402
from geometry_audit import VehicleProfile, vehicle_for_width  # noqa: E402
from hierarchical_plan import (  # noqa: E402
    _additional_loss_inputs, _incompatible_street_entries, _incompatible_vehicle_turns, _walking_shortcuts,
    access_depth, link_mapped_streets,
    solve_hierarchical_reblocking,
)
from metrics import compute_network_access_metrics  # noqa: E402
from reblock_core import build_graph, parcel_depth, synth_block, tessellate  # noqa: E402


def test_hybrid_can_reach_frontage_on_a_new_costed_boundary(monkeypatch):
    block = box(0, 0, 8, 8)
    cells = gpd.GeoDataFrame(geometry=[box(x, y, x + 4, y + 4) for x in (0, 4) for y in (0, 4)], crs=32643)
    buildings = gpd.GeoDataFrame(geometry=cells.geometry.buffer(-1), crs=32643)
    monkeypatch.setattr("hierarchical_plan.tessellate", lambda *_: cells)
    street = LineString([(0, 0), (0, 8)])
    gap = nx.Graph()
    options = dict(existing_street_lines=[street], pedestrian_only=True, preserve_footprints=True,
                   allowed_area=block.buffer(0.8), threads=1)
    base = solve_hierarchical_reblocking(block, buildings, gap, **options)
    hybrid = solve_hierarchical_reblocking(block, buildings, gap, add_boundary_candidates=True, **options)

    assert base["n_unserved_k1"] == 2 and not base["spur_lines"]
    assert hybrid["n_unserved_k1"] == 0
    assert hybrid["total_pedestrian_length_m"] > 0
    assert hybrid["n_walking_boundary_sections"] > 0
    assert hybrid["destroyed_area_m2"] == 0
    assert shapely.union_all(hybrid["spur_lines"]).intersects(street)


def test_street_entry_screen_excludes_the_bad_movement_and_keeps_the_straight_one():
    graph = nx.Graph()
    graph.add_node("street", pos=(0, 0))
    graph.add_node("straight", pos=(8, 0))
    graph.add_node("turn", pos=(0, 8))
    edges = [("street", "straight"), ("street", "turn"), ("ROAD", "street")]
    graph.add_edges_from(edges)
    failures = []
    rejected = _incompatible_street_entries(
        graph, edges, (), vehicle_for_width(4.0), [LineString([(-10, 0), (0, 0)])], failures,
    )
    assert rejected == [(2, 1)]
    assert failures[0]["kind"] == "candidate_street_entry_turn"


def test_walking_shortcut_saves_a_real_street_detour_within_budget():
    s1, s2, a, b = (0., 0.), (4., 0.), (0., 2.), (4., 2.)
    edges = [(s1, a), (s2, b), (a, b), ("ROAD", s1), ("ROAD", s2)]
    graph = nx.Graph(edges)
    street = LineString([s1, (0, -10), (4, -10), s2])
    footprints = gpd.GeoDataFrame(geometry=[box(10, 10, 12, 12)], crs=32643)
    payload = dict(edges=edges, lengths=[2., 2., 4., 0., 0.], forbidden=[], building_area={0: 4.},
                   buffers=[LineString(edge).buffer(.5) for edge in edges[:3]] + [None, None],
                   edge_overlaps=[[] for _ in edges])
    args = (graph, payload, footprints, [], [0, 1], [], [{a}, {b}], [street])
    extra, _, report = _walking_shortcuts(*args, 4.)
    assert extra == [2]
    assert report["mean_trip_before_m"] == pytest.approx(28)
    assert report["mean_trip_after_m"] == pytest.approx(4)
    assert _walking_shortcuts(*args, 3.9)[0] == []
    payload["forbidden"] = [2]
    assert _walking_shortcuts(*args, 4.)[0] == []


def test_mapped_street_roots_replace_boundary_roots_and_cost_tie_ins():
    G = nx.Graph()
    G.add_node("ROAD")
    G.add_nodes_from([(0, {"pos": (1, 0)}), (1, {"pos": (19, 0)})])
    G.add_edge("ROAD", 1, weight=0)
    G.add_edge(0, 1)
    streets = [LineString([(0, 0), (0, 20)])]
    linked = link_mapped_streets(G, streets, 1.5)
    assert list(linked["ROAD"]) == [("street_tie", 0)]
    connector = linked[0][("street_tie", 0)]
    assert connector["length_m"] == pytest.approx(1)
    assert connector["geometry"].intersects(streets[0])
    obstacle = gpd.GeoDataFrame(geometry=[box(0.25, -1, 0.75, 1)], crs=32643)
    payload = block_v2_inputs(linked, obstacle, 1.5)
    forbidden = [set(payload["edges"][i]) for i in payload["forbidden"]]
    assert {0, ("street_tie", 0)} in forbidden

    crossing = link_mapped_streets(G, [LineString([(10, -5), (10, 5)])], 0)
    contact, = crossing["ROAD"]
    assert crossing.nodes[contact]["pos"] == (10, 0)
    assert set(crossing[contact]) == {0, 1, "ROAD"}

    buildings = gpd.GeoDataFrame(geometry=[box(2, 2, 4, 4), box(14, 2, 16, 4)], crs=32643)
    block = box(0, 0, 20, 20)
    result = solve_hierarchical_reblocking(block, buildings, G, compare_flat=True, existing_street_lines=streets)
    assert result["status"] == "OPTIMAL"
    assert result["share_k1"] == 1
    assert any(line.equals(connector["geometry"]) for line in result["spur_lines"])

    unavailable = solve_hierarchical_reblocking(block, buildings, G, existing_street_lines=[])
    assert unavailable["status"] == "INFEASIBLE"
    assert unavailable["n_street_roots"] == 0
    assert unavailable["served_k1"] == 0
    assert unavailable["n_unserved_k1"] == len(buildings)


def test_mapped_plan_uses_width_specific_right_of_way_screen():
    block = box(0, 0, 20, 20)
    buildings = gpd.GeoDataFrame(geometry=[box(2, 2, 4, 4), box(14, 2, 16, 4)], crs=32643)
    graph = nx.Graph()
    graph.add_node(0, pos=(1, 0))
    graph.add_node(1, pos=(19, 0))
    graph.add_edge(0, 1)
    street = LineString([(0, 0), (0, 20)])
    land = box(0, -1, 20, 1)
    offset_land = box(0, 0, 20, 4)
    offset = block_v2_inputs(graph, buildings, 4, buffer_mode="best", allowed_area=offset_land)
    assert offset["forbidden"] == []
    assert offset_land.covers(offset["buffers"][0])

    result = solve_hierarchical_reblocking(
        block, buildings, graph, compare_flat=True, existing_street_lines=[street], allowed_area=land,
    )
    assert result["status"] == "OPTIMAL"
    assert result["widths_m"] == (4, 1.5)
    assert result["spur_edges"]
    assert all(land.covers(corridor) for corridor in result["row_spur"])
    assert result["n_spatially_forbidden_pedestrian"] == 0
    assert result["n_spatially_forbidden_vehicular"] > 0
    assert result["flat_status"] == "Infeasible"

    blocked = solve_hierarchical_reblocking(
        block, buildings, graph, existing_street_lines=[street], allowed_area=land,
        protected_barriers=LineString([(4, -1), (4, 1)]),
    )
    assert blocked["status"] == "INFEASIBLE"
    assert blocked["spur_lines"] == []


@pytest.mark.parametrize("pedestrian_only", [False, True])
def test_mapped_plan_keeps_reachable_frontage_when_barrier_blocks_one_target(pedestrian_only):
    block = box(0, 0, 30, 20)
    buildings = gpd.GeoDataFrame(
        geometry=[box(2, 2, 4, 4), box(12, 2, 14, 4), box(24, 2, 26, 4)], crs=32643,
    )
    graph = nx.path_graph(4)
    for node, x in enumerate((1, 8, 19, 29)):
        graph.nodes[node]["pos"] = (x, 0)
    street = LineString([(0, -10), (0, 0)])
    barrier = LineString([(15, -3), (15, 3)])
    envelope = box(0, -1, 30, 1) if pedestrian_only else None
    plan = solve_hierarchical_reblocking(
        block, buildings, graph, existing_street_lines=[street],
        protected_barriers=barrier, allowed_area=envelope, compare_flat=True,
    )

    assert plan["status"] == "PARTIAL"
    assert plan["flat_status"] == "Infeasible"
    assert plan["unserved_k1"] == {2: "no_admissible_path"}
    assert plan["n_unreachable_k1"] == 0 and plan["n_screened_out_k1"] == 1
    assert plan["served_k1"] == plan["share_k1"] == pytest.approx(2 / 3)
    assert bool(plan["spur_lines"]) is pedestrian_only
    assert bool(plan["spine_lines"]) is not pedestrian_only
    assert shapely.union_all(plan["spine_lines"] + plan["spur_lines"]).intersects(street)
    assert all(not corridor.intersects(barrier) for corridor in plan["row_spine"] + plan["row_spur"])


def test_pedestrian_only_skips_vehicular_service_target_and_preserves_street_ties():
    block = box(0, 0, 30, 20)
    buildings = gpd.GeoDataFrame(
        geometry=[box(2, 2, 4, 4), box(12, 2, 14, 4), box(24, 2, 26, 4)], crs=32643,
    )
    graph = nx.path_graph(4)
    for node, x in enumerate((1, 8, 19, 29)):
        graph.nodes[node]["pos"] = (x, 0)
    street = LineString([(0, -10), (0, 0)])
    plan = solve_hierarchical_reblocking(block, buildings, graph, existing_street_lines=[street],
                                         pedestrian_only=True, compare_flat=True)

    assert plan["plan_mode"] == "pedestrian_only"
    assert plan["status"] == "OPTIMAL" and plan["share_k1"] == 1
    assert plan["stage1"]["status"] == "skipped" and plan["served_k2"] is None
    assert plan["n_terminals_k2"] == 0 and plan["k_after_spine"] == 0
    assert not plan["spine_lines"] and plan["total_vehicular_length_m"] == 0
    assert plan["flat_lines"]
    assert shapely.union_all(plan["spur_lines"]).intersects(street)
    with pytest.raises(ValueError, match="requires mapped streets"):
        solve_hierarchical_reblocking(block, buildings, graph, pedestrian_only=True)


def test_shared_cap_counts_only_new_spur_overlap_on_top_of_the_spine():
    buildings = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=32643)
    payload = dict(buffers=[box(2, 0, 5.5, 10), box(2, 0, 4.5, 10)],
                   edge_overlaps=[[(0, 0.35)], [(0, 0.25)]], building_area={0: 100},
                   loss_atoms=[], turn_pairs=[], alley=None, forbidden=[])
    inputs = _additional_loss_inputs(payload, buildings, [box(0, 0, 3, 10)])
    result = solve_group_steiner([("street", "a"), ("street", "b")], [1, 1], ["street"], [{"a"}, {"b"}],
                                 max_severe=0, **inputs)
    assert result["status"] == "Optimal"
    assert result["chosen"] == [1]
    assert result["z"] == pytest.approx({0: 0.45})


@pytest.mark.parametrize("block_candidate", [False, True])
def test_entrance_targets_node_exact_contacts_and_preserve_unknowns(block_candidate):
    buildings = gpd.GeoDataFrame(geometry=[
        box(7, 5, 9, 7), box(13, 7, 15, 9), box(16, 11, 18, 13),
        box(17, 5, 19, 7), box(1, 12, 3, 14), box(9, 10, 11, 12),
    ], crs=32643)
    approaches = [
        LineString([(8, 5), (8, 2)]),          # hits the interior of the candidate line
        LineString([(14, 7), (14, 2)]),        # crosses the mapped barrier
        LineString([(18, 5), (18, 3)]),        # ends one metre short of the candidate
        LineString([(1, 13), (0, 13)]),        # already tied to the public street
        LineString([(10, 10), (10, 3), (8, 3)]),  # joins the first approach
        LineString([(7, 6), (8, 6)]),         # a second door on the first building, blocked by a roof
    ]
    street = LineString([(0, 0), (0, 20)])
    barriers = [LineString([(13, 4), (15, 4)])]
    if block_candidate:
        barriers.append(LineString([(4, 1), (4, 3)]))
    protected = shapely.union_all(barriers)
    graph = nx.Graph()
    graph.add_node(0, pos=(0, 2))
    graph.add_node(1, pos=(21, 2))
    graph.add_edge(0, 1)
    plan = solve_hierarchical_reblocking(
        box(0, 0, 22, 20), buildings, graph, existing_street_lines=[street],
        protected_barriers=protected, pedestrian_only=True, entrance_approaches=approaches, max_severe=0,
    )

    affected = "no_admissible_path" if block_candidate else "served"
    assert plan["entrance_status"] == {
        0: affected, 1: "blocked", 2: "unknown", 3: "no_network_contact", 4: "served", 5: affected,
    }
    assert plan["entrance_approach_status"][0] == {"building_index": 0, "status": affected}
    assert plan["entrance_approach_status"][5] == {"building_index": 0, "status": "blocked"}
    assert plan["walking_target_basis"] == "entrance_approaches"
    assert plan["status"] == "PARTIAL"
    assert plan["severe_demolitions"] == 0
    if block_candidate:
        assert not plan["spur_lines"]
    else:
        assert shapely.union_all(plan["spur_lines"]).equals(LineString([(0, 2), (8, 2)]))
    reach = compute_network_access_metrics(buildings, [street], planned_pedestrian_lines=plan["spur_lines"],
                                           entrance_approaches=approaches, protected_barriers=protected)
    assert reach.network_reach_share == pytest.approx((1 if block_candidate else 3) / 6)
    assert reach.n_buildings_without_entrance_evidence == 1


def test_empty_entrance_layer_reports_unknown_without_constructing_footpaths():
    buildings = gpd.GeoDataFrame(geometry=[box(7, 5, 9, 7)], crs=32643)
    graph = nx.Graph()
    graph.add_node(0, pos=(0, 2))
    graph.add_node(1, pos=(19, 2))
    graph.add_edge(0, 1)
    street = LineString([(0, 0), (0, 20)])
    result = solve_hierarchical_reblocking(box(0, 0, 20, 20), buildings, graph,
                                           existing_street_lines=[street], pedestrian_only=True,
                                           entrance_approaches=[])
    assert result["status"] == "NO_ENTRANCE_EVIDENCE"
    assert result["entrance_status"] == {0: "unknown"}
    assert result["spur_lines"] == []


@pytest.mark.parametrize("tight_street_turn", [True, False])
@pytest.mark.parametrize("explicit_profile", [False, True])
def test_vehicle_gate_screens_the_street_entry_and_replans_if_needed(tight_street_turn, explicit_profile):
    buildings = gpd.GeoDataFrame(
        geometry=[box(2, 2, 4, 4), box(12, 2, 14, 4), box(24, 2, 26, 4)], crs=32643,
    )
    graph = nx.path_graph(4)
    for node, x in enumerate((1, 8, 19, 29)):
        graph.nodes[node]["pos"] = (x, 0)
    street = LineString([(0, -10) if tight_street_turn else (-10, 0), (0, 0)])
    vehicle = VehicleProfile("Test vehicle", 3.0, 2.4, 5.5) if explicit_profile else None
    plan = solve_hierarchical_reblocking(
        box(0, 0, 30, 20), buildings, graph, existing_street_lines=[street],
        max_severe=0, compare_flat=True, require_vehicle_check=True, vehicle_profile=vehicle,
    )
    if tight_street_turn:
        assert plan["vehicle_screen"]["status"] == "rejected"
        assert plan["vehicle_screen"]["junction_turn_failures"] >= 1
        assert any(item["kind"] == "street_entry_turn" and tuple(item["xy"]) == (0, 0)
                   for item in plan["vehicle_screen"]["maneuver_failures"])
        assert plan["vehicle_screen"]["fallback"] == "pedestrian_only"
        assert not plan["spine_lines"] and plan["share_k1"] == 1
        assert shapely.union_all(plan["rejected_vehicle_lines"]).intersects(street)
        assert shapely.union_all(plan["spur_lines"]).intersects(street)
        assert plan["flat_status"] == "Vehicle screen rejected"
    else:
        assert plan["vehicle_screen"]["status"] == "passed"
        assert plan["vehicle_screen"]["swept_severe_demolitions"] == 0
        assert shapely.union_all(plan["spine_lines"]).intersects(street)
    if explicit_profile:
        assert plan["vehicle_screen"]["profile_parameters"]["width_m"] == 3.0
        assert plan["flat_vehicle_screen"]["profile"] == vehicle.name


def test_vehicle_gate_excludes_failed_street_entry_before_fallback(monkeypatch):
    import hierarchical_plan

    buildings = gpd.GeoDataFrame(
        geometry=[box(2, 2, 4, 4), box(12, 2, 14, 4), box(24, 2, 26, 4)], crs=32643,
    )
    graph = nx.path_graph(4)
    for node, x in enumerate((1, 8, 19, 29)):
        graph.nodes[node]["pos"] = (x, 0)
    street = LineString([(0, -10), (0, 0)])
    original = hierarchical_plan.solve_group_steiner
    excluded_street_links = []

    def record_solve(edges, *args, **kwargs):
        excluded_street_links.extend(
            edges[k] for k in kwargs["forbidden"] if hierarchical_plan.ROAD in edges[k]
        )
        return original(edges, *args, **kwargs)

    monkeypatch.setattr(hierarchical_plan, "solve_group_steiner", record_solve)
    plan = solve_hierarchical_reblocking(
        box(0, 0, 30, 20), buildings, graph, existing_street_lines=[street],
        max_severe=0, require_vehicle_check=True,
    )
    assert excluded_street_links
    assert plan["vehicle_screen"]["retried_street_entries"] >= 1
    assert plan["vehicle_screen"]["fallback"] == "pedestrian_only"


def test_vehicle_turn_screen_keeps_straight_pair_and_checks_turn_clearance():
    graph = nx.Graph()
    for node, xy in {"west": (-8, 0), "corner": (0, 0), "east": (8, 0),
                     "north": (0, 8), "gentle": (8, 3)}.items():
        graph.add_node(node, pos=xy)
    edges = [("west", "corner"), ("corner", "east"), ("corner", "north"), ("corner", "gentle")]
    graph.add_edges_from(edges)
    vehicle = vehicle_for_width(4.0)
    clear = _incompatible_vehicle_turns(graph, edges, (), vehicle, None, None, None)
    restricted = _incompatible_vehicle_turns(
        graph, edges, (), vehicle, None, box(1, 2.1, 2, 2.4), None,
    )
    assert (0, 1) not in clear and (0, 1) not in restricted
    assert (0, 2) in clear
    assert (0, 3) not in clear and (0, 3) in restricted


def test_internal_bend_excluded_from_vehicle_candidates_but_available_to_walk():
    buildings = gpd.GeoDataFrame(
        geometry=[box(2, 2, 4, 4), box(12, 2, 14, 4), box(24, 2, 26, 4)], crs=32643,
    )
    graph = nx.Graph()
    graph.add_node("street", pos=(0, 0))
    graph.add_node("end", pos=(29, 0))
    bent = LineString([(0, 0), (8, 0), (8, -8), (20, -8), (20, 0), (29, 0)])
    graph.add_edge("street", "end", geometry=bent)
    plan = solve_hierarchical_reblocking(
        box(0, -10, 30, 20), buildings, graph,
        existing_street_lines=[LineString([(-10, 0), (0, 0)])],
        terminal_rule="vertex", require_vehicle_check=True,
    )
    assert plan["n_tight_vehicle_bend_edges"] == 1
    assert not plan["spine_lines"]
    assert any(line.equals(bent) for line in plan["spur_lines"])


@pytest.fixture(scope="module")
def block():
    bld, poly = synth_block(36, seed=5, pitch=7.0)          # k = 3 before planning, 1-4 m between houses
    return bld, poly, solve_hierarchical_reblocking(poly, bld, time_limit=120)


def test_two_tiers_give_every_building_frontage(block):
    """Measured on the geometry, not assumed: after the spine no parcel is deeper than layer 2, and after the
    spurs every parcel shares >= 1 m of its boundary with a road (k = 1 for 100 % of buildings)."""
    _, _, r = block
    assert r["status"] == "OPTIMAL"
    assert r["block_k"] >= 3 and r["n_terminals_k2"] > 0 and r["n_terminals_k1"] > r["n_terminals_k2"]
    assert r["served_k2"] == 1.0 and r["served_k1"] == 1.0
    assert r["k_after_spine"] <= 2 and r["share_k2_after_spine"] == 1.0
    assert r["k_after_spurs"] == 1 and r["share_k1"] == 1.0


def test_tiers_are_disjoint_and_measured_at_their_widths(block):
    bld, _, r = block
    assert r["spine_edges"] and r["spur_edges"]
    assert not set(r["spine_edges"]) & set(r["spur_edges"])
    length = lambda ks: sum(shapely.LineString(r["edges"][k]).length for k in ks)
    assert r["total_vehicular_length_m"] == pytest.approx(length(r["spine_edges"]), abs=0.05)
    assert r["total_pedestrian_length_m"] == pytest.approx(length(r["spur_edges"]), abs=0.05)
    # lost floor area = exact union of 4 m spine and 1.5 m spur right-of-ways
    row = shapely.union_all([shapely.LineString(r["edges"][k]).buffer(2.0, cap_style="flat") for k in r["spine_edges"]]
                            + [shapely.LineString(r["edges"][k]).buffer(0.75, cap_style="flat") for k in r["spur_edges"]])
    lost = sum(shapely.intersection(g, row).area for g in bld.geometry)
    assert r["destroyed_area_m2"] == pytest.approx(lost, rel=1e-6, abs=1e-3)


def test_spine_objective_never_exceeds_the_flat_plan():
    """Stage 1 only has to reach the k <= 2 terminals, a subset of the k = 1 ones, so the flat single-tier plan
    (every building to k = 1 at 4 m, same weights) is feasible for it: its optimum can only be lower."""
    bld, poly = synth_block(36, seed=5, pitch=7.0)
    r = solve_hierarchical_reblocking(poly, bld, beta_turn=0.0, compare_flat=True, time_limit=120)
    assert r["status"] == "OPTIMAL" and r["flat_status"] == "Optimal"
    assert r["stage1"]["objective"] <= r["flat_objective"] + 1e-6


def test_block_with_full_frontage_needs_nothing():
    bld, poly = synth_block(4, seed=0)                     # 2 x 2 houses: every parcel touches the street
    r = solve_hierarchical_reblocking(poly, bld)
    assert r["status"] == "OPTIMAL" and r["n_terminals_k1"] == 0
    assert r["spine_edges"] == [] and r["spur_edges"] == [] and r["destroyed_area_m2"] == 0.0
    assert r["share_k1"] == 1.0


def test_access_depth_reduces_to_parcel_depth_on_the_street():
    bld, poly = synth_block(36, seed=5, pitch=7.0)
    tess = tessellate(bld, poly)
    assert np.array_equal(access_depth(tess, [poly.exterior]), parcel_depth(tess, poly))


def test_civic_structures_are_never_cut(block):
    bld, poly, r = block
    k = r["spine_edges"][0]
    civic = [shapely.LineString(r["edges"][k]).centroid.buffer(0.05)]     # a shrine on the planned spine
    G, _ = build_graph(bld, tessellate(bld, poly), poly, max_k=1)
    banned = set(block_v2_inputs(G, bld, 4.0, civic=civic)["forbidden"]) | \
        set(block_v2_inputs(G, bld, 1.5, civic=civic)["forbidden"])
    assert k in banned
    r2 = solve_hierarchical_reblocking(poly, bld, civic=civic, time_limit=120)
    assert r2["status"] in ("OPTIMAL", "INFEASIBLE")
    assert not set(r2["spine_edges"]) & banned
    assert not set(r2["spur_edges"]) & set(block_v2_inputs(G, bld, 1.5, civic=civic)["forbidden"])


def test_frontage_rule_gives_measured_frontage_on_the_tessellation_graph():
    """terminal_rule="frontage": a building is served only through an edge that runs along >= 1 m of its parcel, so
    measured frontage is 100 % (the vertex rule can leave corner-only touches)."""
    bld, poly = synth_block(36, seed=5, pitch=7.0)
    r = solve_hierarchical_reblocking(poly, bld, terminal_rule="frontage", time_limit=120)
    assert r["status"] == "OPTIMAL" and r["terminal_rule"] == "frontage" and r["n_frontage_fallback"] == 0
    assert r["served_k1"] == 1.0 and r["share_k1"] == 1.0 and r["k_after_spine"] <= 2


def test_link_street_and_frontage_groups():
    import networkx as nx
    from hierarchical_plan import frontage_groups, link_street
    poly = shapely.box(0, 0, 20, 20)
    G = nx.Graph()
    G.add_edge(0, 1); G.add_edge(1, 2)
    for n, p in {0: (0.5, 10.0), 1: (10.0, 10.0), 2: (14.0, 10.0)}.items():
        G.nodes[n]["pos"] = p
    H = link_street(G, poly, street_tol_m=1.5)
    assert set(H["ROAD"]) == {0} and "ROAD" not in G           # copy; only the vertex near the block edge
    import geopandas as gpd
    houses = gpd.GeoDataFrame(geometry=[shapely.box(11, 11, 13, 13), shapely.box(3, 2, 4, 3)])
    g = frontage_groups(H, houses, [0, 1], reach_m=3.0)
    assert g[0] == {1, 2} and g[1] == {0}                      # nearest vertex when none is within reach


medial_graph = pytest.importorskip("medial_graph")


@pytest.fixture(scope="module")
def medial_block():
    bld, poly = synth_block(36, seed=5, pitch=7.0)
    G = medial_graph.build_medial_axis_gap_graph(poly, bld, sample_step_m=1.5)
    return bld, poly, G, solve_hierarchical_reblocking(poly, bld, corridor_graph=G, compare_flat=True, time_limit=120)


def test_medial_axis_graph_plugs_in(medial_block):
    """Dilraj's medial-axis gap graph as corridor_graph: street links added, every building reached through an edge
    along its parcel, frontage measured inside the right-of-way, both tiers and the flat plan optimal."""
    bld, _, G, r = medial_block
    assert r["status"] == "OPTIMAL" and r["flat_status"] == "Optimal" and r["terminal_rule"] == "frontage"
    assert r["n_unreachable_k1"] == 0 and r["served_k2"] == 1.0 and r["served_k1"] == 1.0
    assert r["share_k1"] >= 1.0 - r["n_frontage_fallback"] / len(bld)
    assert r["stage1"]["n_detached"] == 0 and r["stage2"]["n_detached"] == 0


def test_medial_plan_loss_is_the_union_of_its_polyline_right_of_ways(medial_block):
    bld, _, _, r = medial_block
    assert r["spine_lines"] or r["spur_lines"]
    # shapely.buffer (quad_segs=8 at polyline bends), as block_v2_inputs builds the right-of-ways
    row = shapely.union_all([shapely.buffer(ln, 2.0, cap_style="flat") for ln in r["spine_lines"]]
                            + [shapely.buffer(ln, 0.75, cap_style="flat") for ln in r["spur_lines"]])
    lost = sum(shapely.intersection(g, row).area for g in bld.geometry)
    assert r["destroyed_area_m2"] == pytest.approx(lost, rel=1e-6, abs=1e-3)
    assert r["total_vehicular_length_m"] == pytest.approx(sum(ln.length for ln in r["spine_lines"]), rel=1e-6)


# ---- unserved reasons (Dilraj's review, 24 Nov 2026) and civic impacts of a plan ----
def test_unserved_reasons_classifies_every_non_k1_parcel():
    import geopandas as gpd
    from hierarchical_plan import unserved_reasons

    cells = [shapely.box(0, 0, 1, 1), shapely.box(1, 0, 2, 1), shapely.Polygon(), shapely.box(3, 0, 4, 1)]
    tess = gpd.GeoDataFrame(geometry=cells)
    depth = np.array([1, 2, np.inf, 2])
    assert unserved_reasons(tess, depth, lacking=[1], rule="frontage") == {1: "no_frontage_edge", 2: "no_cell",
                                                                          3: "other"}
    assert unserved_reasons(tess, depth, lacking=[], rule="vertex")[3] == "vertex_rule"


def test_solver_reports_unserved_and_row_polygons():
    bld, poly = synth_block(36, seed=5, pitch=7.0)
    r = solve_hierarchical_reblocking(poly, bld, time_limit=60)
    assert r["n_unserved_k1"] == round(len(bld) * (1 - r["share_k1"]))
    assert set(r["unserved_k1"].values()) <= {"no_cell", "no_frontage_edge", "vertex_rule", "other"}
    assert len(r["row_spine"]) == len(r["spine_edges"]) and len(r["row_spur"]) == len(r["spur_edges"])


def test_civic_impacts_counts_culverts_taps_and_toilets():
    import importlib
    import geopandas as gpd
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
    _he = importlib.import_module("03_hierarchical_eval")
    civic_impacts, select_civic = _he.civic_impacts, _he.select_civic

    civic = gpd.GeoDataFrame({
        "amenity": [None, None, "drinking_water", "toilets", "school", "drinking_water"],
        "waterway": ["drain", "ditch", None, None, None, None],
    }, geometry=[shapely.LineString([(2, -5), (2, 5)]),            # crosses the road once
                 shapely.LineString([(-5, 0.5), (15, 0.5)]),       # runs inside the road: one long piece
                 shapely.Point(5, 0), shapely.Point(8, 0.2), shapely.Point(30, 30), shapely.Point(6, 9)])
    road = [shapely.box(0, -2, 10, 2)]
    got = civic_impacts(civic, road, select_civic(civic, "structures"))
    assert got == dict(culvert_sites=1, drains_crossed=2, taps_in_row=1, toilets_in_row=1, locked_in_row=0)
    assert civic_impacts(civic, [], None)["culvert_sites"] == 0
    assert civic_impacts(civic, [shapely.box(29, 29, 31, 31)], select_civic(civic, "structures"))["locked_in_row"] == 1
