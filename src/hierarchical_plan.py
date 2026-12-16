"""Two-tier hierarchical reblocking: a vehicular spine (k <= 2) plus pedestrian / utility spurs (k = 1).

    res = solve_hierarchical_reblocking(block_poly, buildings_gdf)

Stage 1 (vehicular spine, default 4 m): the Version 2 MILP (exact_steiner: area-weighted loss, severe demolition,
  turn penalty, alley discount, civic lockout) connects every building deeper than k = 2 to the street, i.e. the
  k <= 2 target of Soman et al. (2020) / Bettencourt & Marchio (Nature 2025): every home is at most one parcel
  away from a drivable road.
Stage 2 (spurs, default 1.5 m): the spine's vertices become roots (it is existing road now); the same MILP at the
  pedestrian width connects every remaining building that still lacks street frontage (k = 1). Turns are free
  by default on foot (spur_beta_turn = 0).

Candidate roads: the tessellation-boundary graph by default (reblock_core.build_graph; the R3 pipeline), or any
corridor_graph such as Dilraj's medial-axis gap graph (src/medial_graph.build_medial_axis_gap_graph), whose edges
carry polyline 'geometry' and 'length_m'. A building is a terminal if its parcel lies deeper than the target layer
(reblock_core.parcel_depth). On the tessellation graph it is served when the network reaches the cell vertex
nearest its centroid (as in R3); on a corridor graph, when it reaches any vertex within frontage_reach_m of the
building's walls (a group terminal: the solver picks which). Access is then MEASURED, not assumed: access_depth
recomputes every parcel's layer against the block edge plus the planned roads (frontage = >= min_frontage m of
the cell boundary on a road; on a corridor graph, inside its right-of-way), so 'k_after_spine' and 'share_k1'
are geometric outcomes.

Lost floor area and severe demolitions are the exact union of the spine's and the spurs' right-of-ways
(exact_steiner.realised_displacement), not the MILP's model value.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from itertools import combinations
import time

import numpy as np
import shapely

import networkx as nx
from shapely.ops import substring

from entrance_access import match_entrance_approaches
from exact_steiner import (_node_xy, block_v2_inputs, blocked_rights_of_way, edge_length, edge_line,
                           is_severe, loss_atoms_for, solve_group_steiner,
                           tier_counts, v2_kwargs)
from geometry_audit import (VehicleProfile, _menger_radius_and_angle, audit_vehicle_alignment,
                            build_swept_path_polygon, street_approach_points, tight_internal_bends, vehicle_for_width)
from reblock_core import ROAD, build_graph, parcel_depth, tessellate


def access_depth(tess, roads, snap_tol: float = 0.05, min_frontage: float = 1.0, zones=None) -> np.ndarray:
    """Parcel layer of each cell against a road network (lines / the block exterior): 1 = shares >= min_frontage m
    of its boundary with a road, d + 1 = shares >= min_frontage m with a layer-d cell (reblock_core.parcel_depth,
    with the planned roads added to the street). zones: road polygons (right-of-ways) whose overlap with a cell
    boundary also counts as frontage (for roads that run in the gaps between cells, not along their edges)."""
    geoms = tess.geometry.values
    n = len(geoms)
    depth = np.full(n, np.inf)
    valid = np.array([g is not None and not g.is_empty for g in geoms])
    net = shapely.union_all([r for r in roads if r is not None and not r.is_empty])
    if not valid.any() or net.is_empty:
        return depth
    zone = net.buffer(snap_tol)
    if zones:
        zone = shapely.union_all([zone] + [shapely.buffer(z, snap_tol) for z in zones if z is not None])
    front = np.zeros(n)
    front[valid] = shapely.length(shapely.intersection(shapely.boundary(geoms[valid]), zone))
    depth[valid & (front >= min_frontage)] = 1
    idx = np.flatnonzero(valid)
    i, j = shapely.STRtree(geoms[idx]).query(geoms[idx], predicate="intersects")
    i, j = idx[i], idx[j]
    keep = i < j
    i, j = i[keep], j[keep]
    shared = shapely.length(shapely.intersection(shapely.boundary(geoms[i]), shapely.boundary(geoms[j])))
    nbrs = [[] for _ in range(n)]
    for a, b in zip(i[shared >= min_frontage], j[shared >= min_frontage]):
        nbrs[a].append(b); nbrs[b].append(a)
    frontier = list(np.flatnonzero(depth == 1))
    while frontier:
        nxt = []
        for a in frontier:
            for b in nbrs[a]:
                if depth[b] == np.inf:
                    depth[b] = depth[a] + 1; nxt.append(b)
        frontier = nxt
    return depth


def _status(*sols) -> str:
    st = [s["status"] for s in sols]
    if all(x in ("Optimal", "trivial") for x in st):
        return "OPTIMAL"
    if any(x == "Infeasible" for x in st):
        return "INFEASIBLE"
    if all(s["coverage_upper_bound"] is not None for s in sols):
        return "FEASIBLE"                 # time limit with an incumbent: see the per-stage gaps
    return "FAILED"


def _served(edges, chosen, roots, groups, n_unreachable=0) -> float:
    """Share of requested groups reached from a root by the chosen edges."""
    total = len(groups) + n_unreachable
    if not total:
        return 1.0
    H = nx.Graph(); H.add_nodes_from(roots); H.add_edges_from(edges[k] for k in chosen)
    H.add_edges_from((roots[0], q) for q in roots[1:])
    comp = nx.node_connected_component(H, roots[0])
    return sum(not comp.isdisjoint(g) for g in groups) / total


def link_street(G, block_poly, street_tol_m: float = 1.5):
    """Copy of a candidate graph with a ROAD node linked at zero length to every vertex within street_tol_m of the
    block edge (the gateway vertices of the medial-axis graph), or to the nearest vertex when none is that close.
    A graph that already has a ROAD node is returned as is."""
    if ROAD in G:
        return G
    H = G.copy()
    nodes = list(H.nodes)
    if not nodes:
        return H
    d = shapely.distance(shapely.points(np.array([_node_xy(H, n) for n in nodes])), block_poly.exterior)
    gate = [n for n, x in zip(nodes, d) if x < street_tol_m] or [nodes[int(np.argmin(d))]]
    H.add_edges_from((ROAD, n, {"weight": 0.0}) for n in gate)
    return H


def link_mapped_streets(G, street_lines, max_connector_m: float):
    """Attach to supplied at-grade streets, charging any new tie-in as a road edge."""
    if not np.isfinite(max_connector_m) or max_connector_m < 0:
        raise ValueError("max_connector_m must be finite and nonnegative")
    H = G.copy()
    if ROAD in H:
        H.remove_node(ROAD)
    H.add_node(ROAD)
    network = shapely.union_all([line for line in street_lines if line is not None and not line.is_empty])
    if network.is_empty:
        return H

    for u, v, attrs in G.edges(data=True):
        if ROAD in (u, v):
            continue
        line = edge_line(G, u, v)
        coords = shapely.get_coordinates(line.intersection(network))
        cuts = sorted({line.project(shapely.Point(p)) for p in coords})
        cuts = [d for d in cuts if 1e-8 < d < line.length - 1e-8]
        if not cuts:
            continue
        marks = [0.0, *cuts, line.length]
        mids = [("street_contact", u, v, i) for i in range(len(cuts))]
        for node, distance in zip(mids, cuts):
            H.add_node(node, pos=tuple(line.interpolate(distance).coords[0]))
        H.remove_edge(u, v)
        vertices = [u, *mids, v]
        for a, b, start, end in zip(vertices, vertices[1:], marks, marks[1:]):
            part = substring(line, start, end)
            H.add_edge(a, b, **{**attrs, "geometry": part, "length_m": part.length, "weight": part.length})

    for node in list(H.nodes):
        if node == ROAD:
            continue
        tie = shapely.shortest_line(shapely.Point(_node_xy(H, node)), network)
        if tie.length > max(max_connector_m, 1e-8):
            continue
        if tie.length <= 1e-8:
            H.add_edge(ROAD, node, weight=0.0)
        else:
            street_node = ("street_tie", node)
            H.add_node(street_node, pos=tuple(tie.coords[-1]))
            H.add_edge(node, street_node, geometry=tie, length_m=tie.length, weight=tie.length, is_street_connector=True)
            H.add_edge(ROAD, street_node, weight=0.0)
    return H


def frontage_groups(G, buildings, idx, reach_m: float = 3.0) -> list:
    """For each building index in idx, the set of graph vertices within reach_m of its footprint: the road gives
    the building access when it reaches any of them. The nearest vertex when none is that close."""
    nodes = [n for n in G.nodes if n != ROAD]
    if not nodes:
        return [set() for _ in idx]
    tree = shapely.STRtree(shapely.points(np.array([_node_xy(G, n) for n in nodes])))
    out = []
    for i in idx:
        g = buildings.geometry.iloc[int(i)]
        hit = tree.query(g, predicate="dwithin", distance=reach_m)
        out.append({nodes[int(j)] for j in (hit if len(hit) else [tree.nearest(g)])})
    return out


def split_for_frontage(G, tess, idx, width_m: float, min_frontage: float = 1.0, snap_tol: float = 0.05,
                       row: bool = True):
    """Edge-based frontage terminals. Every candidate edge each half of which, alone, runs along >= min_frontage m
    of the boundary of a parcel in idx is split at its midpoint; the midpoint joins that parcel's group. A road can
    only reach a midpoint by building one of its halves, so a served parcel HAS frontage (not just a corner touch).
    'Runs along' is measured as access_depth measures it: the half's right-of-way at width_m (row=True, for roads
    in the gaps between cells, e.g. the medial-axis graph) or its centreline (row=False, for roads on the cell
    boundaries, the tessellation graph), widened by snap_tol.
    Returns (H, {parcel index: set of midpoint vertices}); parcels no edge gives frontage get an empty set."""
    cells = tess.geometry.values
    bnd = shapely.boundary(cells)
    tree = shapely.STRtree(cells)
    need = {int(i) for i in idx}
    groups = {i: set() for i in need}
    zone = ((lambda h: shapely.buffer(shapely.buffer(h, width_m / 2.0, cap_style="flat"), snap_tol)) if row
            else (lambda h: shapely.buffer(h, snap_tol)))
    H = G.copy()
    for u, v in list(G.edges):
        if ROAD in (u, v) or not need or G[u][v].get("is_street_connector"):
            continue
        line = edge_line(G, u, v)
        L = line.length
        if L < 2 * min_frontage:
            continue
        cand = [int(c) for c in tree.query(shapely.buffer(line, width_m / 2.0 + snap_tol)) if int(c) in need]
        if not cand:
            continue
        h1, h2 = substring(line, 0.0, L / 2.0), substring(line, L / 2.0, L)
        z1, z2 = zone(h1), zone(h2)
        hits = [c for c in cand if shapely.length(shapely.intersection(bnd[c], z1)) >= min_frontage
                and shapely.length(shapely.intersection(bnd[c], z2)) >= min_frontage]
        if not hits:
            continue
        m = ("mid", u, v)
        attrs, half = dict(G[u][v]), edge_length(G, u, v) / 2.0
        H.remove_edge(u, v)
        H.add_node(m, pos=tuple(line.interpolate(0.5, normalized=True).coords[0][:2]))
        H.add_edge(u, m, **{**attrs, "geometry": h1, "length_m": half, "weight": half})
        H.add_edge(m, v, **{**attrs, "geometry": h2, "length_m": half, "weight": half})
        for c in hits:
            groups[c].add(m)
    return H, groups


def _centroid_vertices(G, buildings, tess, idx) -> list:
    """reblock_core.build_graph's terminal for each building in idx: its cell vertex nearest the building centroid
    (None for an empty cell or a vertex not in G)."""
    from reblock_core import _key, _rings

    out = []
    for i in idx:
        tg, c = tess.geometry.iloc[int(i)], buildings.geometry.iloc[int(i)].centroid
        verts = [] if tg is None or tg.is_empty else [_key(q) for ring in _rings(tg) for q in ring]
        best = min(verts, key=lambda k: (k[0] - c.x) ** 2 + (k[1] - c.y) ** 2) if verts else None
        out.append(best if best in G else None)
    return out


def _reachable(G, groups):
    """Split terminal groups into those with a vertex connected to ROAD in G and the count of the rest (a plan
    cannot reach them; reported, never patched)."""
    comp = nx.node_connected_component(G, ROAD) if ROAD in G else set()
    ok = [g for g in groups if not comp.isdisjoint(g)]
    return ok, len(groups) - len(ok)


def _admissible_nodes(payload, roots):
    """Find nodes connected to the tier's roots after hard edge exclusions."""
    blocked = set(payload["forbidden"])
    graph = nx.Graph()
    graph.add_nodes_from(roots)
    graph.add_edges_from(edge for i, edge in enumerate(payload["edges"]) if i not in blocked)
    reachable = set()
    for root in roots:
        if root not in reachable:
            reachable.update(nx.node_connected_component(graph, root))
    return reachable


def _entrance_groups(G, bld, approaches, streets, barriers):
    """Node candidate edges where they meet clear, existing walking approaches."""
    clear, matched = match_entrance_approaches(bld.geometry.values, approaches, barriers)
    groups = {i: set() for i in matched.values()}
    indexed_paths = [(source, line) for lines in clear.values() for source, line in lines]
    paths = [line for _, line in indexed_paths]
    door_groups = {}
    if not paths:
        return G, groups, matched, door_groups

    linked = nx.Graph()
    linked.add_nodes_from(range(len(paths)))
    pairs = shapely.STRtree(paths).query(paths, predicate="intersects")
    linked.add_edges_from((i, j) for i, j in zip(*pairs) if i < j)
    components = [sorted(nodes) for nodes in nx.connected_components(linked)]
    walks = [shapely.union_all([paths[i] for i in nodes]) for nodes in components]
    walk_tree = shapely.STRtree(walks)
    public = shapely.union_all(streets)
    contacts = [{ROAD} if walk.intersects(public) else set() for walk in walks]

    H = G.copy()
    for u, v, attrs in G.edges(data=True):
        if ROAD in (u, v):
            continue
        line = edge_line(G, u, v)
        cuts = {}
        for j in walk_tree.query(line, predicate="intersects"):
            for coord in shapely.get_coordinates(line.intersection(walks[j])):
                distance = line.project(shapely.Point(coord[:2]))
                if distance <= 1e-8:
                    contacts[j].add(u)
                elif line.length - distance <= 1e-8:
                    contacts[j].add(v)
                else:
                    cuts.setdefault(distance, set()).add(j)
        if not cuts:
            continue
        H.remove_edge(u, v)
        previous, start = u, 0.0
        for index, end in enumerate(sorted(cuts)):
            node = ("entrance_contact", u, v, index)
            H.add_node(node, pos=tuple(line.interpolate(end).coords[0][:2]))
            part = substring(line, start, end)
            H.add_edge(previous, node, **{**attrs, "geometry": part, "length_m": part.length, "weight": part.length})
            for j in cuts[end]:
                contacts[j].add(node)
            previous, start = node, end
        part = substring(line, start, line.length)
        H.add_edge(previous, v, **{**attrs, "geometry": part, "length_m": part.length, "weight": part.length})

    for nodes, targets in zip(components, contacts, strict=True):
        for i in nodes:
            source, _ = indexed_paths[i]
            door_groups[source] = targets
            groups[matched[source]].update(targets)
    return H, groups, matched, door_groups


def _entrance_outcome(group, connected, reachable):
    if not group:
        return "no_network_contact"
    if not connected.isdisjoint(group):
        return "served"
    return "no_admissible_path" if reachable.isdisjoint(group) else "not_selected"


def solve_hierarchical_reblocking(
    block_poly,
    buildings_gdf,
    corridor_graph=None,
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
    lambda_area: float = 5.0,
    lambda_demo: float = 50.0,
    beta_turn: float = 8.0,
    *,
    spur_beta_turn: float = 0.0,
    civic=None,
    buffer_mode: str = "centred",
    time_limit: float = 300.0,
    threads: int = 0,
    compare_flat: bool = False,
    warm_start_flat: bool = True,
    terminal_rule: str | None = None,
    frontage_reach_m: float = 3.0,
    street_tol_m: float = 1.5,
    existing_street_lines=None,
    allowed_area=None,
    protected_barriers=None,
    preserve_footprints: bool = False,
    pedestrian_only: bool = False,
    max_severe: int | None = None,
    entrance_approaches=None,
    require_vehicle_check: bool = False,
    vehicle_profile: VehicleProfile | None = None,
    add_boundary_candidates: bool = False,
    walking_shortcut_budget_m: float = 0.0,
) -> dict:
    """Two-stage hierarchical reblocking (module docstring). Buildings in a projected (metre) CRS.

    corridor_graph: candidate road graph (default: the tessellation-boundary graph of reblock_core.build_graph),
      e.g. medial_graph.build_medial_axis_gap_graph(block_poly, buildings_gdf). Vertices need 'pos' (or x, y);
      edges may carry 'geometry' (polyline) and 'length_m'. Without a ROAD node, one is linked to every vertex
      within street_tol_m of the block edge in legacy mode.
    existing_street_lines: eligible at-grade street geometries in the graph CRS.
      Supplying these, including an empty sequence, enables mapped mode.
      Only mapped contacts serve as roots, and short new tie-ins are costed
      and checked at the selected width. Frontage remains a geometric proxy.
    allowed_area and protected_barriers: optional, projected geometries for a
      hard screen of each candidate right-of-way at the width used in each tier.
      The allowed area needs to include permitted street tie-ins.
    pedestrian_only: skip the vehicular spine and connect walking paths to mapped streets.
      The plan has no vehicular service target and adds no drive corridors.
    max_severe: maximize the number of served targets at each tier within a shared cap on severe footprint
      impacts. The cap applies to the union of the nominal rights-of-way of both tiers.
    entrance_approaches: when supplied, use clear mapped door approaches as walking targets.
      The vehicle tier still uses parcel layers. Empty or ambiguous evidence earns no entrance service credit.
    require_vehicle_check: exclude self-contained tight bends from vehicle candidates and screen
      planned vehicle bends, junctions, dead ends and swept impacts.
      If the spine fails, solve again for walking paths tied to mapped streets.
    vehicle_profile: explicit screening envelope and maneuver parameters. The nominal road width
      must accommodate the envelope. When omitted, retain the historical width-based profile.
    preserve_footprints: treat occupied footprints as hard exclusions for proposed rights-of-way.
      Door approaches still start at their own footprint boundaries.
    add_boundary_candidates: join gap candidates and modeled parcel boundaries before routing.
      Added alignments are costed new works and go through the standard footprint and vehicle checks.
    walking_shortcut_budget_m: extra walking length available to reduce trips between already served
      access points. The nominal footprint overlap area and severe-impact count may not increase.
    terminal_rule: when a building counts as served.
      "frontage" (default with a corridor_graph): the road builds half of an edge that runs along >= 1 m of its
        parcel boundary (split_for_frontage), so served means measured frontage; a building no candidate edge
      gives frontage falls back to "vertex" in legacy mode. Mapped mode reports
      missing frontage as unserved.
      "vertex" (default on the tessellation graph, as in R3): the road reaches the cell vertex nearest the
        centroid (tessellation) or any vertex within frontage_reach_m of the walls (corridor graph).
      Groups no vertex of which connects to the street are dropped and counted in n_unreachable_k1 / k2.
      Mapped plans additionally solve for the groups reachable after each tier's hard edge exclusions.
      Targets excluded by that screen remain in the service denominator and are counted in n_screened_out_k1 / k2.
    compare_flat: also solve the single-tier plan (every building to k = 1 at the vehicular width, same weights)
      and report its vehicular length, for the spine-vs-flat comparison.
    warm_start_flat: offer the hierarchical selection as a starting hint to the
      flat solver. Pedestrian edges can be inadmissible at vehicular width.

    Returns dict(spine_edges, spur_edges (indices into 'edges'), edges, spine_lines, spur_lines,
      total_vehicular_length_m, total_pedestrian_length_m, destroyed_area_m2, severe_demolitions,
      building_loss {building index: share lost}, n_terminals_k2, n_terminals_k1, served_k2, served_k1,
      block_k, k_after_spine, k_after_spurs, share_k1, stage1 / stage2 (status, gap, objective, solve_s),
      n_unreachable_k1 / k2, terminals_k1 / k2 (vertex sets), flat_vehicular_length_m (compare_flat),
      status: OPTIMAL | FEASIBLE | PARTIAL | INFEASIBLE | FAILED | NO_ENTRANCE_EVIDENCE).
    """
    mapped = existing_street_lines is not None
    if not np.isfinite(walking_shortcut_budget_m) or walking_shortcut_budget_m < 0:
        raise ValueError("walking_shortcut_budget_m must be finite and nonnegative")
    if walking_shortcut_budget_m and not mapped:
        raise ValueError("walking shortcuts require mapped streets")
    entrance_mode = entrance_approaches is not None
    if entrance_mode and not mapped:
        raise ValueError("entrance targets require mapped streets")
    if pedestrian_only and not mapped:
        raise ValueError("pedestrian_only requires mapped streets")
    if require_vehicle_check and not mapped:
        raise ValueError("the vehicle check requires mapped streets")
    vehicle = vehicle_profile or vehicle_for_width(vehicular_width_m)
    if vehicle_profile is not None:
        dimensions = (vehicle.width_m, vehicle.wheelbase_m, vehicle.min_turning_radius_m, vehicle.max_dead_end_m)
        if not require_vehicle_check or not all(np.isfinite(v) and v > 0 for v in dimensions):
            raise ValueError("an explicit vehicle profile requires screening and positive, finite dimensions")
        if vehicle.width_m > vehicular_width_m:
            raise ValueError("vehicle screening envelope exceeds the nominal vehicle road width")
    bld = buildings_gdf.reset_index(drop=True)
    tess = tessellate(bld, block_poly)
    if add_boundary_candidates:
        from corridor_graph import with_parcel_boundaries
        if corridor_graph is None:
            from medial_graph import build_medial_axis_gap_graph
            corridor_graph = build_medial_axis_gap_graph(block_poly, bld)
        corridor_graph = with_parcel_boundaries(corridor_graph, tess.geometry.boundary)
    street_lines = list(existing_street_lines) if mapped else [block_poly.exterior]
    depth0 = access_depth(tess, street_lines) if mapped else parcel_depth(tess, block_poly)
    finite = depth0[np.isfinite(depth0)]
    rule = terminal_rule or ("frontage" if mapped or corridor_graph is not None else "vertex")
    if rule not in ("vertex", "frontage"):
        raise ValueError(f"terminal_rule must be 'vertex' or 'frontage', not {rule!r}")
    need_k1 = np.flatnonzero(depth0 > 1)
    need_k2 = np.flatnonzero(depth0 > 2) if not pedestrian_only else ()
    n_fallback, lacking = 0, []
    if mapped:
        base = corridor_graph if corridor_graph is not None else build_graph(bld, tess, block_poly)[0]
        G = link_mapped_streets(base, street_lines, street_tol_m)
    elif corridor_graph is None:
        G, terms_k1 = build_graph(bld, tess, block_poly, max_k=1)
        _, terms_k2 = build_graph(bld, tess, block_poly, max_k=2)
    else:
        G = link_street(corridor_graph, block_poly, street_tol_m)
    use_row = mapped or corridor_graph is not None
    if rule == "frontage":
        G, fr = split_for_frontage(G, tess, need_k1, pedestrian_width_m, row=use_row)
        lacking = [int(i) for i in need_k1 if not fr[int(i)]]
        if lacking and not mapped:
            n_fallback = len(lacking)
            if corridor_graph is None:
                vert = dict(zip(lacking, [{t} for t in _centroid_vertices(G, bld, tess, lacking)]))
            else:
                vert = dict(zip(lacking, frontage_groups(G, bld, lacking, frontage_reach_m)))
            fr.update(vert)
        groups_k1 = [fr[int(i)] for i in need_k1]
        groups_k2 = [fr[int(i)] for i in need_k2]
    elif corridor_graph is None and not mapped:           # R3's graph and terminals (cell vertex nearest the centroid)
        groups_k1 = [{t} for t in terms_k1 if t != ROAD and t in G]
        groups_k2 = [{t} for t in terms_k2 if t != ROAD and t in G]
    else:
        groups_k1 = frontage_groups(G, bld, need_k1, frontage_reach_m)
        groups_k2 = frontage_groups(G, bld, need_k2, frontage_reach_m)
    street_candidates_k1 = dict(zip(need_k1, groups_k1, strict=True)) if mapped else {}
    entrance_groups = {}
    if entrance_mode:
        entrance_approaches = list(entrance_approaches)
        G, entrance_groups, matched_doors, door_groups = _entrance_groups(
            G, bld, entrance_approaches, street_lines, protected_barriers,
        )
        groups_k1 = list(entrance_groups.values())
        street_candidates_k1 = {}
    groups_k1, n_unreach_k1 = _reachable(G, groups_k1)
    groups_k2, n_unreach_k2 = _reachable(G, groups_k2)

    road_barriers = (shapely.union_all([protected_barriers, bld.geometry.union_all()])
                     if preserve_footprints else protected_barriers)
    geometry_constraints = dict(civic=civic, buffer_mode=buffer_mode, allowed_area=allowed_area,
                                protected_barriers=road_barriers)
    if max_severe is not None:
        geometry_constraints["min_overlap_m2"] = 0.0
    veh = block_v2_inputs(G, bld, vehicular_width_m, **geometry_constraints)
    ped = block_v2_inputs(G, bld, pedestrian_width_m, **geometry_constraints)
    edges = veh["edges"]
    assert edges == ped["edges"]
    tight_bend_edges = set()
    incompatible_vehicle_pairs = []
    candidate_failures = []
    if mapped and require_vehicle_check and (not pedestrian_only or compare_flat):
        forbidden = set(veh["forbidden"])
        for k, (u, v) in enumerate(edges):
            if k in forbidden or ROAD in (u, v):
                continue
            for xy, radius in tight_internal_bends(edge_line(G, u, v), vehicle):
                tight_bend_edges.add(k)
                candidate_failures.append(dict(kind="candidate_bend", xy=xy, radius_m=radius))
        veh["forbidden"] = sorted(forbidden | tight_bend_edges)
        incompatible_vehicle_pairs = _incompatible_vehicle_turns(
            G, edges, veh["forbidden"], vehicle, allowed_area, road_barriers, civic, candidate_failures,
        )
        incompatible_vehicle_pairs.extend(_incompatible_street_entries(
            G, edges, veh["forbidden"], vehicle, street_lines, candidate_failures,
        ))
    common = dict(time_limit=time_limit, threads=threads, lambda_area=lambda_area, lambda_demo=lambda_demo,
                  max_severe=max_severe, deterministic_start=mapped)
    capped = max_severe is not None

    # Stage 1: vehicular spine to k <= 2
    spine_targets = groups_k2
    if mapped and spine_targets:
        reachable = _admissible_nodes(veh, veh["roots"])
        spine_targets = [g & reachable for g in groups_k2 if not reachable.isdisjoint(g)]
    n_screened_k2 = len(groups_k2) - len(spine_targets)
    t0 = time.time()
    spine_options = common
    if add_boundary_candidates and require_vehicle_check and spine_targets:
        # Reserve part of the existing vehicle-stage budget for rerouting a failed connection.
        spine_options = {**common, "time_limit": time_limit * 0.8}
    s1 = solve_group_steiner(edges, veh["lengths"], veh["roots"], spine_targets, beta_turn=beta_turn,
                             incompatible_pairs=incompatible_vehicle_pairs,
                             aggregate_flow=capped, directed=not capped,
                             **v2_kwargs(veh), **spine_options)
    s1["solve_s"] = time.time() - t0
    spine = _checked_selection(s1, veh, bld, max_severe)
    spine = [k for k in spine if ROAD not in edges[k]]
    retried_street_entries = 0
    attempted_entry_failures = []
    if mapped and require_vehicle_check and spine:
        first_screen = _screen_vehicle_plan(
            G, veh, bld, vehicle, s1["chosen"], spine, (),
            allowed_area, road_barriers, civic, max_severe, street_lines,
        )
        failed_entries = {tuple(point) for point in first_screen.get("failed_street_entries", ())}
        blocked_links = {
            k for k, (u, v) in enumerate(edges)
            if ROAD in (u, v) and _node_xy(G, v if u == ROAD else u) in failed_entries
        }
        remaining = time_limit - (time.time() - t0)
        if blocked_links and remaining > 0:
            retried_street_entries = len(blocked_links)
            attempted_entry_failures = [item for item in first_screen["maneuver_failures"]
                                        if item["kind"] == "street_entry_turn"]
            retry_inputs = v2_kwargs(veh)
            retry_inputs["forbidden"] = sorted(set(veh["forbidden"]) | blocked_links)
            retry = solve_group_steiner(
                edges, veh["lengths"], veh["roots"], spine_targets, beta_turn=beta_turn,
                incompatible_pairs=incompatible_vehicle_pairs,
                aggregate_flow=capped, directed=not capped,
                **retry_inputs, **{**common, "time_limit": remaining},
            )
            retry_selected = _checked_selection(retry, veh, bld, max_severe)
            retry_spine = [k for k in retry_selected if ROAD not in edges[k]]
            if retry_spine:
                retry_screen = _screen_vehicle_plan(
                    G, veh, bld, vehicle, retry["chosen"], retry_spine, (),
                    allowed_area, road_barriers, civic, max_severe, street_lines,
                )
                original_share = _served(edges, s1["chosen"], veh["roots"], spine_targets, 0)
                retry_share = _served(edges, retry_selected, veh["roots"], spine_targets, 0)
                if retry_screen["status"] == "passed" and (capped or retry_share >= original_share):
                    s1, spine = retry, retry_spine
            s1["solve_s"] = time.time() - t0
    spine_rows = [veh["buffers"][k] for k in spine]

    # Stage 2: spurs to k = 1, with the spine as existing road
    spine_v = {v for k in spine for v in edges[k]}
    roots2 = [ROAD] + sorted(spine_v, key=str)
    spur_targets = groups_k1
    path_exclusions = {}
    if mapped:
        reachable = _admissible_nodes(ped, roots2)
        spur_targets = [g & reachable for g in groups_k1 if not reachable.isdisjoint(g)]
        original_reach = nx.node_connected_component(G, ROAD) if ROAD in G else set()
        path_exclusions = {
            int(i): "no_street_path" if original_reach.isdisjoint(g) else "no_admissible_path"
            for i, g in street_candidates_k1.items() if g and reachable.isdisjoint(g)
        }
    n_screened_k1 = len(groups_k1) - len(spur_targets)
    t0 = time.time()
    spur_inputs = _additional_loss_inputs(ped, bld, spine_rows) if capped and spine else v2_kwargs(ped)
    s2 = solve_group_steiner(edges, ped["lengths"], roots2, spur_targets, beta_turn=spur_beta_turn,
                             aggregate_flow=pedestrian_only or capped, directed=not (pedestrian_only or capped),
                             **spur_inputs, **common)
    s2["solve_s"] = time.time() - t0
    checked_spur = _checked_selection(s2, ped, bld, max_severe, fixed_rows=spine_rows)
    spine_indices = set(spine)
    spur = [k for k in checked_spur if ROAD not in edges[k] and k not in spine_indices]
    shortcut_report = None
    shortcut_edges = []
    if walking_shortcut_budget_m:
        shortcut_edges, shortcut_roots, shortcut_report = _walking_shortcuts(
            G, ped, bld, spine, spur, spine_rows, groups_k1, street_lines, walking_shortcut_budget_m,
        )
        spur.extend(shortcut_edges)
        checked_spur = list(dict.fromkeys([*checked_spur, *shortcut_edges, *shortcut_roots]))

    # Measured outcome: exact union loss of both tiers, and parcel layers against the new network
    bufs = [veh["buffers"][k] for k in spine] + [ped["buffers"][k] for k in spur]
    loss = _union_loss(bufs, bld, veh["building_area"])
    severe = [b for b, a in loss.items() if is_severe(a, veh["building_area"][b])]
    spine_lines, spur_lines = [edge_line(G, *edges[k]) for k in spine], [edge_line(G, *edges[k]) for k in spur]
    zs = [veh["buffers"][k] for k in spine] if use_row else None
    zp = [ped["buffers"][k] for k in spur] if use_row else None
    d_spine = access_depth(tess, street_lines + spine_lines, zones=zs)
    d_all = access_depth(tess, street_lines + spine_lines + spur_lines, zones=(zs or []) + (zp or []))
    fin = lambda d: d[np.isfinite(d)]
    unserved = unserved_reasons(tess, d_all, lacking, rule)
    for i in unserved.keys() & path_exclusions.keys():
        unserved[i] = path_exclusions[i]
    if capped and mapped:
        for i in (unserved.keys() & street_candidates_k1.keys()) - path_exclusions.keys():
            if street_candidates_k1[i] and unserved[i] in ("vertex_rule", "other"):
                unserved[i] = "not_selected_under_cap"
    status = _status(s1, s2)
    n_street_roots = G.degree(ROAD) if ROAD in G else 0
    spine_shortfall = not pedestrian_only and np.any(d_spine > 2)
    entrance_status = None
    entrance_approach_status = None
    walking_shortfall = bool(unserved)
    if entrance_mode:
        selected = nx.Graph()
        selected.add_node(ROAD)
        selected.add_edges_from(edges[k] for k in s1["chosen"] + checked_spur)
        connected = nx.node_connected_component(selected, ROAD)
        entrance_approach_status = {}
        clear_buildings = {matched_doors[index] for index in door_groups}
        for index in range(len(entrance_approaches)):
            building = matched_doors.get(index)
            if building is None:
                result = "unknown"
            elif index not in door_groups:
                result = "blocked"
            else:
                result = _entrance_outcome(door_groups[index], connected, reachable)
            entrance_approach_status[index] = {"building_index": building, "status": result}
        entrance_status = {}
        for i in range(len(bld)):
            group = entrance_groups.get(i)
            if group is None:
                result = "unknown"
            elif i not in clear_buildings:
                result = "blocked"
            else:
                result = _entrance_outcome(group, connected, reachable)
            entrance_status[i] = result
        walking_shortfall = any(state != "served" for state in entrance_status.values())
    if entrance_mode and len(bld) and not entrance_groups and status in ("OPTIMAL", "FEASIBLE"):
        status = "NO_ENTRANCE_EVIDENCE"
    elif (mapped or capped) and status in ("OPTIMAL", "FEASIBLE") and (
        walking_shortfall or spine_shortfall or n_screened_k1 or n_screened_k2
    ):
        has_entrance_service = entrance_mode and "served" in entrance_status.values()
        has_plan = bool(spine or spur or spur_targets)
        if not has_entrance_service and (not n_street_roots or (walking_shortfall and not has_plan)):
            status = "INFEASIBLE"
        else:
            status = "PARTIAL"
    out = dict(
        spine_edges=spine, spur_edges=spur, edges=edges, spine_lines=spine_lines, spur_lines=spur_lines,
        row_spine=[veh["buffers"][k] for k in spine], row_spur=[ped["buffers"][k] for k in spur],
        unserved_k1=unserved, n_unserved_k1=len(unserved),
        total_vehicular_length_m=float(sum(veh["lengths"][k] for k in spine)),
        total_pedestrian_length_m=float(sum(ped["lengths"][k] for k in spur)),
        destroyed_area_m2=float(sum(veh["building_area"][b] * a for b, a in loss.items())),
        severe_demolitions=len(severe), severe_ids=sorted(severe), building_loss=loss,
        damage_tiers=tier_counts(loss, veh["building_area"]),
        n_buildings=len(bld), n_terminals_k2=len(groups_k2), n_terminals_k1=len(groups_k1),
        n_unreachable_k2=n_unreach_k2, n_unreachable_k1=n_unreach_k1, n_candidate_edges=len(edges),
        n_screened_out_k1=n_screened_k1, n_screened_out_k2=n_screened_k2,
        terminal_rule=rule, n_frontage_fallback=n_fallback,
        served_k2=None if pedestrian_only else
        _served(edges, s1["chosen"], veh["roots"], groups_k2, n_unreach_k2 if mapped else 0),
        served_k1=_served(edges, s1["chosen"] + checked_spur, [ROAD], groups_k1, n_unreach_k1 if mapped else 0),
        block_k=int(finite.max()) if finite.size else 0,
        k_after_spine=int(fin(d_spine).max()) if fin(d_spine).size else 0,
        k_after_spurs=int(fin(d_all).max()) if fin(d_all).size else 0,
        share_k1=float(np.mean(d_all == 1)) if len(d_all) else 1.0,
        share_k2_after_spine=float(np.mean(d_spine <= 2)) if len(d_spine) else 1.0,
        stage1=_stage_report(s1), stage2=_stage_report(s2),
        widths_m=(vehicular_width_m, pedestrian_width_m),
        stage1_chosen=list(s1["chosen"]), stage2_chosen=list(s2["chosen"]), roots2=roots2,
        terminals_k1=groups_k1, terminals_k2=groups_k2,
        status=status, street_root_mode="mapped" if mapped else "boundary", n_street_roots=n_street_roots,
        plan_mode="pedestrian_only" if pedestrian_only else "two_tier",
        max_severe=max_severe,
        walking_target_basis="entrance_approaches" if entrance_mode else "parcel_frontage",
        entrance_status=entrance_status, entrance_approach_status=entrance_approach_status,
        vehicle_screen=None,
        n_spatially_forbidden_vehicular=veh["n_spatially_forbidden"],
        n_spatially_forbidden_pedestrian=ped["n_spatially_forbidden"],
        n_tight_vehicle_bend_edges=len(tight_bend_edges),
        n_incompatible_vehicle_turns=len(incompatible_vehicle_pairs),
        n_vehicle_shortcut_sections=sum(G.edges[edges[k]].get("edge_type") == "clearance_shortcut" for k in spine),
        n_walking_shortcut_sections=sum(G.edges[edges[k]].get("edge_type") == "clearance_shortcut" for k in spur),
        n_vehicle_curve_sections=sum(G.edges[edges[k]].get("edge_type") == "clearance_curve" for k in spine),
        n_walking_curve_sections=sum(G.edges[edges[k]].get("edge_type") == "clearance_curve" for k in spur),
        n_vehicle_boundary_sections=sum(G.edges[edges[k]].get("edge_type") == "parcel_boundary" for k in spine),
        n_walking_boundary_sections=sum(G.edges[edges[k]].get("edge_type") == "parcel_boundary" for k in spur),
        walking_shortcut_edges=shortcut_edges, walking_shortcuts=shortcut_report,
    )
    if pedestrian_only:
        out["stage1"]["status"] = "skipped"
    if require_vehicle_check:
        out["vehicle_screen"] = _screen_vehicle_plan(
            G, veh, bld, vehicle, s1["chosen"], spine, out["row_spur"],
            allowed_area, road_barriers, civic, max_severe, street_lines,
        )
        out["vehicle_screen"]["retried_street_entries"] = retried_street_entries
        out["vehicle_screen"]["retried_entry_failures"] = attempted_entry_failures
        out["vehicle_screen"]["candidate_failures"] = candidate_failures
        no_admissible_spine = mapped and not pedestrian_only and not spine and spine_shortfall
        if out["vehicle_screen"]["status"] == "rejected" or no_admissible_spine:
            fallback = solve_hierarchical_reblocking(
                block_poly, bld, corridor_graph, vehicular_width_m, pedestrian_width_m, lambda_area, lambda_demo,
                beta_turn, spur_beta_turn=spur_beta_turn, civic=civic, buffer_mode=buffer_mode, time_limit=time_limit,
                threads=threads, compare_flat=compare_flat, warm_start_flat=warm_start_flat, terminal_rule=terminal_rule,
                frontage_reach_m=frontage_reach_m, street_tol_m=street_tol_m, existing_street_lines=street_lines,
                allowed_area=allowed_area, protected_barriers=protected_barriers, pedestrian_only=True,
                preserve_footprints=preserve_footprints,
                max_severe=max_severe, entrance_approaches=entrance_approaches, require_vehicle_check=True,
                vehicle_profile=vehicle_profile,
                walking_shortcut_budget_m=walking_shortcut_budget_m,
            )
            fallback["vehicle_screen"] = {**out["vehicle_screen"], "fallback": "pedestrian_only"}
            fallback["rejected_vehicle_lines"] = out["spine_lines"]
            if no_admissible_spine:
                fallback["vehicle_screen"]["fallback_reason"] = "no_vehicle_spine_found"
            fallback["n_tight_vehicle_bend_edges"] = len(tight_bend_edges)
            fallback["n_incompatible_vehicle_turns"] = len(incompatible_vehicle_pairs)
            return fallback
    if compare_flat:
        t0 = time.time()
        start = sorted(set(s1["chosen"]) | set(s2["chosen"])) if warm_start_flat else None
        sf = solve_group_steiner(edges, veh["lengths"], veh["roots"], groups_k1,
                                 incompatible_pairs=incompatible_vehicle_pairs,
                                 beta_turn=beta_turn, start=start, aggregate_flow=capped, directed=not capped,
                                 **v2_kwargs(veh), **common)
        flat = [k for k in _checked_selection(sf, veh, bld, max_severe) if ROAD not in edges[k]]
        if require_vehicle_check:
            out["flat_vehicle_screen"] = _screen_vehicle_plan(
                G, veh, bld, vehicle, sf["chosen"], flat, (),
                allowed_area, road_barriers, civic, max_severe, street_lines,
            )
            if out["flat_vehicle_screen"]["status"] == "rejected":
                flat = []
                sf.update(status="Vehicle screen rejected", objective=np.nan, gap=np.nan,
                          coverage_served=sum(ROAD in group for group in groups_k1), coverage_upper_bound=None)
        floss = _union_loss([veh["buffers"][k] for k in flat], bld, veh["building_area"])
        out.update(flat_status=sf["status"], flat_gap=sf["gap"], flat_vehicular_length_m=float(sum(veh["lengths"][k] for k in flat)),
                   flat_destroyed_area_m2=float(sum(veh["building_area"][b] * a for b, a in floss.items())),
                   flat_severe_demolitions=sum(is_severe(a, veh["building_area"][b]) for b, a in floss.items()),
                   flat_damage_tiers=tier_counts(floss, veh["building_area"]),
                   flat_objective=sf["objective"], flat_n_detached=sf["n_detached"],
                   flat_coverage={k: sf[k] for k in ("coverage_targets", "coverage_served", "coverage_upper_bound")},
                   flat_solve_s=time.time() - t0, flat_edges=flat,
                   flat_lines=[edge_line(G, *edges[k]) for k in flat], flat_building_loss=floss)
        if mapped:
            flat_depth = access_depth(tess, street_lines + out["flat_lines"], zones=[veh["buffers"][k] for k in flat])
            out["flat_share_k1"] = float(np.mean(flat_depth == 1)) if len(flat_depth) else 1.0
    return out


def _stage_report(solution):
    keys = ("status", "gap", "objective", "solve_s", "n_binaries", "n_detached", "coverage_targets",
            "coverage_served", "coverage_upper_bound", "start_feasible", "used_start_as_result")
    return {key: solution[key] for key in keys}


UNSERVED_REASONS = (
    "no_cell", "no_frontage_edge", "no_street_path", "no_admissible_path",
    "not_selected_under_cap", "vertex_rule", "other",
)


def unserved_reasons(tess, depth, lacking, rule) -> dict:
    """{building index: reason} for every building whose parcel is not at layer 1 after the plan (depth != 1):
    'no_cell': its tessellation cell is empty (nothing to front onto);
    'no_frontage_edge': no candidate edge runs along >= 1 m of its parcel boundary, so the plan could only reach a
      vertex near its walls (the frontage rule's nearest-vertex fallback, n_frontage_fallback);
    'vertex_rule': reached at a cell vertex under the corner-touch rule (terminal_rule 'vertex'), which does not
      require frontage;
    'other': anything else (should not happen; reported, never hidden)."""
    cells = tess.geometry.values
    lacking = {int(i) for i in lacking}
    out = {}
    for i in np.flatnonzero(np.asarray(depth) != 1):
        i = int(i)
        g = cells[i]
        out[i] = ("no_cell" if g is None or g.is_empty else "no_frontage_edge" if i in lacking
                  else "vertex_rule" if rule == "vertex" else "other")
    return out


def _union_loss(bufs, bld, area) -> dict:
    bufs = [b for b in bufs if b is not None]
    if not bufs:
        return {}
    row = shapely.union_all(bufs)
    geoms = bld.geometry.values
    cand = shapely.STRtree(geoms).query(row, predicate="intersects")
    inter = shapely.area(shapely.intersection(geoms[cand], row))
    return {int(b): float(min(1.0, a / max(area[int(b)], 1e-9))) for b, a in zip(cand, inter) if a > 1e-4}


def _walking_shortcuts(graph, payload, buildings, spine, spurs, spine_rows, groups, streets, budget):
    """Score added walking links on a real street network, with fixed trip endpoints."""
    from metrics import NETWORK_GRID_M, _noded_access_graph, _valid_lines
    from network_shortcuts import add_shortcuts

    edges, lengths = payload["edges"], payload["lengths"]
    spine_set = set(spine)
    forbidden = set(payload["forbidden"]) - spine_set
    candidates = [i for i, edge in enumerate(edges) if ROAD not in edge and i not in forbidden]
    local_index = {edge_id: i for i, edge_id in enumerate(candidates)}
    initial = [local_index[i] for i in spine + spurs]
    street_links = {v if u == ROAD else u: i for i, (u, v) in enumerate(edges)
                    if ROAD in (u, v) and i not in forbidden}
    lines = [edge_line(graph, *edges[i]) for i in candidates]
    existing = _valid_lines(streets)

    def walk_graph(selection):
        return _noded_access_graph(existing, [], [lines[i] for i in selection])[0]

    original = walk_graph(initial)
    access_points = []
    for group in groups:
        coords = (shapely.set_precision(shapely.Point(_node_xy(graph, node)), NETWORK_GRID_M).coords[0]
                  for node in group if node != ROAD)
        point = min((p for p in coords if p in original), default=None)
        if point is not None:
            access_points.append(point)
    components = {node: i for i, comp in enumerate(nx.connected_components(original)) for node in comp}
    pairs = [(a, b) for a, b in combinations(access_points, 2) if a != b and components[a] == components[b]]
    report = dict(budget_m=budget, trip_pairs=len(pairs), added_length_m=0.0,
                  mean_trip_before_m=None, mean_trip_after_m=None)
    if not pairs:
        return [], [], report

    destinations = defaultdict(list)
    for start, end in pairs:
        destinations[start].append(end)
    areas = payload["building_area"]
    extra_rows = payload["buffers"]

    def evaluate(selection):
        network = walk_graph(selection)
        distances = []
        for start, ends in destinations.items():
            paths = nx.single_source_dijkstra_path_length(network, start, weight="weight") if start in network else {}
            distances.extend(paths.get(end, np.inf) for end in ends)
        loss = _union_loss([*spine_rows, *(extra_rows[candidates[i]] for i in selection
                                          if candidates[i] not in spine_set)], buildings, areas)
        return dict(mean_travel_m=float(np.mean(distances)),
                    overlap_m2=sum(areas[b] * share for b, share in loss.items()),
                    severe_impacts=sum(is_severe(share, areas[b]) for b, share in loss.items()))

    edge_hits = [{b for b, _ in payload["edge_overlaps"][i]} if i not in spine_set else set() for i in candidates]
    base = evaluate(initial)
    added = add_shortcuts(initial, street_links, [edges[i] for i in candidates], [lengths[i] for i in candidates],
                          edge_hits, evaluate, sum(lengths[candidates[i]] for i in initial) + budget,
                          max_overlap_m2=base["overlap_m2"], max_evaluations=120, min_added_length_m=0.5)
    chosen = [candidates[i] for i in added]
    new_roots = sorted({street_links[n] for i in chosen for n in edges[i] if n in street_links})
    final = evaluate(initial + added) if added else base
    report.update(added_length_m=float(sum(lengths[i] for i in chosen)),
                  mean_trip_before_m=base["mean_travel_m"], mean_trip_after_m=final["mean_travel_m"])
    return chosen, new_roots, report


def _additional_loss_inputs(payload, bld, fixed_rows):
    """Measure the new loss outside the fixed spine, keeping the original footprint denominators."""
    fixed_row = shapely.union_all(fixed_rows)
    footprints = bld.geometry.values
    remaining = shapely.difference(footprints, fixed_row)
    areas = payload["building_area"]
    sizes = np.array([areas[i] for i in range(len(bld))])
    overlaps = []
    for buf, edge_overlaps in zip(payload["buffers"], payload["edge_overlaps"], strict=True):
        additional = []
        for b, _ in edge_overlaps:
            area = buf.intersection(remaining[b]).area
            if area > 0:
                additional.append((b, area / sizes[b]))
        overlaps.append(additional)
    covered = shapely.area(shapely.intersection(footprints, fixed_row))
    fixed_loss = {int(i): covered[i] / sizes[i] for i in np.flatnonzero(covered > 0)}
    atoms = loss_atoms_for(overlaps, payload["buffers"], remaining, sizes, min_area_m2=0.0)
    return dict(v2_kwargs(payload), edge_overlaps=overlaps, loss_atoms=atoms, fixed_loss=fixed_loss)


def _checked_selection(solution, payload, bld, max_severe, *, fixed_rows=()):
    """Reject an incumbent if the exact geometric union exceeds the cap."""
    if max_severe is not None:
        rows = list(fixed_rows) + [payload["buffers"][k] for k in solution["chosen"]]
        area = payload["building_area"]
        loss = _union_loss(rows, bld, area)
        if sum(is_severe(share, area[b]) for b, share in loss.items()) > max_severe:
            solution.update(chosen=[], status="Impact cap violation", gap=np.nan, objective=np.nan,
                            coverage_upper_bound=None)
    return solution["chosen"]


def _incompatible_street_entries(graph, edges, forbidden, vehicle, streets, failures):
    """Reject entry movements visible before longer corridors have been assembled."""
    root_links, corridor_arms = {}, defaultdict(list)
    forbidden = set(forbidden)
    for index, (u, v) in enumerate(edges):
        if index in forbidden:
            continue
        if ROAD in (u, v):
            root_links[v if u == ROAD else u] = index
            continue
        line = edge_line(graph, u, v)
        # The final audit samples min(3 m, half the corridor); this passage supplies the full 3 m.
        if line.length >= 6:
            corridor_arms[u].append((index, line.interpolate(3).coords[0]))
            corridor_arms[v].append((index, line.interpolate(line.length - 3).coords[0]))
    contacts = [node for node in root_links if node in corridor_arms]
    incompatible = []
    approach_points = street_approach_points(streets, (_node_xy(graph, n) for n in contacts))
    for node, (xy, arms) in zip(contacts, approach_points, strict=True):
        for edge, endpoint in corridor_arms[node]:
            for arm in arms:
                radius, angle = _menger_radius_and_angle(np.asarray(arm), np.asarray(xy), np.asarray(endpoint))
                if angle >= 12 and radius < vehicle.min_turning_radius_m:
                    failures.append(dict(kind="candidate_street_entry_turn", xy=xy, radius_m=float(radius)))
                    incompatible.append((root_links[node], edge))
                    break
    return incompatible


def _incompatible_vehicle_turns(graph, edges, forbidden, vehicle, allowed_area, barriers, civic, failures=None):
    """Screen turns with enough geometry on both sides of the shared node."""
    forbidden = set(forbidden)
    arms = defaultdict(list)
    for k, (u, v) in enumerate(edges):
        if k in forbidden or ROAD in (u, v):
            continue
        line = edge_line(graph, u, v)
        if line.length >= 3.0:
            arms[u].append((k, np.asarray(line.interpolate(3.0).coords[0])))
            arms[v].append((k, np.asarray(line.interpolate(line.length - 3.0).coords[0])))
    if civic is not None:
        civic_geometries = civic.geometry if hasattr(civic, "geometry") else civic
        barriers = shapely.union_all([barriers, *civic_geometries])

    incompatible = []
    for node, approaches in arms.items():
        corner = np.asarray(_node_xy(graph, node))
        for (a, before), (b, after) in combinations(approaches, 2):
            radius, angle = _menger_radius_and_angle(before, corner, after)
            if angle < 12.0:
                continue
            if radius < vehicle.min_turning_radius_m:
                kind = "candidate_turn_radius"
            elif allowed_area is not None or barriers is not None:
                movement = shapely.LineString([before, corner, after])
                swept = build_swept_path_polygon([movement], vehicle)
                if not blocked_rights_of_way([swept], allowed_area, barriers)[0]:
                    continue
                kind = "candidate_turn_clearance"
            else:
                continue
            incompatible.append((a, b))
            if failures is not None:
                failures.append(dict(kind=kind, xy=tuple(map(float, corner)), radius_m=float(radius)))
    return incompatible


def _screen_vehicle_plan(original, payload, buildings, vehicle, chosen, vehicle_edges, walking_rows,
                         allowed_area, barriers, civic, max_severe, street_lines):
    profile = dict(profile=vehicle.name, profile_parameters=asdict(vehicle))
    if not vehicle_edges:
        return {"status": "no_spine", **profile}
    edges = payload["edges"]
    graph = nx.Graph()
    for k in vehicle_edges:
        u, v = edges[k]
        line = edge_line(original, u, v)
        graph.add_node(u, pos=_node_xy(original, u))
        graph.add_node(v, pos=_node_xy(original, v))
        graph.add_edge(u, v, geometry=line, length_m=line.length)
    roots = {n for k in chosen if ROAD in edges[k] for n in edges[k] if n in graph}
    audit = audit_vehicle_alignment(graph, buildings, vehicle, roots, street_lines)
    pavement = audit["road_polygon"]
    rows = [pavement, *walking_rows, *(payload["buffers"][k] for k in vehicle_edges)]
    area = payload["building_area"]
    loss = _union_loss(rows, buildings, area)
    severe = sum(is_severe(share, area[b]) for b, share in loss.items())
    conflict_areas = []
    if allowed_area is not None:
        conflict_areas.append(("sweep_outside_allowed_area", pavement.difference(allowed_area)))
    if barriers is not None:
        conflict_areas.append(("sweep_hits_protected_barrier", pavement.intersection(barriers)))
    if civic is not None:
        civic_geometries = civic.geometry if hasattr(civic, "geometry") else civic
        conflict_areas.extend(("sweep_hits_civic_feature", pavement.intersection(geom))
                              for geom in civic_geometries)
    conflict_locations = [dict(kind=kind, xy=part.representative_point().coords[0])
                          for kind, geom in conflict_areas for part in shapely.get_parts(geom)
                          if not part.is_empty]
    checks = {
        "noncompliant_bends": audit["noncompliant_bends"],
        "junction_turn_failures": audit["junction_turn_failures"],
        "dead_end_violations": audit["screened_dead_ends"],
        "unrooted_components": audit["unrooted_components"],
        "swept_site_conflict": bool(conflict_locations),
        "swept_cap_exceeded": max_severe is not None and severe > max_severe,
    }
    failures = ([dict(kind="bend_radius", **item) for item in audit["failing_bends"]]
                + audit["failing_turns"]
                + [dict(kind="dead_end", **item) for item in audit["dead_end_locations"]]
                + conflict_locations)
    return {"status": "rejected" if any(checks.values()) else "passed", **profile,
            "swept_severe_demolitions": severe, "swept_loss_m2": sum(area[b] * share for b, share in loss.items()),
            "failed_street_entries": audit["failed_street_entries"],
            "maneuver_failures": failures,
            **checks}
