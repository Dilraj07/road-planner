"""Interactive Municipal Co-Design Simulator for Informal Settlement Reblocking.

Run with:
    streamlit run app_demo.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from shapely.geometry import LineString
import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from geometry_audit import VEHICLE_PROFILES, build_swept_path_polygon, make_flat_road_buffer  # noqa: E402
from hierarchical_plan import solve_hierarchical_reblocking  # noqa: E402
from metrics import (  # noqa: E402
    TIER_COLORS,
    TIER_LABELS,
    TIER_ORDER,
    common_pareto_bounds,
    compute_pareto_summary,
    evaluate_polygon_human_impact,
    score_plan,
)
from reblock_core import synth_block, tradeoff_front  # noqa: E402

EXPORT_DIR = ROOT / "results" / "export_layers"
R2_FRONTS_CSV = ROOT / "results" / "r2" / "exact_fronts.csv"
R3_SUMMARY_CSV = ROOT / "results" / "r3" / "table3_city_summary.csv"
HIER_SUMMARY_JSON = ROOT / "results" / "hierarchical" / "eligible_medial" / "summary.json"


def _plot_geom_poly(ax, geom, **kwargs) -> None:
    if geom is None or geom.is_empty:
        return
    parts = geom.geoms if hasattr(geom, "geoms") else [geom]
    for part in parts:
        if part.geom_type == "Polygon" and not part.is_empty:
            gx, gy = part.exterior.xy
            ax.fill(gx, gy, **kwargs)


def _render_plan_map(
    bldgs_gdf: gpd.GeoDataFrame,
    impacts: list[dict],
    tier_counts: dict[str, int],
    spine_lines: list[LineString],
    spur_lines: list[LineString] = (),
    *,
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
    title: str = "4-Color Architectural Severity Map",
):
    fig, ax = plt.subplots(figsize=(7.5, 6.0), facecolor="#ffffff")
    ax.set_facecolor("#f8fafc")
    impact_map = {item["bldg_idx"]: item for item in impacts}

    for idx, geom in enumerate(bldgs_gdf.geometry):
        tier = impact_map.get(idx, {}).get("tier", "none")
        _plot_geom_poly(ax, geom, color=TIER_COLORS[tier], alpha=0.90, edgecolor="#0f172a", lw=0.7, zorder=3)

    for ln in spine_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_geom_poly(ax, make_flat_road_buffer(ln, vehicular_width_m, "center"), color="#1d4ed8", alpha=0.22, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#1e3a8a", lw=2.8, solid_capstyle="round", zorder=4)

    for ln in spur_lines:
        if ln is None or ln.is_empty:
            continue
        _plot_geom_poly(ax, make_flat_road_buffer(ln, pedestrian_width_m, "center"), color="#0f766e", alpha=0.14, zorder=2)
        rx, ry = ln.xy
        ax.plot(rx, ry, color="#0f766e", lw=1.2, ls="--", zorder=4)

    handles = [
        mpatches.Patch(facecolor=TIER_COLORS[t], edgecolor="#0f172a", label=f"{TIER_LABELS[t]} ({tier_counts.get(t, 0)})")
        for t in TIER_ORDER
    ]
    handles.append(Line2D([0], [0], color="#1e3a8a", lw=2.8, label=f"Vehicular Spine ({vehicular_width_m:g} m)"))
    if spur_lines:
        handles.append(Line2D([0], [0], color="#0f766e", lw=1.2, ls="--", label=f"Pedestrian Spurs ({pedestrian_width_m:g} m)"))

    ax.set_title(title, fontweight="bold", color="#0f2942", pad=10)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=8.0, frameon=True)
    plt.tight_layout()
    return fig


def _to_geojson_bytes(gdf: gpd.GeoDataFrame) -> bytes:
    if gdf.crs is not None:
        return gdf.to_crs(4326).to_json().encode("utf-8")
    return gdf.to_json().encode("utf-8")


@st.cache_data(show_spinner=False)
def _load_dar_tandale_layers():
    d = EXPORT_DIR / "dar_tandale"
    if not d.exists():
        return None
    bldgs = gpd.read_file(d / "buildings_severity_4color.gpkg")
    smooth = gpd.read_file(d / "smoothed_carriageways.gpkg") if (d / "smoothed_carriageways.gpkg").exists() else gpd.GeoDataFrame()
    swept = gpd.read_file(d / "swept_path_road_poly.gpkg") if (d / "swept_path_road_poly.gpkg").exists() else gpd.GeoDataFrame()
    scorecard = json.loads((d / "drivability_scorecard.json").read_text(encoding="utf-8"))
    return bldgs, smooth, swept, scorecard


@st.cache_data(show_spinner=False)
def _load_r2_fronts() -> pd.DataFrame:
    if not R2_FRONTS_CSV.exists():
        return pd.DataFrame()
    return pd.read_csv(R2_FRONTS_CSV)


def main() -> None:
    st.set_page_config(page_title="Road-Planner Co-Design Simulator", layout="wide")
    st.title("Displacement-Aware Street Reblocking: Municipal Co-Design Simulator")
    st.caption("Unified 6-Metric Scorecard · 4-Tier Architectural Severity · M1–M4 Trade-Off Explorer")

    with st.sidebar:
        st.header("Co-Design Controls")
        mode = st.radio(
            "Data Source",
            ["Pre-Exported Ground Truth (Dar es Salaam Tandale)", "Interactive Synthetic Block (Live Solver)"],
        )
        width_m = st.select_slider("Vehicular Road Width (m)", options=[3.0, 4.0, 6.0], value=4.0)
        policy = st.selectbox(
            "Access Policy",
            ["Strict Frontage (k = 1)", "Courtyard Spine (k <= 2)", "Hierarchical (4m Spine + 1.5m Spurs)"],
        )
        lam_val = st.select_slider("Displacement Aversion (λ)", options=[0.0, 1.0, 10.0, 100.0], value=10.0)

    if mode.startswith("Pre-Exported"):
        loaded = _load_dar_tandale_layers()
        if loaded is None:
            st.error("Pre-exported layers not found under `results/export_layers/dar_tandale/`.")
            return
        bldgs, smooth, swept, raw_sc = loaded
        swept_poly = swept.geometry.union_all() if not swept.empty else None
        hi = evaluate_polygon_human_impact(swept_poly, bldgs)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Turning Compliance (%)", f"{raw_sc.get('turn_compliance_pct', 0.0):.1f}%")
        k2.metric("Tortuosity (τ)", f"{raw_sc.get('tortuosity', 1.0):.3f}")
        k3.metric("Severe Demolitions (≥50% / <12 m²)", f"{hi.n_severe} / {hi.n_buildings}")
        k4.metric("Destroyed / Remaining (m²)", f"{hi.destroyed_area_m2:.1f} / {hi.remaining_area_m2:.1f}")

        left, right = st.columns([1.25, 1.0])
        with left:
            spine_lines = list(smooth.geometry) if not smooth.empty else []
            fig = _render_plan_map(
                bldgs,
                hi.building_impacts,
                hi.tier_counts,
                spine_lines,
                vehicular_width_m=float(raw_sc.get("carriageway_width_m", 4.0)),
                title="Dar es Salaam (Tandale) — 4-Color Architectural Severity",
            )
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

            # Re-color GeoDataFrame with standardized palette for GeoJSON export
            export_bldgs = bldgs.copy()
            export_bldgs["tier"] = [b["tier"] for b in hi.building_impacts]
            export_bldgs["color_hex"] = [b["color_hex"] for b in hi.building_impacts]
            st.download_button(
                "Export 4-Color Buildings (GeoJSON)",
                data=_to_geojson_bytes(export_bldgs),
                file_name="dar_tandale_buildings_4color.geojson",
                mime="application/geo+json",
            )

        with right:
            r2_df = _load_r2_fronts()
            if not r2_df.empty:
                exact = r2_df[r2_df.frontier_type == "exact_epsilon"]
                st.subheader("R2 Exact Pareto Explorer (160 Certified Blocks)")
                slum_choices = sorted(exact.slum_name.unique())
                sel_slum = st.selectbox("Inspect R2 Settlement", slum_choices)
                sub = exact[exact.slum_name == sel_slum].sort_values("n_hit")
                fig_p, ax_p = plt.subplots(figsize=(5.5, 4.0))
                ax_p.plot(sub["length_m"], sub["n_hit"], "o-", color="#1e40af", lw=2.0)
                ax_p.set_xlabel("New Road Length (m)")
                ax_p.set_ylabel("Structures Hit (count)")
                ax_p.set_title(f"{sel_slum}: Exact ε-Constraint Pareto Front")
                ax_p.grid(True, linestyle=":", alpha=0.6)
                st.pyplot(fig_p, use_container_width=True)
                plt.close(fig_p)

                pts = list(zip(sub["length_m"], sub["n_hit"]))
                ideal, ref = common_pareto_bounds([pts])
                ps = compute_pareto_summary(pts, ref_point=ref, ideal_point=ideal, normalize=True)
                st.json({
                    "exact_points": ps.n_points,
                    "nondominated": ps.n_nondominated,
                    "shared_hypervolume": ps.hypervolume,
                })
    else:
        n_bldgs = st.sidebar.slider("Synthetic Buildings", min_value=16, max_value=49, value=25, step=1)
        seed = st.sidebar.number_input("Random Seed", min_value=0, max_value=100, value=5, step=1)
        bld, block_poly = synth_block(int(n_bldgs), seed=int(seed), pitch=7.5, crs=32643)
        existing_veh = [LineString(block_poly.exterior.coords)]

        if policy.startswith("Hierarchical"):
            res = solve_hierarchical_reblocking(
                block_poly,
                bld,
                vehicular_width_m=width_m,
                pedestrian_width_m=1.5,
                time_limit=30.0,
            )
            spine_lines = res["spine_lines"]
            spur_lines = res["spur_lines"]
            pre_bufs = (
                [make_flat_road_buffer(ln, width_m, "center") for ln in spine_lines]
                + [make_flat_road_buffer(ln, 1.5, "center") for ln in spur_lines]
            )
            sc = score_plan(
                "M4_interactive",
                bld,
                vehicular_lines=spine_lines,
                pedestrian_lines=spur_lines,
                existing_vehicular_lines=existing_veh,
                vehicular_width_m=width_m,
                pedestrian_width_m=1.5,
                smooth_corridors=False,
                pre_smoothing_buffers=pre_bufs,
                status=res["status"],
                solve_time_s=res["stage1"]["solve_s"] + res["stage2"]["solve_s"],
            )
        else:
            max_k = 1 if "k = 1" in policy else 2
            rows = tradeoff_front(bld, block_poly, width=width_m, lams=[0.0, 1.0, 10.0, 100.0], max_k=max_k, return_geoms=True)
            chosen = min(rows, key=lambda r: abs(r["lam"] - lam_val))
            spine_lines = chosen["roads"]
            spur_lines = []
            pre_bufs = [make_flat_road_buffer(ln, width_m, "center") for ln in spine_lines]
            sc = score_plan(
                f"Steiner_k{max_k}",
                bld,
                vehicular_lines=spine_lines,
                existing_vehicular_lines=existing_veh,
                vehicular_width_m=width_m,
                pedestrian_width_m=0.0,
                smooth_corridors=False,
                pre_smoothing_buffers=pre_bufs,
                status="Optimal" if chosen["all_terminals_connected"] else "Partial",
            )

        flat = sc.to_flat_dict()
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("New Road (m)", f"{flat['length_m']:.1f} m")
        k2.metric("Severe Demolitions", f"{flat['n_severe']} / {flat['n_buildings']}")
        k3.metric("Destroyed / Remaining (m²)", f"{flat['destroyed_area_m2']:.1f} / {flat['remaining_area_m2']:.1f}")
        k4.metric("30m Network Reach", f"{flat['network_reach_30m_share'] * 100:.1f}%")

        left, right = st.columns([1.25, 1.0])
        with left:
            fig = _render_plan_map(
                bld,
                sc.human_impact.building_impacts,
                sc.human_impact.tier_counts,
                spine_lines,
                spur_lines,
                vehicular_width_m=width_m,
                pedestrian_width_m=1.5,
                title=f"Live Co-Design Plan ({policy}, {width_m:g} m)",
            )
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

            out_gdf = bld.copy()
            out_gdf["tier"] = [b["tier"] for b in sc.human_impact.building_impacts]
            out_gdf["color_hex"] = [b["color_hex"] for b in sc.human_impact.building_impacts]
            st.download_button(
                "Export Plan Buildings (GeoJSON)",
                data=_to_geojson_bytes(out_gdf),
                file_name="codesign_buildings_4color.geojson",
                mime="application/geo+json",
            )
        with right:
            st.subheader("Unified 6-Metric Scorecard")
            st.json(flat)


if __name__ == "__main__":
    main()
