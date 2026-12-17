# scripts/04_export_geometric_layers.py
"""
Exports standardized GeoPackage spatial layers and drivability scorecard for Ayush's
Municipal Co-Design Simulator (Streamlit app_demo.py) and QGIS cartography.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import importlib
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from medial_graph import (
    build_medial_axis_gap_graph,
    prepare_solver_payload,
)
from geometry_audit import (
    VEHICLE_PROFILES,
    VehicleProfile,
    audit_corridor_drivability,
    extract_corridor_polylines,
    smooth_and_audit_plan,
)
is_mock_site = importlib.import_module("01_fetch_clean_sites").is_mock_site

TIER_COLORS = {
    "none": "#2ca25f",              # Forest Green
    "facade_clip": "#ffbc42",       # Soft Amber
    "partial_retrofit": "#f46036",  # Burnt Orange
    "severe_demolition": "#d7263d", # Crimson Red
}


def export_site_layers(
    site_name: str = "dar_tandale",
    vehicle_name: str = "mini_fire_tender",
    out_dir: Path = Path("results/export_layers"),
) -> dict:
    """Exports candidate road network, smoothed corridors, swept path, and 4-color buildings."""
    out_dir = Path(out_dir) / site_name
    out_dir.mkdir(parents=True, exist_ok=True)

    site_dir = Path("data/clean_sites") / site_name
    if not site_dir.exists():
        raise FileNotFoundError(f"Site directory not found: {site_dir}")

    bldgs_gdf = gpd.read_file(site_dir / "buildings.gpkg")
    target_crs = bldgs_gdf.crs

    alleys_file = site_dir / "existing_alleys.gpkg"
    alleys_gdf = gpd.read_file(alleys_file) if alleys_file.exists() else None

    civic_file = site_dir / "civic_anchors.gpkg"
    civic_gdf = gpd.read_file(civic_file) if civic_file.exists() else None

    # Derive block bounding polygon
    minx, miny, maxx, maxy = bldgs_gdf.total_bounds
    pad = 5.0
    block_poly = box(minx - pad, miny - pad, maxx + pad, maxy + pad)

    vehicle = VEHICLE_PROFILES.get(vehicle_name, VEHICLE_PROFILES["mini_fire_tender"])

    # 1. Build Void-Space Medial Axis Graph
    payload = prepare_solver_payload(
        block_poly=block_poly,
        buildings_gdf=bldgs_gdf,
        existing_alleys_gdf=alleys_gdf,
        road_width_m=vehicle.width_m,
        civic_anchors_gdf=civic_gdf,
    )
    G = payload["G"]

    # Export candidate medial graph layer
    medial_records = []
    for idx, (u, v, d) in enumerate(G.edges(data=True)):
        medial_records.append({
            "edge_idx": idx,
            "length_m": round(d["length_m"], 2),
            "effective_length_m": round(payload["lengths"][idx], 2),
            "w_gap_m": round(d["w_gap_m"], 2),
            "is_existing_alley": d.get("is_existing_alley", False),
            "edge_type": d.get("edge_type", "void_medial"),
            "is_gateway_edge": d.get("is_gateway_edge", False),
            "geometry": d["geometry"],
        })
    medial_gdf = gpd.GeoDataFrame(medial_records, crs=target_crs)
    medial_gdf.to_file(out_dir / "candidate_medial_graph.gpkg", driver="GPKG")

    # 2. Extract and Smooth Corridors on the Main Connected Spine
    if G.number_of_nodes() > 0:
        comp = max(nx.connected_components(G), key=len)
        subgraph = G.subgraph(comp).copy()
        audit = smooth_and_audit_plan(
            selected_graph=subgraph,
            buildings_gdf=bldgs_gdf,
            vehicle=vehicle,
        )
    else:
        audit = {
            "road_polygon": Polygon(),
            "smoothed_corridors": [],
            "turn_compliance_pct": 100.0,
            "tortuosity": 1.0,
            "sharp_turns_gt60": 0,
            "dead_end_violations": 0,
            "destroyed_area_m2": 0.0,
            "tier_counts": {"none": len(bldgs_gdf), "facade_clip": 0, "partial_retrofit": 0, "severe_demolition": 0},
            "building_impacts": [],
        }

    # Export smoothed corridors / carriageways
    smoothed_geoms = audit.get("smoothed_corridors", [])
    if smoothed_geoms:
        smooth_gdf = gpd.GeoDataFrame([
            {"corridor_id": i, "length_m": round(line.length, 2), "geometry": line}
            for i, line in enumerate(smoothed_geoms)
        ], crs=target_crs)
        smooth_gdf.to_file(out_dir / "smoothed_carriageways.gpkg", driver="GPKG")

    # Export swept-path road carriageway polygon
    road_poly = audit.get("road_polygon", Polygon())
    if not road_poly.is_empty:
        poly_gdf = gpd.GeoDataFrame([
            {"vehicle": vehicle.name, "width_m": vehicle.width_m, "geometry": road_poly}
        ], crs=target_crs)
        poly_gdf.to_file(out_dir / "swept_path_road_poly.gpkg", driver="GPKG")

    # 3. Tag and Export 4-Color Building Severity
    bldg_impacts_map = {item["bldg_idx"]: item for item in audit.get("building_impacts", [])}
    bldg_records = []
    for b_idx, geom in enumerate(bldgs_gdf.geometry):
        impact = bldg_impacts_map.get(b_idx, {
            "overlap_m2": 0.0, "overlap_frac": 0.0,
            "remaining_m2": round(float(geom.area), 2), "tier": "none",
        })
        tier = impact["tier"]
        bldg_records.append({
            "bldg_idx": b_idx,
            "area_m2": round(float(geom.area), 2),
            "overlap_m2": impact["overlap_m2"],
            "overlap_frac": impact["overlap_frac"],
            "remaining_m2": impact["remaining_m2"],
            "tier": tier,
            "color_hex": TIER_COLORS.get(tier, "#2ca25f"),
            "geometry": geom,
        })
    bldgs_4color_gdf = gpd.GeoDataFrame(bldg_records, crs=target_crs)
    bldgs_4color_gdf.to_file(out_dir / "buildings_severity_4color.gpkg", driver="GPKG")

    # 4. Save Drivability & Spatial Scorecard JSON
    scorecard = {
        "site": site_name,
        "input_origin": "synthetic_fixture" if is_mock_site(site_name, bldgs_gdf) else "site_layers",
        "network_kind": "candidate_component",
        "vehicle_profile": vehicle.name,
        "carriageway_width_m": vehicle.width_m,
        "wheelbase_m": vehicle.wheelbase_m,
        "min_turning_radius_m": vehicle.min_turning_radius_m,
        "candidate_edges": G.number_of_edges(),
        "candidate_nodes": G.number_of_nodes(),
        "gateway_roots": len(payload["roots"]),
        "buildings_count": len(bldgs_gdf),
        "turn_compliance_pct": audit.get("turn_compliance_pct", 100.0),
        "tortuosity": audit.get("tortuosity", 1.0),
        "sharp_turns_gt60": audit.get("sharp_turns_gt60", 0),
        "dead_end_violations": audit.get("dead_end_violations", 0),
        "total_destroyed_area_m2": audit.get("destroyed_area_m2", 0.0),
        "tier_counts": audit.get("tier_counts", {}),
        "exported_files": [
            str(out_dir / "candidate_medial_graph.gpkg"),
            str(out_dir / "smoothed_carriageways.gpkg"),
            str(out_dir / "swept_path_road_poly.gpkg"),
            str(out_dir / "buildings_severity_4color.gpkg"),
        ],
    }

    with open(out_dir / "drivability_scorecard.json", "w", encoding="utf-8") as f:
        json.dump(scorecard, f, indent=2)

    print("\n" + "="*65)
    print(f" GIS LAYERS EXPORTED: {site_name.upper()} ({vehicle.name})")
    print("="*65)
    print(f"Target Directory         : {out_dir}")
    print(f"Candidate Medial Edges   : {scorecard['candidate_edges']}")
    print(f"Gateway Roots            : {scorecard['gateway_roots']}")
    print(f"Turning Compliance       : {scorecard['turn_compliance_pct']}%")
    print(f"4-Color Severity Counts  : {scorecard['tier_counts']}")
    print(f"Scorecard JSON           : {out_dir / 'drivability_scorecard.json'}")
    print("="*65 + "\n")

    return scorecard


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export GIS layers for Ayush's Streamlit UI and QGIS")
    parser.add_argument("--site", default="dar_tandale", help="Site name in data/clean_sites")
    parser.add_argument("--vehicle", default="mini_fire_tender", help="VehicleProfile name")
    parser.add_argument("--out_dir", default="results/export_layers", help="Output directory")
    args = parser.parse_args()

    export_site_layers(site_name=args.site, vehicle_name=args.vehicle, out_dir=Path(args.out_dir))
