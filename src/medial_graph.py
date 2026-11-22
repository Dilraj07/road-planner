# src/medial_graph.py
from __future__ import annotations

import math
import networkx as nx
import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree


def sample_polygon_adaptive(
    poly: Polygon,
    owner_id: int,
    base_step_m: float = 1.5,
    min_step_m: float = 0.6,
) -> tuple[list[tuple[float, float]], list[int]]:
    """
    Corner-preserving adaptive perimeter sampling.
    Keeps all original vertices and subdivides segments according to local building scale.
    """
    if owner_id >= 0:
        local_step = min(base_step_m, max(min_step_m, 0.25 * math.sqrt(max(poly.area, 1.0))))
    else:
        local_step = base_step_m * 1.25  # block boundary

    coords = list(poly.exterior.coords)
    pts: list[tuple[float, float]] = []
    owners: list[int] = []

    for i in range(len(coords) - 1):
        x0, y0 = coords[i][0], coords[i][1]
        x1, y1 = coords[i + 1][0], coords[i + 1][1]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        if seg_len < 1e-4:
            continue
        n_sub = max(1, int(math.ceil(seg_len / local_step)))
        for k in range(n_sub):
            t = k / n_sub
            pts.append((x0 + t * (x1 - x0), y0 + t * (y1 - y0)))
            owners.append(owner_id)
    return pts, owners


def _unit_tangent(p_from: tuple[float, float], p_to: tuple[float, float]) -> tuple[float, float]:
    dx = p_to[0] - p_from[0]
    dy = p_to[1] - p_from[1]
    norm = math.hypot(dx, dy)
    if norm < 1e-9:
        return (1.0, 0.0)
    return (dx / norm, dy / norm)


def _attach_tangents(G: nx.Graph) -> None:
    """Stores canonical start/end unit tangent vectors on every edge for MILP turn penalties."""
    for u, v, data in G.edges(data=True):
        coords = list(data["geometry"].coords)
        if len(coords) < 2:
            data["tangent_u"] = (1.0, 0.0)
            data["tangent_v"] = (1.0, 0.0)
            continue
        p_u = G.nodes[u]["pos"]
        if Point(coords[0]).distance(Point(p_u)) > Point(coords[-1]).distance(Point(p_u)):
            coords.reverse()
        data["tangent_u"] = _unit_tangent(coords[0], coords[1])
        data["tangent_v"] = _unit_tangent(coords[-2], coords[-1])


def _connect_isolated_components(
    G: nx.Graph,
    block_poly: Polygon,
    max_bridge_len_m: float = 25.0,
) -> nx.Graph:
    """
    Dynamically inserts minimum-length demolition_bridge edges whenever touching
    roofs split the void-space skeleton into disconnected islands.
    """
    if G.number_of_nodes() == 0:
        return G

    gateway_nodes = {
        n for n, d in G.nodes(data=True)
        if block_poly.exterior.distance(Point(d["pos"])) < 1.5
    }
    if not gateway_nodes:
        closest = min(G.nodes(), key=lambda n: block_poly.exterior.distance(Point(G.nodes[n]["pos"])))
        gateway_nodes.add(closest)

    while True:
        comps = list(nx.connected_components(G))
        if len(comps) <= 1:
            break

        main_nodes = set()
        isolated_comps = []
        for c in comps:
            if c & gateway_nodes:
                main_nodes |= c
            else:
                isolated_comps.append(c)

        if not isolated_comps or not main_nodes:
            break

        main_list = list(main_nodes)
        main_xy = np.array([G.nodes[n]["pos"] for n in main_list], dtype=float)

        added_any = False
        for comp in isolated_comps:
            comp_list = list(comp)
            comp_xy = np.array([G.nodes[n]["pos"] for n in comp_list], dtype=float)
            dists = np.linalg.norm(comp_xy[:, None, :] - main_xy[None, :, :], axis=2)
            idx_c, idx_m = np.unravel_index(int(np.argmin(dists)), dists.shape)
            best_dist = float(dists[idx_c, idx_m])
            if best_dist > max_bridge_len_m:
                continue

            u = comp_list[idx_c]
            v = main_list[idx_m]
            line = LineString([G.nodes[u]["pos"], G.nodes[v]["pos"]])
            G.add_edge(
                u, v,
                geometry=line,
                length_m=best_dist,
                w_gap_m=0.0,
                is_existing_alley=False,
                alley_match_ratio=0.0,
                edge_type="demolition_bridge",
                is_gateway_edge=False,
            )
            added_any = True
            break

        if not added_any:
            best_overall_dist = float("inf")
            best_pair = None
            for comp in isolated_comps:
                comp_list = list(comp)
                comp_xy = np.array([G.nodes[n]["pos"] for n in comp_list], dtype=float)
                dists = np.linalg.norm(comp_xy[:, None, :] - main_xy[None, :, :], axis=2)
                idx_c, idx_m = np.unravel_index(int(np.argmin(dists)), dists.shape)
                d = float(dists[idx_c, idx_m])
                if d < best_overall_dist:
                    best_overall_dist = d
                    best_pair = (comp_list[idx_c], main_list[idx_m])
            if best_pair is not None:
                u, v = best_pair
                line = LineString([G.nodes[u]["pos"], G.nodes[v]["pos"]])
                G.add_edge(
                    u, v,
                    geometry=line,
                    length_m=best_overall_dist,
                    w_gap_m=0.0,
                    is_existing_alley=False,
                    alley_match_ratio=0.0,
                    edge_type="demolition_bridge",
                    is_gateway_edge=False,
                )
            else:
                break
    return G


def _merge_degree2_chains(
    G: nx.Graph,
    max_chain_len_m: float = 10.0,
    bldg_union: Polygon | MultiPolygon | None = None,
) -> nx.Graph:
    """Contracts tiny Voronoi degree-2 micro-segments into clean polylines."""
    H = G.copy()
    changed = True
    while changed:
        changed = False
        for node in list(H.nodes()):
            if node not in H or H.degree(node) != 2:
                continue
            nbrs = list(H.neighbors(node))
            if len(nbrs) != 2 or nbrs[0] == nbrs[1]:
                continue
            u, v = nbrs[0], nbrs[1]
            if H.has_edge(u, v):
                continue

            e1 = H[u][node]
            e2 = H[node][v]
            if e1["edge_type"] != e2["edge_type"]:
                continue
            if e1["is_existing_alley"] != e2["is_existing_alley"]:
                continue
            if e1["length_m"] + e2["length_m"] > max_chain_len_m:
                continue

            c1 = list(e1["geometry"].coords)
            if Point(c1[0]).distance(Point(H.nodes[u]["pos"])) > Point(c1[-1]).distance(Point(H.nodes[u]["pos"])):
                c1.reverse()
            c2 = list(e2["geometry"].coords)
            if Point(c2[0]).distance(Point(H.nodes[node]["pos"])) > Point(c2[-1]).distance(Point(H.nodes[node]["pos"])):
                c2.reverse()

            merged_coords = c1 + c2[1:]
            merged_line = LineString(merged_coords).simplify(0.30, preserve_topology=True)
            if bldg_union is not None and not bldg_union.is_empty:
                if merged_line.intersects(bldg_union) and not LineString(merged_coords).intersects(bldg_union):
                    merged_line = LineString(merged_coords)

            total_l = e1["length_m"] + e2["length_m"]
            weighted_alley = (
                e1["alley_match_ratio"] * e1["length_m"] + e2["alley_match_ratio"] * e2["length_m"]
            ) / max(total_l, 1e-6)

            H.add_edge(
                u, v,
                geometry=merged_line,
                length_m=float(merged_line.length),
                w_gap_m=min(e1["w_gap_m"], e2["w_gap_m"]),
                is_existing_alley=bool(weighted_alley >= 0.50),
                alley_match_ratio=round(weighted_alley, 3),
                edge_type=e1["edge_type"],
                is_gateway_edge=bool(e1["is_gateway_edge"] or e2["is_gateway_edge"]),
            )
            H.remove_node(node)
            changed = True
    return H


def build_medial_axis_gap_graph(
    block_poly: Polygon,
    buildings_gdf,
    existing_alleys_gdf=None,
    sample_step_m: float = 1.5,
    snap_tol_m: float = 0.25,
    enable_bridge_fallback: bool = True,
) -> nx.Graph:
    """
    Constructs an adaptive void-space medial-axis road graph:
      1. Corner-preserving adaptive wall sampling
      2. Same-building Voronoi ridge elimination
      3. Exact wall clearance width w_gap_m via STRtree
      4. Existing footpath overlap tagging
      5. Automatic demolition_bridge reconnection if roofs touch
      6. Degree-2 simplification + unit tangent extraction
    """
    bldg_geoms = list(buildings_gdf.geometry) if buildings_gdf is not None and not buildings_gdf.empty else []
    bldg_union = unary_union(bldg_geoms) if bldg_geoms else Polygon()
    prep_bldgs = prep(bldg_union) if not bldg_union.is_empty else None
    prep_block = prep(block_poly)
    bldg_tree = STRtree(bldg_geoms) if bldg_geoms else None

    all_pts: list[tuple[float, float]] = []
    all_owners: list[int] = []

    # Sample block boundary (owner_id = -1)
    bp, bo = sample_polygon_adaptive(block_poly, owner_id=-1, base_step_m=sample_step_m)
    all_pts.extend(bp)
    all_owners.extend(bo)

    # Sample all building exteriors
    for b_idx, geom in enumerate(bldg_geoms):
        if geom.is_empty:
            continue
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for poly in polys:
            if poly.is_empty:
                continue
            pp, po = sample_polygon_adaptive(poly, owner_id=b_idx, base_step_m=sample_step_m)
            all_pts.extend(pp)
            all_owners.extend(po)

    # Deduplicate coincident points while preserving owner IDs
    pts_arr = np.asarray(all_pts, dtype=float)
    owners_arr = np.asarray(all_owners, dtype=int)
    _, unique_idx = np.unique(np.round(pts_arr, 3), axis=0, return_index=True)
    pts_arr = pts_arr[unique_idx]
    owners_arr = owners_arr[unique_idx]

    vor = Voronoi(pts_arr)

    alley_union = None
    if existing_alleys_gdf is not None and not existing_alleys_gdf.empty:
        alley_union = unary_union(existing_alleys_gdf.geometry).buffer(2.0)

    G = nx.Graph()
    node_map: dict[tuple[float, float], int] = {}

    def get_node_id(xy: np.ndarray) -> int:
        rx = round(float(xy[0]) / snap_tol_m) * snap_tol_m
        ry = round(float(xy[1]) / snap_tol_m) * snap_tol_m
        key = (round(rx + 0.0, 4), round(ry + 0.0, 4))
        if key not in node_map:
            nid = len(node_map)
            node_map[key] = nid
            G.add_node(nid, x=key[0], y=key[1], pos=key)
        return node_map[key]

    for (p1_idx, p2_idx), (v1, v2) in zip(vor.ridge_points, vor.ridge_vertices):
        # Drop Voronoi hair generated by same building wall
        if owners_arr[p1_idx] == owners_arr[p2_idx]:
            continue
        if v1 < 0 or v2 < 0:
            continue

        pt1, pt2 = vor.vertices[v1], vor.vertices[v2]
        line = LineString([pt1, pt2])
        if line.length < 0.20:
            continue
        if not prep_block.contains(line):
            continue
        if prep_bldgs is not None and prep_bldgs.intersects(line):
            continue

        u = get_node_id(pt1)
        v = get_node_id(pt2)
        if u == v or G.has_edge(u, v):
            continue

        # Exact wall clearance width
        w_gap = 99.0
        if bldg_tree is not None:
            nearest_idx = int(bldg_tree.nearest(line))
            w_gap = round(2.0 * float(line.distance(bldg_geoms[nearest_idx])), 3)

        # Continuous existing-alley overlap fraction
        alley_ratio = 0.0
        if alley_union is not None:
            inter = line.intersection(alley_union)
            alley_ratio = min(1.0, float(inter.length) / max(float(line.length), 1e-6))

        on_boundary = (
            block_poly.exterior.distance(Point(pt1)) < 1.5
            or block_poly.exterior.distance(Point(pt2)) < 1.5
        )

        G.add_edge(
            u, v,
            geometry=line,
            length_m=float(line.length),
            w_gap_m=w_gap,
            is_existing_alley=bool(alley_ratio >= 0.50),
            alley_match_ratio=round(alley_ratio, 3),
            edge_type="void_medial",
            is_gateway_edge=on_boundary,
        )

    G = _merge_degree2_chains(G, max_chain_len_m=10.0, bldg_union=bldg_union)
    if enable_bridge_fallback:
        G = _connect_isolated_components(G, block_poly)
    _attach_tangents(G)
    return G


# =============================================================================
# Inter-Team Integration: Frontage Terminal Mapping & HiGHS Solver Payload
# =============================================================================

def compute_building_frontage_groups(
    G: nx.Graph,
    buildings_gdf,
    max_frontage_m: float = 12.0,
    max_reach_m: float | None = None,
) -> list[set[int]]:
    """
    Computes frontage terminal groups for Group Steiner Tree optimization.
    For each building B_i, identifies all graph nodes in G that provide physical
    access within max_frontage_m (or max_reach_m). If no node lies within access
    distance, assigns the nearest node in G so every building is guaranteed at least one terminal.
    """
    reach = max_reach_m if max_reach_m is not None else max_frontage_m
    if G.number_of_nodes() == 0 or buildings_gdf is None or buildings_gdf.empty:
        return []

    node_ids = list(G.nodes())
    node_pts = [Point(G.nodes[n]["pos"]) for n in node_ids]
    tree = STRtree(node_pts)

    groups: list[set[int]] = []
    for geom in buildings_gdf.geometry:
        if geom.is_empty:
            groups.append(set())
            continue
        search_zone = geom.buffer(reach)
        matched_indices = tree.query(search_zone)
        valid_nodes = set()
        for idx in matched_indices:
            nid = node_ids[int(idx)]
            pt = node_pts[int(idx)]
            if geom.distance(pt) <= reach:
                valid_nodes.add(nid)

        if not valid_nodes:
            nearest_idx = int(tree.nearest(geom))
            valid_nodes.add(node_ids[nearest_idx])

        groups.append(valid_nodes)

    return groups


def compute_junction_turn_penalties(
    G: nx.Graph,
    edge_index_map: dict[tuple[int, int], int],
    min_deflection_deg: float = 45.0,
) -> list[dict]:
    """
    Computes linearized turn penalties for incident edge pairs at every junction (degree >= 2).
    For each pair (e1, e2) sharing junction node v with turn angle theta > 45 deg:
      p_theta = (theta - 45) / 45
    Returns a list of turn penalty dicts ready for Akshar's MILP formulation.
    """
    penalties = []
    for v in G.nodes():
        incident_edges = list(G.edges(v, data=True))
        if len(incident_edges) < 2:
            continue

        for i in range(len(incident_edges)):
            for j in range(i + 1, len(incident_edges)):
                _, nbr1, d1 = incident_edges[i]
                _, nbr2, d2 = incident_edges[j]

                # Get edge indices
                k1 = edge_index_map.get((nbr1, v), edge_index_map.get((v, nbr1)))
                k2 = edge_index_map.get((nbr2, v), edge_index_map.get((v, nbr2)))
                if k1 is None or k2 is None:
                    continue

                # Determine direction vectors pointing away from junction v
                p_v = Point(G.nodes[v]["pos"])
                c1 = list(d1["geometry"].coords)
                p1_next = c1[1] if Point(c1[0]).distance(p_v) < 1e-3 else c1[-2]
                vec1 = np.array([p1_next[0] - G.nodes[v]["pos"][0], p1_next[1] - G.nodes[v]["pos"][1]], dtype=float)
                norm1 = math.hypot(vec1[0], vec1[1])
                if norm1 < 1e-6:
                    continue
                vec1 /= norm1

                c2 = list(d2["geometry"].coords)
                p2_next = c2[1] if Point(c2[0]).distance(p_v) < 1e-3 else c2[-2]
                vec2 = np.array([p2_next[0] - G.nodes[v]["pos"][0], p2_next[1] - G.nodes[v]["pos"][1]], dtype=float)
                norm2 = math.hypot(vec2[0], vec2[1])
                if norm2 < 1e-6:
                    continue
                vec2 /= norm2

                # Deflection angle is the angle between continuation of e1 and e2
                dot = float(np.clip(np.dot(vec1, vec2), -1.0, 1.0))
                arm_angle_deg = math.degrees(math.acos(dot))
                deflection_deg = max(0.0, 180.0 - arm_angle_deg)

                if deflection_deg > min_deflection_deg:
                    p_theta = (deflection_deg - min_deflection_deg) / min_deflection_deg
                    penalties.append({
                        "junction_node": v,
                        "edge_idx_1": k1,
                        "edge_idx_2": k2,
                        "deflection_deg": round(deflection_deg, 1),
                        "penalty": round(p_theta, 3),
                    })
    return penalties


def prepare_solver_payload(
    block_poly: Polygon,
    buildings_gdf,
    existing_alleys_gdf=None,
    road_width_m: float = 4.0,
    max_frontage_m: float = 12.0,
    alley_discount: float = 0.50,
    sample_step_m: float = 1.5,
    civic_anchors_gdf=None,
) -> dict:
    """
    Master handoff contract: Dilraj -> Akshar.
    Packages the complete mathematical programming payload for Akshar's HiGHS MILP solver:
      - G: Medial-Axis NetworkX Graph
      - edges: List of (u, v) tuples
      - lengths: Construction-discounted lengths (discounted by alley_discount for existing alleys)
      - raw_lengths: Physical Euclidean lengths in meters
      - roots: Gateway node IDs touching the block boundary road
      - groups: List of terminal node sets per building for Group Steiner frontage
      - edge_overlaps: STRtree flat-cap building overlaps for center alignment
      - multi_offset_overlaps: Dict with 'center', 'left', 'right' overlap profiles
      - edge_hits: List of sets of building IDs hit by each edge (V1 compatibility)
      - bldg_areas: Array of building areas in m2
      - civic_lockout_edges: List of edge indices intersecting protected civic structures
      - junction_turn_penalties: Linearized turn penalties for angles > 45 deg
    """
    try:
        from src.geometry_audit import compute_edge_building_overlaps, make_flat_road_buffer
    except ImportError:
        from geometry_audit import compute_edge_building_overlaps, make_flat_road_buffer

    G = build_medial_axis_gap_graph(
        block_poly=block_poly,
        buildings_gdf=buildings_gdf,
        existing_alleys_gdf=existing_alleys_gdf,
        sample_step_m=sample_step_m,
        enable_bridge_fallback=True,
    )

    edges_list = list(G.edges())
    edge_geoms = [G[u][v]["geometry"] for u, v in edges_list]
    edge_index_map = {edge: idx for idx, edge in enumerate(edges_list)}

    # Lengths with existing alley discount
    raw_lengths = np.array([float(G[u][v]["length_m"]) for u, v in edges_list], dtype=float)
    discounts = np.array([
        alley_discount if G[u][v].get("is_existing_alley", False) else 1.0
        for u, v in edges_list
    ], dtype=float)
    effective_lengths = raw_lengths * discounts

    # Gateway roots touching perimeter
    roots = [
        n for n, d in G.nodes(data=True)
        if block_poly.exterior.distance(Point(d["pos"])) < 1.5
    ]
    if not roots and G.number_of_nodes() > 0:
        closest = min(G.nodes(), key=lambda n: block_poly.exterior.distance(Point(G.nodes[n]["pos"])))
        roots = [closest]

    # Frontage terminal groups per building
    groups = compute_building_frontage_groups(G, buildings_gdf, max_frontage_m=max_frontage_m)

    # Multi-offset flat-cap overlaps
    overlaps_center, bldg_areas = compute_edge_building_overlaps(
        edge_geoms, buildings_gdf, road_width_m=road_width_m, offset_mode="center"
    )
    overlaps_left, _ = compute_edge_building_overlaps(
        edge_geoms, buildings_gdf, road_width_m=road_width_m, offset_mode="left"
    )
    overlaps_right, _ = compute_edge_building_overlaps(
        edge_geoms, buildings_gdf, road_width_m=road_width_m, offset_mode="right"
    )

    # Edge hits (V1 compatibility)
    edge_hits = [{h["bldg_idx"] for h in overlaps_center[i]} for i in range(len(edges_list))]

    # Hard civic lockout detection
    civic_union = None
    if civic_anchors_gdf is not None and not civic_anchors_gdf.empty:
        civic_union = unary_union(list(civic_anchors_gdf.geometry))
    elif buildings_gdf is not None and "is_civic" in buildings_gdf.columns:
        civic_bldgs = buildings_gdf[buildings_gdf["is_civic"] == True]
        if not civic_bldgs.empty:
            civic_union = unary_union(list(civic_bldgs.geometry))

    civic_lockout_edges = []
    if civic_union is not None and not civic_union.is_empty:
        for idx, line in enumerate(edge_geoms):
            buf = make_flat_road_buffer(line, road_width_m, offset_mode="center")
            if buf.intersects(civic_union):
                civic_lockout_edges.append(idx)

    # Linearized junction turn penalties
    turn_penalties = compute_junction_turn_penalties(G, edge_index_map, min_deflection_deg=45.0)

    return {
        "G": G,
        "edges": edges_list,
        "edge_index_map": edge_index_map,
        "lengths": effective_lengths,
        "raw_lengths": raw_lengths,
        "roots": roots,
        "groups": groups,
        "edge_overlaps": overlaps_center,
        "multi_offset_overlaps": {
            "center": overlaps_center,
            "left": overlaps_left,
            "right": overlaps_right,
        },
        "edge_hits": edge_hits,
        "bldg_areas": bldg_areas,
        "civic_lockout_edges": civic_lockout_edges,
        "junction_turn_penalties": turn_penalties,
    }


# Standard alias matching inter-team interface contract
prepare_solver_inputs = prepare_solver_payload
