"""Real-data loader: building footprints + OSM street blocks for a bounding box, in metres.

    blocks, buildings = load_area((77.590, 12.960, 77.600, 12.970))   # (min_lon, min_lat, max_lon, max_lat)

Sources (licences in docs/DATA.md):
  * Buildings: VIDA Google+Microsoft merge (ODbL), GeoParquet partitioned by country and S2 cell on
    Source Cooperative. We pick the S2 file(s) covering the bbox from their cell ids, then read only
    rows whose `bbox` column intersects ours (DuckDB over HTTP; nothing country-sized is downloaded).
  * Streets: OpenStreetMap via osmnx. Blocks = polygons enclosed by streets (polygonized street lines
    plus the bbox edge). Blocks touching the bbox edge are artificial and flagged `edge_block`.

Stated choices (report in the paper):
  * Default street set is osmnx `network_type="drive"`: reblocking targets vehicle/emergency access,
    so footpaths do not bound a block. `network_type="all"` is the sensitivity case.
  * Buildings are assigned to the block containing their representative point and clipped to it.
  * Cleaning: make_valid, polygons only, drop parts < `min_area` m², drop exact duplicates.
Everything returned is in the local UTM CRS (e.g. EPSG:32643 for Bengaluru).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import urllib.parse
import urllib.request

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import box

VIDA_BASE = "https://data.source.coop/vida/google-microsoft-open-buildings/geoparquet/by_country_s2"
VIDA_LIST = "https://data.source.coop/vida?list-type=2&prefix=google-microsoft-open-buildings/geoparquet/by_country_s2/country_iso={iso}/"
CACHE = pathlib.Path(__file__).resolve().parents[1] / "data" / "cache"


# ---------------------------------------------------------------- CRS
def utm_epsg(lon: float, lat: float) -> int:
    """EPSG code of the WGS84 UTM zone containing (lon, lat)."""
    zone = int((lon + 180) // 6) + 1
    return (32600 if lat >= 0 else 32700) + zone


# ---------------------------------------------------------------- S2 file selection
def _unsigned(i: int) -> int:
    return i + 2**64 if i < 0 else i


def _leaf_id(lon: float, lat: float) -> int:
    import s2sphere
    return s2sphere.CellId.from_lat_lng(s2sphere.LatLng.from_degrees(lat, lon)).id()


def s2_files_for_bbox(bbox, file_ids) -> list[int]:
    """Subset of S2 partition ids (signed, as VIDA names them) whose cell contains a probe point of bbox.

    A cell id c covers leaf ids in [c - lsb + 1, c + lsb - 1], lsb = lowest set bit of c. Probing the
    corners, edge midpoints and centre covers any bbox much smaller than an S2 partition cell.
    """
    x0, y0, x1, y1 = bbox
    xs, ys = (x0, (x0 + x1) / 2, x1), (y0, (y0 + y1) / 2, y1)
    leaves = {_leaf_id(x, y) for x in xs for y in ys}
    hits = []
    for fid in file_ids:
        c = _unsigned(fid)
        lsb = c & -c
        if any(c - lsb < leaf < c + lsb for leaf in leaves):
            hits.append(fid)
    return sorted(set(hits))


def list_vida_files(iso: str) -> list[int]:
    """All S2 partition ids for a country (S3 ListObjectsV2 on Source Cooperative, paginated). Cached."""
    cache = CACHE / f"vida_index_{iso}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    ids, token = [], None
    while True:
        url = VIDA_LIST.format(iso=iso) + (f"&continuation-token={urllib.parse.quote(token)}" if token else "")
        req = urllib.request.Request(url, headers={"User-Agent": "reblocking-research/0.1"})  # default UA gets 403
        xml = urllib.request.urlopen(req, timeout=60).read().decode()
        ids += [int(m) for m in re.findall(r"country_iso=\w+/(-?\d+)\.parquet</Key>", xml)]
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", xml)
        if not m:
            break
        token = m.group(1)
    if not ids:
        raise RuntimeError(f"no VIDA partitions listed for country_iso={iso}")
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(ids))
    return ids


# ---------------------------------------------------------------- buildings
def clean_buildings(gdf: gpd.GeoDataFrame, min_area: float = 2.0) -> gpd.GeoDataFrame:
    """Valid polygons only, multipart exploded, slivers (< min_area m²) and exact duplicates dropped.
    Expects a projected (metre) CRS."""
    g = gdf.copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)
    g = g.explode(index_parts=False)
    g = g[g.geometry.geom_type == "Polygon"]
    g = g[g.geometry.area >= min_area]
    if len(g):
        g = g[~pd.Series(shapely.to_wkb(g.geometry.values)).duplicated().values]
    return g.reset_index(drop=True)


def load_buildings(bbox, iso: str = "IND", sources=None, cache: bool = True) -> gpd.GeoDataFrame:
    """VIDA footprints intersecting bbox (WGS84). `sources`: None (both) or e.g. ["Google"]."""
    key = hashlib.md5(json.dumps([list(bbox), iso, sources]).encode()).hexdigest()[:12]
    path = CACHE / f"vida_{iso}_{key}.parquet"
    if cache and path.exists():
        return gpd.read_parquet(path)
    import duckdb
    files = s2_files_for_bbox(bbox, list_vida_files(iso))
    if not files:
        raise RuntimeError(f"bbox {bbox} not covered by any VIDA {iso} partition (wrong country?)")
    urls = ", ".join(f"'{VIDA_BASE}/country_iso={iso}/{f}.parquet'" for f in files)
    x0, y0, x1, y1 = bbox
    src = "" if not sources else "AND bf_source IN (" + ", ".join(f"'{s}'" for s in sources) + ")"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial;")
    df = con.execute(f"""
        SELECT bf_source, confidence, area_in_meters, ST_AsWKB(geometry) AS wkb
        FROM read_parquet([{urls}])
        WHERE bbox.xmax >= {x0} AND bbox.xmin <= {x1} AND bbox.ymax >= {y0} AND bbox.ymin <= {y1} {src}
    """).fetch_df()
    geom = shapely.from_wkb(df.pop("wkb").map(bytes).values)
    gdf = gpd.GeoDataFrame(df, geometry=geom, crs=4326)
    if cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        gdf.to_parquet(path)
    return gdf


# ---------------------------------------------------------------- streets and blocks
def polygonize_blocks(streets: gpd.GeoSeries, frame) -> gpd.GeoDataFrame:
    """Blocks enclosed by street lines inside `frame` (polygon, same CRS). Flags blocks on the frame edge."""
    lines = list(streets.geometry.values) + [frame.exterior]
    merged = shapely.unary_union(lines)
    polys = [p for p in shapely.get_parts(shapely.polygonize(shapely.get_parts(merged)))
             if p.within(frame.buffer(1e-6)) and p.area > 0]
    blocks = gpd.GeoDataFrame(geometry=polys, crs=streets.crs)
    blocks["edge_block"] = blocks.geometry.boundary.intersects(frame.exterior.buffer(1e-3))
    blocks["area_m2"] = blocks.geometry.area
    blocks.index.name = "block_id"
    return blocks


def load_streets(bbox, network_type: str = "drive") -> gpd.GeoDataFrame:
    """OSM street centrelines in bbox (WGS84), as undirected unique edges."""
    import osmnx as ox
    ox.settings.cache_folder = str(CACHE / "osmnx")  # keep HTTP cache out of the repo root
    G = ox.graph_from_bbox(tuple(bbox), network_type=network_type, simplify=True, retain_all=True,
                           truncate_by_edge=True)
    edges = ox.graph_to_gdfs(ox.convert.to_undirected(G), nodes=False)
    return edges[["highway", "geometry"]].reset_index(drop=True)


def assign_buildings(buildings: gpd.GeoDataFrame, blocks: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add `block_id` (block containing the representative point) and clip each building to its block."""
    pts = gpd.GeoDataFrame(geometry=buildings.geometry.representative_point(), crs=buildings.crs)
    right = gpd.GeoDataFrame({"block_id": blocks.index.values}, geometry=blocks.geometry.values, crs=blocks.crs)
    j = gpd.sjoin(pts, right, how="left", predicate="within")
    j = j[~j.index.duplicated()]
    out = buildings.copy()
    out["block_id"] = j["block_id"].reindex(out.index)
    out = out[out["block_id"].notna()].copy()
    out["block_id"] = out["block_id"].astype(int)
    block_geom = blocks.geometry.reindex(out["block_id"]).values
    out["geometry"] = shapely.intersection(out.geometry.values, block_geom)
    out = out[~out.geometry.is_empty]
    out = out.explode(index_parts=False)
    return out[out.geometry.geom_type == "Polygon"].reset_index(drop=True)


# ---------------------------------------------------------------- one call
def load_area(bbox, iso: str = "IND", network_type: str = "drive", sources=None, min_area: float = 2.0):
    """(blocks, buildings) for bbox = (min_lon, min_lat, max_lon, max_lat), both in local UTM metres.
    buildings carries `block_id`; blocks carries `edge_block`, `area_m2`, `n_buildings`."""
    epsg = utm_epsg((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    frame = gpd.GeoSeries([box(*bbox)], crs=4326).to_crs(epsg).iloc[0]
    streets = load_streets(bbox, network_type).to_crs(epsg)
    blocks = polygonize_blocks(streets.geometry, frame)
    bld = clean_buildings(load_buildings(bbox, iso, sources).to_crs(epsg), min_area)
    bld = assign_buildings(bld, blocks)
    blocks["n_buildings"] = bld.groupby("block_id").size().reindex(blocks.index).fillna(0).astype(int)
    return blocks, bld
