# src/geometry_audit.py
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import math
import networkx as nx
import numpy as np
from shapely import get_parts
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import linemerge, nearest_points, unary_union
from shapely.strtree import STRtree


@dataclass(frozen=True)
class VehicleProfile:
    name: str
    width_m: float
    wheelbase_m: float
    min_turning_radius_m: float
    max_dead_end_m: float = 45.0


VEHICLE_PROFILES: dict[str, VehicleProfile] = {
    "ambulance_tuk": VehicleProfile("Compact Ambulance", 3.0, 2.4, 4.0, 60.0),
    "mini_fire_tender": VehicleProfile("Mini Fire Tender (Cape Town s.12)", 4.0, 3.6, 5.5, 45.0),
    "nbc_fire_tender": VehicleProfile("Heavy Fire Engine (Indian NBC 2016)", 6.0, 4.8, 9.0, 45.0),
    "ifc_fire_engine": VehicleProfile("IFC Emergency Apparatus", 6.1, 5.0, 9.5, 45.7),
}


def vehicle_for_width(width_m: float) -> VehicleProfile:
    for profile in VEHICLE_PROFILES.values():
        if math.isclose(profile.width_m, width_m, abs_tol=0.05):
            return profile
    return VehicleProfile(
        name=f"Custom ({width_m:.1f}m)",
        width_m=width_m,
        wheelbase_m=3.6 if width_m >= 4.0 else 2.4,
        min_turning_radius_m=5.5 if width_m >= 4.0 else 4.0,
    )


def classify_impact_tier(overlap_frac: float, remaining_area_m2: float, min_habitable_m2: float = 12.0) -> str:
    """Classifies building damage into a 4-tier severity standard."""
    if overlap_frac <= 1e-5:
        return "none"
    if overlap_frac >= 0.50 or remaining_area_m2 < min_habitable_m2:
        return "severe_demolition"
    if overlap_frac >= 0.20:
        return "partial_retrofit"
    return "facade_clip"


def make_flat_road_buffer(line: LineString, road_width_m: float, offset_mode: str = "center") -> Polygon:
    """Flat-cap road buffer avoiding semicircular endpoint bleed."""
    if line.is_empty or line.length < 1e-5:
        return Polygon()
    if offset_mode == "center":
        return line.buffer(road_width_m / 2.0, cap_style=2, join_style=2)
    if offset_mode == "left":
        return line.buffer(road_width_m, single_sided=True, join_style=2)
    if offset_mode == "right":
        return line.buffer(-road_width_m, single_sided=True, join_style=2)
    raise ValueError(f"Unknown offset_mode: {offset_mode}. Must be 'center', 'left', or 'right'.")


def compute_edge_building_overlaps(
    edges_geom_list: list[LineString],
    buildings_gdf,
    road_width_m: float,
    offset_mode: str = "center",
    min_habitable_m2: float = 12.0,
) -> tuple[dict[int, list[dict]], np.ndarray]:
    """
    STRtree-accelerated flat-cap building overlap profiling per candidate edge.
    Returns (edge_overlaps_dict, bldg_areas_array).
    """
    bldg_geoms = list(buildings_gdf.geometry) if buildings_gdf is not None and not buildings_gdf.empty else []
    bldg_areas = np.array([float(g.area) for g in bldg_geoms], dtype=float)
    tree = STRtree(bldg_geoms) if bldg_geoms else None

    overlaps: dict[int, list[dict]] = {}
    for e_idx, line in enumerate(edges_geom_list):
        hits: list[dict] = []
        if tree is not None and not line.is_empty:
            buf = make_flat_road_buffer(line, road_width_m, offset_mode=offset_mode)
            if not buf.is_empty:
                for b_idx in tree.query(buf):
                    idx = int(b_idx)
                    inter_geom = buf.intersection(bldg_geoms[idx])
                    inter_area = float(inter_geom.area) if not inter_geom.is_empty else 0.0
                    if inter_area <= 1e-4:
                        continue
                    area = float(bldg_areas[idx])
                    frac = min(1.0, inter_area / max(area, 1e-6))
                    rem = max(0.0, area - inter_area)
                    tier = classify_impact_tier(frac, rem, min_habitable_m2)
                    hits.append({
                        "bldg_idx": idx,
                        "overlap_m2": round(inter_area, 3),
                        "overlap_frac": round(frac, 4),
                        "remaining_m2": round(rem, 3),
                        "tier": tier,
                        "is_severe": tier == "severe_demolition",
                    })
        overlaps[e_idx] = hits
    return overlaps, bldg_areas


def resample_polyline(line: LineString, step_m: float = 1.5) -> np.ndarray:
    """Resamples a LineString uniformly while preserving exact start and end points."""
    length = float(line.length)
    if length < 1e-4:
        return np.asarray(line.coords, dtype=float)
    n_segs = max(2, int(math.ceil(length / step_m)))
    dists = np.linspace(0.0, length, n_segs + 1)
    return np.array([(line.interpolate(d).x, line.interpolate(d).y) for d in dists], dtype=float)


def smooth_corridor_elastic_band(
    corridor_line: LineString,
    buildings_gdf,
    road_width_m: float,
    civic_indices: set[int] | None = None,
    n_iters: int = 25,
    step_rate: float = 0.22,
    w_smooth: float = 0.65,
    w_anchor: float = 0.15,
    w_obs: float = 0.90,
) -> LineString:
    """
    Collision-aware Elastic Band corridor smoother.
    Straightens sharp Voronoi bends while actively repelling the centerline away
    from adjacent building walls and protected civic structures.
    """
    if n_iters <= 0:
        return corridor_line
    pts = resample_polyline(corridor_line, step_m=1.5)
    if len(pts) <= 2:
        return corridor_line

    init_pts = pts.copy()
    bldg_geoms = list(buildings_gdf.geometry) if buildings_gdf is not None and not buildings_gdf.empty else []
    tree = STRtree(bldg_geoms) if bldg_geoms else None
    civic_set = civic_indices or set()
    d_safe = (road_width_m / 2.0) + 0.50

    for _ in range(n_iters):
        forces = np.zeros_like(pts)
        for i in range(1, len(pts) - 1):
            f_smooth = w_smooth * (0.5 * (pts[i - 1] + pts[i + 1]) - pts[i])
            f_anchor = w_anchor * (init_pts[i] - pts[i])
            f_obs = np.zeros(2, dtype=float)

            if tree is not None:
                p_geom = Point(pts[i, 0], pts[i, 1])
                search_zone = p_geom.buffer(d_safe + 0.5)
                for b_idx in tree.query(search_zone):
                    idx = int(b_idx)
                    b_geom = bldg_geoms[idx]
                    dist = float(p_geom.distance(b_geom))
                    if dist >= d_safe:
                        continue
                    if dist > 1e-4:
                        _, q_wall = nearest_points(p_geom, b_geom)
                        vec = np.array([pts[i, 0] - q_wall.x, pts[i, 1] - q_wall.y], dtype=float)
                        norm = float(np.linalg.norm(vec))
                        vec = vec / max(norm, 1e-6)
                    else:
                        c = b_geom.centroid
                        vec = np.array([pts[i, 0] - c.x, pts[i, 1] - c.y], dtype=float)
                        norm = float(np.linalg.norm(vec))
                        vec = vec / max(norm, 1e-6)

                    mult = 4.0 if (idx in civic_set or b_geom.area > 100.0) else 1.0
                    penetration = d_safe - dist
                    f_obs += (w_obs * mult * penetration) * vec

            delta = step_rate * (f_smooth + f_anchor + f_obs)
            mag = float(np.linalg.norm(delta))
            if mag > 0.35:
                delta *= 0.35 / mag
            forces[i] = delta

        pts[1:-1] += forces[1:-1]

    return LineString(pts)


def _menger_radius_and_angle(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray) -> tuple[float, float]:
    """Computes discrete Menger circumradius R_k (meters) and deflection angle (degrees)."""
    v1 = p1 - p0
    v2 = p2 - p1
    a = float(np.linalg.norm(v1))
    b = float(np.linalg.norm(v2))
    c = float(np.linalg.norm(p2 - p0))
    if a < 1e-4 or b < 1e-4:
        return (float("inf"), 0.0)

    cos_th = float(np.clip(np.dot(v1, v2) / (a * b), -1.0, 1.0))
    theta_deg = math.degrees(math.acos(cos_th))

    cross = abs(float(v1[0] * v2[1] - v1[1] * v2[0]))
    area = 0.5 * cross
    if area < 1e-6:
        return (0.0 if cos_th < 0.0 else float("inf"), theta_deg)
    radius = (a * b * c) / (4.0 * area)
    return (radius, theta_deg)


def has_tight_internal_bend(line: LineString, vehicle: VehicleProfile) -> bool:
    """Identify bends that can be tested using only the candidate's own geometry."""
    return next(tight_internal_bends(line, vehicle), None) is not None


def tight_internal_bends(line: LineString, vehicle: VehicleProfile):
    """Yield locations and estimated radii for bends wholly within a candidate."""
    chord_m = 3.0
    if line.length < 2 * chord_m:
        return
    coords = np.asarray(line.coords, dtype=float)
    distances = np.cumsum(np.linalg.norm(np.diff(coords, axis=0), axis=1))
    for distance, vertex in zip(distances[:-1], coords[1:-1]):
        if distance < chord_m or line.length - distance < chord_m:
            continue
        before = np.asarray(line.interpolate(distance - chord_m).coords[0])
        after = np.asarray(line.interpolate(distance + chord_m).coords[0])
        radius, angle = _menger_radius_and_angle(before, vertex, after)
        if angle >= 12.0 and radius < vehicle.min_turning_radius_m:
            yield tuple(map(float, vertex)), float(radius)


def build_swept_path_polygon(
    smoothed_polylines: list[LineString],
    vehicle: VehicleProfile,
) -> Polygon:
    """
    Constructs the physically accurate road carriageway polygon including
    off-tracking corner widening on tight bends.
    """
    pieces: list[Polygon] = []
    half_w = vehicle.width_m / 2.0

    for line in smoothed_polylines:
        if line.is_empty or line.length < 0.1:
            continue
        pieces.append(line.buffer(half_w, cap_style=2, join_style=1))

        # Add localized off-tracking widening discs at tight bends
        pts = resample_polyline(line, step_m=3.0)
        for i in range(1, len(pts) - 1):
            r_k, theta_deg = _menger_radius_and_angle(pts[i - 1], pts[i], pts[i + 1])
            if theta_deg >= 15.0 and r_k < 12.0:
                if r_k > vehicle.wheelbase_m:
                    offtrack = r_k - math.sqrt(r_k**2 - vehicle.wheelbase_m**2)
                else:
                    offtrack = 1.5
                extra = min(1.5, offtrack)
                pieces.append(Point(pts[i]).buffer(half_w + 0.5 * extra))

    return unary_union(pieces) if pieces else Polygon()


def audit_dead_ends(selected_graph: nx.Graph, max_dead_end_m: float = 45.0) -> list[dict]:
    """
    Detects dead-end spurs longer than max_dead_end_m (IFC 503.2.5 standard)
    that lack a hammerhead or loop turnaround.
    """
    violations: list[dict] = []
    gateway_nodes = {
        n for u, v, d in selected_graph.edges(data=True)
        if d.get("is_gateway_edge", False)
        for n in (u, v)
    }

    for leaf in list(selected_graph.nodes()):
        if selected_graph.degree(leaf) != 1 or leaf in gateway_nodes:
            continue
        curr = leaf
        prev = None
        spur_len = 0.0
        path_nodes = [curr]
        while True:
            nbrs = [n for n in selected_graph.neighbors(curr) if n != prev]
            if not nbrs:
                break
            nxt = nbrs[0]
            spur_len += float(selected_graph[curr][nxt].get("length_m", 0.0))
            path_nodes.append(nxt)
            if selected_graph.degree(nxt) >= 3 or nxt in gateway_nodes:
                break
            prev, curr = curr, nxt

        if spur_len > max_dead_end_m:
            violations.append({
                "leaf_node": leaf,
                "spur_length_m": round(spur_len, 2),
                "path_nodes": path_nodes,
            })
    return violations


def audit_corridor_drivability(
    smoothed_polylines: list[LineString],
    selected_graph: nx.Graph,
    buildings_gdf,
    vehicle: VehicleProfile,
    min_habitable_m2: float = 12.0,
) -> dict:
    """
    Master geometric drivability & post-smoothing ground-truth impact audit.
    Recomputes exact building impacts on the FINAL swept-path carriageway polygon.
    """
    total_len = 0.0
    total_euclid = 0.0
    total_bends = 0
    compliant_bends = 0
    sharp_turns_gt60 = 0
    failing_bends = []

    for line in smoothed_polylines:
        if line.is_empty or line.length < 0.5:
            continue
        coords = np.asarray(line.coords, dtype=float)
        total_len += float(line.length)
        total_euclid += max(float(np.linalg.norm(coords[-1] - coords[0])), 1e-6)

        pts = resample_polyline(line, step_m=3.0)
        for i in range(1, len(pts) - 1):
            r_k, theta_deg = _menger_radius_and_angle(pts[i - 1], pts[i], pts[i + 1])
            if theta_deg < 12.0:
                continue
            total_bends += 1
            if theta_deg > 60.0:
                sharp_turns_gt60 += 1
            if r_k >= vehicle.min_turning_radius_m:
                compliant_bends += 1
            else:
                failing_bends.append(dict(xy=tuple(map(float, pts[i])), radius_m=float(r_k)))

    road_poly = build_swept_path_polygon(smoothed_polylines, vehicle)
    tier_counts = {"none": 0, "facade_clip": 0, "partial_retrofit": 0, "severe_demolition": 0}
    destroyed_area_m2 = 0.0
    building_impacts = []

    bldg_geoms = list(buildings_gdf.geometry) if buildings_gdf is not None and not buildings_gdf.empty else []
    for b_idx, geom in enumerate(bldg_geoms):
        if geom.is_empty:
            continue
        area = float(geom.area)
        inter_geom = road_poly.intersection(geom) if not road_poly.is_empty else Polygon()
        inter_area = float(inter_geom.area) if not inter_geom.is_empty else 0.0
        frac = min(1.0, inter_area / max(area, 1e-6))
        rem = max(0.0, area - inter_area)
        tier = classify_impact_tier(frac, rem, min_habitable_m2)
        tier_counts[tier] += 1
        destroyed_area_m2 += inter_area
        building_impacts.append({
            "bldg_idx": b_idx,
            "overlap_m2": round(inter_area, 3),
            "overlap_frac": round(frac, 4),
            "remaining_m2": round(rem, 3),
            "tier": tier,
        })

    dead_ends = audit_dead_ends(selected_graph, max_dead_end_m=vehicle.max_dead_end_m)

    feedback_edges: list[tuple[int, int]] = []
    for bend in failing_bends:
        zone = Point(bend["xy"]).buffer(2.5)
        for u, v, d in selected_graph.edges(data=True):
            geom = d.get("geometry")
            if geom is not None and geom.intersects(zone) and (u, v) not in feedback_edges and (v, u) not in feedback_edges:
                feedback_edges.append((u, v))

    trc_pct = 100.0 * (compliant_bends / total_bends) if total_bends > 0 else 100.0
    return {
        "vehicle_profile": vehicle.name,
        "road_polygon": road_poly,
        "tortuosity": round(total_len / max(total_euclid, 1e-6), 3),
        "turn_compliance_pct": round(trc_pct, 1),
        "total_bends": total_bends,
        "noncompliant_bends": total_bends - compliant_bends,
        "failing_bends": failing_bends,
        "sharp_turns_gt60": sharp_turns_gt60,
        "dead_end_violations": len(dead_ends),
        "dead_end_details": dead_ends,
        "destroyed_area_m2": round(destroyed_area_m2, 2),
        "tier_counts": tier_counts,
        "building_impacts": building_impacts,
        "feedback_penalized_edges": feedback_edges,
    }


# =============================================================================
# Post-Solve Corridor Extraction & End-to-End Drivability Pipeline
# =============================================================================

def reconstruct_corridor_graph(
    G: nx.Graph,
    chosen_edge_indices: list[int],
) -> nx.Graph:
    """
    Extracts the subgraph of G chosen by Akshar's HiGHS MILP solver.
    Preserves all node and edge spatial attributes.
    """
    edges_list = list(G.edges(data=True))
    H = nx.Graph()
    for idx in chosen_edge_indices:
        if 0 <= idx < len(edges_list):
            u, v, data = edges_list[idx]
            if not H.has_node(u):
                H.add_node(u, **G.nodes[u])
            if not H.has_node(v):
                H.add_node(v, **G.nodes[v])
            H.add_edge(u, v, **data)
    return H


def extract_corridor_polylines(
    selected_graph: nx.Graph, *, anchor_nodes=(),
) -> list[LineString]:
    """
    Decomposes a selected road corridor graph into maximal continuous polylines
    between junctions (degree != 2) or gateways, ready for Elastic Band smoothing.
    """
    H = selected_graph
    anchors = set(anchor_nodes)
    anchors.update(n for n, deg in H.degree() if deg != 2 or H.nodes[n].get("is_gateway"))
    visited_edges = set()
    corridors: list[LineString] = []

    def trace(start, neighbor):
        coords = []
        u, v = start, neighbor
        edge_key = frozenset((u, v))
        while edge_key not in visited_edges:
            visited_edges.add(edge_key)
            edge_coords = list(H[u][v]["geometry"].coords)
            start_point = Point(H.nodes[u]["pos"])
            if start_point.distance(Point(edge_coords[0])) > start_point.distance(Point(edge_coords[-1])):
                edge_coords.reverse()
            coords.extend(edge_coords[1:] if coords else edge_coords)
            if v in anchors or v == start:
                break
            u, v = v, next(n for n in H[v] if n != u)
            edge_key = frozenset((u, v))
        if len(coords) >= 2:
            line = LineString(coords)
            if line.length > 0:
                corridors.append(line)

    for start in H:
        if start in anchors:
            for neighbor in H[start]:
                trace(start, neighbor)
    # Each remaining component is a closed loop without an anchor.
    for u, v in H.edges:
        trace(u, v)
    return corridors


def street_approach_points(streets, coordinates):
    """Sample the existing street arms at each mapped contact."""
    lines = [part for line in streets if line is not None for part in get_parts(line)
             if isinstance(part, LineString) and not part.is_empty]
    tree = STRtree(lines)
    for coords in coordinates:
        point = Point(coords)
        arms = []
        for index in tree.query(point, predicate="dwithin", distance=1e-6):
            line = lines[index]
            along = line.project(point)
            for end in (max(0, along - 3), min(line.length, along + 3)):
                if abs(end - along) > 1e-6:
                    arms.append(line.interpolate(end).coords[0])
        yield coords, arms


def audit_vehicle_alignment(graph: nx.Graph, buildings, vehicle: VehicleProfile, street_nodes, streets=()) -> dict:
    """Screen the drawn alignment, junction movements and dead ends using a planar vehicle profile."""
    corridors = extract_corridor_polylines(graph, anchor_nodes=street_nodes)
    merged = linemerge(MultiLineString(corridors)) if corridors else MultiLineString([])
    through_lines = [merged] if isinstance(merged, LineString) else list(merged.geoms)
    audit = audit_corridor_drivability(through_lines, graph, buildings, vehicle)
    # A branch is not a turnaround. Use actual loops and known street contacts as exit points.
    bridges = {frozenset(edge) for edge in nx.bridges(graph)}
    exits = set(street_nodes)
    for u, v in graph.edges:
        if frozenset((u, v)) not in bridges:
            exits.update((u, v))
    distances = nx.multi_source_dijkstra_path_length(graph, exits, weight="length_m") if exits else {}
    leaves = [n for n, degree in graph.degree if degree == 1 and n not in street_nodes]
    overdue = [n for n in leaves if distances.get(n, math.inf) > vehicle.max_dead_end_m]
    unrooted = sum(not group.intersection(street_nodes) for group in nx.connected_components(graph))

    # Corridors retain all branch endpoints. Test every represented through movement at those junctions.
    junctions = {tuple(graph.nodes[n]["pos"][:2]): [] for n, degree in graph.degree
                 if degree >= 3 or n in street_nodes}
    for line in corridors:
        d = min(3.0, line.length / 2)
        if line.coords[0] in junctions:
            junctions[line.coords[0]].append((line.interpolate(d).coords[0], True))
        if line.coords[-1] in junctions:
            junctions[line.coords[-1]].append((line.interpolate(line.length - d).coords[0], True))
    coordinates = (tuple(graph.nodes[n]["pos"][:2]) for n in street_nodes)
    for coords, arms in street_approach_points(streets, coordinates):
        junctions[coords].extend((arm, False) for arm in arms)
    turn_failures, turn_paths = [], []
    failed_entries = set()
    for junction, points in junctions.items():
        for (a, new_a), (b, new_b) in combinations(points, 2):
            if not (new_a or new_b):
                continue
            radius, angle = _menger_radius_and_angle(np.asarray(a), np.asarray(junction), np.asarray(b))
            if angle < 12:
                continue
            if radius < vehicle.min_turning_radius_m:
                turn_failures.append(dict(
                    kind="street_entry_turn" if new_a != new_b else "junction_turn",
                    xy=junction, approaches=(a, b), radius_m=float(radius),
                ))
                if new_a != new_b:
                    failed_entries.add(junction)
            turn_paths.append(LineString([a, junction, b]))
    audit.update(junction_turn_failures=len(turn_failures), failing_turns=turn_failures,
                 screened_dead_ends=len(overdue), dead_end_locations=[
                     dict(xy=tuple(graph.nodes[n]["pos"][:2]), distance_to_exit_m=distances.get(n))
                     for n in overdue
                 ],
                 failed_street_entries=sorted(failed_entries),
                 unrooted_components=unrooted,
                 road_polygon=unary_union([audit["road_polygon"], build_swept_path_polygon(turn_paths, vehicle)]))
    return audit


def smooth_and_audit_plan(
    selected_graph: nx.Graph,
    buildings_gdf,
    vehicle: VehicleProfile,
    civic_indices: set[int] | None = None,
    n_iters: int = 25,
    *,
    anchor_nodes=(),
    allowed_area=None,
    protected_barriers=None,
) -> dict:
    """
    Master post-solve pipeline:
      1. Extracts maximal continuous corridor polylines.
      2. Smooths each corridor via Collision-Aware Elastic Band.
      3. Audits Menger turning radius (R_k), off-tracking, swept-path, and dead ends.
      4. Recomputes exact true union 4-tier building impacts.
      5. Returns drivability scorecard + feedback_penalized_edges.
    """
    def across_anchors(lines):
        # A fixed point along a through corridor still has a turning radius.
        if not lines:
            return []
        merged = linemerge(MultiLineString(lines))
        return [merged] if isinstance(merged, LineString) else list(merged.geoms)

    raw_corridors = extract_corridor_polylines(selected_graph, anchor_nodes=anchor_nodes)
    raw_through_lines = across_anchors(raw_corridors)
    raw_pavement = build_swept_path_polygon(raw_through_lines, vehicle)
    buildings = list(buildings_gdf.geometry) if buildings_gdf is not None else []
    tree = STRtree(buildings)

    def violates_site_constraints(pavement):
        return not pavement.is_empty and (
            (allowed_area is not None and not allowed_area.covers(pavement))
            or (protected_barriers is not None and protected_barriers.intersects(pavement))
        )

    def increases_footprint_impact(pavement):
        additional_pavement = pavement.difference(raw_pavement)
        return any(
            additional_pavement.intersection(buildings[int(i)]).area > 1e-4
            for i in tree.query(additional_pavement, predicate="intersects")
        )

    smoothed_corridors = []
    n_reverted = 0
    n_refined = 0
    for line in raw_corridors:
        refined = smooth_corridor_elastic_band(
            corridor_line=line,
            buildings_gdf=buildings_gdf,
            road_width_m=vehicle.width_m,
            civic_indices=civic_indices,
            n_iters=n_iters,
        )
        if not refined.equals_exact(line, 0.0):
            pavement = build_swept_path_polygon([refined], vehicle)
            if violates_site_constraints(pavement) or increases_footprint_impact(pavement):
                refined = line
                n_reverted += 1
            else:
                n_refined += 1
        smoothed_corridors.append(refined)

    through_lines = raw_through_lines
    if n_refined:
        through_lines = across_anchors(smoothed_corridors)
        pavement = build_swept_path_polygon(through_lines, vehicle)
        if violates_site_constraints(pavement) or increases_footprint_impact(pavement):
            n_reverted += n_refined
            smoothed_corridors = raw_corridors
            through_lines = raw_through_lines

    audit_result = audit_corridor_drivability(
        smoothed_polylines=through_lines,
        selected_graph=selected_graph,
        buildings_gdf=buildings_gdf,
        vehicle=vehicle,
    )
    audit_result["raw_corridors"] = raw_corridors
    audit_result["smoothed_corridors"] = smoothed_corridors
    audit_result["n_reverted_corridors"] = n_reverted
    audit_result["corridor_screen_passed"] = (
        not violates_site_constraints(audit_result["road_polygon"])
        if allowed_area is not None or protected_barriers is not None
        else None
    )
    return audit_result
