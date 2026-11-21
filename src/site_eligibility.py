"""
Site Eligibility Gate for Informal Settlement Reblocking.

This module implements the 4-Rule Site Eligibility Gate to filter candidate
settlement blocks prior to automated reblocking optimization:
  - Rule 1: Existing Paved Access (Internal lane density > 80 m/ha OR > 70% buildings within 15 m)
  - Rule 2: Genuine Landlocked Deficit (N >= 20, k_max >= 3, share(k > 1) >= 30%)
  - Rule 3: Footprint Quality / Anti-Blob (median area <= 120 m2, giant share <= 15%)
  - Rule 4: Informal Morphology Check (built_ratio >= 0.20, not formal low-entropy grid with wide gaps)
"""
from __future__ import annotations

import warnings
import numpy as np
import geopandas as gpd
import shapely
from shapely.geometry import Polygon, MultiPolygon


def get_dominant_orientation(geom) -> float:
    """
    Extract dominant orientation angle theta in [0, 90) degrees
    from a polygon's minimum rotated bounding box.
    """
    if geom is None or geom.is_empty:
        return 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        mrr = shapely.minimum_rotated_rectangle(geom)
    if mrr.is_empty or not hasattr(mrr, "exterior") or mrr.exterior is None:
        return 0.0
    coords = list(mrr.exterior.coords)
    if len(coords) < 4:
        return 0.0
    x0, y0 = coords[0]
    x1, y1 = coords[1]
    x2, y2 = coords[2]
    dx1, dy1 = x1 - x0, y1 - y0
    dx2, dy2 = x2 - x1, y2 - y1
    L1 = float(np.hypot(dx1, dy1))
    L2 = float(np.hypot(dx2, dy2))
    if L1 >= L2:
        ang = float(np.degrees(np.arctan2(dy1, dx1)))
    else:
        ang = float(np.degrees(np.arctan2(dy2, dx2)))
    theta = ang % 90.0
    if theta < 0.0:
        theta += 90.0
    if theta >= 90.0:
        theta = 89.999
    return theta


def compute_orientation_entropy(geometries) -> float:
    """
    Orientation Shannon Entropy H_theta:
    dominant orientation angles binned into 18 bins of 5 degrees in [0, 90).
    H_theta = - sum_{b=1}^{18} p_b * ln(p_b) for p_b > 0.
    Formal planned grids: H_theta < 1.0 (or < 1.2).
    Organic informal settlements: H_theta >= 1.3.
    """
    geoms = [g for g in geometries if g is not None and not g.is_empty]
    if not geoms:
        return 0.0
    angles = [get_dominant_orientation(g) for g in geoms]
    bin_edges = np.linspace(0.0, 90.0, 19)
    counts, _ = np.histogram(angles, bins=bin_edges)
    total = len(angles)
    if total == 0:
        return 0.0
    probs = counts / total
    entropy = -sum(float(p * np.log(p)) for p in probs if p > 0.0)
    return float(max(0.0, entropy))


def compute_mean_gap(geometries) -> float:
    """
    Mean nearest-neighbor gap (clearance distance) between buildings in metres.
    Uses STRtree query_nearest with exclusive=True and all_matches=False.
    """
    geoms = [g for g in geometries if g is not None and not g.is_empty]
    if len(geoms) <= 1:
        return 0.0
    tree = shapely.STRtree(geoms)
    try:
        _, dists = tree.query_nearest(geoms, exclusive=True, return_distance=True, all_matches=False)
        if len(dists) == 0:
            return 0.0
        return float(np.mean(dists))
    except Exception:
        dists = []
        for i, g in enumerate(geoms):
            min_d = min(shapely.distance(g, geoms[j]) for j in range(len(geoms)) if j != i)
            dists.append(min_d)
        return float(np.mean(dists)) if dists else 0.0


def evaluate_block_eligibility(
    block_poly: shapely.geometry.Polygon | shapely.geometry.MultiPolygon,
    buildings_gdf: gpd.GeoDataFrame | None,
    internal_lanes_gdf: gpd.GeoDataFrame | None = None,
    k_depths: dict | list | np.ndarray | None = None
) -> dict:
    """
    Evaluates a candidate settlement block against the 4-Rule Site Eligibility Gate.

    Parameters:
      block_poly: Polygon representing the block boundary (projected metric CRS).
      buildings_gdf: GeoDataFrame of building footprints in the block.
      internal_lanes_gdf: Optional GeoDataFrame of internal street/lane lines.
      k_depths: Optional mapping of building index/id to topological depth k.

    Returns:
      {
        'eligible': bool,
        'reason': 'PASS' | 'RULE1_ALREADY_SERVICED' | 'RULE2_LOW_DEPTH' | 
                  'RULE3_MERGED_FOOTPRINTS' | 'RULE4_VACANT_OR_FORMAL',
        'metrics': {
            'n_bldgs': int,
            'k_max': int,
            'inaccessible_share': float,
            'median_area_m2': float,
            'giant_blob_share': float,
            'internal_lane_m_per_ha': float,
            'built_ratio': float,
            'orientation_entropy': float
        }
      }
    """
    if block_poly is None or block_poly.is_empty:
        return {
            'eligible': False,
            'reason': 'RULE2_LOW_DEPTH',
            'metrics': {
                'n_bldgs': 0, 'k_max': 0, 'inaccessible_share': 0.0,
                'median_area_m2': 0.0, 'giant_blob_share': 0.0,
                'internal_lane_m_per_ha': 0.0, 'built_ratio': 0.0,
                'orientation_entropy': 0.0
            }
        }

    block_area_m2 = float(block_poly.area)
    block_area_ha = block_area_m2 / 10000.0

    bldgs = buildings_gdf if buildings_gdf is not None else gpd.GeoDataFrame()
    valid_bldgs = [g for g in bldgs.geometry if g is not None and not g.is_empty] if len(bldgs) > 0 else []
    n_bldgs = len(valid_bldgs)

    # Building areas & geometric morphology
    if n_bldgs > 0:
        areas = np.array([float(g.area) for g in valid_bldgs], dtype=float)
        median_area_m2 = float(np.median(areas))
        giant_blob_share = float(np.mean(areas > 250.0))
        built_ratio = float(np.sum(areas) / block_area_m2) if block_area_m2 > 0 else 0.0
        orientation_entropy = compute_orientation_entropy(valid_bldgs)
        mean_gap = compute_mean_gap(valid_bldgs)
    else:
        median_area_m2 = 0.0
        giant_blob_share = 0.0
        built_ratio = 0.0
        orientation_entropy = 0.0
        mean_gap = 0.0

    # Rule 1: Internal lanes (> 5m from perimeter) and proximity
    internal_lane_length_m = 0.0
    serviced_share = 0.0

    if internal_lanes_gdf is not None and len(internal_lanes_gdf) > 0:
        valid_lanes = [g for g in internal_lanes_gdf.geometry if g is not None and not g.is_empty]
        if valid_lanes:
            interior_zone = block_poly.buffer(-5.0)
            if not interior_zone.is_empty:
                inter_parts = [shapely.intersection(g, interior_zone) for g in valid_lanes]
                internal_lane_length_m = float(sum(shapely.length(p) for p in inter_parts if not p.is_empty))

            lanes_union = shapely.unary_union(valid_lanes)
            if not lanes_union.is_empty and n_bldgs > 0:
                dists = [float(shapely.distance(b, lanes_union)) for b in valid_bldgs]
                serviced_share = float(np.mean([d <= 15.0 for d in dists]))

    internal_lane_m_per_ha = float(internal_lane_length_m / block_area_ha) if block_area_ha > 0 else 0.0

    # Topological depth k metrics
    if k_depths is not None:
        if isinstance(k_depths, dict):
            k_vals = [v for v in k_depths.values() if np.isfinite(v)]
        else:
            k_vals = [v for v in k_depths if np.isfinite(v)]
        if k_vals:
            k_max = int(max(k_vals))
            inaccessible_share = float(sum(1 for v in k_vals if v > 1) / len(k_vals))
        else:
            k_max = 0
            inaccessible_share = 0.0
    else:
        k_max = 0
        inaccessible_share = 0.0

    metrics = {
        'n_bldgs': int(n_bldgs),
        'k_max': int(k_max),
        'inaccessible_share': round(float(inaccessible_share), 4),
        'median_area_m2': round(float(median_area_m2), 2),
        'giant_blob_share': round(float(giant_blob_share), 4),
        'internal_lane_m_per_ha': round(float(internal_lane_m_per_ha), 2),
        'built_ratio': round(float(built_ratio), 4),
        'orientation_entropy': round(float(orientation_entropy), 4),
    }

    # Rule 1: Existing Paved Access
    if internal_lane_m_per_ha > 80.0 or serviced_share > 0.70:
        return {'eligible': False, 'reason': 'RULE1_ALREADY_SERVICED', 'metrics': metrics}

    # Rule 2: Genuine Landlocked Deficit
    if n_bldgs < 20 or k_max < 3 or inaccessible_share < 0.30:
        return {'eligible': False, 'reason': 'RULE2_LOW_DEPTH', 'metrics': metrics}

    # Rule 3: Footprint Quality (Anti-Blob)
    if median_area_m2 > 120.0 or giant_blob_share > 0.15:
        return {'eligible': False, 'reason': 'RULE3_MERGED_FOOTPRINTS', 'metrics': metrics}

    # Rule 4: Informal Morphology Check
    if built_ratio < 0.20 or (orientation_entropy < 1.2 and mean_gap > 4.0):
        return {'eligible': False, 'reason': 'RULE4_VACANT_OR_FORMAL', 'metrics': metrics}

    return {'eligible': True, 'reason': 'PASS', 'metrics': metrics}

