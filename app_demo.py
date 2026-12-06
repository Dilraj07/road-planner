"""Offline-first Streamlit Co-Design Simulator for Informal Settlement Reblocking.

Run with:
    streamlit run app_demo.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import warnings

warnings.filterwarnings("ignore")

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd
from shapely.geometry import LineString
import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from geometry_audit import make_flat_road_buffer  # noqa: E402
from metrics import (  # noqa: E402
    TIER_COLORS,
    TIER_LABELS,
    TIER_ORDER,
    common_pareto_bounds,
    compute_pareto_summary,
    evaluate_polygon_human_impact,
)

EXPORT_DIR = ROOT / "results" / "export_layers"
CLEAN_SITES_DIR = ROOT / "data" / "clean_sites"
R1_CSV = ROOT / "results" / "r1" / "r1_windows.csv"
R2_CSV = ROOT / "results" / "r2" / "exact_fronts.csv"
R3_K1_CSV = ROOT / "results" / "r3" / "bengaluru_r3_k1_centred.csv"
HIER_TANDALE_CSV = ROOT / "results" / "hierarchical" / "dar_tandale_medial" / "hier_blocks.csv"

SITES = ("Tandale", "Sri Ram Nagar", "Kibera Kianda", "Cape Town 1")
WIDTHS = (3.0, 4.0, 6.0)
POLICIES = ("Strict Frontage (k = 1)", "Hierarchical (4m Spine + 1.5m Spurs)")
LAMBDAS = (0.0, 1.0, 10.0, 100.0)


def _plot_polygon(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "Polygon" and not part.is_empty:
            gx, gy = part.exterior.xy
            ax.fill(gx, gy, **kwargs)


def render_4color_map(
    bldgs_gdf: gpd.GeoDataFrame,
    impacts: list[dict],
    tier_counts: dict[str, int],
    spine_lines: list[LineString],
    spur_lines: list[LineString] = (),
    *,
    vehicular_width_m: float = 4.0,
    title: str = "4-Color Building-Impact Map",
):
    fig, ax = plt.subplots(figsize=(7.5, 6.0), facecolor="#ffffff")
    ax.set_facecolor("#f8fafc")
    impact_map = {item["bldg_idx"]: item for item in impacts}

    for idx, geom in enumerate(bldgs_gdf.geometry):
        tier = impact_map.get(idx, {}).get("tier", "none")
        _plot_polygon(ax, geom, color=TIER_COLORS[tier], alpha=0.90, edgecolor="#0f172a", lw=0.7, zorder=3)

    for ln in spine_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_geom = make_flat_road_buffer(ln, vehicular_width_m, "center")
        _plot_polygon(ax, _plot_geom, color="#1d4ed8", alpha=0.22, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#1e3a8a", lw=2.8, solid_capstyle="round", zorder=4)

    for ln in spur_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_polygon(ax, make_flat_road_buffer(ln, 1.5, "center"), color="#0f766e", alpha=0.14, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#0f766e", lw=1.2, ls="--", zorder=4)

    handles = [
        mpatches.Patch(facecolor=TIER_COLORS[t], edgecolor="#0f172a", label=f"{TIER_LABELS[t]} ({tier_counts.get(t, 0)})")
        for t in TIER_ORDER
    ]
    handles.append(Line2D([0], [0], color="#1e3a8a", lw=2.8, label=f"Vehicular Road ({vehicular_width_m:g} m)"))
    if spur_lines:
        handles.append(Line2D([0], [0], color="#0f766e", lw=1.2, ls="--", label="Pedestrian Spurs (1.5 m)"))

    ax.set_title(title, fontweight="bold", color="#0f2942", pad=10)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=8.0, frameon=True)
    plt.tight_layout()
    return fig


def export_geojson_bytes(gdf: gpd.GeoDataFrame) -> bytes:
    if gdf.crs is not None:
        return gdf.to_crs(4326).to_json().encode("utf-8")
    return gdf.to_json().encode("utf-8")


def export_gpkg_bytes(gdf: gpd.GeoDataFrame) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".gpkg", delete=False) as tmp:
        tmp_path = pathlib.Path(tmp.name)
    try:
        gdf.to_file(tmp_path, driver="GPKG")
        return tmp_path.read_bytes()
    finally:
        tmp_path.unlink(missing_ok=True)


@st.cache_data(show_spinner=False)
def load_tandale_export():
    d = EXPORT_DIR / "dar_tandale"
    if not d.exists():
        return None
    bldgs = gpd.read_file(d / "buildings_severity_4color.gpkg")
    smooth = gpd.read_file(d / "smoothed_carriageways.gpkg")
    swept = gpd.read_file(d / "swept_path_road_poly.gpkg")
    scorecard = json.loads((d / "drivability_scorecard.json").read_text(encoding="utf-8"))
    return bldgs, smooth, swept, scorecard


@st.cache_data(show_spinner=False)
def load_csv(path: pathlib.Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def render_kpis(length_val: str, severe_val: str, area_val: str, trc_val: str) -> None:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Road Length", length_val)
    k2.metric("Severe Impacts", severe_val)
    k3.metric("Destroyed Area", area_val)
    k4.metric("Turning Compliance", trc_val)


def render_tandale_view(width_m: float, policy: str) -> None:
    loaded = load_tandale_export()
    if loaded is None:
        st.warning("Tandale pre-exported GeoPackages not found under `results/export_layers/dar_tandale/`.")
        return

    bldgs, smooth, swept, raw_sc = loaded
    origin = raw_sc.get("input_origin")
    if origin is None:
        origin = "synthetic_fixture" if raw_sc.get("buildings_count") == 64 else "unverified"
    if origin == "synthetic_fixture":
        st.warning("This Tandale overlay uses a synthetic fixture and shows candidate road geometry.")
    else:
        st.info("This overlay audits a component of the candidate graph. Select and validate a route before using it as a plan.")
    swept_poly = swept.geometry.union_all() if not swept.empty else None
    hi = evaluate_polygon_human_impact(swept_poly, bldgs)

    if width_m != 4.0 or policy != POLICIES[0]:
        st.info(
            f"The archived geometry uses the 4.0 m profile. Changing the width or policy does not rerun it."
        )

    if policy == POLICIES[1] and HIER_TANDALE_CSV.exists():
        hdf = load_csv(HIER_TANDALE_CSV)
        ok = hdf[hdf.status == "OPTIMAL"]
        if not ok.empty:
            st.caption(
                f"Committed Tandale Hierarchical Summary (`dar_tandale_medial`): {len(ok)} optimal blocks, "
                f"spine={ok.spine_m.sum():.1f} m, spurs={ok.spur_m.sum():.1f} m, "
                f"lost={ok.lost_m2.sum():.1f} m², severe={int(ok.severe.sum())}."
            )

    road_len = float(smooth.length.sum()) if not smooth.empty else 0.0
    render_kpis(
        f"{road_len:.1f} m",
        f"{hi.n_severe} / {hi.n_buildings}",
        f"{hi.destroyed_area_m2:.1f} m²",
        f"{raw_sc.get('turn_compliance_pct', 0.0):.1f}%",
    )

    left, right = st.columns([1.2, 1.0])
    with left:
        fig = render_4color_map(
            bldgs,
            hi.building_impacts,
            hi.tier_counts,
            list(smooth.geometry),
            vehicular_width_m=float(raw_sc.get("carriageway_width_m", 4.0)),
            title="Dar es Salaam (Tandale) — 4-Color Architectural Severity",
        )
        st.pyplot(fig, use_container_width=True)
        plt.close(fig)

        export_bldgs = bldgs.copy()
        export_bldgs["tier"] = [b["tier"] for b in hi.building_impacts]
        export_bldgs["color_hex"] = [b["color_hex"] for b in hi.building_impacts]
        export_bldgs["remaining_m2"] = [b["remaining_m2"] for b in hi.building_impacts]
        export_bldgs["input_origin"] = origin
        export_bldgs["network_kind"] = raw_sc.get("network_kind", "candidate_component")
        c_dl1, c_dl2 = st.columns(2)
        c_dl1.download_button(
            "Export GeoJSON (WGS84)",
            data=export_geojson_bytes(export_bldgs),
            file_name="tandale_buildings_4color.geojson",
            mime="application/geo+json",
        )
        c_dl2.download_button(
            "Export GeoPackage (UTM)",
            data=export_gpkg_bytes(export_bldgs),
            file_name="tandale_buildings_4color.gpkg",
            mime="application/geopackage+sqlite3",
        )

    with right:
        r2_df = load_csv(R2_CSV)
        if not r2_df.empty:
            exact = r2_df[r2_df.frontier_type == "exact_epsilon"]
            st.subheader("Bengaluru R2 Reference Pareto Curve (160 Exact Blocks)")
            sel_slum = st.selectbox("Inspect R2 Settlement", sorted(exact.slum_name.unique()))
            sub = exact[exact.slum_name == sel_slum].sort_values("n_hit")
            fig_p, ax_p = plt.subplots(figsize=(5.5, 4.0))
            ax_p.plot(sub["length_m"], sub["n_hit"], "o-", color="#1e40af", lw=2.0)
            ax_p.set_xlabel("New Road Length (m)")
            ax_p.set_ylabel("Structures Hit (count)")
            ax_p.set_title(f"{sel_slum}: Exact ε-Constraint Front")
            ax_p.grid(True, linestyle=":", alpha=0.6)
            st.pyplot(fig_p, use_container_width=True)
            plt.close(fig_p)


def render_sri_ram_nagar_view(width_m: float, policy: str, lam_val: float) -> None:
    df = load_csv(R3_K1_CSV)
    sub = df[(df.slum_name == "SRI_RAM_NAGAR") & (df.width_m == width_m) & df.lam.notna()]
    if sub.empty:
        st.warning("Committed Sri Ram Nagar results not found in `results/r3/bengaluru_r3_k1_centred.csv`.")
        return

    if policy == POLICIES[1]:
        st.info("Hierarchical (4 m spine + 1.5 m spurs) rows are not committed for Sri Ram Nagar; showing committed `k = 1` R3 results.")

    agg = sub.groupby("lam", as_index=False)[["length_m", "hit_any", "hit_50pct", "n_buildings"]].sum().sort_values("lam")
    sel = agg.iloc[(agg["lam"] - lam_val).abs().argsort()[:1]].iloc[0]

    render_kpis(
        f"{sel['length_m']:.1f} m",
        f"{int(sel['hit_50pct'])} / {int(sel['n_buildings'])}",
        "N/A (R3 CSV: counts only)",
        "N/A (R3 CSV: pre-audit)",
    )

    left, right = st.columns([1.0, 1.2])
    with left:
        st.warning(
            "Building polygons for Sri Ram Nagar (`data/raw/bengaluru/slum_candidates_imagery_check.geojson`) "
            "are not present locally; spatial map and GeoJSON export are unavailable without `data/`."
        )
        st.dataframe(agg, use_container_width=True)
    with right:
        fig_p, ax_p = plt.subplots(figsize=(6.0, 4.2))
        ax_p.plot(agg["length_m"], agg["hit_any"], "o-", color="#1e40af", lw=2.0, label="Any overlap")
        ax_p.plot(agg["length_m"], agg["hit_50pct"], "s--", color=TIER_COLORS["severe_demolition"], lw=2.0, label="Severe (≥50%)")
        ax_p.scatter([sel["length_m"]], [sel["hit_any"]], color="#f59e0b", s=120, zorder=5, label=f"Selected λ={sel['lam']:g}")
        ax_p.set_xlabel("New Road Length (m)")
        ax_p.set_ylabel("Structures Affected (count)")
        ax_p.set_title(f"Sri Ram Nagar (width={width_m:g} m): Length vs. Displacement")
        ax_p.grid(True, linestyle=":", alpha=0.6)
        ax_p.legend()
        st.pyplot(fig_p, use_container_width=True)
        plt.close(fig_p)


def render_capetown1_view(width_m: float, policy: str) -> None:
    df = load_csv(R1_CSV)
    sub = df[(df.window == "CapeTown1") & (df.width_m == width_m)]
    if sub.empty:
        st.warning("Committed Cape Town 1 results not found in `results/r1/r1_windows.csv`.")
        return

    if policy == POLICIES[1]:
        st.info("Hierarchical (4 m spine + 1.5 m spurs) is not part of R1; showing committed R1 benchmark methods.")

    steiner_row = sub[sub.method == "steiner_min_hit"].iloc[0] if not sub[sub.method == "steiner_min_hit"].empty else sub.iloc[0]
    render_kpis(
        f"{float(steiner_row['length_m']):.1f} m",
        f"{int(steiner_row['structures_hit'])} / {int(steiner_row['n_structures'])} (any-hit)",
        "N/A (R1 CSV: counts only)",
        "N/A (R1 CSV: pre-audit)",
    )

    left, right = st.columns([1.0, 1.2])
    with left:
        st.warning(
            "Cape Town 1 `.mg`/`.shp` geometries (`road-planning-for-slums/`) are not re-hosted locally; "
            "spatial map and GeoJSON export are unavailable."
        )
        cols = [c for c in ("method", "length_m", "length_to_full_connection_m", "structures_hit", "share_reach_45m", "status", "solve_s") if c in sub.columns]
        st.dataframe(sub[cols], use_container_width=True)
    with right:
        plot_df = sub[sub.structures_hit.notna()].copy()
        fig_p, ax_p = plt.subplots(figsize=(6.0, 4.2))
        ax_p.scatter(plot_df["length_m"], plot_df["structures_hit"], c="#1e40af", s=80)
        for _, r in plot_df.iterrows():
            ax_p.annotate(r["method"], (r["length_m"], r["structures_hit"]), xytext=(4, 4), textcoords="offset points", fontsize=8)
        ax_p.set_xlabel("New Road Length (m)")
        ax_p.set_ylabel("Structures Hit (count)")
        ax_p.set_title(f"Cape Town 1 (width={width_m:g} m): R1 Methods")
        ax_p.grid(True, linestyle=":", alpha=0.6)
        st.pyplot(fig_p, use_container_width=True)
        plt.close(fig_p)


def main() -> None:
    st.set_page_config(page_title="Road-Planner Co-Design Simulator", layout="wide")
    st.title("Displacement-Aware Street Reblocking: Offline-First Co-Design Simulator")
    st.caption("4-Color Severity Cartography (`src/metrics.py`) · Committed GeoPackages & Benchmark CSVs")

    with st.sidebar:
        st.header("Co-Design Controls")
        site = st.selectbox("Settlement Site", SITES)
        width_m = st.select_slider("Road Width (m)", options=WIDTHS, value=4.0)
        policy = st.selectbox("Access Policy", POLICIES)
        lam_val = st.select_slider("Displacement Aversion (λ)", options=LAMBDAS, value=10.0)

    if site == "Tandale":
        render_tandale_view(width_m, policy)
    elif site == "Sri Ram Nagar":
        render_sri_ram_nagar_view(width_m, policy, lam_val)
    elif site == "Kibera Kianda":
        st.warning(
            "Kibera Kianda (`data/clean_sites/nairobi_kibera_kianda/` and `results/export_layers/nairobi_kibera_kianda/`) "
            "is unavailable locally. No other site's results will be substituted."
        )
    elif site == "Cape Town 1":
        render_capetown1_view(width_m, policy)


if __name__ == "__main__":
    main()
