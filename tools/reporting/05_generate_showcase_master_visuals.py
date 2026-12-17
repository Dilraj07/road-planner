"""Generate master showcase figures with standardized 4-color architectural cartography.

Outputs (when corresponding source datasets exist):
1. results/figures/showcase_benchmark_capetown2.png
2. results/figures/showcase_benchmark_mumbai.png
3. results/figures/showcase_policy_k1_vs_k2.png
4. results/figures/showcase_real_satellite_bengaluru.png
"""
from __future__ import annotations

import csv
import importlib
import math
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import ImageEnhance
import shapely
from shapely.geometry import LineString, MultiPolygon, Polygon

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from geometry_audit import VEHICLE_PROFILES, build_swept_path_polygon, make_flat_road_buffer  # noqa: E402
from metrics import TIER_COLORS, TIER_LABELS, TIER_ORDER, evaluate_polygon_human_impact  # noqa: E402
_r1 = importlib.import_module("03_r1_windows")  # noqa: E402
WINDOWS, fit_transform, import_tsinghua, load_mg, read_shp, structure_hits = (
    _r1.WINDOWS, _r1.fit_transform, _r1.import_tsinghua, _r1.load_mg, _r1.read_shp, _r1.structure_hits
)
from exact_steiner import solve_group_steiner  # noqa: E402
from reblock_core import tradeoff_front  # noqa: E402

OUT_DIR = ROOT / "results" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

C_BG = "#ffffff"
C_PANEL_BG = "#f8fafc"
C_BORDER = "#cbd5e1"
C_NAVY = "#0f2942"
C_SLATE = "#1e293b"
C_BLUE = "#2563eb"
C_AMBER = "#d97706"
C_GREEN = "#059669"
C_GREY_LIGHT = "#e2e8f0"
C_GREY_MID = "#94a3b8"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "figure.titlesize": 13,
    "figure.dpi": 250,
})


def _plot_polygon(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "Polygon" and not part.is_empty:
            gx, gy = part.exterior.xy
            ax.fill(gx, gy, **kwargs)


def _plot_4color_buildings(ax, bldgs_gdf: gpd.GeoDataFrame, impacts: list[dict], lw: float = 0.7) -> None:
    impact_map = {item["bldg_idx"]: item for item in impacts}
    for idx, geom in enumerate(bldgs_gdf.geometry):
        if geom is None or geom.is_empty:
            continue
        tier = impact_map.get(idx, {}).get("tier", "none")
        col = TIER_COLORS[tier]
        _plot_polygon(ax, geom, color=col, alpha=0.88, edgecolor="#0f172a", lw=lw, zorder=3)


def _tier_legend_patches(tier_counts: dict[str, int]) -> list[mpatches.Patch]:
    return [
        mpatches.Patch(
            facecolor=TIER_COLORS[t],
            edgecolor="#0f172a",
            label=f"{TIER_LABELS[t]} ({tier_counts.get(t, 0)})",
        )
        for t in TIER_ORDER
    ]


def draw_hierarchical_network(
    ax,
    spine_lines: list[LineString],
    spur_lines: list[LineString] = (),
    *,
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
) -> None:
    """Render 4 m vehicular spine as a solid prominent ribbon and 1.5 m spurs as thin dashed lines."""
    for ln in spine_lines:
        if ln is None or ln.is_empty:
            continue
        buf = make_flat_road_buffer(ln, vehicular_width_m, offset_mode="center")
        _plot_polygon(ax, buf, color="#1d4ed8", alpha=0.22, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#1e3a8a", lw=3.0, solid_capstyle="round", zorder=4)

    for ln in spur_lines:
        if ln is None or ln.is_empty:
            continue
        buf = make_flat_road_buffer(ln, pedestrian_width_m, offset_mode="center")
        _plot_polygon(ax, buf, color="#0f766e", alpha=0.14, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#0f766e", lw=1.2, ls="--", zorder=4)


def generate_benchmark_figure(slum_key: str, out_name: str, title_name: str, n_expected: int):
    """Generate 4-panel benchmark comparison: Baseline, DRL, Shortest Steiner, Displacement-Aware."""
    repo_dir = ROOT / "road-planning-for-slums"
    if not repo_dir.exists():
        print(f"Skipping {out_name}: {repo_dir} not found.")
        return None

    import_tsinghua(str(repo_dir))
    shp, has_struct, merc = WINDOWS[slum_key]
    mg = load_mg(slum_key)
    polys = read_shp(shp)
    s, t, rms = fit_transform(mg, polys)
    to_m = lambda x, y, s=s, t=t, merc=merc: ((s * x + t[0]) * merc, (s * y + t[1]) * merc)
    scale_m = s * merc

    structures = [shapely.affinity.scale(p, merc, merc, origin=(0, 0)) for p in polys]
    bldgs_gdf = gpd.GeoDataFrame(geometry=structures, crs="EPSG:32643")  # local metric plane
    stree = shapely.STRtree(structures)
    roots = set(mg.road_nodes)
    cand = [e for e in mg.myedges() if not e.road]
    xy = [((e.nodes[0].x, e.nodes[0].y), (e.nodes[1].x, e.nodes[1].y)) for e in cand]
    lengths_m = [mg.G[e.nodes[0]][e.nodes[1]]["weight"] * scale_m for e in cand]
    groups = [set(f.nodes) for f in mg.interior_parcels]
    init_roads = [LineString([to_m(e.nodes[0].x, e.nodes[0].y), to_m(e.nodes[1].x, e.nodes[1].y)]) for e in mg.road_edges]
    vehicle = VEHICLE_PROFILES["mini_fire_tender"]

    # 1. Shortest Steiner
    sol_len = solve_group_steiner([e.nodes for e in cand], lengths_m, roots, groups)
    steiner_len_edges = [(to_m(*xy[i][0]), to_m(*xy[i][1])) for i in sol_len["chosen"]]
    len_lines = [LineString([p, q]) for p, q in steiner_len_edges]
    len_poly = build_swept_path_polygon(len_lines, vehicle)
    len_impact = evaluate_polygon_human_impact(len_poly, bldgs_gdf)
    len_m_steiner = sum(math.dist(p, q) for p, q in steiner_len_edges)

    # 2. Displacement-Aware Steiner
    hits_per_edge = [structure_hits([(to_m(*p), to_m(*q))], structures, 4.0, stree) for p, q in xy]
    costs_hit = [len(h) * 1000.0 + L for h, L in zip(hits_per_edge, lengths_m)]
    sol_hit = solve_group_steiner([e.nodes for e in cand], costs_hit, roots, groups)
    steiner_hit_edges = [(to_m(*xy[i][0]), to_m(*xy[i][1])) for i in sol_hit["chosen"]]
    hit_lines = [LineString([p, q]) for p, q in steiner_hit_edges]
    hit_poly = build_swept_path_polygon(hit_lines, vehicle)
    hit_impact = evaluate_polygon_human_impact(hit_poly, bldgs_gdf)
    len_m_minhit = sum(math.dist(p, q) for p, q in steiner_hit_edges)

    # 3. DRL Plan (optional)
    drl_csv = ROOT / "results" / "drl" / "transfer_plans" / f"{slum_key}_transfer_epworth_seed0" / "plan_edges.csv"
    drl_conn, drl_after = [], []
    if drl_csv.exists():
        with open(drl_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["is_initial_road"] == "0" and row["build_order"]:
                    p0 = to_m(float(row["x0"]), float(row["y0"]))
                    p1 = to_m(float(row["x1"]), float(row["y1"]))
                    (drl_conn if row["stage"] == "connecting" else drl_after).append((p0, p1))
    drl_all = drl_conn + drl_after
    drl_lines = [LineString([p, q]) for p, q in drl_all]
    drl_poly = build_swept_path_polygon(drl_lines, vehicle) if drl_lines else Polygon()
    drl_impact = evaluate_polygon_human_impact(drl_poly, bldgs_gdf) if drl_lines else None
    len_m_drl = sum(math.dist(p, q) for p, q in drl_all)

    all_pts = np.array([c for g in structures for c in g.exterior.coords])
    pad = 5.0
    xmin, ymin = all_pts.min(0) - pad
    xmax, ymax = all_pts.max(0) + pad

    fig, axes = plt.subplots(1, 4, figsize=(22, 5.8), facecolor=C_BG)
    for ax in axes:
        ax.set_facecolor(C_PANEL_BG)
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect("equal")
        for spine in ax.spines.values():
            spine.set_color(C_BORDER)
            spine.set_linewidth(1.0)
        ax.set_xticks([])
        ax.set_yticks([])

    # Panel 1: Baseline
    ax = axes[0]
    for r in init_roads:
        rx, ry = r.xy
        ax.plot(rx, ry, color=C_NAVY, lw=3.2)
    for p, q in xy:
        p_m, q_m = to_m(*p), to_m(*q)
        ax.plot([p_m[0], q_m[0]], [p_m[1], q_m[1]], color=C_GREY_LIGHT, lw=0.9, ls=":")
    for g in structures:
        _plot_polygon(ax, g, color=C_SLATE, alpha=0.85, edgecolor=C_NAVY, lw=0.7)
    ax.set_title(f"1. Settlement Baseline\n{title_name} ({len(structures)} Structures)", fontweight="bold", color=C_NAVY, pad=12)

    # Panel 2: DRL
    ax = axes[1]
    for r in init_roads:
        rx, ry = r.xy
        ax.plot(rx, ry, color=C_NAVY, lw=2.5)
    if drl_impact is not None:
        _plot_polygon(ax, drl_poly, color=C_AMBER, alpha=0.20, zorder=2)
        _plot_4color_buildings(ax, bldgs_gdf, drl_impact.building_impacts)
        for p, q in drl_conn:
            ax.plot([p[0], q[0]], [p[1], q[1]], color=C_NAVY, lw=2.4, zorder=4)
        for p, q in drl_after:
            ax.plot([p[0], q[0]], [p[1], q[1]], color="#ea580c", lw=1.4, ls="--", zorder=4)
        ax.set_title(
            f"2. Model 1: Deep RL (KDD 2023)\n"
            f"Road: {len_m_drl:.1f}m · Severe: {drl_impact.n_severe}/{len(structures)} · Lost: {drl_impact.destroyed_area_m2:.1f} m²",
            fontweight="bold", color="#991b1b", pad=12,
        )
        ax.legend(handles=_tier_legend_patches(drl_impact.tier_counts), loc="lower center", bbox_to_anchor=(0.5, -0.22), frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=7.8)
    else:
        ax.text(0.5, 0.5, "DRL plan CSV unavailable", transform=ax.transAxes, ha="center", va="center", color=C_SLATE)
        ax.set_title("2. Model 1: Deep RL (Unavailable)", fontweight="bold", color=C_SLATE, pad=12)

    # Panel 3: Shortest Steiner
    ax = axes[2]
    for r in init_roads:
        rx, ry = r.xy
        ax.plot(rx, ry, color=C_NAVY, lw=2.5)
    _plot_polygon(ax, len_poly, color=C_BLUE, alpha=0.20, zorder=2)
    _plot_4color_buildings(ax, bldgs_gdf, len_impact.building_impacts)
    for p, q in steiner_len_edges:
        ax.plot([p[0], q[0]], [p[1], q[1]], color=C_BLUE, lw=2.6, zorder=4)
    ax.set_title(
        f"3. Model 2A: Shortest Steiner (λ=0)\n"
        f"Road: {len_m_steiner:.1f}m · Severe: {len_impact.n_severe}/{len(structures)} · Lost: {len_impact.destroyed_area_m2:.1f} m²",
        fontweight="bold", color=C_BLUE, pad=12,
    )
    ax.legend(handles=_tier_legend_patches(len_impact.tier_counts), loc="lower center", bbox_to_anchor=(0.5, -0.22), frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=7.8)

    # Panel 4: Displacement-Aware Steiner
    ax = axes[3]
    for r in init_roads:
        rx, ry = r.xy
        ax.plot(rx, ry, color=C_NAVY, lw=2.5)
    _plot_polygon(ax, hit_poly, color=C_GREEN, alpha=0.20, zorder=2)
    _plot_4color_buildings(ax, bldgs_gdf, hit_impact.building_impacts)
    for p, q in steiner_hit_edges:
        ax.plot([p[0], q[0]], [p[1], q[1]], color=C_GREEN, lw=2.6, zorder=4)
    ax.set_title(
        f"4. Model 2B: Displacement-Aware\n"
        f"Road: {len_m_minhit:.1f}m · Severe: {hit_impact.n_severe}/{len(structures)} · Lost: {hit_impact.destroyed_area_m2:.1f} m²",
        fontweight="bold", color=C_GREEN, pad=12,
    )
    ax.legend(handles=_tier_legend_patches(hit_impact.tier_counts), loc="lower center", bbox_to_anchor=(0.5, -0.22), frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=7.8)

    plt.tight_layout()
    fig_path = OUT_DIR / out_name
    plt.savefig(fig_path, dpi=260, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig_path}")
    return fig_path


def generate_k1_vs_k2_policy_revolution():
    """Figure 3: Policy Revolution - Universal Frontage (k=1) vs Courtyard Access (k<=2)."""
    slums_path = ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson"
    vida_path = ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson"
    if not slums_path.exists() or not vida_path.exists():
        print(f"Skipping showcase_policy_k1_vs_k2.png: missing {slums_path} or {vida_path}.")
        return None

    slums = gpd.read_file(slums_path)
    sri_slum = slums[slums.Slum_Name == "SRI_RAM_NAGAR"].to_crs(32643).iloc[0].geometry
    vida = gpd.read_file(vida_path)
    sri_bld = vida[vida.Slum_Name == "SRI_RAM_NAGAR"].to_crs(32643).reset_index(drop=True)

    rows_k1 = tradeoff_front(sri_bld, sri_slum, width=4.0, max_k=1, lams=[0.0], return_geoms=True)
    rows_k2 = tradeoff_front(sri_bld, sri_slum, width=4.0, max_k=2, lams=[0.0], return_geoms=True)
    r1, r2 = rows_k1[0], rows_k2[0]

    vehicle = VEHICLE_PROFILES["mini_fire_tender"]
    poly1 = build_swept_path_polygon(r1["roads"], vehicle)
    poly2 = build_swept_path_polygon(r2["roads"], vehicle)
    imp1 = evaluate_polygon_human_impact(poly1, sri_bld)
    imp2 = evaluate_polygon_human_impact(poly2, sri_bld)

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5), facecolor=C_BG)
    for ax in axes:
        ax.set_facecolor(C_PANEL_BG)
        ax.set_aspect("equal")
        for spine in ax.spines.values():
            spine.set_color(C_BORDER)
            spine.set_linewidth(1.0)
        ax.set_xticks([])
        ax.set_yticks([])

    bx, by = sri_slum.exterior.xy

    # Left Panel: k=1
    ax = axes[0]
    ax.plot(bx, by, color=C_NAVY, lw=2.5)
    _plot_polygon(ax, poly1, color=C_BLUE, alpha=0.22, zorder=2)
    _plot_4color_buildings(ax, sri_bld, imp1.building_impacts)
    for r in r1["roads"]:
        rx, ry = r.xy
        ax.plot(rx, ry, color=C_BLUE, lw=2.6, zorder=4)
    ax.set_title(
        f"Regime A: Universal Frontage (k = 1)\n"
        f"New Road: {r1['length_m']:.1f} m · Severe: {imp1.n_severe}/{len(sri_bld)} · Lost: {imp1.destroyed_area_m2:.1f} m²",
        fontweight="bold", color=C_BLUE, pad=12,
    )
    ax.legend(handles=_tier_legend_patches(imp1.tier_counts), loc="lower center", bbox_to_anchor=(0.5, -0.18), frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=8.5)

    # Right Panel: k<=2 vehicular spine
    ax = axes[1]
    ax.plot(bx, by, color=C_NAVY, lw=2.5)
    draw_hierarchical_network(ax, r2["roads"], [], vehicular_width_m=4.0)
    _plot_4color_buildings(ax, sri_bld, imp2.building_impacts)
    ax.set_title(
        f"Regime B: Courtyard & Feeder Spine (k ≤ 2, 4.0 m)\n"
        f"New Road: {r2['length_m']:.1f} m · Severe: {imp2.n_severe}/{len(sri_bld)} · Lost: {imp2.destroyed_area_m2:.1f} m²",
        fontweight="bold", color=C_GREEN, pad=12,
    )
    ax.legend(handles=_tier_legend_patches(imp2.tier_counts), loc="lower center", bbox_to_anchor=(0.5, -0.18), frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=8.5)

    plt.tight_layout()
    fig_path = OUT_DIR / "showcase_policy_k1_vs_k2.png"
    plt.savefig(fig_path, dpi=260, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig_path}")
    return fig_path


def generate_enhanced_satellite_bengaluru():
    """Figure 4: Bengaluru Slum (KS Garden) with 4-color severity cartography."""
    slums_path = ROOT / "data" / "raw" / "bengaluru" / "slum_candidates_imagery_check.geojson"
    vida_path = ROOT / "data" / "raw" / "bengaluru" / "vida_candidates_imagery_check.geojson"
    if not slums_path.exists() or not vida_path.exists():
        print(f"Skipping showcase_real_satellite_bengaluru.png: missing {slums_path} or {vida_path}.")
        return None

    fetch_satellite_image = importlib.import_module("05_generate_real_satellite_visuals").fetch_satellite_image

    slums = gpd.read_file(slums_path)
    s = slums[slums.Slum_Name == "KS_GARDEN"].iloc[0]
    vida = gpd.read_file(vida_path)
    ks_bld = vida[vida.Slum_Name == "KS_GARDEN"].reset_index(drop=True)

    b = s.geometry.bounds
    pad = 0.0003
    lon_min, lat_min, lon_max, lat_max = b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad

    sat_img_enhanced = None
    sat_extent = None
    try:
        sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=19)
        if sat_img.getbbox() is not None:
            sat_img_enhanced = ImageEnhance.Contrast(ImageEnhance.Brightness(sat_img).enhance(1.15)).enhance(1.20)
        else:
            print("Satellite imagery returned empty tiles; rendering clean vector map.")
    except Exception as exc:
        print(f"Satellite imagery unavailable ({exc}); rendering clean vector map.")

    s_utm = gpd.GeoSeries([s.geometry], crs=4326).to_crs(32643).iloc[0]
    ks_bld_utm = ks_bld.to_crs(32643)
    rows = tradeoff_front(ks_bld_utm, s_utm, width=4.0, lams=[10.0], return_geoms=True)
    r = rows[0]

    vehicle = VEHICLE_PROFILES["mini_fire_tender"]
    swept_utm = build_swept_path_polygon(r["roads"], vehicle)
    impact = evaluate_polygon_human_impact(swept_utm, ks_bld_utm)

    roads_wgs = gpd.GeoSeries(r["roads"], crs=32643).to_crs(4326)
    swept_wgs = gpd.GeoSeries([swept_utm], crs=32643).to_crs(4326).iloc[0]

    fig, ax = plt.subplots(figsize=(11, 7.5), facecolor=C_BG)
    if sat_img_enhanced is not None and sat_extent is not None:
        ax.imshow(sat_img_enhanced, extent=sat_extent, aspect="equal")
    else:
        ax.set_facecolor(C_PANEL_BG)
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.axis("off")

    bx, by = s.geometry.exterior.xy
    ax.plot(bx, by, color="#f59e0b", lw=3.0, ls="--", label="BBMP Slum Boundary (KS Garden)")
    _plot_polygon(ax, swept_wgs, color="#facc15", alpha=0.25, zorder=2)
    _plot_4color_buildings(ax, ks_bld, impact.building_impacts, lw=0.9)

    for geom in roads_wgs:
        gx, gy = geom.xy
        ax.plot(gx, gy, color="#facc15", lw=3.0, solid_capstyle="round", zorder=4)

    ax.set_title(
        f"KS Garden (Bengaluru): 4-Color Architectural Severity ({len(ks_bld)} Dwellings)\n"
        f"Road: {r['length_m']:.1f} m · Severe: {impact.n_severe} · Lost Area: {impact.destroyed_area_m2:.1f} m²",
        fontweight="bold", color=C_NAVY, pad=14, fontsize=12,
    )
    leg = [Line2D([0], [0], color="#f59e0b", lw=3.0, ls="--", label="BBMP Slum Boundary")] + _tier_legend_patches(impact.tier_counts)
    ax.legend(handles=leg, loc="lower right", frameon=True, facecolor="#ffffff", edgecolor=C_BORDER, fontsize=8.5)

    plt.tight_layout()
    fig_path = OUT_DIR / "showcase_real_satellite_bengaluru.png"
    plt.savefig(fig_path, dpi=260, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig_path}")
    return fig_path


if __name__ == "__main__":
    generate_benchmark_figure("CapeTown2", "showcase_benchmark_capetown2.png", "Cape Town 2 (South Africa)", 59)
    generate_benchmark_figure("india", "showcase_benchmark_mumbai.png", "Mumbai (India)", 88)
    generate_k1_vs_k2_policy_revolution()
    generate_enhanced_satellite_bengaluru()
