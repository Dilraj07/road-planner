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
import os
import pathlib
import re
import ssl
import urllib.parse
import urllib.request

try:
    import certifi as _certifi
    _SSL_CTX = ssl.create_default_context(cafile=_certifi.where())
except ImportError:  # certifi not installed: fall back to system default (still validates)
    _SSL_CTX = ssl.create_default_context()

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import box

VIDA_BASE = "https://data.source.coop/vida/google-microsoft-open-buildings/geoparquet/by_country_s2"
VIDA_LIST = "https://data.source.coop/vida?list-type=2&prefix=google-microsoft-open-buildings/geoparquet/by_country_s2/country_iso={iso}/"
CACHE = pathlib.Path(__file__).resolve().parents[1] / "data" / "cache"
VIDA_LOCAL = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw" / "vida"


# ---------------------------------------------------------------- CRS
def utm_epsg(lon: float, lat: float) -> int:
    """EPSG code of the WGS84 UTM zone containing (lon, lat)."""
    zone = int((lon + 180) // 6) + 1
    return (32600 if lat >= 0 else 32700) + zone


def get_city_crs(city_name: str) -> str:
    """Standard projected UTM CRS for known study cities."""
    c = city_name.strip().lower()
    if "bengaluru" in c or "bangalore" in c:
        return "EPSG:32643"
    elif "freetown" in c:
        return "EPSG:32628"
    elif "harare" in c or "epworth" in c:
        return "EPSG:32736"
    raise ValueError(f"Unknown city: {city_name}")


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
        xml = urllib.request.urlopen(req, timeout=60, context=_SSL_CTX).read().decode()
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
        normalized = shapely.normalize(g.geometry.values)
        g = g[~pd.Series(shapely.to_wkb(normalized)).duplicated().values]
    return g.reset_index(drop=True)


_AREAS: dict = {}          # in-memory copies of downloaded areas: (iso, bbox) -> GeoDataFrame with sindex


def _from_area_cache(bbox, iso):
    """Footprints for bbox cut from a previously downloaded area that contains it (memory, then disk)."""
    index = CACHE / "vida_areas.json"
    areas = json.loads(index.read_text()) if index.exists() else []
    x0, y0, x1, y1 = bbox
    for a in areas:
        ax0, ay0, ax1, ay1 = a["bbox"]
        if a["iso"] == iso and ax0 <= x0 and ay0 <= y0 and ax1 >= x1 and ay1 >= y1:
            k = (iso, tuple(a["bbox"]))
            if k not in _AREAS:
                _AREAS[k] = gpd.read_parquet(CACHE / a["file"])
            g = _AREAS[k]
            return g.iloc[g.sindex.query(box(*bbox), predicate="intersects")].copy()
    return None


def download_area(bbox, iso: str = "IND") -> gpd.GeoDataFrame:
    """Download all VIDA footprints in a large bbox once (e.g. a whole city); later load_buildings calls
    inside it are served locally. One remote query is far faster than many small ones (each re-reads
    remote row groups: ~5 min per slum vs one city-wide pull)."""
    gdf = load_buildings(bbox, iso, cache=True, use_areas=False)
    index = CACHE / "vida_areas.json"
    areas = json.loads(index.read_text()) if index.exists() else []
    key = hashlib.md5(json.dumps([list(bbox), iso, None]).encode()).hexdigest()[:12]
    if not any(a["bbox"] == list(bbox) and a["iso"] == iso for a in areas):
        areas.append(dict(bbox=list(bbox), iso=iso, file=f"vida_{iso}_{key}.parquet", n=len(gdf)))
        index.write_text(json.dumps(areas, indent=1))
    return gdf


def load_buildings(bbox, iso: str = "IND", sources=None, cache: bool = True,
                   use_areas: bool = True) -> gpd.GeoDataFrame:
    """VIDA footprints intersecting bbox (WGS84). `sources`: None (both) or e.g. ["google"]."""
    if use_areas and not sources:
        hit = _from_area_cache(bbox, iso)
        if hit is not None:
            return hit.reset_index(drop=True)
    key = hashlib.md5(json.dumps([list(bbox), iso, sources]).encode()).hexdigest()[:12]
    path = CACHE / f"vida_{iso}_{key}.parquet"
    if cache and path.exists():
        return gpd.read_parquet(path)
    import duckdb
    files = s2_files_for_bbox(bbox, list_vida_files(iso))
    if not files:
        raise RuntimeError(f"bbox {bbox} not covered by any VIDA {iso} partition (wrong country?)")
    # Prefer a fully downloaded local copy (data/raw/vida/<ISO>/<S2>.parquet): on a slow link one sequential
    # download (~35 min for Bengaluru's 783 MB file at 0.4 MB/s) beats remote range reads (~9 h estimated).
    local = lambda f: VIDA_LOCAL / iso / f"{f}.parquet"
    complete = lambda f: local(f).exists() and not (VIDA_LOCAL / iso / f"{f}.parquet.part").exists()
    urls = ", ".join(f"'{local(f).as_posix()}'" if complete(f) else f"'{VIDA_BASE}/country_iso={iso}/{f}.parquet'"
                     for f in files)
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


def osmnx_setup():
    import osmnx as ox
    ox.settings.cache_folder = str(CACHE / "osmnx")  # keep HTTP cache out of the repo root
    # overpass-api.de resolves to two servers; one (65.109.112.52) refused connections on 4 Oct 2026.
    # z.overpass-api.de points at the working one. Override with the OVERPASS_URL environment variable.
    ox.settings.overpass_url = os.environ.get("OVERPASS_URL", "https://z.overpass-api.de/api")
    return ox


_STREETS: dict = {}


def download_streets(bbox, network_type: str = "drive") -> gpd.GeoDataFrame:
    """Fetch a whole city's street network once; later load_streets calls inside bbox are cut locally."""
    path = CACHE / f"streets_{network_type}_{hashlib.md5(json.dumps(list(bbox)).encode()).hexdigest()[:12]}.parquet"
    if not path.exists():
        streets = load_streets(bbox, network_type, use_areas=False)
        CACHE.mkdir(parents=True, exist_ok=True)
        streets.assign(highway=streets["highway"].astype(str)).to_parquet(path)
    index = CACHE / "street_areas.json"
    areas = json.loads(index.read_text()) if index.exists() else []
    if not any(a["bbox"] == list(bbox) and a["network_type"] == network_type for a in areas):
        areas.append(dict(bbox=list(bbox), network_type=network_type, file=path.name))
        index.write_text(json.dumps(areas, indent=1))
    return gpd.read_parquet(path)


def load_streets(bbox, network_type: str = "drive", use_areas: bool = True) -> gpd.GeoDataFrame:
    """OSM street centrelines in bbox (WGS84), as undirected unique edges."""
    index = CACHE / "street_areas.json"
    if use_areas and index.exists():
        x0, y0, x1, y1 = bbox
        for a in json.loads(index.read_text()):
            ax0, ay0, ax1, ay1 = a["bbox"]
            if a["network_type"] == network_type and ax0 <= x0 and ay0 <= y0 and ax1 >= x1 and ay1 >= y1:
                if a["file"] not in _STREETS:
                    _STREETS[a["file"]] = gpd.read_parquet(CACHE / a["file"])
                s = _STREETS[a["file"]]
                return s.iloc[s.sindex.query(box(*bbox), predicate="intersects")].reset_index(drop=True)
    ox = osmnx_setup()
    from_bbox = getattr(ox, "graph_from_bbox", None) or getattr(ox.graph, "graph_from_bbox")
    G = from_bbox(tuple(bbox), network_type=network_type, simplify=True, retain_all=True,
                  truncate_by_edge=True)
    to_undir = getattr(ox.convert, "to_undirected", None) or getattr(ox, "get_undirected", None) or (lambda g: g.to_undirected(as_view=False))
    to_gdfs = getattr(ox, "graph_to_gdfs", None) or getattr(ox.convert, "graph_to_gdfs")
    edges = to_gdfs(to_undir(G), nodes=False)
    columns = ["highway", "bridge", "tunnel", "layer", "access", "geometry"]
    return edges[[col for col in columns if col in edges]].reset_index(drop=True)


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
def load_area(bbox, iso: str = "IND", network_type: str = "drive", sources=None, min_area: float = 2.0, *,
              include_streets: bool = False):
    """(blocks, buildings) for bbox = (min_lon, min_lat, max_lon, max_lat), both in local UTM metres.
    buildings carries `block_id`; blocks carries `edge_block`, `area_m2`, `n_buildings`."""
    epsg = utm_epsg((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    frame = gpd.GeoSeries([box(*bbox)], crs=4326).to_crs(epsg).iloc[0]
    streets = load_streets(bbox, network_type).to_crs(epsg)
    blocks = polygonize_blocks(streets.geometry, frame)
    bld = clean_buildings(load_buildings(bbox, iso, sources).to_crs(epsg), min_area)
    bld = assign_buildings(bld, blocks)
    blocks["n_buildings"] = bld.groupby("block_id").size().reindex(blocks.index).fillna(0).astype(int)
    return (blocks, bld, streets) if include_streets else (blocks, bld)
