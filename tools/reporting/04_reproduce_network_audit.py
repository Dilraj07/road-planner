"""Reproduce the network audit on frozen local vector inputs and small counterexamples."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import importlib
import json
from math import isfinite
from pathlib import Path
import subprocess
import sys
import types
from xml.etree import ElementTree

import geopandas as gpd
import highspy
import matplotlib
import networkx as nx
import shapely
from shapely.geometry import LineString, box

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("src", "scripts")]
from exact_steiner import solve_group_steiner
from geometry_audit import _menger_radius_and_angle, audit_dead_ends
CLEAN_SITES = importlib.import_module("01_fetch_clean_sites").CLEAN_SITES
from data_loader import assign_buildings, clean_buildings, polygonize_blocks
from hierarchical_plan import link_street, solve_hierarchical_reblocking
from medial_graph import build_medial_axis_gap_graph
from metrics import compute_network_access_metrics
from reblock_core import ROAD, tradeoff_front
import numpy as np


def vector_cases(inputs):
    raw = ROOT / "data/raw/bengaluru"
    footprints_file = raw / "vida_candidates_imagery_check.geojson"
    boundaries_file = raw / "slum_candidates_imagery_check.geojson"
    streets_file = ROOT / "data/cache/streets_drive_63aae7a1508f.parquet"
    inputs.extend([footprints_file, boundaries_file, streets_file])
    footprints = gpd.read_file(footprints_file).to_crs(32643)
    boundaries = gpd.read_file(boundaries_file).to_crs(32643)
    streets = gpd.read_parquet(streets_file).to_crs(32643)
    for name in ("SRI_RAM_NAGAR", "JCW_NAGAR"):
        poly = boundaries.loc[boundaries.Slum_Name == name, "geometry"].iloc[0]
        bld = footprints[footprints.Slum_Name == name].reset_index(drop=True)
        yield name, poly, bld, streets[streets.intersects(poly.buffer(45))], None, None

    site = ROOT / "data/clean_sites/dar_tandale"
    inputs.extend(sorted(site.glob("*.gpkg")))
    buildings = gpd.read_file(site / "buildings.gpkg")
    alleys = gpd.read_file(site / "existing_alleys.gpkg")
    civic = gpd.read_file(site / "civic_anchors.gpkg")
    roads = gpd.read_file(site / "roads_drive.gpkg")
    frame = gpd.GeoSeries([box(*CLEAN_SITES[site.name]["bbox"])], crs=4326).to_crs(buildings.crs).iloc[0]
    x0, y0, x1, y1 = frame.bounds
    expected = [box(x, y, x + 8, y + 8)
                for x in range(int(x0) + 10, int(x0) + 120, 15)
                for y in range(int(y0) + 10, int(y0) + 120, 15)]
    assert all(a.equals(b) for a, b in zip(buildings.geometry, expected, strict=True))
    assert list(roads.geometry) == [LineString([(x0, y0), (x1, y0)]), LineString([(x0, y0), (x0, y1)])]
    assert list(alleys.geometry) == [LineString([(x0 + 50, y0), (x0 + 50, y1)]),
                                     LineString([(x0, y0 + 50), (x1, y0 + 50)])]
    assert civic.geometry.iloc[0].equals(box(x0 + 70, y0 + 70, x0 + 95, y0 + 95)) and len(civic) == 1
    yield "TANDALE_MOCK", box(*buildings.total_bounds).buffer(5, join_style="mitre"), buildings, roads, alleys, civic


def live_osm_case(path, inputs):
    """Freeze a dated OSM map response. Use the largest enclosed block by building count."""
    path = path.resolve()
    inputs.append(path)
    bounds = ElementTree.parse(path).getroot().find("bounds").attrib
    wgs84_bbox = [float(bounds[k]) for k in ("minlon", "minlat", "maxlon", "maxlat")]
    frame = gpd.GeoSeries([box(*wgs84_bbox)], crs=4326).to_crs(32737).iloc[0]
    lines = gpd.read_file(path, layer="lines").to_crs(32737)
    polygons = gpd.read_file(path, layer="multipolygons").to_crs(32737)
    roads = lines[lines.highway.isin(("residential", "service", "unclassified", "primary", "secondary", "tertiary",
                                     "living_street"))]
    alleys = lines[lines.highway.isin(("footway", "pedestrian", "steps", "path"))]
    blocks = polygonize_blocks(roads.geometry, frame)
    buildings = assign_buildings(clean_buildings(polygons[polygons.building.notna()]), blocks)
    enclosed = buildings[buildings.block_id.isin(blocks.index[~blocks.edge_block])]
    block_id = enclosed.groupby("block_id").size().idxmax()
    bld = enclosed[enclosed.block_id == block_id].reset_index(drop=True)
    poly = blocks.loc[block_id, "geometry"]
    return "TANDALE_OSM_SAMPLE", poly, bld, roads[roads.intersects(poly.buffer(45))], alleys, None


def components(lines, streets, tolerance):
    """Planar linework screen. A proximity hit still requires a verified tie-in."""
    parts = list(shapely.get_parts(shapely.union_all(lines))) if lines else []
    graph = nx.Graph()
    for part in parts:
        coords = list(part.coords)
        graph.add_edges_from((a, b, {"length": LineString([a, b]).length}) for a, b in zip(coords, coords[1:]))
    road_union = shapely.union_all(list(streets.geometry))
    rooted, isolated, nearest = 0, 0.0, []
    for nodes in nx.connected_components(graph):
        edges = graph.subgraph(nodes).edges(data="length")
        gaps = [LineString([a, b]).distance(road_union) for a, b, _ in edges]
        gap = min(gaps) if not road_union.is_empty else None
        nearest.append(gap)
        if gap is not None and gap <= tolerance:
            rooted += 1
        else:
            isolated += sum(length for _, _, length in edges)
    return {
        "components": len(nearest),
        "near_mapped_street_components": rooted,
        "length_without_nearby_street_m": round(isolated, 3),
        "component_min_street_gaps_m": sorted(round(gap, 3) for gap in nearest if gap is not None),
    }


def counterexamples():
    public = LineString([(0, 0), (40, 0)])
    orphan = LineString([(0, 50), (40, 50)])
    buildings = gpd.GeoDataFrame(geometry=[box(19, 48, 21, 49)], crs=32643)
    invented = nx.Graph()
    invented.add_nodes_from([(0, {"pos": (12, 12)}), (1, {"pos": (15, 12)})])
    invented.add_edge(0, 1, weight=3)
    linked = link_street(invented, box(0, 0, 30, 30))
    # A spur count that stops at the first branch misses cumulative dead-end travel.
    fork = nx.Graph()
    fork.add_edge("street", "start", length_m=1, is_gateway_edge=True)
    fork.add_edge("start", "junction", length_m=35)
    fork.add_edge("junction", "tail", length_m=30)
    fork.add_edge("junction", "side", length_m=10)
    # The linework lacks level metadata, so a grade-separated crossing can
    # appear as an interchange. The target-tagging pass can also miss a node.
    crossing = compute_network_access_metrics(
        gpd.GeoDataFrame(geometry=[box(19, 11, 21, 12)], crs=32643),
        existing_vehicular_lines=[public],
        planned_pedestrian_lines=[LineString([(20, 0), (20, 20)])],
    )
    # Two edge footprints totalling exactly the severe-share threshold.
    severe = solve_group_steiner(
        [(0, 1), (1, 2)], [1.0, 1.0], [0], [{2}], building_area={0: 100.0},
        edge_overlaps=[[(0, 0.25)], [(0, 0.25)]], loss_atoms=[(0, 0.25, [0]), (0, 0.25, [1])],
        lambda_demo=50.0, threads=1,
    )
    near_boundary = solve_group_steiner(
        [(0, 1), (1, 2)], [1.0, 1.0], [0], [{2}], building_area={0: 100.0},
        edge_overlaps=[[(0, 0.25)], [(0, 0.24995)]], loss_atoms=[(0, 0.25, [0]), (0, 0.24995, [1])],
        lambda_demo=50.0, threads=1,
    )
    return {
        "detached_vehicular_reported": asdict(compute_network_access_metrics(
            buildings, existing_vehicular_lines=[public], planned_vehicular_lines=[orphan],
        )),
        "separate_plan_components": components([orphan], gpd.GeoDataFrame(geometry=[public]), 0.05),
        "synthetic_gateway": {"nodes": list(linked.neighbors(ROAD)), "gap_m": 12, "weight": linked[ROAD][0]["weight"]},
        "endpoint_grounded_fork": {"longest_leaf_path_m": 66, "reported_violations": audit_dead_ends(fork)},
        "right_angle_crossing_without_level_metadata": asdict(crossing),
        "u_turn": {"radius": str(_menger_radius_and_angle(*np.array([[0, 0], [2, 0], [0, 0]]))[0]),
                   "angle_deg": _menger_radius_and_angle(*np.array([[0, 0], [2, 0], [0, 0]]))[1]},
        "exact_severe_boundary": {k: severe.get(k) for k in ("status", "objective", "n_severe", "severe_ids")},
        "just_below_severe_boundary": {k: near_boundary.get(k) for k in ("status", "objective", "n_severe", "severe_ids")},
    }


def previous_planner():
    rev = subprocess.check_output(["git", "rev-parse", "cc4d2ca^"], cwd=ROOT, text=True).strip()
    code = subprocess.check_output(["git", "show", f"{rev}:src/hierarchical_plan.py"], cwd=ROOT, encoding="utf-8")
    module = types.ModuleType("pre_unserved_diagnostics")
    exec(compile(code, f"{rev}:src/hierarchical_plan.py", "exec"), module.__dict__)
    return rev, module.solve_hierarchical_reblocking


def plot_case(ax, poly, buildings, streets, spine, spurs):
    streets.plot(ax=ax, color="#2f6946", linewidth=1.1)
    buildings.plot(ax=ax, color="#9ca3af", edgecolor="#646b76", linewidth=0.18)
    gpd.GeoSeries([poly.boundary], crs=buildings.crs).plot(ax=ax, color="#292f3a", linewidth=0.6, linestyle="--")
    for lines, color in ((spine, "#225ec2"), (spurs, "#c76700")):
        if lines:
            gpd.GeoSeries(lines, crs=buildings.crs).plot(ax=ax, color=color, linewidth=1.25)
    x0, y0, x1, y1 = poly.bounds
    ax.set(xlim=(x0 - 14, x1 + 14), ylim=(y0 - 14, y1 + 14), aspect="equal")
    ax.set_axis_off()


def json_finite(value):
    if isinstance(value, dict):
        return {k: json_finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_finite(v) for v in value]
    return None if isinstance(value, float) and not isfinite(value) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/audit")
    parser.add_argument("--time-limit", type=float, default=20)
    parser.add_argument("--tandale-osm", type=Path, help="Optional dated OSM API map snapshot for a third real case")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    prev_rev, prev_solve = previous_planner()
    inputs = []
    rows = []
    cases = list(vector_cases(inputs))
    if args.tandale_osm:
        cases.append(live_osm_case(args.tandale_osm, inputs))
    fig, axes = plt.subplots(len(cases), 3, figsize=(12, 3.4 * len(cases) + 0.7), layout="constrained")
    for index, (site, poly, bld, streets, alleys, civic) in enumerate(cases):
        candidate = build_medial_axis_gap_graph(poly, bld, alleys)
        legacy = tradeoff_front(bld, poly, lams=[10.0], buffer_mode="centred", return_geoms=True)[0]
        opts = dict(corridor_graph=candidate, civic=civic,
                    time_limit=args.time_limit, threads=1, compare_flat=True)
        current = solve_hierarchical_reblocking(poly, bld, **opts)
        cols = [("R3 heuristic", legacy["roads"], []),
                ("Hierarchical medial", current["spine_lines"], current["spur_lines"]),
                ("Flat medial", current["flat_lines"], [])]
        row = {"site": site, "n_buildings": len(bld), "k": current["block_k"], "graph_nodes": len(candidate),
               "graph_edges": candidate.number_of_edges(), "legacy": {k: legacy[k] for k in ("buildings_hit", "n_cut_off", "all_terminals_connected", "share_reach", "share_network_reach")},
               "current": {k: current[k] for k in ("status", "stage1", "stage2", "flat_status", "flat_gap", "n_frontage_fallback",
                   "flat_n_detached", "n_unreachable_k1", "n_unserved_k1", "served_k1", "share_k1", "share_k2_after_spine",
                   "total_vehicular_length_m", "total_pedestrian_length_m", "flat_vehicular_length_m",
                   "destroyed_area_m2", "flat_destroyed_area_m2", "severe_demolitions", "flat_severe_demolitions",
                   "unserved_k1")}}
        logical = nx.Graph()
        logical.add_edges_from(current["edges"][k] for k in current["spine_edges"] + current["spur_edges"])
        row["hierarchical_graph_components_without_virtual_root"] = nx.number_connected_components(logical)
        if site in ("SRI_RAM_NAGAR", "JCW_NAGAR"):
            prior = prev_solve(poly, bld, **{**opts, "compare_flat": False})
            keys = ("status", "spine_edges", "spur_edges", "share_k1", "destroyed_area_m2")
            row["before_diagnostics_same_selection_and_metrics"] = all(prior[k] == current[k] for k in keys)
        if site == "TANDALE_MOCK":
            unlocked = solve_hierarchical_reblocking(poly, bld, **{**opts, "civic": None, "compare_flat": False})
            row["unlocked_sensitivity"] = {k: unlocked[k] for k in ("status", "share_k1", "served_k1", "severe_demolitions")}
        row["mapped_street_proximity"] = {}
        for col, (label, spine, spurs) in enumerate(cols):
            lines = spine + spurs
            row["mapped_street_proximity"][label] = {
                str(tol): components(lines, streets, tol) for tol in (0.05, 0.25, 1.5)
            }
            plot_case(axes[index, col], poly, bld, streets, spine, spurs)
            statuses = ("", current["status"], current["flat_status"].upper())
            suffix = f" ({statuses[col].lower()})" if statuses[col] not in ("", "OPTIMAL") else ""
            axes[index, col].set_title(f"{site.replace('_', ' ').title()}  |  {label}{suffix}", fontsize=9)
        rows.append(row)
        print(site, current["status"], current["share_k1"], current["flat_status"], flush=True)
    legend = [Line2D([], [], color=color, label=label) for color, label in
              [("#2f6946", "Drive streets"), ("#225ec2", "New vehicle roads"),
               ("#c76700", "New walking routes"), ("#9ca3af", "Footprints")]]
    legend.append(Line2D([], [], color="#292f3a", linestyle="--", label="Analysis boundary"))
    fig.legend(handles=legend, loc="outside lower center", ncol=5, frameon=False,
               title="Mapped streets and Tandale OSM footprints © OpenStreetMap contributors · openstreetmap.org/copyright")
    fig.suptitle("Proposed centerlines against mapped streets", fontsize=16)
    fig.savefig(args.out / "technical_network_maps.png", dpi=165)
    plt.close(fig)
    payload = {"commit": rev, "historical_planner_commit": prev_rev,
               "historical_scope": "Historical hierarchical module with current dependencies and identical input/options",
               "python": sys.version.split()[0], "highs": highspy.Highs().version(), "geopandas": gpd.__version__,
               "shapely": shapely.__version__, "threads": 1, "seconds_per_solve": args.time_limit,
               "tandale_input": "All four local layers exactly match fetch_site(mock=True) geometry",
               "input_sha256": {}, "sites": rows, "counterexamples": counterexamples()}
    for path in inputs:
        name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
        with path.open("rb") as stream:
            payload["input_sha256"][name] = hashlib.file_digest(stream, "sha256").hexdigest()
    (args.out / "technical_network_audit.json").write_text(
        json.dumps(json_finite(payload), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
