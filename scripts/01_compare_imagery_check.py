"""Imagery Check Comparison Tool (Publication Plan R3-c / Week 6 Data Gate).

Compares manually traced building footprints against VIDA footprints for a given slum boundary:
  1. Footprint count (Traced vs VIDA)
  2. Median building footprint area (m2)
  3. Merged roof detection (1-to-many overlaps: VIDA footprint containing multiple traced buildings)
  4. Undercount / overcount ratio (Traced / VIDA)

Usage:
    python scripts/01_compare_imagery_check.py --traced results/r3/traced/sri_ram_nagar.geojson --slum SRI_RAM_NAGAR
"""
import argparse
import pathlib
import sys
import geopandas as gpd
import pandas as pd
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import utm_epsg

CANDIDATES_GEOJSON = ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson"
VIDA_GEOJSON = ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson"
OUT_CSV = ROOT / "results" / "r3" / "imagery_check_summary.csv"


def load_traced_file(path, target_crs):
    """Load traced buildings from either GeoJSON or OSM XML file."""
    if str(path).lower().endswith(".osm") or str(path).lower().endswith(".xml"):
        import xml.etree.ElementTree as ET
        from shapely.geometry import Polygon
        tree = ET.parse(path)
        root = tree.getroot()
        nodes = {}
        for n in root.findall("node"):
            nodes[n.get("id")] = (float(n.get("lon")), float(n.get("lat")))
        polygons = []
        for w in root.findall("way"):
            refs = [nd.get("ref") for nd in w.findall("nd")]
            if len(refs) >= 4 and refs[0] == refs[-1]:
                pts = [nodes[ref] for ref in refs if ref in nodes]
                if len(pts) >= 4:
                    polygons.append(Polygon(pts))
        gdf = gpd.GeoDataFrame(geometry=polygons, crs=4326)
        return gdf.to_crs(target_crs)
    else:
        gdf = gpd.read_file(path)
        return gdf.to_crs(target_crs)


def main():
    parser = argparse.ArgumentParser(description="Compare traced footprints with VIDA footprints.")
    parser.add_argument("--traced", required=True, help="Path to traced GeoJSON file")
    parser.add_argument("--slum", required=True, help="Slum name (e.g. SRI_RAM_NAGAR, KS_GARDEN, SOMESHWAR_NAGAR)")
    parser.add_argument("--out", default=str(OUT_CSV), help="Output CSV path")
    args = parser.parse_args()

    traced_path = pathlib.Path(args.traced)
    if not traced_path.exists():
        sys.exit(f"Error: traced file not found at {traced_path}")

    slums = gpd.read_file(CANDIDATES_GEOJSON)
    match = slums[slums.Slum_Name.str.upper() == args.slum.upper()]
    if match.empty:
        # Try finding in all BBMP slums
        all_slums = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson")
        match = all_slums[all_slums.Slum_Name.str.upper() == args.slum.upper()]
        if match.empty:
            sys.exit(f"Slum '{args.slum}' not found in candidate or full BBMP boundaries.")

    slum_geom = match.geometry.iloc[0]
    slum_code = str(match.Slum_Code.iloc[0]) if "Slum_Code" in match.columns else "N/A"
    epsg = utm_epsg(slum_geom.centroid.x, slum_geom.centroid.y)

    # Load traced footprints
    traced = load_traced_file(traced_path, slums.crs)
    # Clip to slum boundary
    traced_inside = traced[traced.intersects(slum_geom)].copy()
    traced_utm = traced_inside.to_crs(epsg)
    traced_areas = traced_utm.geometry.area

    # Load VIDA footprints
    if VIDA_GEOJSON.exists():
        vida = gpd.read_file(VIDA_GEOJSON)
        vida_inside = vida[vida.Slum_Name.str.upper() == args.slum.upper()].copy()
    else:
        # Fallback to cache
        cache_path = list((ROOT / "data" / "cache").glob("vida_IND_*.parquet"))[0]
        vida = gpd.read_parquet(cache_path)
        if vida.crs != slums.crs:
            vida = vida.to_crs(slums.crs)
        vida_inside = vida[vida.intersects(slum_geom)].copy()

    vida_utm = vida_inside.to_crs(epsg)
    vida_areas = vida_utm.geometry.area

    n_traced = len(traced_inside)
    n_vida = len(vida_inside)
    ratio = n_traced / max(1, n_vida)
    med_traced_m2 = float(np.median(traced_areas)) if n_traced > 0 else 0.0
    med_vida_m2 = float(np.median(vida_areas)) if n_vida > 0 else 0.0

    # Merged roof analysis: For each VIDA footprint, count how many traced building centroids are inside it (in UTM)
    traced_centroids = gpd.GeoDataFrame(geometry=traced_utm.geometry.centroid, crs=epsg)
    joined = gpd.sjoin(traced_centroids, vida_utm, predicate="within")
    blobs_per_vida = joined["index_right"].value_counts() if not joined.empty else pd.Series(dtype=int)
    merged_vida_count = int((blobs_per_vida > 1).sum()) if not blobs_per_vida.empty else 0

    print("=" * 60)
    print(f"IMAGERY CHECK REPORT: {args.slum} (Code: {slum_code})")
    print("=" * 60)
    print(f"Traced footprints (Ground Truth):  {n_traced}")
    print(f"VIDA ML footprints (Satellite):    {n_vida}")
    print(f"Ratio (Traced / VIDA):             {ratio:.2f}x")
    print(f"Traced Median Area:                {med_traced_m2:.1f} m²")
    print(f"VIDA Median Area:                  {med_vida_m2:.1f} m²")
    print(f"VIDA merged footprints (>1 roof):  {merged_vida_count}")
    print(f"Data-gate condition (within 2x):   {'PASS' if 0.5 <= ratio <= 2.0 else 'FAIL (>2x discrepancy)'}")
    print("=" * 60)

    # Save summary row
    row = {
        "slum_name": args.slum,
        "slum_code": slum_code,
        "n_traced": n_traced,
        "n_vida": n_vida,
        "ratio_traced_vida": round(ratio, 3),
        "traced_median_m2": round(med_traced_m2, 1),
        "vida_median_m2": round(med_vida_m2, 1),
        "vida_merged_roofs": merged_vida_count,
        "gate_pass": bool(0.5 <= ratio <= 2.0)
    }
    out_file = pathlib.Path(args.out)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists():
        df_out = pd.read_csv(out_file)
        df_out = df_out[df_out.slum_name != args.slum]
        df_out = pd.concat([df_out, pd.DataFrame([row])], ignore_index=True)
    else:
        df_out = pd.DataFrame([row])
    df_out.to_csv(out_file, index=False)
    print(f"Updated summary saved to: {out_file}")


if __name__ == "__main__":
    main()

