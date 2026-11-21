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
        # Fallback: mark closest node to perimeter as gateway
        closest = min(G.nodes(), key=lambda n: block_poly.exterior.distance(Point(G.nodes[n]["pos"])))
        gateway_nodes.add(closest)

    while True:
        comps = list(nx.connected_components(G))
        if len(comps) <= 1:
            break

        # Partition components into gateway-connected vs isolated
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
            # Pairwise Euclidean distance matrix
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
            break  # recompute components after each bridge

        if not added_any:
            # Fallback if remaining components exceed max_bridge_len_m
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

            # Stitch coordinate sequences cleanly in order u -> node -> v
            c1 = list(e1["geometry"].coords)
            if Point(c1[0]).distance(Point(H.nodes[u]["pos"])) > Point(c1[-1]).distance(Point(H.nodes[u]["pos"])):
                c1.reverse()
            c2 = list(e2["geometry"].coords)
            if Point(c2[0]).distance(Point(H.nodes[node]["pos"])) > Point(c2[-1]).distance(Point(H.nodes[node]["pos"])):
                c2.reverse()

            merged_coords = c1 + c2[1:]
            merged_line = LineString(merged_coords).simplify(0.30, preserve_topology=True)
            # Ensure simplification didn't cut across any building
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
        # Critical filter: drop Voronoi hair generated by same building wall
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
