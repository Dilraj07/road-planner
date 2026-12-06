"""Unified 6-metric evaluation scorecard for informal settlement reblocking.

Implements the six evaluation pillars across M0–M4:
  1. Optimization Rigor: MIP gap (%) and heuristic optimality gap (%).
  2. Pareto Quality: 2D dominated hypervolume with fixed shared bounds across
     models and marginal cost (extra road m per m^2 of destroyed area avoided).
  3. True Human Impact: post-smoothing swept-path union destroyed area (primary),
     pre-smoothing MILP flat-cap destroyed area (secondary), independent remaining
     building area, and 4-tier severity counts (alpha >= 0.50 or remaining < 12 m^2).
  4. Service Access: 30 m planned-network reach to nearest verified vehicular road
     (width >= 4.0 m) via graph shortest paths, plus separately labelled 45 m
     legacy Euclidean emergency reach.
  5. Physical Buildability: corridor tortuosity, turning-radius compliance (%),
     sharp turns (> 60 deg), and IFC dead-end violations via `geometry_audit`.
  6. Scalability: wall-clock solve time (s).
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Sequence

import geopandas as gpd
import networkx as nx
import numpy as np
import shapely
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

from exact_steiner import (
    MIN_HABITABLE_M2 as _ES_MIN_HABITABLE_M2,
    TAU_DEMO as _ES_TAU_DEMO,
    TAU_RETROFIT as _ES_TAU_RETROFIT,
    blocked_rights_of_way,
    damage_tier as _es_damage_tier,
)
from geometry_audit import (
    VEHICLE_PROFILES,
    VehicleProfile,
    audit_corridor_drivability,
    classify_impact_tier,
    make_flat_road_buffer,
    smooth_and_audit_plan,
)
from reblock_core import emergency_reach_share

TAU_DEMO: float = float(_ES_TAU_DEMO)                 # 0.50
TAU_DEMO_LEGACY: float = 0.45                         # explicit legacy reproduction only
TAU_RETROFIT: float = float(_ES_TAU_RETROFIT)         # 0.20
MIN_HABITABLE_M2: float = float(_ES_MIN_HABITABLE_M2) # 12.0
VEHICULAR_MIN_WIDTH_M: float = 4.0
DEFAULT_NETWORK_REACH_M: float = 30.0
LEGACY_EMERGENCY_REACH_M: float = 45.0
NETWORK_GRID_M: float = 0.001

TIER_ORDER: tuple[str, ...] = (
    "none",
    "facade_clip",
    "partial_retrofit",
    "severe_demolition",
)

TIER_COLORS: dict[str, str] = {
    "none": "#1B9E77",
    "facade_clip": "#FDB462",
    "partial_retrofit": "#E6550D",
    "severe_demolition": "#CB181D",
}

TIER_LABELS: dict[str, str] = {
    "none": "Untouched (0%)",
    "facade_clip": "Facade / Porch Clip (<20%)",
    "partial_retrofit": "Partial Retrofit (20–50%)",
    "severe_demolition": "Severe Demolition (≥50% or <12 m²)",
}

_FAILED_STATUSES = frozenset({
    "infeasible",
    "unbounded",
    "modelerror",
    "failed",
    "error",
})


@dataclass(frozen=True)
class HumanImpactSummary:
    """Building footprint impact summary with independent destroyed and remaining areas."""

    n_buildings: int
    total_building_area_m2: float
    destroyed_area_m2: float
    remaining_area_m2: float
    pre_smoothing_destroyed_area_m2: float | None
    pre_smoothing_remaining_area_m2: float | None
    n_touched: int
    n_severe: int
    tier_counts: dict[str, int]
    building_impacts: list[dict[str, Any]]
    impact_geometry_source: str
    tau_demo: float = TAU_DEMO


@dataclass(frozen=True)
class ServiceAccessSummary:
    """Network-based 30 m vehicular access and separate 45 m legacy Euclidean reach."""

    network_reach_m: float
    network_reach_share: float
    mean_network_dist_to_vehicular_m: float | None
    median_network_dist_to_vehicular_m: float | None
    max_network_dist_to_vehicular_m: float | None
    n_unreachable_buildings: int
    legacy_emergency_reach_m: float
    legacy_emergency_reach_45m_share: float
    access_basis: str = "footprint_proxy"
    n_buildings_without_entrance_evidence: int | None = None


@dataclass(frozen=True)
class DrivabilitySummary:
    """Physical buildability metrics from `geometry_audit`."""

    vehicle_profile: str
    tortuosity: float
    turn_compliance_pct: float
    total_bends: int
    sharp_turns_gt60: int
    dead_end_violations: int
    n_reverted_corridors: int = 0


@dataclass(frozen=True)
class ParetoSummary:
    """Pareto frontier quality summary under fixed shared bounds."""

    n_points: int
    n_nondominated: int
    hypervolume: float
    ref_point: tuple[float, float]
    ideal_point: tuple[float, float]
    marginal_cost_m_per_unit: float | None
    min_length_m: float | None
    min_loss: float | None


@dataclass(frozen=True)
class PlanScorecard:
    """Unified 6-metric scorecard for a single evaluated reblocking plan."""

    model_id: str
    status: str
    width_m: float
    pedestrian_width_m: float
    mip_gap_pct: float | None
    optimality_gap_pct: float | None
    length_m: float
    vehicular_length_m: float
    pedestrian_length_m: float
    human_impact: HumanImpactSummary
    service_access: ServiceAccessSummary
    drivability: DrivabilitySummary
    solve_time_s: float | None
    notes: str = ""
    corridor_screen_passed: bool | None = None

    def to_flat_dict(self) -> dict[str, Any]:
        """Serialize scorecard to a flat dictionary for CSV, JSON, and UI tables."""
        hi = self.human_impact
        sa = self.service_access
        dr = self.drivability
        return {
            "model_id": self.model_id,
            "status": self.status,
            "width_m": self.width_m,
            "pedestrian_width_m": self.pedestrian_width_m,
            "mip_gap_pct": self.mip_gap_pct,
            "optimality_gap_pct": self.optimality_gap_pct,
            "length_m": round(self.length_m, 3),
            "vehicular_length_m": round(self.vehicular_length_m, 3),
            "pedestrian_length_m": round(self.pedestrian_length_m, 3),
            "n_buildings": hi.n_buildings,
            "total_building_area_m2": round(hi.total_building_area_m2, 3),
            "destroyed_area_m2": round(hi.destroyed_area_m2, 3),
            "remaining_area_m2": round(hi.remaining_area_m2, 3),
            "pre_smoothing_destroyed_area_m2": (
                round(hi.pre_smoothing_destroyed_area_m2, 3)
                if hi.pre_smoothing_destroyed_area_m2 is not None
                else None
            ),
            "pre_smoothing_remaining_area_m2": (
                round(hi.pre_smoothing_remaining_area_m2, 3)
                if hi.pre_smoothing_remaining_area_m2 is not None
                else None
            ),
            "n_touched": hi.n_touched,
            "n_severe": hi.n_severe,
            "n_none": hi.tier_counts["none"],
            "n_facade_clip": hi.tier_counts["facade_clip"],
            "n_partial_retrofit": hi.tier_counts["partial_retrofit"],
            "n_severe_demolition": hi.tier_counts["severe_demolition"],
            "impact_geometry_source": hi.impact_geometry_source,
            "tau_demo": hi.tau_demo,
            "network_reach_m": sa.network_reach_m,
            "network_reach_30m_share": round(sa.network_reach_share, 4),
            "mean_network_dist_to_vehicular_m": (
                round(sa.mean_network_dist_to_vehicular_m, 3)
                if sa.mean_network_dist_to_vehicular_m is not None
                else None
            ),
            "median_network_dist_to_vehicular_m": (
                round(sa.median_network_dist_to_vehicular_m, 3)
                if sa.median_network_dist_to_vehicular_m is not None
                else None
            ),
            "max_network_dist_to_vehicular_m": (
                round(sa.max_network_dist_to_vehicular_m, 3)
                if sa.max_network_dist_to_vehicular_m is not None
                else None
            ),
            "n_unreachable_buildings": sa.n_unreachable_buildings,
            "access_basis": sa.access_basis,
            "n_buildings_without_entrance_evidence": sa.n_buildings_without_entrance_evidence,
            "corridor_screen_passed": self.corridor_screen_passed,
            "legacy_emergency_reach_45m_share": round(sa.legacy_emergency_reach_45m_share, 4),
            "vehicle_profile": dr.vehicle_profile,
            "tortuosity": dr.tortuosity,
            "turn_compliance_pct": dr.turn_compliance_pct,
            "total_bends": dr.total_bends,
            "sharp_turns_gt60": dr.sharp_turns_gt60,
            "dead_end_violations": dr.dead_end_violations,
            "n_reverted_corridors": dr.n_reverted_corridors,
            "solve_time_s": round(self.solve_time_s, 3) if self.solve_time_s is not None else None,
            "notes": self.notes,
        }


# ---------------------------------------------------------------------------
# F. Geometry & CRS Validation
# ---------------------------------------------------------------------------

def validate_metric_crs(
    gdf: gpd.GeoDataFrame | None,
    label: str = "buildings_gdf",
    allow_empty_without_crs: bool = True,
) -> None:
    """Ensure a GeoDataFrame uses a projected metric CRS (reject geographic or missing CRS)."""
    if gdf is None:
        return
    if len(gdf) == 0 and allow_empty_without_crs and gdf.crs is None:
        return
    if gdf.crs is None:
        raise ValueError(f"{label} must have a projected metric CRS (got crs=None).")
    if gdf.crs.is_geographic:
        raise ValueError(f"{label} must use a projected metric CRS, not geographic {gdf.crs}.")


def validate_matching_crs(*items: tuple[gpd.GeoDataFrame | None, str]) -> None:
    """Verify all non-empty GeoDataFrames share the same projected metric CRS."""
    ref_crs = None
    ref_label = None
    for gdf, label in items:
        if gdf is None or len(gdf) == 0:
            continue
        validate_metric_crs(gdf, label=label, allow_empty_without_crs=False)
        if ref_crs is None:
            ref_crs = gdf.crs
            ref_label = label
        elif gdf.crs != ref_crs:
            raise ValueError(
                f"CRS mismatch: {label} ({gdf.crs}) does not match {ref_label} ({ref_crs})."
            )


# ---------------------------------------------------------------------------
# 1. Optimization Rigor
# ---------------------------------------------------------------------------

def compute_mip_gap_pct(mip_gap: float | None, status: str | None = None) -> float | None:
    """Convert HiGHS fractional MIP gap to percentage; return None for invalid/failed solves."""
    if status is not None and status.strip().lower() in _FAILED_STATUSES:
        return None
    if mip_gap is None:
        return None
    val = float(mip_gap)
    if not math.isfinite(val) or val < 0.0:
        return None
    return round(val * 100.0, 4)


def compute_optimality_gap_pct(heuristic_value: float | None, exact_value: float | None) -> float | None:
    """Compute percentage optimality gap ``100 * (heur - exact) / exact`` safely.

    Returns ``None`` whenever inputs are missing, non-finite, negative, or ``exact_value <= 0``.
    Never fabricates ``0.0`` for an invalid comparison.
    """
    if heuristic_value is None or exact_value is None:
        return None
    h_val = float(heuristic_value)
    e_val = float(exact_value)
    if not (math.isfinite(h_val) and math.isfinite(e_val)):
        return None
    if h_val < 0.0 or e_val <= 0.0:
        return None
    return round(100.0 * (h_val - e_val) / e_val, 4)


# ---------------------------------------------------------------------------
# 2. Pareto Quality (Fixed Shared Bounds Across M1–M4)
# ---------------------------------------------------------------------------

def _clean_points(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    cleaned: list[tuple[float, float]] = []
    for pt in points:
        if pt is None or len(pt) < 2:
            continue
        x, y = float(pt[0]), float(pt[1])
        if math.isfinite(x) and math.isfinite(y):
            cleaned.append((x, y))
    return cleaned


def extract_nondominated_front(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Return deduplicated, Pareto-nondominated points sorted by ascending length (x)."""
    cleaned = sorted(set(_clean_points(points)), key=lambda p: (p[0], p[1]))
    front: list[tuple[float, float]] = []
    best_y = float("inf")
    for x, y in cleaned:
        if front and math.isclose(x, front[-1][0], abs_tol=1e-9):
            continue
        if y < best_y - 1e-12:
            front.append((x, y))
            best_y = y
    return front


def common_pareto_bounds(
    fronts: Sequence[Sequence[tuple[float, float]]],
    pad_frac: float = 0.05,
    ideal_origin: bool = True,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Compute one fixed ``(ideal_point, ref_point)`` shared across all compared models."""
    all_pts = [pt for f in fronts for pt in _clean_points(f)]
    if not all_pts:
        return (0.0, 0.0), (1.0, 1.0)
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    ix = 0.0 if ideal_origin else min(xs)
    iy = 0.0 if ideal_origin else min(ys)
    max_x = max(xs)
    max_y = max(ys)
    span_x = max(max_x - ix, 1e-6)
    span_y = max(max_y - iy, 1e-6)
    rx = max_x + max(pad_frac * span_x, 1e-6)
    ry = max_y + max(pad_frac * span_y, 1e-6)
    return (ix, iy), (rx, ry)


def compute_pareto_hypervolume(
    points: Sequence[tuple[float, float]],
    ref_point: tuple[float, float],
    ideal_point: tuple[float, float] = (0.0, 0.0),
    normalize: bool = True,
) -> float:
    """Compute exact 2D dominated hypervolume under fixed ``ref_point`` and ``ideal_point``.

    Points must be minimized on both axes ``(length_m, destroyed_area_m2)``.
    Using fixed bounds across models avoids per-model normalization bias.
    """
    rx, ry = float(ref_point[0]), float(ref_point[1])
    ix, iy = float(ideal_point[0]), float(ideal_point[1])
    if not (math.isfinite(rx) and math.isfinite(ry) and math.isfinite(ix) and math.isfinite(iy)):
        raise ValueError("ref_point and ideal_point must be finite.")
    if rx <= ix or ry <= iy:
        raise ValueError("ref_point must strictly exceed ideal_point on both axes.")

    front = extract_nondominated_front(points)
    bounded = [(x, y) for x, y in front if x < rx and y < ry]
    if not bounded:
        return 0.0

    scale_x = (rx - ix) if normalize else 1.0
    scale_y = (ry - iy) if normalize else 1.0
    ref_nx = (rx - ix) / scale_x
    ref_ny = (ry - iy) / scale_y

    hv = 0.0
    prev_y = ref_ny
    for x, y in bounded:
        nx_val = max(0.0, (x - ix) / scale_x)
        ny_val = max(0.0, (y - iy) / scale_y)
        if ny_val < prev_y:
            hv += (ref_nx - nx_val) * (prev_y - ny_val)
            prev_y = ny_val
    return float(max(0.0, hv))


def compute_marginal_cost(points: Sequence[tuple[float, float]]) -> float | None:
    """Compute extra road length (m) per unit of destroyed area avoided (m^2).

    Evaluated between the shortest-length endpoint and lowest-destroyed-area
    endpoint of the non-dominated front. Returns ``None`` if fewer than 2 distinct
    tradeoff points exist or avoided area is zero.
    """
    front = extract_nondominated_front(points)
    if len(front) < 2:
        return None
    p_short = front[0]
    p_avoid = front[-1]
    delta_l = p_avoid[0] - p_short[0]
    delta_d = p_short[1] - p_avoid[1]
    if delta_d <= 1e-9:
        return None
    return float(delta_l / delta_d)


def compute_pareto_summary(
    points: Sequence[tuple[float, float]],
    ref_point: tuple[float, float],
    ideal_point: tuple[float, float] = (0.0, 0.0),
    normalize: bool = True,
) -> ParetoSummary:
    """Summarize a 2D (length_m, destroyed_area_m2) front under fixed bounds."""
    cleaned = _clean_points(points)
    front = extract_nondominated_front(cleaned)
    hv = compute_pareto_hypervolume(front, ref_point=ref_point, ideal_point=ideal_point, normalize=normalize)
    mc = compute_marginal_cost(front)
    return ParetoSummary(
        n_points=len(cleaned),
        n_nondominated=len(front),
        hypervolume=round(hv, 6),
        ref_point=(float(ref_point[0]), float(ref_point[1])),
        ideal_point=(float(ideal_point[0]), float(ideal_point[1])),
        marginal_cost_m_per_unit=round(mc, 4) if mc is not None else None,
        min_length_m=round(min(p[0] for p in front), 3) if front else None,
        min_loss=round(min(p[1] for p in front), 3) if front else None,
    )


# ---------------------------------------------------------------------------
# 3. True Human Impact
# ---------------------------------------------------------------------------

def classify_building_tier(
    overlap_frac: float,
    remaining_area_m2: float,
    *,
    tau_demo: float = TAU_DEMO,
    min_habitable_m2: float = MIN_HABITABLE_M2,
) -> str:
    """Classify a building into the 4-tier severity standard.

    Uses ``geometry_audit.classify_impact_tier`` for the adopted 50% threshold
    and ``exact_steiner.damage_tier`` when an explicit legacy threshold (e.g. 0.45)
    is requested.
    """
    if math.isclose(tau_demo, TAU_DEMO, abs_tol=1e-9):
        return classify_impact_tier(overlap_frac, remaining_area_m2, min_habitable_m2=min_habitable_m2)
    area = remaining_area_m2 / max(1.0 - overlap_frac, 1e-9) if overlap_frac < 1.0 else remaining_area_m2
    tier = _es_damage_tier(
        overlap_frac,
        max(area, 1e-9),
        tau_demo=tau_demo,
        tau_retrofit=TAU_RETROFIT,
        min_habitable_m2=min_habitable_m2,
    )
    return "none" if tier is None else tier


def _union_polygon_impact(
    union_poly: Polygon | MultiPolygon,
    buildings_gdf: gpd.GeoDataFrame,
    *,
    tau_demo: float,
    min_habitable_m2: float,
) -> tuple[float, float, float, dict[str, int], list[dict[str, Any]]]:
    bldg_geoms = list(buildings_gdf.geometry) if buildings_gdf is not None and not buildings_gdf.empty else []
    tier_counts = {k: 0 for k in TIER_ORDER}
    impacts: list[dict[str, Any]] = []
    total_area = 0.0
    total_destroyed = 0.0
    total_remaining = 0.0

    has_road = union_poly is not None and not union_poly.is_empty
    tree = STRtree(bldg_geoms) if (bldg_geoms and has_road) else None
    cand_set = {int(i) for i in tree.query(union_poly, predicate="intersects")} if tree is not None else set()

    for idx, geom in enumerate(bldg_geoms):
        if geom is None or geom.is_empty:
            continue
        area = float(geom.area)
        total_area += area
        if idx in cand_set:
            inter = union_poly.intersection(geom)
            inter_area = min(area, float(inter.area)) if not inter.is_empty else 0.0
        else:
            inter_area = 0.0

        rem_area = max(0.0, area - inter_area)
        frac = min(1.0, inter_area / max(area, 1e-9)) if area > 0 else 0.0
        tier = classify_building_tier(
            frac,
            rem_area,
            tau_demo=tau_demo,
            min_habitable_m2=min_habitable_m2,
        )
        tier_counts[tier] += 1
        total_destroyed += inter_area
        total_remaining += rem_area
        impacts.append({
            "bldg_idx": idx,
            "area_m2": round(area, 3),
            "overlap_m2": round(inter_area, 3),
            "overlap_frac": round(frac, 4),
            "remaining_m2": round(rem_area, 3),
            "tier": tier,
            "color_hex": TIER_COLORS[tier],
            "is_severe": tier == "severe_demolition",
        })

    return total_area, total_destroyed, total_remaining, tier_counts, impacts


def evaluate_polygon_human_impact(
    road_polygon: Polygon | MultiPolygon | None,
    buildings_gdf: gpd.GeoDataFrame,
    *,
    tau_demo: float = TAU_DEMO,
    min_habitable_m2: float = MIN_HABITABLE_M2,
    impact_geometry_source: str = "post_smoothing_swept_path",
    pre_smoothing_buffers: Sequence[Polygon | MultiPolygon] | None = None,
) -> HumanImpactSummary:
    """Evaluate 4-tier building impacts against the exact union of road polygons."""
    validate_metric_crs(buildings_gdf, label="buildings_gdf")

    union_poly = road_polygon if road_polygon is not None else Polygon()
    total_area, destroyed_m2, remaining_m2, tier_counts, impacts = _union_polygon_impact(
        union_poly,
        buildings_gdf,
        tau_demo=tau_demo,
        min_habitable_m2=min_habitable_m2,
    )

    pre_destroyed: float | None = None
    pre_remaining: float | None = None
    if pre_smoothing_buffers is not None:
        valid_bufs = [b for b in pre_smoothing_buffers if b is not None and not b.is_empty]
        pre_union = unary_union(valid_bufs) if valid_bufs else Polygon()
        _, pre_destroyed, pre_remaining, _, _ = _union_polygon_impact(
            pre_union,
            buildings_gdf,
            tau_demo=tau_demo,
            min_habitable_m2=min_habitable_m2,
        )

    n_touched = len(impacts) - tier_counts["none"]
    return HumanImpactSummary(
        n_buildings=len(impacts),
        total_building_area_m2=total_area,
        destroyed_area_m2=destroyed_m2,
        remaining_area_m2=remaining_m2,
        pre_smoothing_destroyed_area_m2=pre_destroyed,
        pre_smoothing_remaining_area_m2=pre_remaining,
        n_touched=n_touched,
        n_severe=tier_counts["severe_demolition"],
        tier_counts=tier_counts,
        building_impacts=impacts,
        impact_geometry_source=impact_geometry_source,
        tau_demo=tau_demo,
    )


# ---------------------------------------------------------------------------
# 4. Service Access (30 m Planned-Network Reach + 45 m Legacy Reach)
# ---------------------------------------------------------------------------

def _valid_lines(lines):
    return [line for line in lines if line is not None and not line.is_empty and line.length > 0]


def _noded_access_graph(existing, proposed_vehicular, walking):
    """Node the supplied at-grade network once and preserve segment modes."""
    if not existing:
        return nx.Graph(), set()
    # A shared millimetre grid keeps computed street contacts connected despite
    # projection/interpolation roundoff. Require actual noded junctions.
    grid_m = NETWORK_GRID_M
    streets = STRtree(existing)
    vehicle_lines = STRtree(existing + proposed_vehicular)
    noded = shapely.get_parts(shapely.union_all(existing + proposed_vehicular + walking, grid_size=grid_m))
    pedestrian, vehicular = nx.Graph(), nx.Graph()
    public_nodes = set()
    for line in noded:
        if line.geom_type != "LineString":
            continue
        coords = [xy[:2] for xy in line.coords]
        for u, v in zip(coords, coords[1:]):
            length = math.dist(u, v)
            if length == 0:
                continue
            midpoint = Point((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)
            pedestrian.add_edge(u, v, weight=length)
            # Union nodes shared junctions but does not preserve source labels.
            # A midpoint of the noded segment identifies its source within the precision grid.
            if len(vehicle_lines.query(midpoint, predicate="dwithin", distance=grid_m)):
                vehicular.add_edge(u, v)
                if len(streets.query(midpoint, predicate="dwithin", distance=grid_m)):
                    public_nodes.update((u, v))
    rooted_edges = {
        frozenset((u, v))
        for nodes in nx.connected_components(vehicular) if nodes & public_nodes
        for u, v in vehicular.subgraph(nodes).edges
    }
    return pedestrian, rooted_edges


def _surveyed_entrances(footprints, approaches, barriers, match_m):
    """Associate each supplied path with one footprint and keep unblocked door nodes."""
    if not math.isfinite(match_m) or match_m < 0:
        raise ValueError("entrance_match_m must be finite and nonnegative")
    roofs = np.asarray(footprints, dtype=object)
    building_tree = STRtree(roofs)
    boundary_tree = STRtree(shapely.boundary(roofs))
    observed, entry_nodes, clear_paths = set(), {}, []
    for path in approaches:
        if path is None or path.is_empty:
            continue
        if path.geom_type != "LineString" or not path.is_valid or path.length == 0:
            raise ValueError("entrance approaches must be nonempty LineStrings from door to network")
        door = Point(path.coords[0][:2])
        matched = boundary_tree.query(door, predicate="dwithin", distance=match_m)
        if len(matched) != 1:
            continue
        building = int(matched[0])
        observed.add(building)
        hit = building_tree.query(path)
        if (barriers is not None and path.intersects(barriers)) or np.any(
            shapely.relate_pattern(path, roofs[hit], "T********")
        ):
            continue
        node = tuple(shapely.set_precision(door, NETWORK_GRID_M).coords[0])
        entry_nodes.setdefault(building, []).append(node)
        clear_paths.append(path)
    return clear_paths, entry_nodes, observed


def compute_network_access_metrics(
    buildings_gdf: gpd.GeoDataFrame,
    existing_vehicular_lines: Sequence[LineString] = (),
    planned_vehicular_lines: Sequence[LineString] = (),
    planned_pedestrian_lines: Sequence[LineString] = (),
    *,
    vehicular_width_m: float = 4.0,
    reach_m: float = DEFAULT_NETWORK_REACH_M,
    legacy_reach_m: float = LEGACY_EMERGENCY_REACH_M,
    legacy_roads_for_45m: Sequence | None = None,
    entrance_approaches: Sequence[LineString] | None = None,
    protected_barriers=None,
    entrance_match_m: float = 0.25,
) -> ServiceAccessSummary:
    """Measure walking distance to a vehicle road connected to an existing vehicle street.

    Inputs describe at-grade junctions. If supplied, entrance approaches are
    mapped walking lines whose first coordinate identifies a unique footprint
    boundary. Missing or ambiguous evidence stays unknown and receives no
    reach credit. Observed approaches blocked by roofs or barriers remain
    unserved. Without the entrance layer, report a nearest-footprint proxy.
    """
    validate_metric_crs(buildings_gdf, label="buildings_gdf")

    bldg_geoms = [
        g for g in (buildings_gdf.geometry if buildings_gdf is not None else [])
        if g is not None and not g.is_empty
    ]
    n_bldgs = len(bldg_geoms)

    existing = _valid_lines(existing_vehicular_lines)
    walking = _valid_lines(planned_pedestrian_lines)
    proposed = _valid_lines(planned_vehicular_lines)
    observed: set[int] = set()
    entrance_nodes = {}
    access_basis = "footprint_proxy"
    n_unknown = None
    if entrance_approaches is not None:
        paths, entrance_nodes, observed = _surveyed_entrances(bldg_geoms, entrance_approaches,
                                                             protected_barriers, entrance_match_m)
        walking.extend(paths)
        access_basis = "entrance_approaches"
        n_unknown = n_bldgs - len(observed)
    if vehicular_width_m >= VEHICULAR_MIN_WIDTH_M:
        G, rooted_edges = _noded_access_graph(existing, proposed, walking)
    else:
        G, rooted_edges = _noded_access_graph(existing, [], walking + proposed)

    edge_pairs = list(G.edges())
    edge_geoms = [LineString([u, v]) for u, v in edge_pairs]
    road_edges = [frozenset(edge) in rooted_edges for edge in edge_pairs]
    legacy_roads = (legacy_roads_for_45m if legacy_roads_for_45m is not None
                    else [line for line, is_rooted in zip(edge_geoms, road_edges) if is_rooted])
    legacy_45m = (
        emergency_reach_share(gpd.GeoDataFrame(geometry=bldg_geoms, crs=buildings_gdf.crs),
                              legacy_roads, reach_m=legacy_reach_m)
        if n_bldgs > 0
        else 1.0
    )

    if n_bldgs == 0:
        return ServiceAccessSummary(
            network_reach_m=reach_m,
            network_reach_share=1.0,
            mean_network_dist_to_vehicular_m=0.0,
            median_network_dist_to_vehicular_m=0.0,
            max_network_dist_to_vehicular_m=0.0,
            n_unreachable_buildings=0,
            legacy_emergency_reach_m=legacy_reach_m,
            legacy_emergency_reach_45m_share=legacy_45m,
            access_basis=access_basis,
            n_buildings_without_entrance_evidence=n_unknown,
        )

    if not rooted_edges:
        return ServiceAccessSummary(
            network_reach_m=reach_m,
            network_reach_share=0.0,
            mean_network_dist_to_vehicular_m=None,
            median_network_dist_to_vehicular_m=None,
            max_network_dist_to_vehicular_m=None,
            n_unreachable_buildings=n_bldgs - (n_unknown or 0),
            legacy_emergency_reach_m=legacy_reach_m,
            legacy_emergency_reach_45m_share=legacy_45m,
            access_basis=access_basis,
            n_buildings_without_entrance_evidence=n_unknown,
        )

    vehicle_nodes = set().union(*rooted_edges)
    net_dists = nx.multi_source_dijkstra_path_length(G, vehicle_nodes, weight="weight")
    reachable_dists = []
    if entrance_approaches is not None:
        reachable_dists = [min(net_dists[node] for node in nodes if node in net_dists)
                           for nodes in entrance_nodes.values() if any(node in net_dists for node in nodes)]
    else:
        edge_tree = STRtree(edge_geoms)
        for geom in bldg_geoms:
            nearest_edge_idx = int(edge_tree.nearest(geom))
            u, v = edge_pairs[nearest_edge_idx]
            seg = edge_geoms[nearest_edge_idx]
            p_bldg, p_net = nearest_points(geom, seg)
            along = seg.project(p_net)
            route = 0.0 if road_edges[nearest_edge_idx] else min(
                along + net_dists.get(u, math.inf),
                seg.length - along + net_dists.get(v, math.inf),
            )
            if math.isfinite(route):
                reachable_dists.append(p_bldg.distance(p_net) + route)

    reach_share = sum(d <= reach_m for d in reachable_dists) / n_bldgs
    return ServiceAccessSummary(
        network_reach_m=reach_m,
        network_reach_share=reach_share,
        mean_network_dist_to_vehicular_m=float(np.mean(reachable_dists)) if reachable_dists else None,
        median_network_dist_to_vehicular_m=float(np.median(reachable_dists)) if reachable_dists else None,
        max_network_dist_to_vehicular_m=float(np.max(reachable_dists)) if reachable_dists else None,
        n_unreachable_buildings=n_bldgs - len(reachable_dists) - (n_unknown or 0),
        legacy_emergency_reach_m=legacy_reach_m,
        legacy_emergency_reach_45m_share=legacy_45m,
        access_basis=access_basis,
        n_buildings_without_entrance_evidence=n_unknown,
    )


# ---------------------------------------------------------------------------
# 5–6. Unified Plan Scorecard
# ---------------------------------------------------------------------------

def _resolve_vehicle(vehicle: VehicleProfile | None, width_m: float) -> VehicleProfile:
    if vehicle is not None:
        return vehicle
    for prof in VEHICLE_PROFILES.values():
        if math.isclose(prof.width_m, width_m, abs_tol=0.05):
            return prof
    return VehicleProfile(
        name=f"Custom ({width_m:.1f}m)",
        width_m=width_m,
        wheelbase_m=3.6 if width_m >= 4.0 else 2.4,
        min_turning_radius_m=5.5 if width_m >= 4.0 else 4.0,
        max_dead_end_m=45.0,
    )


def score_plan(
    model_id: str,
    buildings_gdf: gpd.GeoDataFrame,
    *,
    vehicular_graph: nx.Graph | None = None,
    vehicular_lines: Sequence[LineString] = (),
    pedestrian_lines: Sequence[LineString] = (),
    existing_vehicular_lines: Sequence[LineString] = (),
    legacy_roads_for_45m: Sequence | None = None,
    vehicle: VehicleProfile | None = None,
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
    smooth_corridors: bool = True,
    pre_smoothing_buffers: Sequence[Polygon | MultiPolygon] | None = None,
    status: str = "Optimal",
    mip_gap: float | None = None,
    optimality_gap_pct: float | None = None,
    solve_time_s: float | None = None,
    reach_m: float = DEFAULT_NETWORK_REACH_M,
    legacy_reach_m: float = LEGACY_EMERGENCY_REACH_M,
    tau_demo: float = TAU_DEMO,
    civic_indices: set[int] | None = None,
    notes: str = "",
    entrance_approaches: Sequence[LineString] | None = None,
    allowed_area=None,
    protected_barriers=None,
) -> PlanScorecard:
    """Compute the complete 6-metric scorecard for a single reblocking plan."""
    validate_metric_crs(buildings_gdf, label="buildings_gdf")
    prof = _resolve_vehicle(vehicle, vehicular_width_m)
    ped_lines = _valid_lines(pedestrian_lines)

    if vehicular_graph is not None and vehicular_graph.number_of_edges() > 0:
        if smooth_corridors:
            connections = STRtree(_valid_lines(existing_vehicular_lines) + ped_lines)
            anchor_nodes = {
                node for node, degree in vehicular_graph.degree() if degree == 2
                and connections.query(
                    Point(vehicular_graph.nodes[node]["pos"]), predicate="dwithin", distance=1e-5,
                ).size
            }
            audit = smooth_and_audit_plan(
                selected_graph=vehicular_graph,
                buildings_gdf=buildings_gdf,
                vehicle=prof,
                civic_indices=civic_indices,
                anchor_nodes=anchor_nodes,
                allowed_area=allowed_area,
                protected_barriers=protected_barriers,
            )
            eval_veh_lines = list(audit.get("smoothed_corridors", []))
        else:
            eval_veh_lines = list(vehicular_lines) or [
                d.get("geometry") for _, _, d in vehicular_graph.edges(data=True) if d.get("geometry") is not None
            ]
            audit = audit_corridor_drivability(
                smoothed_polylines=eval_veh_lines,
                selected_graph=vehicular_graph,
                buildings_gdf=buildings_gdf,
                vehicle=prof,
            )
    else:
        eval_veh_lines = [ln for ln in vehicular_lines if ln is not None and not ln.is_empty]
        empty_graph = nx.Graph()
        audit = audit_corridor_drivability(
            smoothed_polylines=eval_veh_lines,
            selected_graph=empty_graph,
            buildings_gdf=buildings_gdf,
            vehicle=prof,
        )

    # Combined carriageway polygon: post-smoothing swept-path vehicular union + pedestrian spur flat buffers
    veh_poly = audit.get("road_polygon", Polygon())
    ped_bufs = [make_flat_road_buffer(ln, pedestrian_width_m, offset_mode="center") for ln in ped_lines]
    poly_parts = [p for p in ([veh_poly] + ped_bufs) if p is not None and not p.is_empty]
    combined_poly = unary_union(poly_parts) if poly_parts else Polygon()
    screen_passed = None
    if allowed_area is not None or protected_barriers is not None:
        screen_passed = not blocked_rights_of_way(poly_parts, allowed_area, protected_barriers).any().item()

    impact_source = "post_smoothing_swept_path" if smooth_corridors else "unsmoothed_swept_path"
    human_impact = evaluate_polygon_human_impact(
        combined_poly,
        buildings_gdf,
        tau_demo=tau_demo,
        impact_geometry_source=impact_source,
        pre_smoothing_buffers=pre_smoothing_buffers,
    )

    service_access = compute_network_access_metrics(
        buildings_gdf,
        existing_vehicular_lines=existing_vehicular_lines,
        planned_vehicular_lines=eval_veh_lines,
        planned_pedestrian_lines=ped_lines,
        vehicular_width_m=prof.width_m,
        reach_m=reach_m,
        legacy_reach_m=legacy_reach_m,
        legacy_roads_for_45m=legacy_roads_for_45m,
        entrance_approaches=entrance_approaches,
        protected_barriers=protected_barriers,
    )

    drivability = DrivabilitySummary(
        vehicle_profile=prof.name,
        tortuosity=float(audit.get("tortuosity", 1.0)),
        turn_compliance_pct=float(audit.get("turn_compliance_pct", 100.0)),
        total_bends=int(audit.get("total_bends", 0)),
        sharp_turns_gt60=int(audit.get("sharp_turns_gt60", 0)),
        dead_end_violations=int(audit.get("dead_end_violations", 0)),
        n_reverted_corridors=int(audit.get("n_reverted_corridors", 0)),
    )

    veh_len = float(sum(ln.length for ln in eval_veh_lines))
    ped_len = float(sum(ln.length for ln in ped_lines))

    return PlanScorecard(
        model_id=model_id,
        status=status,
        width_m=prof.width_m,
        pedestrian_width_m=pedestrian_width_m,
        mip_gap_pct=compute_mip_gap_pct(mip_gap, status=status),
        optimality_gap_pct=optimality_gap_pct,
        length_m=veh_len + ped_len,
        vehicular_length_m=veh_len,
        pedestrian_length_m=ped_len,
        human_impact=human_impact,
        service_access=service_access,
        drivability=drivability,
        solve_time_s=solve_time_s,
        notes=notes,
        corridor_screen_passed=screen_passed,
    )
