"""Build the R3 preview page from results/r3/bengaluru_r3_blocks.csv (+ one slum re-planned for the map).

    python tools/reporting/05_make_r3_preview.py --slum 2901215039 --out results/r3/preview.html

Data: BBMP slum polygons (OpenCity, public domain), VIDA footprints and OSM streets (ODbL), so the page
may be shared. Every number on it comes from the CSV or from the re-plan below (same code as 03_r3_slums).
"""
import argparse
import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shapely  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import load_area  # noqa: E402
from reblock_core import tradeoff_front  # noqa: E402

TEMPLATE = pathlib.Path(__file__).with_name("r3_preview_template.html")


def coords(geom, ox, oy):
    """Polygon/line coordinates relative to (ox, oy), rounded to 0.1 m."""
    return [[round(x - ox, 1), round(y - oy, 1)] for x, y in geom.coords]


def map_data(slum_code, width=4.0, buffer_mode="centred"):
    slums = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson")
    match = slums[slums.Slum_Code.astype(str) == str(slum_code)]
    if len(match) == 0:
        raise ValueError(f"Slum code {slum_code} not found in slum_boundaries.geojson")
    s = match.iloc[0]
    x0, y0, x1, y1 = s.geometry.bounds
    blocks, bld = load_area((x0 - 0.003, y0 - 0.003, x1 + 0.003, y1 + 0.003))
    poly = gpd.GeoSeries([s.geometry], crs=4326).to_crs(blocks.crs).iloc[0]
    inside = blocks.geometry.intersection(poly).area / blocks.area_m2
    keep = blocks[(~blocks.edge_block) & (inside >= 0.5) & (blocks.n_buildings >= 2) & (blocks.n_buildings <= 600)]
    ox, oy = keep.total_bounds[0], keep.total_bounds[1]
    out = dict(code=str(slum_code), name=s.Slum_Name.replace("_", " ").title(), type=s.Slum_Type, zone=s.Zone_Name, width=width,
               buildings=[], blocks=[coords(g.exterior, ox, oy) for g in keep.geometry],
               slum=[coords(p.exterior, ox, oy) for p in getattr(poly, "geoms", [poly])],
               plans={"shortest": dict(roads=[], hit=[], hit50=[], length=0.0, saved=[], extra_len=0.0, mca=0.0),
                      "knee": dict(roads=[], hit=[], hit50=[], length=0.0, saved=[], extra_len=0.0, mca=0.0),
                      "fewest": dict(roads=[], hit=[], hit50=[], length=0.0, saved=[], extra_len=0.0, mca=0.0)})
    base = 0
    for bid, blk in keep.iterrows():
        b = bld[bld.block_id == bid].reset_index(drop=True)
        rows = tradeoff_front(b, blk.geometry, width=width, lams=[0.0, 10.0, 100.0],
                              return_geoms=True, buffer_mode=buffer_mode)
        for key, r in zip(["shortest", "knee", "fewest"], rows):
            p = out["plans"][key]
            p["roads"] += [coords(l, ox, oy) for l in r["roads"]]
            p["hit"] += [base + i for i in r["hit_ids"]]
            p["hit50"] += [base + i for i in r["hit50_ids"]]
            p["length"] += r["length_m"]
        out["buildings"] += [coords(shapely.simplify(g, 0.2).exterior, ox, oy) for g in b.geometry]
        base += len(b)
    for p in out["plans"].values():
        p["length"] = round(p["length"], 1)

    # Compute structures spared from demolition and marginal cost of avoidance
    short_hits = set(out["plans"]["shortest"]["hit"])
    short_len = out["plans"]["shortest"]["length"]
    for key in ["knee", "fewest"]:
        p = out["plans"][key]
        spared = sorted(short_hits - set(p["hit"]))
        p["saved"] = spared
        p["extra_len"] = round(p["length"] - short_len, 1)
        p["mca"] = round(p["extra_len"] / len(spared), 2) if len(spared) > 0 else 0.0

    w, h = keep.total_bounds[2] - ox, keep.total_bounds[3] - oy
    out["extent"] = [round(w, 1), round(h, 1)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(ROOT / "results" / "r3" / "bengaluru_r3_k1_centred.csv"))
    ap.add_argument("--buffer-mode", choices=["centred", "best"], default="centred",
                    help="buffer mode for re-planned map data")
    ap.add_argument("--slums", nargs="+", default=["2901215039", "2901215043", "2901214096"],
                    help="slum codes to pre-bake for interactive map inspection")
    ap.add_argument("--out", default=str(ROOT / "results" / "r3" / "preview.html"))
    a = ap.parse_args()

    # Determine total input slum polygons dynamically
    chk_path = ROOT / "results" / "r3" / "r3_data_checks.json"
    slums_total = 509
    if chk_path.exists():
        try:
            with open(chk_path) as f:
                slums_total = json.load(f).get("slum_polygons_in_input", 509)
        except Exception:
            pass

    d = pd.read_csv(a.csv)
    d = d[d.error.isna() & d.lam.notna()]
    # Deduplicate redundant rows on canonical key
    d = d.drop_duplicates(subset=["slum_code", "slum_name", "block_id", "width_m", "lam"])
    one = d[(d.width_m == 4.0) & (d.lam == 0.0)]
    summary = dict(slums=int(d.slum_name.nunique()), slums_total=slums_total,
                   blocks=int(one.groupby(["slum_name", "block_id"]).ngroups),
                   buildings=int(one.n_buildings.sum()), inaccessible=int(one.n_inaccessible.sum()))
    agg = d.groupby(["width_m", "lam"])[["length_m", "hit_any", "hit_10pct", "hit_50pct"]].sum().reset_index()
    widths = [dict(width=float(w), **{f"{k}_{tag}": float(agg[(agg.width_m == w) & (agg.lam == lam)][k].iloc[0])
                                      for k in ["length_m", "hit_any", "hit_10pct", "hit_50pct"]
                                      for tag, lam in [("short", 0.0), ("fewest", 100.0)]})
              for w in sorted(agg.width_m.unique())]
    front = [dict(lam=float(r.lam), length_m=float(r.length_m), hit_any=float(r.hit_any), hit_50pct=float(r.hit_50pct))
             for r in agg[agg.width_m == 4.0].itertuples()]
    t = d[d.width_m == 4.0].pivot_table(index=["slum_code", "slum_name", "slum_type"], columns="lam",
                                         values=["n_buildings", "n_inaccessible", "length_m", "hit_any", "hit_50pct"],
                                         aggfunc="sum").reset_index()
    table = [dict(name=str(r[("slum_name", "")]).replace("_", " ").title(), type=str(r[("slum_type", "")]),
                  buildings=int(r[("n_buildings", 0.0)]), inaccessible=int(r[("n_inaccessible", 0.0)]),
                  road_m=float(r[("length_m", 0.0)]), hit=int(r[("hit_any", 0.0)]), hit50=int(r[("hit_50pct", 0.0)]),
                  hit_fewest=int(r[("hit_any", 100.0)]), road_fewest_m=float(r[("length_m", 100.0)]))
             for _, r in t.iterrows()]
    table.sort(key=lambda r: -r["inaccessible"])

    print(f"Baking maps for {len(a.slums)} slums: {a.slums} (buffer_mode={a.buffer_mode})...")
    maps = {}
    for code in a.slums:
        print(f"  generating map for slum {code}...", flush=True)
        maps[str(code)] = map_data(code, buffer_mode=a.buffer_mode)

    default_code = str(a.slums[0])
    data = dict(summary=summary, widths=widths, front=front, table=table,
                maps=maps, map=maps[default_code], default_slum=default_code)
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data, separators=(",", ":")))
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB): {summary}")


if __name__ == "__main__":
    main()
