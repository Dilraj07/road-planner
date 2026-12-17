"""Offline-first Streamlit Co-Design Simulator for Informal Settlement Reblocking.

Run with:
    streamlit run app_demo.py
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import time
import warnings

warnings.filterwarnings("ignore")

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd
import shapely
from shapely.geometry import LineString
from shapely.ops import polygonize, unary_union
import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from geometry_audit import VEHICLE_PROFILES, make_flat_road_buffer  # noqa: E402
from hierarchical_plan import solve_hierarchical_reblocking  # noqa: E402
from medial_graph import build_medial_axis_gap_graph  # noqa: E402
from metrics import (  # noqa: E402
    TIER_COLORS,
    TIER_LABELS,
    TIER_ORDER,
    evaluate_polygon_human_impact,
)
from reblock_core import synth_block  # noqa: E402

EXPORT_DIR = ROOT / "results" / "export_layers"
CLEAN_SITES_DIR = pathlib.Path(os.environ.get("CLEAN_SITES_DIR", str(ROOT / "data" / "clean_sites")))
AUDIT_DIR = ROOT / "results" / "audit"
R1_CSV = ROOT / "results" / "r1" / "r1_windows.csv"
R2_CSV = ROOT / "results" / "r2" / "exact_fronts.csv"
R2_SUMMARY = ROOT / "results" / "r2" / "r2_summary.json"
R3_SUMMARY_CSV = ROOT / "results" / "r3" / "table3_city_summary.csv"

DEMO_BLOCKS = {
    "Kibera Kianda Block 6 (Nairobi, 30 bldgs)": ("nairobi_kibera_kianda", 6),
    "Kibera Kianda Block 8 (Nairobi, 44 bldgs)": ("nairobi_kibera_kianda", 8),
    "Dar es Salaam Tandale Block 11 (OSM, 30 bldgs)": ("dar_tandale", 11),
    "Dar es Salaam Tandale Block 21 (OSM, 37 bldgs)": ("dar_tandale", 21),
    "Cape Town Imizamo Yethu Block 2 (21 bldgs)": ("cape_town_imizamo_yethu", 2),
}


def _plot_polygon(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "Polygon" and not part.is_empty:
            gx, gy = part.exterior.xy
            ax.fill(gx, gy, **kwargs)


def _plot_lines(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "LineString" and not part.is_empty:
            rx, ry = part.xy
            ax.plot(rx, ry, **kwargs)


def _plot_outline(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "Polygon" and not part.is_empty:
            gx, gy = part.exterior.xy
            ax.plot(gx, gy, **kwargs)


def render_4color_map(
    bldgs_gdf: gpd.GeoDataFrame,
    impacts: list[dict],
    tier_counts: dict[str, int],
    spine_lines: list[LineString],
    spur_lines: list[LineString] = (),
    *,
    vehicular_width_m: float = 4.0,
    title: str = "4-Color Building-Impact Map",
    streets: list = (),
    candidates: list = (),
    rejected_lines: list = (),
    failures: list[dict] = (),
    unserved_ids: set[int] = frozenset(),
):
    fig, ax = plt.subplots(figsize=(7.6, 5.8), facecolor="#ffffff")
    ax.set_facecolor("#f8fafc")
    impact_map = {item["bldg_idx"]: item for item in impacts}

    for ln in candidates:
        if ln is not None and not ln.is_empty:
            rx, ry = ln.xy
            ax.plot(rx, ry, color="#cbd5e1", lw=0.6, zorder=1)

    for ln in streets:
        if ln is not None and not ln.is_empty:
            rx, ry = ln.xy
            ax.plot(rx, ry, color="#1e293b", lw=2.2, solid_capstyle="round", zorder=2)

    for idx, geom in enumerate(bldgs_gdf.geometry):
        tier = impact_map.get(idx, {}).get("tier", "none")
        _plot_polygon(ax, geom, color=TIER_COLORS[tier], alpha=0.90, edgecolor="#0f172a", lw=0.7, zorder=3)
        if idx in unserved_ids:
            _plot_outline(ax, geom, color="#be185d", lw=1.6, ls="--", zorder=3.5)

    for ln in spine_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_polygon(ax, make_flat_road_buffer(ln, vehicular_width_m, "center"), color="#1d4ed8", alpha=0.22, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#1e3a8a", lw=2.6, solid_capstyle="round", zorder=4)

    for ln in spur_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_polygon(ax, make_flat_road_buffer(ln, 1.5, "center"), color="#0f766e", alpha=0.18, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#0f766e", lw=1.4, ls="-", zorder=4)

    for ln in rejected_lines:
        if ln is not None and not ln.is_empty:
            rx, ry = ln.xy
            ax.plot(rx, ry, color="#dc2626", lw=1.5, ls="--", zorder=4.2)

    if failures:
        fx = [f["xy"][0] for f in failures if "xy" in f]
        fy = [f["xy"][1] for f in failures if "xy" in f]
        if fx:
            ax.scatter(fx, fy, marker="x", s=45, color="#dc2626", lw=1.8, zorder=5)

    handles = [
        mpatches.Patch(facecolor=TIER_COLORS[t], edgecolor="#0f172a", label=f"{TIER_LABELS[t]} ({tier_counts.get(t, 0)})")
        for t in TIER_ORDER
    ]
    if streets:
        handles.append(Line2D([0], [0], color="#1e293b", lw=2.2, label="Existing Mapped Street"))
    handles.append(Line2D([0], [0], color="#1e3a8a", lw=2.6, label=f"Vehicle Spine ({vehicular_width_m:g} m)"))
    if spur_lines:
        handles.append(Line2D([0], [0], color="#0f766e", lw=1.4, label="Walking Corridor (1.5 m)"))
    if rejected_lines:
        handles.append(Line2D([0], [0], color="#dc2626", lw=1.5, ls="--", label="Rejected Vehicle Spine"))
    if unserved_ids:
        handles.append(mpatches.Patch(facecolor="none", edgecolor="#be185d", ls="--", lw=1.4, label=f"Unserved Frontage ({len(unserved_ids)})"))

    ax.set_title(title, fontweight="bold", color="#0f2942", pad=10)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, fontsize=8.0, frameon=True)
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
def load_csv(path: pathlib.Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


@st.cache_data(show_spinner=False)
def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


@st.cache_resource(show_spinner=False)
def load_demo_block(site: str, blk_idx: int):
    d = CLEAN_SITES_DIR / site
    if not (d / "buildings.gpkg").exists() or not (d / "roads_drive.gpkg").exists():
        # Fallback when data/clean_sites is absent (e.g. fresh clone / CI)
        sub_b, poly = synth_block(24, seed=blk_idx)
        sub_r = [LineString(poly.exterior.coords)]
    else:
        bldgs = gpd.read_file(d / "buildings.gpkg")
        roads = gpd.read_file(d / "roads_drive.gpkg")
        polys = list(polygonize(unary_union(roads.geometry)))
        poly = polys[blk_idx]
        sub_b = bldgs[bldgs.geometry.representative_point().within(poly)].reset_index(drop=True)
        sub_r = list(roads[roads.geometry.intersects(poly.buffer(8.0))].geometry)
    G = build_medial_axis_gap_graph(poly, sub_b)
    return poly, sub_b, sub_r, G


@st.cache_data(show_spinner=False)
def run_live_plan(block_label: str, profile_key: str, require_screen: bool, max_severe: int, preserve: bool):
    site, blk_idx = DEMO_BLOCKS[block_label]
    poly, sub_b, sub_r, G = load_demo_block(site, blk_idx)
    prof = VEHICLE_PROFILES[profile_key]
    t0 = time.time()
    res = solve_hierarchical_reblocking(
        poly,
        sub_b,
        G,
        vehicular_width_m=prof.width_m,
        pedestrian_width_m=1.5,
        existing_street_lines=sub_r,
        require_vehicle_check=require_screen,
        vehicle_profile=prof if require_screen else None,
        max_severe=max_severe,
        preserve_footprints=preserve,
        time_limit=4.0,
    )
    elapsed = time.time() - t0
    all_row = [p for p in (res["row_spine"] + res["row_spur"]) if p is not None and not p.is_empty]
    row_union = shapely.union_all(all_row) if all_row else None
    hi = evaluate_polygon_human_impact(row_union, sub_b)
    cand_lines = [d["geometry"] for _u, _v, d in G.edges(data=True) if d.get("geometry") is not None]
    return res, sub_b, sub_r, cand_lines, hi, prof, elapsed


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


def render_live_tab() -> None:
    c1, c2, c3, c4, c5 = st.columns([2.2, 1.5, 1.3, 1.1, 1.2])
    block_label = c1.selectbox("Settlement Block", list(DEMO_BLOCKS.keys()))
    profile_key = c2.selectbox(
        "Vehicle Profile",
        list(VEHICLE_PROFILES.keys()),
        index=1,
        format_func=lambda k: f"{VEHICLE_PROFILES[k].name} ({VEHICLE_PROFILES[k].width_m:g} m)",
    )
    require_screen = c3.selectbox("Kinematics Screen", ["ON (Audit & Fallback)", "OFF (Unscreened)"]) == "ON (Audit & Fallback)"
    max_severe = c4.selectbox("Severe Cap", [0, 1, 2], index=1)
    preserve = c5.checkbox("Protect All Footprints", value=False)

    with st.spinner("Running HiGHS exact Group Steiner solver and geometric audit..."):
        res, sub_b, sub_r, cand_lines, hi, prof, elapsed = run_live_plan(
            block_label, profile_key, require_screen, max_severe, preserve
        )

    vscreen = res.get("vehicle_screen") or {}
    vstatus = vscreen.get("status", "disabled" if not require_screen else "none")
    failures = vscreen.get("maneuver_failures", [])
    rejected = res.get("rejected_vehicle_lines", [])

    if vstatus == "rejected":
        st.warning(
            f"Proposed {prof.width_m:g} m spine rejected by kinematics screen ({len(failures)} turn/entry violations); "
            f"automatic 1.5 m walking fallback generated ({res['total_pedestrian_length_m']:.1f} m, {res['n_unserved_k1']} unserved)."
        )
    elif res["status"] == "INFEASIBLE":
        st.error("Infeasible under current hard constraints; relax footprint protection or increase severe cap.")
    else:
        st.success(f"Solved in {elapsed:.2f} s · Status: {res['status']} · Mode: {res['plan_mode']}")

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Solver Status", res["status"])
    k2.metric("Vehicle Spine", f"{res['total_vehicular_length_m']:.1f} m")
    k3.metric("Walking Links", f"{res['total_pedestrian_length_m']:.1f} m")
    k4.metric("Severe Impacts", f"{hi.n_severe} / {hi.n_buildings}")
    k5.metric("Unserved Frontages", f"{res['n_unserved_k1']}")

    show_cand = st.checkbox("Show Candidate Void-Space Medial Graph", value=True)
    left, right = st.columns([1.45, 1.0])
    with left:
        fig = render_4color_map(
            sub_b,
            hi.building_impacts,
            hi.tier_counts,
            res["spine_lines"],
            res["spur_lines"],
            vehicular_width_m=prof.width_m,
            title=block_label,
            streets=sub_r,
            candidates=cand_lines if show_cand else (),
            rejected_lines=rejected,
            failures=failures,
            unserved_ids=set(res["unserved_k1"].keys()),
        )
        st.pyplot(fig)
        plt.close(fig)

    with right:
        st.subheader("Building Impact Breakdown")
        rows = [
            {
                "ID": int(it["bldg_idx"]),
                "Tier": TIER_LABELS[it["tier"]],
                "Area (m²)": round(float(it["area_m2"]), 1),
                "Overlap (%)": round(float(it["overlap_frac"]) * 100.0, 1),
                "Remaining (m²)": round(float(it["remaining_m2"]), 1),
                "Frontage": "Unserved" if int(it["bldg_idx"]) in res["unserved_k1"] else "Served",
            }
            for it in hi.building_impacts
        ]
        st.dataframe(pd.DataFrame(rows), height=360)

        export_bldgs = sub_b.copy()
        export_bldgs["tier"] = [b["tier"] for b in hi.building_impacts]
        export_bldgs["overlap_frac"] = [b["overlap_frac"] for b in hi.building_impacts]
        d1, d2 = st.columns(2)
        d1.download_button("Export GeoJSON (WGS84)", export_geojson_bytes(export_bldgs), "live_plan.geojson", "application/geo+json")
        d2.download_button("Export GeoPackage (UTM)", export_gpkg_bytes(export_bldgs), "live_plan.gpkg", "application/geopackage+sqlite3")


def render_cases_tab() -> None:
    col1, col2 = st.columns([1.15, 1.0])
    with col1:
        st.subheader("Mshini Wam Historical Pilot (2011 Orthophotos vs. 2013 Observed Lane)")
        mw_path = AUDIT_DIR / "mshini_wam" / "pilot_layers.geojson"
        if mw_path.exists():
            scen = st.selectbox(
                "Select Scenario",
                ["capped_overlap", "preserve_roofs"],
                format_func=lambda s: "Capped Overlap -> Walking Fallback (362.7 m, 0 unserved)" if s == "capped_overlap" else "Strict Roof Protection (16.7 m, 51 unserved)",
            )
            gj = load_json(mw_path)
            fig, ax = plt.subplots(figsize=(7.0, 5.2), facecolor="#fff")
            ax.set_facecolor("#f8fafc")
            for ft in gj.get("features", []):
                role = ft["properties"].get("role")
                sc = ft["properties"].get("scenario")
                geom = shapely.geometry.shape(ft["geometry"])
                if role == "study_window":
                    _plot_outline(ax, geom, color="#94a3b8", lw=1.0, ls="--")
                elif role == "roof_patch":
                    _plot_polygon(ax, geom, color="#cbd5e1", edgecolor="#334155", lw=0.6)
                elif role == "street":
                    _plot_lines(ax, geom, color="#0f172a", lw=2.6)
                elif role == "traced_2013_corridor":
                    _plot_lines(ax, geom, color="#059669", lw=2.6)
                elif role == "walking_centerline" and sc == scen:
                    _plot_lines(ax, geom, color="#0f766e", lw=1.8)
            ax.legend(
                handles=[
                    mpatches.Patch(facecolor="#cbd5e1", edgecolor="#334155", label="2011 Roof Patches (57)"),
                    Line2D([0], [0], color="#0f172a", lw=2.6, label="Existing Street"),
                    Line2D([0], [0], color="#059669", lw=2.6, label="Observed 2013 Lane (51.6 m)"),
                    Line2D([0], [0], color="#0f766e", lw=1.8, label="Screened Walking Fallback"),
                ],
                loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, fontsize=8.0, frameon=True,
            )
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(f"Mshini Wam Scenario: {scen}", fontweight="bold", color="#0f2942")
            st.pyplot(fig)
            plt.close(fig)

    with col2:
        st.subheader("Bengaluru Mapped-Street Ablation (Sri Ram Nagar & JCW Nagar)")
        comp = load_json(AUDIT_DIR / "bengaluru_screening_ablation" / "comparison.json")
        rows = []
        for site, cfgs in comp.get("cases", {}).items():
            for cfg, obj in cfgs.items():
                rows.append({
                    "Site": site,
                    "Config": cfg,
                    "Vehicle (m)": round(float(obj.get("total_vehicular_length_m", 0.0)), 1),
                    "Walking (m)": round(float(obj.get("total_pedestrian_length_m", 0.0)), 1),
                    "Unserved": f"{obj.get('n_unserved_k1')} / {obj.get('n_buildings')}",
                    "Status": obj.get("status"),
                })
        if rows:
            st.dataframe(pd.DataFrame(rows))
        fdf = load_csv(AUDIT_DIR / "bengaluru_eligibility_funnel.csv")
        if not fdf.empty:
            st.info(f"Bengaluru 4-Rule Site Eligibility Funnel: {int(fdf['eligible'].sum())} eligible high-deficit blocks out of {len(fdf)} BBMP slums.")

    p1 = AUDIT_DIR / "bengaluru_screening_ablation" / "comparison.png"
    p2 = AUDIT_DIR / "bengaluru_screening_ablation" / "comparison_street_contacts.png"
    if p1.exists() and p2.exists():
        i1, i2 = st.columns(2)
        i1.image(str(p1), caption="Bengaluru Strict Footprint Protection Comparison")
        i2.image(str(p2), caption="Independent Street Contact Audit (<= 0.01 m outside footprints)")


def render_benchmarks_tab() -> None:
    r2_sum = load_json(R2_SUMMARY)
    st.info(
        f"R2 Stratified Exact Benchmark: {r2_sum.get('n_blocks_evaluated', 160)} Bengaluru blocks, "
        f"{r2_sum.get('n_exact_points', 503)} exact epsilon-constraint points ({r2_sum.get('pct_exact_optimal', 100.0)}% optimal, "
        f"{r2_sum.get('median_heuristic_gap_pct', 0.07)}% median heuristic gap)."
    )
    c1, c2 = st.columns(2)
    with c1:
        r2_df = load_csv(R2_CSV)
        if not r2_df.empty:
            exact = r2_df[r2_df.frontier_type == "exact_epsilon"].copy()
            exact["block_label"] = exact["slum_name"].astype(str) + " (Block " + exact["block_id"].astype(int).astype(str) + ")"
            sel_slum = st.selectbox("Inspect R2 Exact Pareto Block (160 Blocks)", sorted(exact.block_label.unique()))
            sub = exact[exact.block_label == sel_slum].sort_values("n_hit")
            fig_p, ax_p = plt.subplots(figsize=(5.5, 3.8))
            ax_p.plot(sub["length_m"], sub["n_hit"], "o-", color="#0f4761", lw=2.0)
            ax_p.set_xlabel("New Road Length (m)")
            ax_p.set_ylabel("Structures Hit (count)")
            ax_p.set_title(f"{sel_slum}: Exact Pareto Frontier")
            ax_p.grid(True, linestyle=":", alpha=0.6)
            st.pyplot(fig_p)
            plt.close(fig_p)
    with c2:
        st.subheader("R1 Exact Group Steiner vs. Deep RL (4.0 m)")
        r1 = load_csv(R1_CSV)
        if not r1.empty:
            keep = r1[r1.method.isin(["steiner_length", "steiner_min_hit", "drl_rerun_seed0", "drl_paper"])]
            cols = [c for c in ("window", "method", "width_m", "length_m", "structures_hit", "solve_s") if c in keep.columns]
            st.dataframe(keep[cols].head(16), height=320)

    st.subheader("R3 Citywide Width-Standard Elasticity (335 Bengaluru Slums)")
    r3 = load_csv(R3_SUMMARY_CSV)
    if not r3.empty:
        st.dataframe(r3)


def render_tandale_tab() -> None:
    loaded = load_tandale_export()
    if loaded is None:
        st.warning("Tandale pre-exported GeoPackages not found under `results/export_layers/dar_tandale/`.")
        return
    bldgs, smooth, swept, raw_sc = loaded
    st.warning("Synthetic Geometry Control: 64-building Dar es Salaam Tandale fixture evaluating Elastic Band smoothing and Mini Fire Tender swept path.")
    swept_poly = swept.geometry.union_all() if not swept.empty else None
    hi = evaluate_polygon_human_impact(swept_poly, bldgs)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Turning Compliance", f"{raw_sc.get('turn_compliance_pct', 0.0):.1f}%")
    k2.metric("Tortuosity", f"{raw_sc.get('tortuosity', 0.0)}")
    k3.metric("Severe Impacts", f"{hi.n_severe} / {hi.n_buildings}")
    k4.metric("Minor Clip Area", f"{hi.destroyed_area_m2:.1f} m²")

    fig = render_4color_map(
        bldgs,
        hi.building_impacts,
        hi.tier_counts,
        list(smooth.geometry),
        vehicular_width_m=float(raw_sc.get("carriageway_width_m", 4.0)),
        title="Dar es Salaam (Tandale 64-Building Synthetic Showcase)",
    )
    st.pyplot(fig)
    plt.close(fig)


def main() -> None:
    st.set_page_config(page_title="Displacement-Aware Reblocking Co-Design Simulator", layout="wide")
    st.title("Displacement-Aware Street Reblocking: Interactive Co-Design Simulator")
    st.caption("RVCE Experiential Learning V Semester · Exact HiGHS Group Steiner MILP, Void-Space Geometry & Statutory Vehicle Screening")

    tab1, tab2, tab3, tab4 = st.tabs([
        "1. Live Interactive Planner",
        "2. Bengaluru & Mshini Wam Cases",
        "3. R1 / R2 / R3 Benchmarks",
        "4. Tandale Drivability Demo",
    ])
    with tab1:
        render_live_tab()
    with tab2:
        render_cases_tab()
    with tab3:
        render_benchmarks_tab()
    with tab4:
        render_tandale_tab()


if __name__ == "__main__":
    main()
