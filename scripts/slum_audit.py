"""Footprint audit of Bengaluru slums for the week-6 data gate (docs/PLAN.md) and R3 block selection.

    python scripts/slum_audit.py --limit 40 --out results/r3/bengaluru_slum_audit.csv

For each BBMP slum polygon (OpenCity, "Other (Public Domain)"), counts building footprints inside it from
  * VIDA Google+Microsoft (src/data_loader.py), split by source, and
  * OpenStreetMap `building=*` (osmnx),
and joins KSDB 2011 household counts where the slum name matches exactly one KSDB row and one polygon
(`hh_match` says why it is empty otherwise). A building counts if its representative point is inside.
Gate question: do footprint sources disagree by > 2x, or undercount structures (buildings << households)?
Inputs: data/raw/bengaluru/slum_boundaries.geojson, slums_amenities_2011.csv (see docs/DATA.md).
"""
import argparse
import pathlib
import re
import sys
import time
import warnings

warnings.filterwarnings("ignore")
import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_buildings, utm_epsg, CACHE  # noqa: E402

RAW = ROOT / "data" / "raw" / "bengaluru"
norm = lambda s: re.sub(r"[^a-z]", "", str(s).lower())


def households():
    csv_path = RAW / "slums_amenities_2011.csv"
    if not csv_path.exists():
        import warnings as _w
        _w.warn(
            f"Census file not found: {csv_path}\n"
            "Household joins will be skipped. Download from OpenCity/KSDB 2011 and place at that path "
            "(see docs/DATA.md) to enable household-level matching."
        )
        # Return a dummy DataFrame with the expected columns so callers work unchanged.
        return pd.DataFrame(columns=["Name of town", "Name of the slum", "No of HHs (approx)",
                                     "Population of slum", "k", "hh", "pop"])
    c = pd.read_csv(csv_path)
    c = c[c["Name of town"].str.contains("BBMP", na=False)].copy()
    c["k"] = c["Name of the slum"].map(norm)
    c["hh"] = pd.to_numeric(c["No of HHs (approx)"], errors="coerce")
    c["pop"] = pd.to_numeric(c["Population of slum"], errors="coerce")
    return c


def osm_buildings(poly):
    from data_loader import osmnx_setup
    ox = osmnx_setup()
    try:
        g = ox.features_from_polygon(poly, tags={"building": True})
    except ox._errors.InsufficientResponseError:               # query worked, no buildings mapped
        return gpd.GeoDataFrame(geometry=[], crs=4326)
    except Exception:                                          # server/network failure: unknown, not zero
        return None
    return g[g.geometry.geom_type.isin(["Polygon", "MultiPolygon"])][["geometry"]]


def inside(gdf, poly):
    if len(gdf) == 0:
        return gdf
    return gdf[gdf.geometry.representative_point().within(poly)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="audit only the N largest slums (0 = all)")
    ap.add_argument("--osm-limit", type=int, default=25, help="OSM counts for the N largest only (~75 s each)")
    ap.add_argument("--out", default=str(ROOT / "results" / "r3" / "bengaluru_slum_audit.csv"))
    a = ap.parse_args()

    slums = gpd.read_file(RAW / "slum_boundaries.geojson")
    slums["Slum_Type"] = slums["Slum_Type"].fillna("").str.replace("Notofied", "Notified").str.replace("_", "-") \
        .str.replace(" ", "-").str.strip("-")
    slums["k"] = slums["Slum_Name"].map(norm)
    hh = households()
    csv_counts, poly_counts = hh.k.value_counts(), slums.k.value_counts()
    slums = slums.sort_values("Slum_Area_Hectares", ascending=False)
    if a.limit:
        slums = slums.head(a.limit)

    rows, t0 = [], time.time()
    for _, s in slums.iterrows():
        poly = s.geometry
        epsg = utm_epsg(poly.centroid.x, poly.centroid.y)
        vida = inside(load_buildings(tuple(poly.bounds), iso="IND"), poly)
        osm_raw = osm_buildings(poly) if len(rows) < a.osm_limit else None
        osm = inside(osm_raw, poly) if osm_raw is not None else None
        if csv_counts.get(s.k, 0) == 1 and poly_counts.get(s.k, 0) == 1:
            m = hh[hh.k == s.k].iloc[0]; hh_n, pop, why = m.hh, m["pop"], "unique"
        else:
            hh_n = pop = None
            why = "no_name_match" if csv_counts.get(s.k, 0) == 0 else "ambiguous_name"
        area_ha = gpd.GeoSeries([poly], crs=4326).to_crs(epsg).area.iloc[0] / 1e4
        vm = vida.to_crs(epsg).area if len(vida) else pd.Series(dtype=float)
        rows.append(dict(slum_code=s.Slum_Code, slum_name=s.Slum_Name, slum_type=s.Slum_Type, zone=s.Zone_Name,
                         area_ha=round(area_ha, 2), vida_n=len(vida),
                         vida_google=int((vida.bf_source == "google").sum()) if len(vida) else 0,
                         vida_microsoft=int((vida.bf_source == "microsoft").sum()) if len(vida) else 0,
                         vida_median_m2=round(vm.median(), 1) if len(vm) else None,
                         osm_n=len(osm) if osm is not None else None, hh_2011=hh_n, pop_2011=pop, hh_match=why,
                         vida_per_ha=round(len(vida) / area_ha, 1) if area_ha else None,
                         vida_per_hh=round(len(vida) / hh_n, 2) if hh_n else None))
        print(f"{len(rows):3d} {s.Slum_Name[:28]:28s} {area_ha:6.2f} ha  VIDA {len(vida):5d}  OSM {len(osm) if osm is not None else '-':>5}  "
              f"HH {hh_n if hh_n else '-':>5}  ({time.time() - t0:.0f}s)", flush=True)
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
