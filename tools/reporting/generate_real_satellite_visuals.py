"""Generate real satellite imagery figures for mentor evaluation.

Fetches real RGB satellite aerial photographs (ESRI World Imagery, sub-meter zoom 19)
and overlays real detected building footprints, morphological tessellation, and planned road networks.
"""
import math
import urllib.request
import io
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")

import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
import geopandas as gpd
import shapely
from shapely.geometry import box, LineString, MultiLineString, Polygon, MultiPolygon

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from reblock_core import tessellate, build_graph, tradeoff_front, parcel_depth, ROAD

OUT_DIR = ROOT / "results" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def deg2num(lat_deg, lon_deg, zoom):
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def num2deg(xtile, ytile, zoom):
    n = 2.0 ** zoom
    lon_deg = xtile / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * ytile / n)))
    lat_deg = math.degrees(lat_rad)
    return lat_deg, lon_deg


def fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=19):
    """Fetch and stitch real satellite imagery tiles covering bounding box."""
    x_min, y_min = deg2num(lat_max, lon_min, zoom)
    x_max, y_max = deg2num(lat_min, lon_max, zoom)
    x0, x1 = min(x_min, x_max), max(x_min, x_max)
    y0, y1 = min(y_min, y_max), max(y_min, y_max)
    nx = x1 - x0 + 1
    ny = y1 - y0 + 1
    print(f"Fetching {nx}x{ny} = {nx*ny} satellite tiles at zoom {zoom}...")
    stitched = Image.new("RGB", (nx * 256, ny * 256))
    for i, x in enumerate(range(x0, x1 + 1)):
        for j, y in enumerate(range(y0, y1 + 1)):
            url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{zoom}/{y}/{x}"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            try:
                with urllib.request.urlopen(req, timeout=8) as resp:
                    tile = Image.open(io.BytesIO(resp.read()))
                    stitched.paste(tile, (i * 256, j * 256))
            except Exception as e:
                print(f"Tile fetch warning ({x},{y}): {e}")
    top_lat, left_lon = num2deg(x0, y0, zoom)
    bot_lat, right_lon = num2deg(x1 + 1, y1 + 1, zoom)
    return stitched, (left_lon, right_lon, bot_lat, top_lat)


def generate_real_satellite_pipeline():
    """Figure 1: Real satellite imagery + transformation pipeline on Sri Ram Nagar (Bengaluru)."""
    slums = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson")
    sri_slum = slums[slums.Slum_Name == "SRI_RAM_NAGAR"].iloc[0]
    vida = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson")
    sri_bld = vida[vida.Slum_Name == "SRI_RAM_NAGAR"].reset_index(drop=True)

    # Slum bounds in WGS84 with small margin
    b = sri_slum.geometry.bounds
    pad = 0.0003
    lon_min, lat_min, lon_max, lat_max = b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad
    sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=19)

    # Also compute metric UTM geometries for graph algorithms
    sri_slum_utm = gpd.GeoSeries([sri_slum.geometry], crs=4326).to_crs(32643).iloc[0]
    sri_bld_utm = sri_bld.to_crs(32643)

    tess_utm = tessellate(sri_bld_utm, sri_slum_utm)
    tess_wgs = tess_utm.to_crs(4326)

    G_utm, terminals = build_graph(sri_bld_utm, tess_utm, sri_slum_utm)

    # Setup 4-panel figure
    fig, axes = plt.subplots(1, 4, figsize=(22, 5.5), facecolor="#0f172a")

    for ax in axes:
        ax.imshow(sat_img, extent=sat_extent, aspect="equal")
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.axis("off")

    # Panel 1: True Aerial Satellite Photograph
    ax = axes[0]
    bx, by = sri_slum.geometry.exterior.xy
    ax.plot(bx, by, color="#f59e0b", lw=2.5, ls="--", label="Slum Cadastral Boundary")
    ax.set_title("1. Real Satellite Aerial Photograph\nSpace-borne True RGB (ESRI 0.3m/px)", color="#ffffff", fontweight="bold", pad=12)
    leg1 = [
        Line2D([0], [0], color="#f59e0b", lw=2.5, ls="--", label="BBMP Slum Boundary"),
        mpatches.Patch(facecolor="#38bdf8", alpha=0.0, label="True Satellite Ground View")
    ]
    ax.legend(handles=leg1, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    # Panel 2: Detected Footprints over Satellite
    ax = axes[1]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    for _, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.fill(gx, gy, color="#06b6d4", alpha=0.65, edgecolor="#ffffff", lw=1.2)
    ax.set_title(f"2. Detected Satellite Footprints\nGoogle/MS Open Buildings (N={len(sri_bld)})", color="#ffffff", fontweight="bold", pad=12)
    leg2 = [
        mpatches.Patch(facecolor="#06b6d4", edgecolor="#ffffff", label=f"Real Building Roofs ({len(sri_bld)})")
    ]
    ax.legend(handles=leg2, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    # Panel 3: Morphological Cadastral Tessellation
    ax = axes[2]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    for _, r in tess_wgs.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.plot(gx, gy, color="#fbbf24", lw=1.0, ls=":")
        ax.fill(gx, gy, color="#fbbf24", alpha=0.18)
    for _, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.fill(gx, gy, color="#06b6d4", alpha=0.75, edgecolor="#ffffff", lw=0.8)
        c = r.geometry.centroid
        ax.plot(c.x, c.y, "o", color="#f43f5e", ms=3.5)
    ax.set_title("3. Morphological Voronoi Parcels\nCentroid Seeds -> Cadastral Demarcations", color="#ffffff", fontweight="bold", pad=12)
    leg3 = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#f43f5e", markersize=5, label="Centroid Seed Site"),
        Line2D([0], [0], color="#fbbf24", lw=1.2, ls=":", label="Voronoi Parcel Boundary"),
    ]
    ax.legend(handles=leg3, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    # Panel 4: Candidate Corridor Network on Satellite
    ax = axes[3]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    for _, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.fill(gx, gy, color="#94a3b8", alpha=0.45, edgecolor="#cbd5e1", lw=0.6)
    # Convert dual graph edges from UTM back to WGS84 for plotting
    lines_utm = []
    roots_utm = [n for n in G_utm.neighbors(ROAD)] if ROAD in G_utm else []
    for u, v in G_utm.edges():
        if u != ROAD and v != ROAD:
            lines_utm.append(LineString([u, v]))
    if lines_utm:
        lines_wgs = gpd.GeoSeries(lines_utm, crs=32643).to_crs(4326)
        for geom in lines_wgs:
            gx, gy = geom.xy
            ax.plot(gx, gy, color="#38bdf8", lw=1.4, alpha=0.85)
    if roots_utm:
        roots_wgs = gpd.GeoSeries([shapely.geometry.Point(r) for r in roots_utm], crs=32643).to_crs(4326)
        for pt in roots_wgs:
            ax.plot(pt.x, pt.y, "s", color="#e11d48", ms=6)

    ax.set_title("4. Planar Dual Corridor Network\nCandidate Streets through Interstitial Gaps", color="#ffffff", fontweight="bold", pad=12)
    leg4 = [
        Line2D([0], [0], color="#38bdf8", lw=1.6, label="Candidate Road Corridor"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#e11d48", markersize=6, label="External Street Roots (S)"),
    ]
    ax.legend(handles=leg4, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    plt.tight_layout()
    fig_path = OUT_DIR / "real_satellite_pipeline_sri_ram_nagar.png"
    plt.savefig(fig_path, dpi=250, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close()
    print(f"Saved: {fig_path}")


def generate_real_satellite_models_sri_ram_nagar():
    """Figure 2: Road planning models running directly on real satellite photo (Sri Ram Nagar)."""
    slums = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson")
    sri_slum = slums[slums.Slum_Name == "SRI_RAM_NAGAR"].iloc[0]
    vida = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson")
    sri_bld = vida[vida.Slum_Name == "SRI_RAM_NAGAR"].reset_index(drop=True)

    b = sri_slum.geometry.bounds
    pad = 0.0003
    lon_min, lat_min, lon_max, lat_max = b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad
    sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=19)

    sri_slum_utm = gpd.GeoSeries([sri_slum.geometry], crs=4326).to_crs(32643).iloc[0]
    sri_bld_utm = sri_bld.to_crs(32643)

    # Solve Shortest (lam=0) vs Displacement-Aware (lam=10)
    rows = tradeoff_front(sri_bld_utm, sri_slum_utm, width=4.0, lams=[0.0, 10.0], return_geoms=True)
    r_short, r_aware = rows[0], rows[1]

    # Convert road lines and buffers to WGS84 for plotting
    roads_short_wgs = gpd.GeoSeries(r_short["roads"], crs=32643).to_crs(4326)
    roads_aware_wgs = gpd.GeoSeries(r_aware["roads"], crs=32643).to_crs(4326)

    # 4.0m buffers in UTM then to WGS84
    buf_short = shapely.buffer(MultiLineString(r_short["roads"]), 2.0, cap_style="flat")
    buf_short_wgs = gpd.GeoSeries([buf_short], crs=32643).to_crs(4326).iloc[0]

    buf_aware = shapely.buffer(MultiLineString(r_aware["roads"]), 2.0, cap_style="flat")
    buf_aware_wgs = gpd.GeoSeries([buf_aware], crs=32643).to_crs(4326).iloc[0]

    hit_short = set(r_short["hit_ids"])
    hit_aware = set(r_aware["hit_ids"])
    spared = hit_short - hit_aware

    fig, axes = plt.subplots(1, 3, figsize=(18, 5.8), facecolor="#0f172a")

    for ax in axes:
        ax.imshow(sat_img, extent=sat_extent, aspect="equal")
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.axis("off")

    bx, by = sri_slum.geometry.exterior.xy

    # Panel 1: Satellite Aerial Baseline
    ax = axes[0]
    ax.plot(bx, by, color="#f59e0b", lw=2.5, ls="--")
    for _, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.fill(gx, gy, color="#06b6d4", alpha=0.75, edgecolor="#ffffff", lw=1.0)
    ax.set_title("1. Real Informal Settlement Aerial Baseline\nSri Ram Nagar (Bengaluru, 45 Structures)", color="#ffffff", fontweight="bold", pad=12)
    leg1 = [
        Line2D([0], [0], color="#f59e0b", lw=2.5, ls="--", label="BBMP Slum Perimeter"),
        mpatches.Patch(facecolor="#06b6d4", edgecolor="#ffffff", label="Real Dwelling Roofs (45)"),
    ]
    ax.legend(handles=leg1, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    # Panel 2: Model 2A - Shortest Steiner on Satellite
    ax = axes[1]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    # Buffer
    for sub in getattr(buf_short_wgs, "geoms", [buf_short_wgs]):
        gx, gy = sub.exterior.xy
        ax.fill(gx, gy, color="#ef4444", alpha=0.30)
    # Buildings
    for i, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        col = "#ef4444" if i in hit_short else "#10b981"
        ax.fill(gx, gy, color=col, alpha=0.85, edgecolor="#ffffff", lw=1.0)
    # Roads
    for geom in roads_short_wgs:
        gx, gy = geom.xy
        ax.plot(gx, gy, color="#38bdf8", lw=2.6)
    ax.set_title(f"2. Model 2A: Shortest Steiner (λ=0)\nRoad: {r_short['length_m']:.1f}m · Demolitions: {len(hit_short)}/45 ({len(hit_short)/len(sri_bld)*100:.1f}%)",
                 color="#38bdf8", fontweight="bold", pad=12)
    leg2 = [
        Line2D([0], [0], color="#38bdf8", lw=2.6, label="Shortest Road Backbone"),
        mpatches.Patch(facecolor="#ef4444", edgecolor="#ffffff", label=f"Demolished Roofs ({len(hit_short)})"),
        mpatches.Patch(facecolor="#10b981", edgecolor="#ffffff", label=f"Untouched Roofs ({len(sri_bld)-len(hit_short)})"),
    ]
    ax.legend(handles=leg2, loc="lower center", bbox_to_anchor=(0.5, -0.15), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.5)

    # Panel 3: Model 2B - Displacement-Aware Steiner on Satellite
    ax = axes[2]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    # Buffer
    for sub in getattr(buf_aware_wgs, "geoms", [buf_aware_wgs]):
        gx, gy = sub.exterior.xy
        ax.fill(gx, gy, color="#10b981", alpha=0.25)
    # Buildings
    for i, r in sri_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        if i in spared:
            col = "#f59e0b"  # Spared from demolition!
        elif i in hit_aware:
            col = "#ef4444"
        else:
            col = "#10b981"
        ax.fill(gx, gy, color=col, alpha=0.90, edgecolor="#ffffff", lw=1.1)
    # Roads
    for geom in roads_aware_wgs:
        gx, gy = geom.xy
        ax.plot(gx, gy, color="#10b981", lw=2.6)
    ax.set_title(f"3. Model 2B: Displacement-Aware (λ=10)\nRoad: {r_aware['length_m']:.1f}m · Demolitions: {len(hit_aware)}/45 ({len(hit_aware)/len(sri_bld)*100:.1f}%)\n★ {len(spared)} Real Homes Spared from Eviction!",
                 color="#10b981", fontweight="bold", pad=12)
    leg3 = [
        Line2D([0], [0], color="#10b981", lw=2.6, label="Displacement-Aware Road"),
        mpatches.Patch(facecolor="#f59e0b", edgecolor="#ffffff", label=f"★ Spared from Demolition ({len(spared)})"),
        mpatches.Patch(facecolor="#ef4444", edgecolor="#ffffff", label=f"Demolished Roofs ({len(hit_aware)})"),
        mpatches.Patch(facecolor="#10b981", edgecolor="#ffffff", label="Untouched"),
    ]
    ax.legend(handles=leg3, loc="lower center", bbox_to_anchor=(0.5, -0.19), frameon=True, facecolor="#1e293b", edgecolor="#475569", labelcolor="white", fontsize=8.2)

    plt.tight_layout()
    fig_path = OUT_DIR / "real_satellite_models_sri_ram_nagar.png"
    plt.savefig(fig_path, dpi=250, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close()
    print(f"Saved: {fig_path}")


def generate_real_satellite_ks_garden():
    """Figure 3: City-Scale Slum (KS Garden, 331 buildings) on real satellite imagery."""
    slums = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson")
    ks_slum = slums[slums.Slum_Name == "KS_GARDEN"].iloc[0]
    vida = gpd.read_file(ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson")
    ks_bld = vida[vida.Slum_Name == "KS_GARDEN"].reset_index(drop=True)

    b = ks_slum.geometry.bounds
    pad = 0.0004
    lon_min, lat_min, lon_max, lat_max = b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad
    sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=18)

    ks_slum_utm = gpd.GeoSeries([ks_slum.geometry], crs=4326).to_crs(32643).iloc[0]
    ks_bld_utm = ks_bld.to_crs(32643)

    rows = tradeoff_front(ks_bld_utm, ks_slum_utm, width=4.0, lams=[0.0, 10.0], return_geoms=True)
    r_aware = rows[1]
    roads_aware_wgs = gpd.GeoSeries(r_aware["roads"], crs=32643).to_crs(4326)

    fig, axes = plt.subplots(1, 2, figsize=(16, 7.0), facecolor="#0f172a")

    for ax in axes:
        ax.imshow(sat_img, extent=sat_extent, aspect="equal")
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.axis("off")

    bx, by = ks_slum.geometry.exterior.xy

    # Left: Real satellite aerial with building footprints
    ax = axes[0]
    ax.plot(bx, by, color="#f59e0b", lw=2.5, ls="--")
    for _, r in ks_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        ax.fill(gx, gy, color="#06b6d4", alpha=0.70, edgecolor="#ffffff", lw=0.6)
    ax.set_title(f"Real Satellite Aerial View: KS Garden (Bengaluru)\n{len(ks_bld)} Informal Dwelling Footprints Detected from Space",
                 color="#ffffff", fontweight="bold", pad=12)

    # Right: Displacement-Aware Planned Reblocking Network
    ax = axes[1]
    ax.plot(bx, by, color="#f59e0b", lw=2.0, ls="--")
    hit_ids = set(r_aware["hit_ids"])
    for i, r in ks_bld.iterrows():
        gx, gy = r.geometry.exterior.xy
        col = "#ef4444" if i in hit_ids else "#10b981"
        ax.fill(gx, gy, color=col, alpha=0.80, edgecolor="#ffffff", lw=0.6)
    for geom in roads_aware_wgs:
        gx, gy = geom.xy
        ax.plot(gx, gy, color="#fbbf24", lw=2.4)
    ax.set_title(f"Displacement-Aware Road Network Overlaid on Satellite\nRoad: {r_aware['length_m']:.1f}m · Touched: {len(hit_ids)}/{len(ks_bld)} ({len(hit_ids)/len(ks_bld)*100:.1f}%)",
                 color="#fbbf24", fontweight="bold", pad=12)

    plt.tight_layout()
    fig_path = OUT_DIR / "real_satellite_slum_ks_garden.png"
    plt.savefig(fig_path, dpi=250, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close()
    print(f"Saved: {fig_path}")


if __name__ == "__main__":
    generate_real_satellite_pipeline()
    generate_real_satellite_models_sri_ram_nagar()
    generate_real_satellite_ks_garden()

