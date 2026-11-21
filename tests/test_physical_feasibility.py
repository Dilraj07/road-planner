"""
Unit tests for the 4-Rule Site Eligibility Gate and physical feasibility checks.
Verifies Rule 1 (Already Serviced), Rule 2 (Low Depth), Rule 3 (Merged Blobs),
Rule 4 (Vacant or Formal), and the orientation Shannon entropy metric.
"""
from __future__ import annotations

import sys
import pathlib
import pytest
import numpy as np
import geopandas as gpd
import shapely
from shapely.geometry import Polygon, LineString, box

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from site_eligibility import (
    evaluate_block_eligibility,
    compute_orientation_entropy,
    compute_mean_gap,
    get_dominant_orientation,
)


def test_eligibility_gate_rejects_already_planned_block():
    """A block bisected by formal internal streets must be rejected by Rule 1."""
    block = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])  # 1 hectare
    # 25 small houses
    bldgs = gpd.GeoDataFrame(
        geometry=[Polygon([(x, y), (x + 6, y), (x + 6, y + 6), (x, y + 6)])
                  for x in range(10, 85, 15) for y in range(10, 85, 15)]
    )
    # Two 90m internal paved streets -> 180 m/ha (> 80 m/ha threshold)
    lanes = gpd.GeoDataFrame(
        geometry=[LineString([(5, 50), (95, 50)]), LineString([(50, 5), (50, 95)])]
    )
    k_depths = {i: 3 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, lanes, k_depths)
    assert res["eligible"] is False
    assert res["reason"] == "RULE1_ALREADY_SERVICED"
    assert res["metrics"]["internal_lane_m_per_ha"] > 80.0


def test_eligibility_gate_rejects_merged_satellite_blobs():
    """Blocks with giant merged polygons (median > 120 m2) must be rejected by Rule 3."""
    block = Polygon([(0, 0), (150, 0), (150, 150), (0, 150)])
    # 20 giant 20x15m (300 m2) merged blobs
    bldgs = gpd.GeoDataFrame(
        geometry=[Polygon([(x, y), (x + 20, y), (x + 20, y + 15), (x, y + 15)])
                  for x in range(5, 125, 25) for y in range(5, 105, 25)]
    )
    k_depths = {i: 3 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, None, k_depths)
    assert res["eligible"] is False
    assert res["reason"] in ("RULE3_MERGED_FOOTPRINTS", "RULE3_MERGED_FOOTPRINTS_OR_FORMAL")
    assert res["metrics"]["median_area_m2"] > 120.0


def test_eligibility_gate_rejects_shallow_depth_or_small():
    """Blocks with fewer than 20 buildings or shallow depth (k_max < 3) must be rejected by Rule 2."""
    block = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
    # 10 small buildings (N < 20)
    bldgs = gpd.GeoDataFrame(
        geometry=[Polygon([(x, 10), (x + 5, 10), (x + 5, 15), (x, 15)])
                  for x in range(10, 60, 5)]
    )
    # k_depths all 1 or 2
    k_depths = {i: 1 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, None, k_depths)
    assert res["eligible"] is False
    assert res["reason"] == "RULE2_LOW_DEPTH"
    assert res["metrics"]["n_bldgs"] < 20
    assert res["metrics"]["k_max"] < 3


def test_eligibility_gate_rejects_vacant_or_formal():
    """Vacant land (built ratio < 0.20) or formal subdivisions with wide gaps must be rejected by Rule 4."""
    # 1 hectare block
    block = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
    # 25 buildings of only 10 m2 each -> 250 m2 total built area out of 10,000 m2 -> ratio 0.025 (< 0.20)
    bldgs = gpd.GeoDataFrame(
        geometry=[box(x, y, x + 3.16, y + 3.16)
                  for x in range(10, 85, 15) for y in range(10, 85, 15)]
    )
    k_depths = {i: 3 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, None, k_depths)
    assert res["eligible"] is False
    assert res["reason"] == "RULE4_VACANT_OR_FORMAL"
    assert res["metrics"]["built_ratio"] < 0.20


def test_eligibility_gate_passes_high_need_slum():
    """A genuine dense informal settlement block must pass all 4 rules."""
    # 100m x 100m block (1 hectare = 10,000 m2)
    block = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
    # 36 dense shacks: 6x6 grid, each 6m x 6m (36 m2), spacing 1.5m gap
    # Total area: 36 * 36 = 1296 m2 -> built ratio = 0.25 (scaled for 70x70 block or 36 shacks)
    block_small = Polygon([(0, 0), (60, 0), (60, 60), (0, 60)])  # 3600 m2
    bldgs_list = []
    # Create 30 organically rotated shacks of 30 m2 each
    np.random.seed(42)
    for i, x in enumerate(range(5, 50, 9)):
        for j, y in enumerate(range(5, 50, 9)):
            shack = box(x, y, x + 6, y + 5)
            # rotate organically
            shack_rot = shapely.affinity.rotate(shack, (i * 23 + j * 17) % 90)
            bldgs_list.append(shack_rot)

    bldgs = gpd.GeoDataFrame(geometry=bldgs_list[:25])
    # k_depths with deep interior shacks
    k_depths = {i: (4 if i > 10 else (2 if i > 5 else 1)) for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block_small, bldgs, None, k_depths)
    assert res["eligible"] is True
    assert res["reason"] == "PASS"
    assert res["metrics"]["n_bldgs"] >= 20
    assert res["metrics"]["k_max"] >= 3
    assert res["metrics"]["inaccessible_share"] >= 0.30
    assert res["metrics"]["median_area_m2"] <= 120.0
    assert res["metrics"]["giant_blob_share"] <= 0.15


def test_orientation_entropy_metric():
    """Formal grid has low orientation entropy (< 1.0); organic settlement has high entropy (>= 1.3)."""
    # Grid of identical rectangles
    aligned = [box(x, y, x + 8, y + 4) for x in range(0, 50, 10) for y in range(0, 50, 10)]
    h_aligned = compute_orientation_entropy(aligned)
    assert h_aligned < 1.0

    # Organic shacks distributed across multiple angles
    organic = [shapely.affinity.rotate(box(x, y, x + 8, y + 4), (i * 17) % 90)
               for i, (x, y) in enumerate([(x, y) for x in range(0, 50, 10) for y in range(0, 50, 10)])]
    h_organic = compute_orientation_entropy(organic)
    assert h_organic >= 1.3

