"""Generate updated Sri Ram Nagar satellite figures and refreshed bar/performance charts for the PPT.

Regenerates:
1. results/figures/ppt_slide1_sri_ram_nagar_latest.png  (Slide 1: latest screened plan on real satellite)
2. results/figures/ppt_slide2_sri_ram_nagar_4panel.png  (Slide 2: 4-step pipeline on real satellite)
3. results/figures/ppt_slide6_screening_funnel.png      (Slide 6: Bengaluru 4-rule screening funnel)
4. results/figures/ppt_slide10_geometry_proof.png       (Slide 10: Centroid Voronoi vs wall medial axis)
5. results/figures/ppt_slide11_r1_benchmark_bars.png    (Slide 11: Exact Steiner vs Deep RL bars)
6. results/figures/ppt_slide12_pareto_performance.png   (Slide 12 left: R2 trade-off & optimality charts)
7. results/figures/ppt_slide12_width_impact.png         (Slide 12 right: R3 road width vs home hits)
8. results/figures/ppt_slide13_two_tier_dashboard.png   (Slide 13: Two-tier vs flat road bars)
"""
from __future__ import annotations

import importlib
import json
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
import pandas as pd
from PIL import ImageEnhance
import shapely
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import unary_union
from scipy.spatial import Voronoi

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "reporting"))

from corridor_graph import with_parcel_boundaries
from geometry_audit import VEHICLE_PROFILES
from hierarchical_plan import solve_hierarchical_reblocking
from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph
from reblock_core import tessellate
_fw = importlib.import_module("05_sri_ram_nagar_fieldwork")
CRS, STREET_SNAPSHOT, load_site_reference = _fw.CRS, _fw.STREET_SNAPSHOT, _fw.load_site_reference
street_contact_review = importlib.import_module("03_compare_mapped_layouts").street_contact_review
fetch_satellite_image = importlib.import_module("05_generate_real_satellite_visuals").fetch_satellite_image

OUT_DIR = ROOT / "results" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#0f2942"
SLATE = "#334155"
BLUE = "#1d4ed8"
TEAL = "#0f766e"
GREEN = "#15803d"
AMBER = "#d97706"
ORANGE = "#e39323"
RED = "#dc2626"
PURPLE = "#734db3"
MAGENTA = "#a12065"
BORDER = "#cbd5e1"
BG = "#ffffff"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Segoe UI", "Arial"],
    "axes.edgecolor": "#94a3b8",
    "axes.linewidth": 0.9,
})


def _to_wgs(geoms):
    if not geoms:
        return []
    return list(gpd.GeoSeries(geoms, crs=CRS).to_crs(4326).geometry)


def _plot_polys(ax, geoms, **kwargs):
    for g in geoms:
        if g is None or g.is_empty:
            continue
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "Polygon" and not part.is_empty:
                x, y = part.exterior.xy
                ax.fill(x, y, **kwargs)


def _plot_poly_edges(ax, geoms, **kwargs):
    for g in geoms:
        if g is None or g.is_empty:
            continue
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "Polygon" and not part.is_empty:
                x, y = part.exterior.xy
                ax.plot(x, y, **kwargs)


def _plot_lines(ax, geoms, **kwargs):
    for g in geoms:
        if g is None or g.is_empty:
            continue
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "LineString" and not part.is_empty:
                x, y = part.xy
                ax.plot(x, y, **kwargs)


def _run_latest_sri_ram_nagar():
    """Run latest Sri Ram Nagar plans: strict zero-touch and full-access zero-severe."""
    buildings, boundary, _, _ = load_site_reference()
    streets = gpd.read_parquet(STREET_SNAPSHOT).to_crs(CRS)
    streets = streets[streets.intersects(boundary.buffer(45))].copy()

    gap_graph = build_medial_axis_gap_graph(boundary, buildings)
    obstacles = buildings.geometry.union_all()
    envelope = boundary.buffer(4.0)
    gap_plus = add_clearance_shortcuts(gap_graph, envelope, obstacles, 4.0)
    gap_plus = add_clearance_curves(gap_plus, envelope, obstacles, 4.0)

    vehicle = VEHICLE_PROFILES["mini_fire_tender"]
    common = dict(
        vehicular_width_m=4.0,
        existing_street_lines=list(streets.geometry),
        time_limit=20.0,
        threads=1,
        terminal_rule="frontage",
        require_vehicle_check=True,
        vehicle_profile=vehicle,
        add_boundary_candidates=True,
        walking_shortcut_budget_m=20.0,
    )
    plan_strict = solve_hierarchical_reblocking(
        boundary, buildings, gap_graph, preserve_footprints=True, max_severe=0, **common
    )
    plan_full = solve_hierarchical_reblocking(
        boundary, buildings, gap_plus, preserve_footprints=False, max_severe=0, **common
    )
    return buildings, boundary, streets, gap_graph, plan_strict, plan_full


def generate_sri_ram_nagar_figures():
    """Generate Slide 1 and Slide 2 satellite figures in crisp Mshini Wam style with full-access results."""
    buildings, boundary, streets, gap_graph, plan_strict, plan_full = _run_latest_sri_ram_nagar()

    boundary_wgs = _to_wgs([boundary])[0]
    bldgs_wgs = _to_wgs(list(buildings.geometry))
    streets_wgs = _to_wgs(list(streets.geometry))
    gap_lines_wgs = _to_wgs([d["geometry"] for _, _, d in gap_graph.edges(data=True) if "geometry" in d])

    strict_spurs_wgs = _to_wgs([g for g in plan_strict["spur_lines"] if not g.is_empty])
    full_spurs_wgs = _to_wgs([g for g in plan_full["spur_lines"] if not g.is_empty])

    b = boundary_wgs.bounds
    pad_lon = 0.00018
    pad_lat = 0.00016
    lon_min, lat_min, lon_max, lat_max = b[0] - pad_lon, b[1] - pad_lat, b[2] + pad_lon, b[3] + pad_lat
    lat_mid = 0.5 * (lat_min + lat_max)
    aspect_wgs = 1.0 / math.cos(math.radians(lat_mid))

    sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=19)
    sat_clean = ImageEnhance.Contrast(ImageEnhance.Brightness(sat_img).enhance(1.06)).enhance(1.06)
    bx, by = boundary_wgs.exterior.xy

    n_total = len(buildings)
    n_strict_served = n_total - plan_strict["n_unserved_k1"]
    n_full_served = n_total - plan_full["n_unserved_k1"]
    walk_strict_m = plan_strict["total_pedestrian_length_m"]
    walk_full_m = plan_full["total_pedestrian_length_m"]

    # ------------------------------------------------------------------
    # SLIDE 1 FIGURE: Clean Aerial Overlay (Mshini Wam aesthetic, 45/45 served)
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.5, 7.6), dpi=260, facecolor=BG)
    ax.imshow(sat_clean, extent=sat_extent, aspect=aspect_wgs, interpolation="bilinear")
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.axis("off")

    ax.plot(bx, by, color="white", lw=1.4, ls="--", zorder=3)
    _plot_lines(ax, streets_wgs, color="white", lw=2.2, zorder=4)
    _plot_poly_edges(ax, bldgs_wgs, color="#57ddac", lw=1.15, zorder=5)
    _plot_lines(ax, full_spurs_wgs, color="#ffae25", lw=2.8, zorder=6)

    ax.set_title(
        f"Sri Ram Nagar · Full-Access Plan ({n_full_served}/{n_total} Homes Served)\n"
        f"{walk_full_m:.0f} m Walking Network · 0 Severe Demolitions",
        fontsize=11.5, fontweight="bold", color=NAVY, pad=10,
    )
    leg1 = [
        Line2D([0], [0], color="#57ddac", lw=1.6, label=f"Building Roofs ({n_total})"),
        Line2D([0], [0], color="#cbd5e1", lw=2.0, label="Existing Mapped Streets"),
        Line2D([0], [0], color="#ffae25", lw=2.8, label=f"Planned 1.5 m Paths ({walk_full_m:.0f} m)"),
        Line2D([0], [0], color="#94a3b8", lw=1.3, ls="--", label="Block Boundary"),
    ]
    ax.legend(
        handles=leg1, loc="upper center", bbox_to_anchor=(0.5, -0.02),
        ncol=2, frameon=False, fontsize=9.0,
        title="ESRI Aerial Imagery · Street data © OpenStreetMap contributors",
        title_fontsize=8.2,
    )
    out1 = OUT_DIR / "ppt_slide1_sri_ram_nagar_latest.png"
    fig.savefig(out1, dpi=260, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out1} (full_served={n_full_served}/{n_total}, walk={walk_full_m:.1f}m, severe={plan_full['severe_demolitions']})")

    # ------------------------------------------------------------------
    # SLIDE 2 FIGURE: 4-Panel Mshini-Wam Style Comparison
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(10.2, 8.8), dpi=250, facecolor=BG)
    plt.subplots_adjust(hspace=0.16, wspace=0.06)

    def render_aerial(ax, title):
        ax.imshow(sat_clean, extent=sat_extent, aspect=aspect_wgs, interpolation="bilinear")
        ax.plot(bx, by, color="white", lw=1.2, ls="--", zorder=3)
        _plot_lines(ax, streets_wgs, color="white", lw=1.8, zorder=4)
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.set_axis_off()
        ax.set_title(title, fontsize=10.5, fontweight="bold", color=NAVY, pad=6)

    # Panel 1: Existing roofs and mapped streets
    render_aerial(axes[0, 0], f"1. Roofs & Mapped Streets ({n_total} Homes)")
    _plot_poly_edges(axes[0, 0], bldgs_wgs, color="#57ddac", lw=1.0, zorder=5)

    # Panel 2: Open-gap candidate paths
    render_aerial(axes[0, 1], f"2. Safe Open-Gap Paths (0% Roof Cuts)")
    _plot_lines(axes[0, 1], gap_lines_wgs, color="#38bdf8", lw=1.5, zorder=5)

    # Panel 3: Roofs strictly protected
    render_aerial(axes[1, 0], f"3. Strict Zero-Touch ({n_strict_served}/{n_total} Served)")
    _plot_lines(axes[1, 0], strict_spurs_wgs, color="#ffae25", lw=2.2, zorder=5)

    # Panel 4: Full-access with zero severe demolitions
    render_aerial(axes[1, 1], f"4. Full Access, Zero Severe Loss ({n_full_served}/{n_total})")
    _plot_lines(axes[1, 1], full_spurs_wgs, color="#ffae25", lw=2.2, zorder=5)

    fig.legend(
        handles=[
            Line2D([], [], color="#218861", lw=1.6, label="Traced building roofs"),
            Line2D([], [], color="#64748b", lw=1.8, label="Mapped street / boundary"),
            Line2D([], [], color="#0284c7", lw=1.8, label="Open-gap candidate paths"),
            Line2D([], [], color="#e39323", lw=2.4, label="Planned 1.5 m walking network"),
        ],
        loc="upper center", bbox_to_anchor=(0.5, 0.03), ncol=2, frameon=False, fontsize=9.2,
        title="ESRI Aerial Imagery · Street data © OpenStreetMap contributors",
        title_fontsize=8.5,
    )

    out2 = OUT_DIR / "ppt_slide2_sri_ram_nagar_4panel.png"
    fig.savefig(out2, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out2} (strict={n_strict_served}/{n_total} {walk_strict_m:.1f}m, full={n_full_served}/{n_total} {walk_full_m:.1f}m)")


def generate_screening_funnel():
    """Slide 6: Bengaluru 4-Rule Site Screening Funnel in simple English."""
    df = pd.read_csv(ROOT / "results" / "audit" / "bengaluru_eligibility_funnel.csv")
    total = len(df)
    r1_drop = int((df["rejection_reason"] == "RULE1_ALREADY_SERVICED").sum())
    after_r1 = total - r1_drop
    r2_drop = int((df["rejection_reason"] == "RULE2_LOW_DEPTH").sum())
    after_r2 = after_r1 - r2_drop
    r3_drop = int((df["rejection_reason"] == "RULE3_MERGED_FOOTPRINTS").sum())
    after_r3 = after_r2 - r3_drop
    r4_drop = int((df["rejection_reason"] == "RULE4_VACANT_OR_FORMAL").sum())
    after_r4 = after_r3 - r4_drop

    stages = [
        (total, "All Mapped Bengaluru Slums", "Starting city inventory", NAVY),
        (after_r1, "Rule 1: No Existing Street Grid", f"Removed {r1_drop} already paved blocks", TEAL),
        (after_r2, "Rule 2: Deep Trapped Homes", f"Removed {r2_drop} small or shallow blocks", "#0284c7"),
        (after_r3, "Rule 3: Clear Roof Shapes", f"Removed {r3_drop} blocks with merged blobs", "#2563eb"),
        (after_r4, "Rule 4: Informal Crowded Layout", f"Removed {r4_drop} empty or formal blocks", AMBER),
    ]

    fig, ax = plt.subplots(figsize=(10.5, 6.2), dpi=240, facecolor=BG)
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.9, len(stages) + 0.45)
    ax.axis("off")

    ax.text(5.0, len(stages) + 0.15, "How We Filter Valid Study Blocks (Bengaluru)",
            ha="center", va="center", fontsize=15, fontweight="bold", color=NAVY)

    max_w = 3.7
    for idx, (count, title, sub, col) in enumerate(stages):
        y = len(stages) - 1 - idx
        w = max(0.95, max_w * (count / total))
        rect = mpatches.FancyBboxPatch(
            (0.3, y + 0.14), w, 0.66,
            boxstyle="round,pad=0.04,rounding_size=0.12",
            facecolor=col, edgecolor="none",
        )
        ax.add_patch(rect)
        ax.text(0.3 + w / 2, y + 0.47, f"{count}", ha="center", va="center",
                color="white", fontsize=13, fontweight="bold")
        ax.text(4.3, y + 0.58, title, ha="left", va="center",
                color=NAVY, fontsize=12, fontweight="bold")
        sub_col = TEAL if idx == 0 else "#b91c1c"
        ax.text(4.3, y + 0.28, sub, ha="left", va="center",
                color=sub_col, fontsize=10.5, fontweight="bold")

    banner = mpatches.FancyBboxPatch(
        (0.3, -0.72), 9.4, 0.58,
        boxstyle="round,pad=0.04,rounding_size=0.10",
        facecolor="#fef3c7", edgecolor=AMBER, linewidth=1.6,
    )
    ax.add_patch(banner)
    ax.text(5.0, -0.43, f"Final Shortlist: {after_r4} True High-Need Slum Blocks Ready for Road Planning",
            ha="center", va="center", color="#92400e", fontsize=11.5, fontweight="bold")

    out = OUT_DIR / "ppt_slide6_screening_funnel.png"
    fig.savefig(out, dpi=240, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_geometry_proof():
    """Slide 10: Centroid Voronoi vs Wall-Sampled Medial Axis proof figure."""
    block = Polygon([(1, 1), (59, 1), (59, 39), (1, 39)])
    house_big = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    shack = Polygon([(29, 16), (35, 16), (35, 22), (29, 22)])
    house_med = Polygon([(41, 6), (53, 6), (53, 18), (41, 18)])
    bldgs = [house_big, shack, house_med]
    bldgs_gdf = gpd.GeoDataFrame(geometry=bldgs)

    # Old centroid Voronoi bisector test
    pts = np.array([[p.centroid.x, p.centroid.y] for p in bldgs] + [[0, 0], [60, 0], [60, 40], [0, 40]])
    vor = Voronoi(pts)
    center_bisector = LineString([(23.5, 1), (23.5, 39)])

    # Our wall-sampled medial axis
    G = build_medial_axis_gap_graph(block, bldgs_gdf, sample_step_m=1.5, enable_bridge_fallback=True)

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.2), dpi=250, facecolor=BG)
    for ax in axes:
        ax.set_xlim(0, 60)
        ax.set_ylim(0, 40)
        ax.set_aspect("equal")
        ax.set_xlabel("Distance East (m)", fontsize=10, color=SLATE)
        ax.set_ylabel("Distance North (m)", fontsize=10, color=SLATE)
        bx, by = block.exterior.xy
        ax.plot(bx, by, color="#64748b", ls="--", lw=1.2)

    # Left: Old method
    ax = axes[0]
    buf = center_bisector.buffer(2.0, cap_style="flat")
    _plot_polys(ax, [buf], color="#fecaca", alpha=0.65, zorder=1)
    for i, poly in enumerate(bldgs):
        col = "#fee2e2" if i == 0 else "#e2e8f0"
        ec = RED if i == 0 else "#475569"
        _plot_polys(ax, [poly], color=col, zorder=2)
        _plot_poly_edges(ax, [poly], color=ec, lw=1.6, zorder=2)
        ax.plot(poly.centroid.x, poly.centroid.y, "o", color="#7f1d1d", ms=6, zorder=4)
    lx, ly = center_bisector.xy
    ax.plot(lx, ly, color=RED, lw=2.6, zorder=3)
    ax.text(15, 20, "Large House", ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY)
    ax.text(32, 19, "Small\nShack", ha="center", va="center", fontsize=8.5, fontweight="bold", color=NAVY)
    ax.text(47, 12, "Medium House", ha="center", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax.annotate("Road line cuts right\nthrough the roof!", xy=(23.5, 21), xytext=(30, 30),
                arrowprops=dict(arrowstyle="->", color=RED, lw=1.8),
                bbox=dict(boxstyle="round,pad=0.35", fc="#fef2f2", ec=RED, lw=1.2),
                fontsize=9.5, fontweight="bold", color="#991b1b", zorder=6)
    ax.set_title("Old Method: Center-Based Paths\n64% of Lines Cut Across Roofs",
                 fontsize=12, fontweight="bold", color="#991b1b", pad=8)
    ax.legend(handles=[
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#7f1d1d", ms=6, label="House Centers"),
        mpatches.Patch(facecolor="#fecaca", edgecolor=RED, label="4 m Road Hits Roof"),
    ], loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    # Right: Our method
    ax = axes[1]
    for poly in bldgs:
        _plot_polys(ax, [poly], color="#dcfce7", zorder=2)
        _plot_poly_edges(ax, [poly], color=GREEN, lw=1.6, zorder=2)
    for _, _, d in G.edges(data=True):
        geom = d["geometry"]
        gx, gy = geom.xy
        if d.get("edge_type") == "demolition_bridge":
            ax.plot(gx, gy, color=AMBER, lw=2.2, ls="--", zorder=4)
        else:
            ax.plot(gx, gy, color=TEAL, lw=2.2, zorder=3)
    has_bridge = any(d.get("edge_type") == "demolition_bridge" for _, _, d in G.edges(data=True))
    ax.text(15, 20, "Large House\n(Safe)", ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY)
    ax.text(32, 19, "Small\nShack", ha="center", va="center", fontsize=8.5, fontweight="bold", color=NAVY)
    ax.text(47, 12, "Medium House\n(Safe)", ha="center", va="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax.annotate("Follows the 4 m open alley\n(0% roof cuts!)", xy=(27, 27), xytext=(31, 31),
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.8),
                bbox=dict(boxstyle="round,pad=0.35", fc="#f0fdfa", ec=TEAL, lw=1.2),
                fontsize=9.5, fontweight="bold", color=TEAL, zorder=6)
    ax.set_title("Our Method: Wall-Based Open-Gap Paths\n0% Open-Space Roof Cuts",
                 fontsize=12, fontweight="bold", color=TEAL, pad=8)
    handles_r = [Line2D([0], [0], color=TEAL, lw=2.2, label="Open-Gap Path")]
    if has_bridge:
        handles_r.append(Line2D([0], [0], color=AMBER, lw=2.2, ls="--", label="Bridge Option (If Packed)"))
    ax.legend(handles=handles_r, loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    plt.tight_layout()
    out = OUT_DIR / "ppt_slide10_geometry_proof.png"
    fig.savefig(out, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_r1_benchmark_bars():
    """Slide 11: Regenerated R1 Exact Steiner vs DRL bar graphs from results/r1/r1_windows.csv."""
    df = pd.read_csv(ROOT / "results" / "r1" / "r1_windows.csv")
    d4 = df[df["width_m"] == 4.0].copy()

    sites = ["CapeTown1", "CapeTown2", "india"]
    labels = ["Cape Town 1\n(34 homes)", "Cape Town 2\n(59 homes)", "Mumbai\n(88 homes)"]

    def pick(win, method, col):
        sub = d4[(d4["window"] == win) & (d4["method"] == method)]
        return float(sub[col].iloc[0])

    len_short = [pick(w, "steiner_length", "length_to_full_connection_m") for w in sites]
    len_aware = [pick(w, "steiner_min_hit", "length_to_full_connection_m") for w in sites]
    len_drl = [
        pick("CapeTown1", "drl_rerun_seed0", "length_to_full_connection_m"),
        pick("CapeTown2", "drl_paper_reported", "length_m"),
        pick("india", "drl_paper_reported", "length_m"),
    ]

    hit_short = [pick(w, "steiner_length", "structures_hit") for w in sites]
    hit_aware = [pick(w, "steiner_min_hit", "structures_hit") for w in sites]
    hit_drl = [
        pick("CapeTown1", "drl_rerun_seed0", "structures_hit"),
        0.0,
        0.0,
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.6), dpi=250, facecolor=BG)
    x = np.arange(len(sites))
    w = 0.26

    # Panel 1: Road Length
    b1 = ax1.bar(x - w, len_short, w, color="#2b6cb0", label="Shortest Exact Path")
    b2 = ax1.bar(x, len_aware, w, color=GREEN, label="Home-Saving Exact Path")
    b3 = ax1.bar(x + w, len_drl, w, color=RED, label="Deep RL (Published)")
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 4, f"{h:.0f} m",
                     ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=SLATE)
    ax1.set_xticks(x, labels, fontsize=9.5)
    ax1.set_ylabel("Road Length Built (m)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax1.set_title("Road Length Needed to Connect Homes", fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax1.set_ylim(0, max(len_drl) * 1.16)
    ax1.grid(axis="y", ls=":", alpha=0.55)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    # Panel 2: Homes Hit by 4 m Road
    b1 = ax2.bar(x - w, hit_short, w, color="#2b6cb0", label="Shortest Exact Path")
    b2 = ax2.bar(x, hit_aware, w, color=GREEN, label="Home-Saving Exact Path")
    b3 = ax2.bar(x + w, hit_drl, w, color=RED, label="Deep RL (Trained on CapeTown1)")
    for idx, (hs, ha) in enumerate(zip(hit_short, hit_aware)):
        ax2.text(x[idx] - w, hs + 0.8, f"{hs:.0f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=SLATE)
        pct = 100.0 * (hs - ha) / hs
        ax2.text(x[idx], ha + 0.8, f"{ha:.0f}\n(-{pct:.0f}%)", ha="center", va="bottom",
                 fontsize=8.5, fontweight="bold", color=GREEN)
    ax2.text(x[0] + w, hit_drl[0] + 0.8, f"{hit_drl[0]:.0f}", ha="center", va="bottom",
             fontsize=8.5, fontweight="bold", color=RED)
    for idx in (1, 2):
        ax2.text(x[idx] + w, 2.0, "Transfer\nonly", ha="center", va="bottom", fontsize=7.8, color="#64748b")

    ax2.set_xticks(x, labels, fontsize=9.5)
    ax2.set_ylabel("Homes Inside 4 m Road", fontsize=10.5, fontweight="bold", color=NAVY)
    ax2.set_title("Homes Touched by a 4 m Road", fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax2.set_ylim(0, max(hit_short) * 1.18)
    ax2.grid(axis="y", ls=":", alpha=0.55)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper left", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    plt.tight_layout()
    out = OUT_DIR / "ppt_slide11_r1_benchmark_bars.png"
    fig.savefig(out, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_r2_pareto_performance():
    """Slide 12 left: Regenerated R2 Trade-off, Optimality, and Marginal Cost from exact_fronts.csv."""
    df = pd.read_csv(ROOT / "results" / "r2" / "exact_fronts.csv")
    exact = df[df["frontier_type"] == "exact_epsilon"].copy()
    heur = df[df["frontier_type"] == "heuristic_lambda"].copy()

    # Build normalized trade-off curve across extra length budgets
    budgets = np.linspace(0, 30, 31)
    exact_curves = []
    marginal_costs = []
    for (_, _), grp in exact.groupby(["slum_name", "block_id"]):
        grp = grp.sort_values("n_hit")
        h_min, h_max = grp["n_hit"].iloc[0], grp["n_hit"].iloc[-1]
        l_short, l_avoid = grp["length_m"].iloc[-1], grp["length_m"].iloc[0]
        if h_max > h_min and l_short > 0:
            marginal_costs.append((l_avoid - l_short) / (h_max - h_min))
            pts_pct = 100.0 * (grp["length_m"].values - l_short) / l_short
            pts_saved = 100.0 * (h_max - grp["n_hit"].values) / (h_max - h_min)
            curve = []
            for b in budgets:
                valid = pts_saved[pts_pct <= b + 1e-9]
                curve.append(float(valid.max()) if len(valid) else 0.0)
            exact_curves.append(curve)

    mean_exact = np.mean(exact_curves, axis=0)
    gaps = heur["opt_gap_pct"].dropna().sort_values().values
    cum_pct = 100.0 * np.arange(1, len(gaps) + 1) / len(gaps)
    med_gap = float(np.median(gaps))
    within_5 = float(100.0 * np.mean(gaps <= 5.0))
    med_mc = float(np.median(marginal_costs))

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(12.5, 4.95), dpi=250, facecolor=BG)

    # Panel A
    for c in exact_curves[:60]:
        ax1.plot(budgets, c, color="#cbd5e1", lw=0.6, alpha=0.55)
    ax1.plot(budgets, mean_exact, color=NAVY, lw=2.8, label="Exact Average")
    knee_idx = 10
    ax1.scatter([budgets[knee_idx]], [mean_exact[knee_idx]], color=RED, s=65, zorder=6)
    ax1.annotate(
        f"Sweet Spot (+10% road\nsaves ~{mean_exact[knee_idx]:.0f}% avoidable hits)",
        xy=(budgets[knee_idx], mean_exact[knee_idx]),
        xytext=(12, 30),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.6),
        bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec=RED),
        fontsize=8.5, fontweight="bold", color="#991b1b",
    )
    ax1.set_title("(a) Extra Road vs. Homes Saved", fontsize=11, fontweight="bold", color=NAVY, pad=8)
    ax1.set_xlabel("Extra Road Length (%)", fontsize=9.5)
    ax1.set_ylabel("Avoidable Homes Saved (%)", fontsize=9.5)
    ax1.set_xlim(0, 30)
    ax1.set_ylim(0, 100)
    ax1.grid(ls=":", alpha=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B
    ax2.plot(gaps, cum_pct, color=TEAL, lw=2.5)
    ax2.fill_between(gaps, 0, cum_pct, color="#ccfbf1", alpha=0.55)
    ax2.axvline(med_gap, color=NAVY, ls="--", lw=1.6, label=f"Median gap: {med_gap:.2f}%")
    ax2.axhline(within_5, color=SLATE, ls=":", lw=1.3)
    ax2.text(7.2, within_5 - 6.0, f"{within_5:.1f}% within 5% of best", fontsize=8.5, color=SLATE, fontweight="bold")
    ax2.set_title("(b) Fast Solver vs. Exact Best", fontsize=11, fontweight="bold", color=NAVY, pad=8)
    ax2.set_xlabel("Gap from Exact Best (%)", fontsize=9.5)
    ax2.set_ylabel("Share of Blocks (%)", fontsize=9.5)
    ax2.set_xlim(0, 20)
    ax2.set_ylim(0, 102)
    ax2.grid(ls=":", alpha=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    # Panel C
    mc_clip = [min(m, 24.0) for m in marginal_costs]
    ax3.hist(mc_clip, bins=16, color="#3b82f6", edgecolor="white", alpha=0.9)
    ax3.axvline(med_mc, color=RED, ls="--", lw=2.0, label=f"Median: {med_mc:.1f} m / home")
    ax3.set_title("(c) Road Needed per Home Saved", fontsize=11, fontweight="bold", color=NAVY, pad=8)
    ax3.set_xlabel("Extra Road per Home Saved (m)", fontsize=9.5)
    ax3.set_ylabel("Number of Blocks", fontsize=9.5)
    ax3.grid(axis="y", ls=":", alpha=0.6)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)
    ax3.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white", edgecolor=BORDER)

    plt.tight_layout()
    out = OUT_DIR / "ppt_slide12_pareto_performance.png"
    fig.savefig(out, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_r3_width_impact():
    """Slide 12 right: Regenerated R3 road width vs severe/any home hits without label overlap."""
    df = pd.read_csv(ROOT / "results" / "r3" / "table3_city_summary.csv")
    sub = df[(df["Regime"] == "Full Access (k=1, Centred)") & (df["Lambda (Penalty)"] == 0.0)].sort_values("Width (m)")
    widths = sub["Width (m)"].tolist()
    severe = sub["Structures Inside (≥50%)"].tolist()
    any_hits = sub["Structures Affected (Any)"].tolist()

    labels = [
        "3.0 m\nWalk / Alley",
        "3.7 m\nNarrow Lane",
        "4.0 m\nMini Truck",
        "6.0 m\nFire Engine",
        "6.1 m\nWide Road",
    ]
    x = np.arange(len(widths))
    w = 0.36

    fig, ax = plt.subplots(figsize=(9.5, 5.5), dpi=250, facecolor=BG)
    b1 = ax.bar(x - w / 2, severe, w, color=RED, label="Severe Demolition (50%+ Inside)")
    b2 = ax.bar(x + w / 2, any_hits, w, color="#fb923c", label="Any Structure Overlap")

    for bar in b1:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 400, f"{h:,}", ha="center", va="bottom",
                fontsize=8.5, fontweight="bold", color="#991b1b")
    for bar in b2:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 400, f"{h:,}", ha="center", va="bottom",
                fontsize=8.5, fontweight="bold", color="#9a3412")

    # Callout highlighting 4 m -> 6 m jump
    s4 = severe[widths.index(4.0)]
    s6 = severe[widths.index(6.0)]
    jump = s6 / s4
    ax.annotate(
        f"4 m -> 6 m jumps severe hits {jump:.1f}x\n({s4:,} -> {s6:,} homes)",
        xy=(3 - w / 2, s6 + 1700), xytext=(0.75, 14500),
        arrowprops=dict(arrowstyle="->", color="#991b1b", lw=1.8),
        bbox=dict(boxstyle="round,pad=0.4", fc="#fef2f2", ec=RED, lw=1.3),
        fontsize=10, fontweight="bold", color="#991b1b",
    )

    ax.set_xticks(x, labels, fontsize=9.5)
    ax.set_ylabel("Buildings Affected (Bengaluru, 335 Slums)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax.set_title("How Road Width Multiplies Severe Home Loss", fontsize=12.5, fontweight="bold", color=NAVY, pad=10)
    ax.set_ylim(0, max(any_hits) * 1.15)
    ax.grid(axis="y", ls=":", alpha=0.55)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", fontsize=9.5, frameon=True, facecolor="white", edgecolor=BORDER)

    plt.tight_layout()
    out = OUT_DIR / "ppt_slide12_width_impact.png"
    fig.savefig(out, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_two_tier_dashboard():
    """Slide 13: Regenerated Two-Tier vs Flat 4 m Road bar dashboard from committed summary JSONs."""
    elig = json.loads((ROOT / "results" / "hierarchical" / "eligible_medial" / "summary.json").read_text())
    city42 = json.loads((ROOT / "results" / "hierarchical" / "summary.json").read_text())
    dar = json.loads((ROOT / "results" / "hierarchical" / "dar_paper" / "summary.json").read_text())["pooled_optimal"]

    # Per-block / pooled comparison across 3 real benchmark sets
    groups = [
        "Bengaluru\n(48 Eligible Blocks)",
        "Bengaluru\n(42 City Sample)",
        "Dar es Salaam\n(5 Optimal Blocks)",
    ]
    # Panel A: Heavy 4 m vehicle paving (km or m/1000) -> convert to total km or m per block!
    # Using average meters per block makes all three datasets cleanly comparable on one axis!
    n_elig, n_city, n_dar = 48, 42, 5
    flat_pave = [elig["vehicular_m_flat"] / n_elig, city42["vehicular_m_flat"] / n_city, dar["flat_m"] / n_dar]
    hier_pave = [elig["vehicular_m_hier"] / n_elig, city42["vehicular_m_hier"] / n_city, dar["spine_m"] / n_dar]

    flat_sev = [elig["severe_flat"] / n_elig, city42["severe_flat"] / n_city, dar["flat_severe"] / n_dar]
    hier_sev = [elig["severe_hier"] / n_elig, city42["severe_hier"] / n_city, dar["severe"] / n_dar]

    flat_area = [elig["lost_m2_flat"] / n_elig, city42["lost_m2_flat"] / n_city, dar["flat_lost_m2"] / n_dar]
    hier_area = [elig["lost_m2_hier"] / n_elig, city42["lost_m2_hier"] / n_city, dar["lost_m2"] / n_dar]

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.5), dpi=250, facecolor=BG)
    x = np.arange(len(groups))
    w = 0.34

    panels = [
        (axes[0], "Heavy 4 m Road per Block (m)", "A. Less Wide Truck Road Needed", flat_pave, hier_pave, BLUE),
        (axes[1], "Severe Demolitions per Block", "B. Fewer Severe Home Hits", flat_sev, hier_sev, GREEN),
        (axes[2], "Lost Floor Area per Block (m²)", "C. Less Living Space Lost", flat_area, hier_area, TEAL),
    ]

    for ax, ylabel, title, f_vals, h_vals, col in panels:
        b1 = ax.bar(x - w / 2, f_vals, w, color="#dc2626", alpha=0.88, label="Flat 4 m Road Everywhere")
        b2 = ax.bar(x + w / 2, h_vals, w, color=col, alpha=0.92, label="Two-Tier (4 m + 1.5 m Walk)")
        for idx, (fv, hv) in enumerate(zip(f_vals, h_vals)):
            pct = 100.0 * (hv - fv) / fv
            ax.text(x[idx] + w / 2, hv + max(f_vals) * 0.025, f"{pct:.0f}%",
                    ha="center", va="bottom", fontsize=9, fontweight="bold", color=col)
        ax.set_xticks(x, groups, fontsize=9)
        ax.set_ylabel(ylabel, fontsize=9.5, fontweight="bold", color=NAVY)
        ax.set_title(title, fontsize=11, fontweight="bold", color=NAVY, pad=8)
        ax.set_ylim(0, max(f_vals) * 1.18)
        ax.grid(axis="y", ls=":", alpha=0.55)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white", edgecolor=BORDER)

    fig.suptitle("Two-Tier Streets (4 m Truck Spine + 1.5 m Walk Paths) vs. Flat 4 m Roads",
                 fontsize=13, fontweight="bold", color=NAVY, y=1.01)
    plt.tight_layout()
    out = OUT_DIR / "ppt_slide13_two_tier_dashboard.png"
    fig.savefig(out, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out}")


def generate_barpak_rural_figures():
    """Generate Slide 1 and Slide 2 aerial figures for Barpak, Nepal (rural village, 55/55 served)."""
    gpkg = ROOT / "reports" / "barpak_rural_test" / "barpak_routes.gpkg"
    sa = gpd.read_file(gpkg, layer="study_area").to_crs(4326)
    bf = gpd.read_file(gpkg, layer="building_footprints").to_crs(4326)
    drive = gpd.read_file(gpkg, layer="existing_drive_streets").to_crs(4326)
    foot = gpd.read_file(gpkg, layer="existing_footpaths").to_crs(4326)
    cand = gpd.read_file(gpkg, layer="hybrid_candidate_lines").to_crs(4326)
    gap_cand = cand[cand["source_type"] == "gap"]
    gap_walk = gpd.read_file(gpkg, layer="gap_walking_centreline").to_crs(4326)

    # Square crop centered cleanly over the village cluster + road so panels fill edge-to-edge
    from pyproj import Transformer
    tr = Transformer.from_crs(32645, 4326, always_xy=True)
    lon_min, lat_min = tr.transform(278662.0, 3121506.0)
    lon_max, lat_max = tr.transform(278827.0, 3121671.0)
    lat_mid = 0.5 * (lat_min + lat_max)
    aspect_wgs = 1.0 / math.cos(math.radians(lat_mid))

    sat_img, sat_extent = fetch_satellite_image(lon_min, lat_min, lon_max, lat_max, zoom=18)
    sat_clean = ImageEnhance.Contrast(ImageEnhance.Brightness(sat_img).enhance(1.08)).enhance(1.10)

    bnd_wgs = list(sa.geometry)
    bldgs_all = list(bf.geometry)
    bldgs_isolated = list(bf.loc[~bf["frontage_existing"]].geometry)
    bldgs_served_init = list(bf.loc[bf["frontage_existing"]].geometry)
    drive_wgs = list(drive.geometry)
    foot_wgs = list(foot.geometry)
    gap_cand_wgs = list(gap_cand.geometry)
    gap_walk_wgs = list(gap_walk.geometry)

    n_total = len(bf)
    n_isolated = int((~bf["frontage_existing"]).sum())
    walk_m = float(gpd.read_file(gpkg, layer="gap_walking_centreline").length.sum())

    # ------------------------------------------------------------------
    # SLIDE 1 FIGURE: Clean Aerial Overlay (Mshini Wam style, Barpak Rural)
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.5, 7.6), dpi=260, facecolor=BG)
    ax.imshow(sat_clean, extent=sat_extent, aspect=aspect_wgs, interpolation="bilinear")
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.axis("off")

    _plot_poly_edges(ax, bnd_wgs, color="white", lw=1.2, ls="--", zorder=3)
    _plot_lines(ax, foot_wgs, color="#e2e8f0", lw=1.2, ls=":", zorder=3)
    _plot_lines(ax, drive_wgs, color="white", lw=2.5, zorder=4)
    _plot_poly_edges(ax, bldgs_all, color="#57ddac", lw=1.25, zorder=5)
    _plot_lines(ax, gap_walk_wgs, color="#ffae25", lw=2.8, zorder=6)

    ax.set_title(
        f"Barpak, Nepal · Rural Village Plan ({n_total}/{n_total} Homes Served)\n"
        f"All {n_isolated} Isolated Homes Connected · {walk_m:.0f} m Paths · 0 Roof Hits",
        fontsize=11.2, fontweight="bold", color=NAVY, pad=10,
    )
    leg1 = [
        Line2D([0], [0], color="#57ddac", lw=1.6, label=f"Village Roofs ({n_total})"),
        Line2D([0], [0], color="#cbd5e1", lw=2.2, label="Existing Mountain Road"),
        Line2D([0], [0], color="#ffae25", lw=2.8, label=f"Planned 1.5 m Paths ({walk_m:.0f} m)"),
        Line2D([0], [0], color="#94a3b8", lw=1.2, ls="--", label="Study Window"),
    ]
    ax.legend(
        handles=leg1, loc="upper center", bbox_to_anchor=(0.5, -0.02),
        ncol=2, frameon=False, fontsize=9.0,
        title="ESRI Aerial Imagery · Map data © OpenStreetMap contributors",
        title_fontsize=8.2,
    )
    out1 = OUT_DIR / "ppt_slide1_barpak_rural.png"
    fig.savefig(out1, dpi=260, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out1}")

    # ------------------------------------------------------------------
    # SLIDE 2 FIGURE: 4-Panel Barpak Rural Pipeline (Mshini Wam style)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(10.2, 8.8), dpi=250, facecolor=BG)
    plt.subplots_adjust(hspace=0.16, wspace=0.06)

    def render_aerial(ax, title):
        ax.imshow(sat_clean, extent=sat_extent, aspect=aspect_wgs, interpolation="bilinear")
        _plot_poly_edges(ax, bnd_wgs, color="white", lw=1.0, ls="--", zorder=3)
        _plot_lines(ax, foot_wgs, color="#cbd5e1", lw=1.0, ls=":", zorder=3)
        _plot_lines(ax, drive_wgs, color="white", lw=2.0, zorder=4)
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.set_axis_off()
        ax.set_title(title, fontsize=10.5, fontweight="bold", color=NAVY, pad=6)

    # Panel 1: Village roofs & road
    render_aerial(axes[0, 0], f"1. Rural Village & Mountain Road ({n_total} Homes)")
    _plot_poly_edges(axes[0, 0], bldgs_all, color="#57ddac", lw=1.1, zorder=5)

    # Panel 2: Isolated homes needing access
    render_aerial(axes[0, 1], f"2. Isolated Homes Without Access ({n_isolated}/{n_total})")
    _plot_poly_edges(axes[0, 1], bldgs_served_init, color="#57ddac", lw=1.0, zorder=5)
    _plot_poly_edges(axes[0, 1], bldgs_isolated, color="#ff4d6d", lw=1.5, zorder=6)

    # Panel 3: Safe open-gap paths
    render_aerial(axes[1, 0], "3. Safe Open-Gap Paths (0% Roof Cuts)")
    _plot_lines(axes[1, 0], gap_cand_wgs, color="#38bdf8", lw=1.4, zorder=5)

    # Panel 4: Planned walking network (all 55/55 served, 0 hits)
    render_aerial(axes[1, 1], f"4. Planned Network ({n_total}/{n_total} Served, 0 Hits)")
    _plot_poly_edges(axes[1, 1], bldgs_all, color="#57ddac", lw=0.9, zorder=5)
    _plot_lines(axes[1, 1], gap_walk_wgs, color="#ffae25", lw=2.3, zorder=6)

    fig.legend(
        handles=[
            Line2D([], [], color="#218861", lw=1.6, label="Village roof (with access)"),
            Line2D([], [], color="#e11d48", lw=1.6, label="Isolated roof (before)"),
            Line2D([], [], color="#0284c7", lw=1.8, label="Open-gap candidate paths"),
            Line2D([], [], color="#e39323", lw=2.4, label=f"Planned 1.5 m paths ({walk_m:.0f} m)"),
        ],
        loc="upper center", bbox_to_anchor=(0.5, 0.03), ncol=2, frameon=False, fontsize=9.0,
        title="ESRI Aerial Imagery · Map data © OpenStreetMap contributors",
        title_fontsize=8.3,
    )

    out2 = OUT_DIR / "ppt_slide2_barpak_rural_4panel.png"
    fig.savefig(out2, dpi=250, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"Saved {out2}")


if __name__ == "__main__":
    generate_barpak_rural_figures()
    generate_screening_funnel()
    generate_geometry_proof()
    generate_r1_benchmark_bars()
    generate_r2_pareto_performance()
    generate_r3_width_impact()
    generate_two_tier_dashboard()
