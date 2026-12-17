"""
Download and curate OpenStreetMap settlement snapshots
(Dar es Salaam - Tandale, Nairobi - Kibera Kianda, Cape Town - Imizamo Yethu)
using OSMnx, saving 4 distinct physical layers into clean GeoPackages (.gpkg):
  1. roads_drive.gpkg       (External vehicular street network)
  2. existing_alleys.gpkg   (Footpaths, pedestrian paths, tracks, and living streets)
  3. buildings.gpkg         (Surveyed building footprints, area >= 4.0 m2)
  4. civic_anchors.gpkg     (Protected schools, clinics, places of worship, water points, drains)
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import warnings
import geopandas as gpd
import shapely
from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point

warnings.filterwarnings("ignore")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CLEAN_SITES = {
    "dar_tandale": {
        "bbox": (39.2360, -6.7975, 39.2470, -6.7885),
        "crs": "EPSG:32737",  # Tanzania UTM 37S
        "city": "Dar es Salaam",
        "country": "Tanzania",
        "desc": "Ramani Huria community mapping (Dar es Salaam)",
    },
    "nairobi_kibera_kianda": {
        "bbox": (36.7740, -1.3145, 36.7845, -1.3075),
        "crs": "EPSG:32737",  # Kenya UTM 37S
        "city": "Nairobi",
        "country": "Kenya",
        "desc": "Map Kibera project ground-truth cadastral survey",
    },
    "cape_town_imizamo_yethu": {
        "bbox": (18.3565, -34.0345, 18.3660, -34.0270),
        "crs": "EPSG:32734",  # South Africa UTM 34S
        "city": "Cape Town",
        "country": "South Africa",
        "desc": "Imizamo Yethu informal settlement survey",
    },
}

ALLEY_TAGS = ["footway", "path", "pedestrian", "living_street", "service", "track", "alley"]
CIVIC_AMENITIES = ["school", "clinic", "hospital", "place_of_worship", "toilets", "drinking_water", "community_centre"]
CIVIC_WATERWAYS = ["drain", "ditch", "stream"]


def ensure_clean_geometries(gdf: gpd.GeoDataFrame, target_types=("Polygon", "MultiPolygon")) -> gpd.GeoDataFrame:
    """Filter to target geometry types, explode multipart geometries, and fix invalid shapes."""
    if gdf is None or len(gdf) == 0:
        return gpd.GeoDataFrame(geometry=[], crs=4326)
    g = gdf.copy()
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    g["geometry"] = shapely.make_valid(g.geometry.values)
    g = g.explode(index_parts=False)
    g = g[g.geometry.geom_type.isin(target_types)].reset_index(drop=True)
    return g


def create_empty_layer(crs: str, geom_type: str = "Polygon") -> gpd.GeoDataFrame:
    """Return an empty GeoDataFrame with valid schema and CRS."""
    return gpd.GeoDataFrame({"name": []}, geometry=[], crs=crs)


def mock_footprints(x0, y0):
    return [shapely.box(x, y, x + 8, y + 8)
            for x in range(int(x0) + 10, int(x0) + 120, 15)
            for y in range(int(y0) + 10, int(y0) + 120, 15)]


def is_mock_site(site_name, buildings):
    """Recognize the deterministic fixture even in older unlabelled layers."""
    info = CLEAN_SITES.get(site_name)
    if info is None or buildings.crs is None:
        return False
    frame = gpd.GeoSeries([shapely.box(*info["bbox"])], crs=4326).to_crs(buildings.crs).iloc[0]
    expected = mock_footprints(*frame.bounds[:2])
    return len(buildings) == len(expected) and all(
        left is not None and left.equals(right) for left, right in zip(buildings.geometry, expected)
    )


def fetch_site(site_key: str, site_info: dict, out_dir: pathlib.Path, mock: bool = False):
    """Fetch and export the 4 layers for a single site."""
    import osmnx as ox

    # Configure OSMnx
    ox.settings.use_cache = True
    ox.settings.log_console = False

    site_dir = out_dir / site_key
    if mock and site_dir.resolve().is_relative_to(ROOT / "data" / "clean_sites"):
        raise ValueError("Choose a mock output directory outside data/clean_sites")
    site_dir.mkdir(parents=True, exist_ok=True)
    bbox = site_info["bbox"]
    crs = site_info["crs"]

    print(f"\n========================================================")
    print(f"Fetching Gold-Standard Site: {site_key}")
    print(f"Location: {site_info['city']}, {site_info['country']} | Target CRS: {crs}")
    print(f"Bounding Box: {bbox}")
    print(f"Source: {site_info['desc']}")
    print(f"========================================================")

    if mock:
        print("[MOCK MODE] Generating synthetic ground-truth layers...")
        min_lon, min_lat, max_lon, max_lat = bbox
        poly = Polygon([(min_lon, min_lat), (max_lon, min_lat), (max_lon, max_lat), (min_lon, max_lat)])
        frame_gdf = gpd.GeoDataFrame(geometry=[poly], crs=4326).to_crs(crs)
        bounds = frame_gdf.total_bounds
        x0, y0, x1, y1 = bounds

        # Roads
        roads = gpd.GeoDataFrame(
            {"highway": ["residential", "residential"]},
            geometry=[LineString([(x0, y0), (x1, y0)]), LineString([(x0, y0), (x0, y1)])],
            crs=crs,
        )
        roads.to_file(site_dir / "roads_drive.gpkg", driver="GPKG")

        # Alleys
        alleys = gpd.GeoDataFrame(
            {"highway": ["footway", "path"]},
            geometry=[LineString([(x0 + 50, y0), (x0 + 50, y1)]), LineString([(x0, y0 + 50), (x1, y0 + 50)])],
            crs=crs,
        )
        alleys.to_file(site_dir / "existing_alleys.gpkg", driver="GPKG")

        # Buildings
        bldg_polys = mock_footprints(x0, y0)
        bldgs = gpd.GeoDataFrame({"building": ["yes"] * len(bldg_polys)}, geometry=bldg_polys, crs=crs)
        bldgs.to_file(site_dir / "buildings.gpkg", driver="GPKG")

        # Civic Anchors
        anchors = gpd.GeoDataFrame(
            {"amenity": ["school"], "waterway": [None]},
            geometry=[Polygon([(x0 + 70, y0 + 70), (x0 + 95, y0 + 70), (x0 + 95, y0 + 95), (x0 + 70, y0 + 95)])],
            crs=crs,
        )
        anchors.to_file(site_dir / "civic_anchors.gpkg", driver="GPKG")
        print(f"Successfully generated mock layers in {site_dir}/")
        return

    # 1. roads_drive.gpkg
    print("1/4: Fetching external vehicular street network (network_type='drive')...")
    try:
        G = ox.graph_from_bbox(bbox, network_type="drive", simplify=True, retain_all=True)
        roads_gdf = ox.graph_to_gdfs(G, nodes=False)
        roads_gdf = roads_gdf.to_crs(crs)
        roads_gdf.to_file(site_dir / "roads_drive.gpkg", driver="GPKG")
        print(f"     Saved {len(roads_gdf)} drive road segments -> roads_drive.gpkg")
    except Exception as e:
        print(f"     Warning: Could not fetch drive roads ({e}). Writing empty layer.")
        create_empty_layer(crs, "LineString").to_file(site_dir / "roads_drive.gpkg", driver="GPKG")

    # 2. existing_alleys.gpkg
    print("2/4: Fetching pedestrian paths, footways, and living streets...")
    try:
        alleys_gdf = ox.features_from_bbox(bbox, tags={"highway": ALLEY_TAGS})
        alleys_gdf = ensure_clean_geometries(alleys_gdf, target_types=("LineString", "MultiLineString"))
        alleys_gdf = alleys_gdf.to_crs(crs)
        alleys_gdf.to_file(site_dir / "existing_alleys.gpkg", driver="GPKG")
        print(f"     Saved {len(alleys_gdf)} pedestrian/alley segments -> existing_alleys.gpkg")
    except Exception as e:
        print(f"     Warning: Could not fetch alleys ({e}). Writing empty layer.")
        create_empty_layer(crs, "LineString").to_file(site_dir / "existing_alleys.gpkg", driver="GPKG")

    # 3. buildings.gpkg
    print("3/4: Fetching surveyed building footprints...")
    try:
        bldgs_raw = ox.features_from_bbox(bbox, tags={"building": True})
        bldgs_clean = ensure_clean_geometries(bldgs_raw, target_types=("Polygon", "MultiPolygon"))
        bldgs_clean = bldgs_clean.to_crs(crs)
        bldgs_clean = bldgs_clean[bldgs_clean.geometry.area >= 4.0].reset_index(drop=True)
        bldgs_clean.to_file(site_dir / "buildings.gpkg", driver="GPKG")
        print(f"     Saved {len(bldgs_clean)} building footprints (area >= 4.0 m2) -> buildings.gpkg")
    except Exception as e:
        print(f"     Warning: Could not fetch buildings ({e}). Writing empty layer.")
        create_empty_layer(crs, "Polygon").to_file(site_dir / "buildings.gpkg", driver="GPKG")

    # 4. civic_anchors.gpkg
    print("4/4: Fetching protected civic amenities and drainage waterways...")
    try:
        civic_gdf = ox.features_from_bbox(bbox, tags={"amenity": CIVIC_AMENITIES, "waterway": CIVIC_WATERWAYS})
        civic_gdf = civic_gdf[civic_gdf.geometry.notna() & ~civic_gdf.geometry.is_empty]
        civic_gdf["geometry"] = shapely.make_valid(civic_gdf.geometry.values)
        civic_gdf = civic_gdf.to_crs(crs)
        civic_gdf.to_file(site_dir / "civic_anchors.gpkg", driver="GPKG")
        print(f"     Saved {len(civic_gdf)} civic anchors/drains -> civic_anchors.gpkg")
    except Exception as e:
        print(f"     Warning: Could not fetch civic anchors ({e}). Writing empty layer.")
        create_empty_layer(crs, "Polygon").to_file(site_dir / "civic_anchors.gpkg", driver="GPKG")

    print(f"Done: {site_key} successfully saved into {site_dir}/")


def main():
    parser = argparse.ArgumentParser(description="Download gold-standard ground-truth settlement layers.")
    parser.add_argument("--site", choices=list(CLEAN_SITES.keys()) + ["all"], default="all",
                        help="Specific site to download (default: all)")
    parser.add_argument("--out-dir",
                        help="GeoPackage directory (default: data/clean_sites, or data/mock_sites with --mock)")
    parser.add_argument("--mock", action="store_true",
                        help="Generate mock ground-truth layers without making remote Overpass network calls")
    args = parser.parse_args()

    out_path = pathlib.Path(args.out_dir) if args.out_dir else ROOT / "data" / (
        "mock_sites" if args.mock else "clean_sites"
    )
    sites_to_fetch = CLEAN_SITES if args.site == "all" else {args.site: CLEAN_SITES[args.site]}

    for key, info in sites_to_fetch.items():
        fetch_site(key, info, out_path, mock=args.mock)


if __name__ == "__main__":
    main()

