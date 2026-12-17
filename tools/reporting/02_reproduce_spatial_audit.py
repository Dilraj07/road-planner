"""Measure input, sampling and centerline sensitivity on the frozen audit cases."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
_rna = importlib.import_module("04_reproduce_network_audit")
ROOT, components, json_finite, live_osm_case, vector_cases = (
    _rna.ROOT, _rna.components, _rna.json_finite, _rna.live_osm_case, _rna.vector_cases
)

import geopandas as gpd
import networkx as nx
import numpy as np
from pyproj import Geod, Transformer
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, Point, box

from data_loader import assign_buildings, clean_buildings, polygonize_blocks
from hierarchical_plan import link_street, solve_hierarchical_reblocking
from medial_graph import build_medial_axis_gap_graph
from reblock_core import ROAD, parcel_depth, tessellate


def spatial_inputs(poly, buildings, streets):
    roofs = buildings.geometry.values
    outside = shapely.area(shapely.difference(roofs, poly))
    mapped = shapely.union_all(list(streets.geometry))
    roads = shapely.intersection(mapped, poly)
    overlap = shapely.length(shapely.intersection(roads, shapely.union_all(roofs)))
    return {
        "n_footprints": len(roofs),
        "median_footprint_m2": round(float(np.median(shapely.area(roofs))), 3),
        "footprints_crossing_outline": int(np.sum(outside > 0.05)),
        "footprint_area_outside_m2": round(float(outside.sum()), 3),
        "road_centerline_in_outline_m": round(float(roads.length), 3),
        "road_centerline_inside_roofs_m": round(float(overlap), 3),
        "footprints_touching_road_centerline": int(np.sum(shapely.intersects(roofs, roads))),
        "boundary_within_1_5m_of_mapped_drive_centerline_share": round(
            poly.boundary.intersection(shapely.buffer(mapped, 1.5)).length / poly.boundary.length, 4
        ),
        "building_columns": list(buildings.columns),
        "road_columns": list(streets.columns),
    }


def candidate_metrics(graph, poly, buildings, streets):
    lines = np.array([d["geometry"] for _, _, d in graph.edges(data=True)], dtype=object)
    if not len(lines):
        return {"edges": 0, "logical_components": nx.number_connected_components(graph)}
    lengths = shapely.length(lines)
    roofs = buildings.geometry.values
    tree = shapely.STRtree(roofs)
    roof_union = shapely.union_all(roofs)
    mapped = shapely.union_all(list(streets.geometry))
    widths = 2.0 * shapely.distance(lines, roofs[tree.nearest(lines)])
    row = {
        "edges": len(lines),
        "logical_components": nx.number_connected_components(graph),
        "length_m": round(float(lengths.sum()), 3),
        "bridge_edges": sum(d.get("edge_type") == "demolition_bridge" for _, _, d in graph.edges(data=True)),
        "centerline_roof_intersection_m": round(float(shapely.length(shapely.intersection(lines, roof_union)).sum()), 3),
        "widths_m": {},
    }
    for width in (1.5, 4.0, 6.0):
        section = shapely.buffer(lines, width / 2, cap_style="flat")
        outside = shapely.area(shapely.difference(section, poly)) > 0.01
        overlaps = shapely.area(shapely.intersection(section, roof_union)) > 0.01
        row["widths_m"][str(width)] = {
            "length_share_by_min_centerline_clearance": round(float(lengths[widths >= width].sum() / lengths.sum()), 4),
            "length_share_by_footprint_and_outline_screen": round(float(lengths[~(outside | overlaps)].sum() / lengths.sum()), 4),
        }
    roots = list(link_street(graph, poly).neighbors(ROAD))
    root_points = [Point(graph.nodes[n]["pos"]) for n in roots]
    row["virtual_root_count"] = len(roots)
    row["virtual_roots_within_1_5m_of_drive_centerline"] = int(np.sum(shapely.dwithin(root_points, mapped, 1.5)))
    return row


def parcel_metrics(buildings, poly, baseline=None):
    cells = tessellate(buildings, poly)
    depths = parcel_depth(cells, poly)
    finite = depths[np.isfinite(depths)]
    result = {"n_parcels_at_k1": int(np.sum(depths == 1)),
              "n_infinite_depth": int(np.sum(~np.isfinite(depths))),
              "max_finite_k": int(finite.max()) if len(finite) else None}
    if baseline is not None:
        result["n_changed_depth"] = int(np.sum(depths != baseline))
        result["n_changed_k1"] = int(np.sum((depths == 1) != (baseline == 1)))
    return result, depths


def reconcile_endpoints(result, poly, buildings, streets):
    """Diagnostic only. Move stored endpoints to one observed endpoint per graph vertex."""
    outcomes = {}
    bld = shapely.union_all(list(buildings.geometry))
    for role in ("spine", "spur"):
        outcomes[role] = list(zip([result["edges"][i] for i in result[f"{role}_edges"]],
                                  result[f"{role}_lines"], strict=True))
    incident = defaultdict(list)
    for edge, line in outcomes["spine"] + outcomes["spur"]:
        incident[edge[0]].append(line.coords[0])
        incident[edge[1]].append(line.coords[-1])
    anchors = {}
    for node, coords in incident.items():
        # A deterministic medoid is an observed endpoint, even at mixed-width junctions.
        xy = np.array(coords)
        costs = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2).sum(axis=1)
        anchors[node] = coords[int(np.argmin(costs))]
    raw, reconciled, moves = [], [], []
    loss_raw, loss_reconciled = [], []
    for role, paths in outcomes.items():
        width = result["widths_m"][0 if role == "spine" else 1]
        for (u, v), line in paths:
            coords = list(line.coords)
            moves.extend((Point(coords[0]).distance(Point(anchors[u])), Point(coords[-1]).distance(Point(anchors[v]))))
            new_line = LineString([anchors[u], *coords[1:-1], anchors[v]])
            raw.append(line)
            reconciled.append(new_line)
            loss_raw.append(line.buffer(width / 2, cap_style="flat"))
            loss_reconciled.append(new_line.buffer(width / 2, cap_style="flat"))
    return {
        "solver_status": result["status"],
        "stage1_gap": result["stage1"]["gap"],
        "stage2_gap": result["stage2"]["gap"],
        "n_shared_nodes": sum(len(points) > 1 for points in incident.values()),
        "n_shared_nodes_disagreeing_above_1mm": sum(
            max(Point(point).distance(Point(anchors[node])) for point in points) > 0.001
            for node, points in incident.items() if len(points) > 1
        ),
        "max_endpoint_move_m": round(max(moves, default=0.0), 4),
        "before": components(raw, streets, 1.5),
        "reconciled": components(reconciled, streets, 1.5),
        "model_row_before_roof_union_overlap_m2": round(float(shapely.union_all(loss_raw).intersection(bld).area), 3),
        "model_row_after_roof_union_overlap_m2": round(float(shapely.union_all(loss_reconciled).intersection(bld).area), 3),
        "length_outside_outline_before_m": round(sum(g.difference(poly).length for g in raw), 3),
        "length_outside_outline_after_m": round(sum(g.difference(poly).length for g in reconciled), 3),
    }


def synthetic_checks():
    polygon = box(0, 0, 10, 10)
    reverse = shapely.reverse(polygon)
    duplicate = gpd.GeoDataFrame({"source": ["a", "b"]}, geometry=[polygon, reverse], crs=32643)
    blocks = gpd.GeoDataFrame(geometry=[box(0, 0, 5.05, 10)], crs=32643)
    clipped = assign_buildings(duplicate.iloc[:1], blocks)
    # Both elevations project to a closed ring although there is no permitted junction between them.
    carto = [LineString(xy) for xy in [
        [(2, 2), (18, 2)], [(2, 18), (18, 18)], [(2, 2), (2, 18)], [(18, 2), (18, 18)],
    ]]
    routes = gpd.GeoSeries(carto, crs=32643)
    planar = polygonize_blocks(routes, box(0, 0, 20, 20))
    return {"topologically_equal_polygons_retained_after_cleaning": len(clean_buildings(duplicate)),
            "footprint_area_before_and_after_block_assignment_m2": [polygon.area, float(clipped.area.sum())],
            "interior_polygons_created_from_separate_road_levels": int(np.sum(~planar.edge_block)),
            "level_labels_in_fixture": [1, 1, 0, 0]}


def metric_scale(lon, lat, epsg):
    geod = Geod(ellps="WGS84")
    lon_end, lat_end, _ = geod.fwd(lon, lat, 90, 100)
    distances = {}
    for code in (epsg, 3857):
        transform = Transformer.from_crs(4326, code, always_xy=True)
        a, b = transform.transform(lon, lat), transform.transform(lon_end, lat_end)
        distances[str(code)] = round(float(np.linalg.norm(np.subtract(b, a))), 3)
    return distances


def package_schema(path):
    layers = {}
    with ZipFile(path) as bundle:
        for name in sorted(bundle.namelist()):
            if not name.endswith(".geojson"):
                continue
            features = json.loads(bundle.read(name))["features"]
            layers[Path(name).stem] = {
                "n_features": len(features),
                "geometry_types": sorted({f["geometry"]["type"] for f in features if f["geometry"]}),
                "properties": sorted({key for f in features for key in f["properties"]}),
            }
    return layers


def plot_sensitivity(sites, out):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained")
    names = [s["site"].replace("_", " ").title().replace("Osm", "OSM").replace("Jcw", "JCW") for s in sites]
    x = np.arange(len(sites))
    for j, width in enumerate(("1.5", "4.0", "6.0")):
        shares = [100 * s["candidate_variants"]["nominal"]["widths_m"][width]
                  ["length_share_by_footprint_and_outline_screen"] for s in sites]
        axes[0].bar(x + (j - 1) * 0.24, shares, width=0.23, label=f"{width} m")
    for j, (field, label) in enumerate((("before", "Stored endpoints"), ("reconciled", "Shared endpoint per node"))):
        lengths = [s["selected_linework_endpoint_experiment"][field]["length_without_nearby_street_m"] for s in sites]
        bars = axes[1].bar(x + (j - 0.5) * 0.34, lengths, width=0.32, label=label)
        axes[1].bar_label(bars, fmt="%.1f", padding=3, fontsize=8)
    axes[0].set(title="Candidate corridors passing the planar screen", ylabel="Share of candidate edge length (%)", ylim=(0, 88))
    axes[1].set(title="New components lacking drive-street proximity (1.5 m)",
                ylabel="Centerline length (m)", ylim=(0, 245))
    for ax in axes:
        ax.set_xticks(x, names, fontsize=9)
        ax.legend(frameon=False, fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#dedede", linewidth=0.5)
        ax.set_axisbelow(True)
    fig.savefig(out, dpi=165)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tandale-osm", type=Path, required=True)
    parser.add_argument("--time-limit", type=float, default=30)
    parser.add_argument("--out", type=Path, default=ROOT / "results/audit/spatial_preprocessing_sensitivity.json")
    parser.add_argument("--kibera-zip", type=Path, help="Optional downloaded Kibra Youth Network GIS package")
    args = parser.parse_args()
    inputs = []
    cases = [c for c in vector_cases(inputs) if c[0] != "TANDALE_MOCK"]
    cases.append(live_osm_case(args.tandale_osm, inputs))
    if args.kibera_zip:
        inputs.append(args.kibera_zip.resolve())
    rows = []
    for name, poly, buildings, streets, alleys, civic in cases:
        row = {"site": name, "inputs": spatial_inputs(poly, buildings, streets)}
        loc = gpd.GeoSeries([poly.centroid], crs=buildings.crs).to_crs(4326).iloc[0]
        row["measured_distance_for_100_ground_m"] = metric_scale(loc.x, loc.y, buildings.crs.to_epsg())
        row["parcel_nominal"], reference = parcel_metrics(buildings, poly)
        row["candidate_variants"] = {}
        for tag, step, snap, bridges, shift in (
            ("nominal", 1.5, 0.25, True, 0),
            ("half_wall_sample_step", 0.75, 0.25, True, 0),
            ("double_wall_sample_step", 3.0, 0.25, True, 0),
            ("without_bridge_fallback", 1.5, 0.25, False, 0),
            ("tighter_snap", 1.5, 0.05, True, 0),
            ("east_shift_0_5m", 1.5, 0.25, True, 0.5),
            ("east_shift_1m", 1.5, 0.25, True, 1.0),
            ("west_shift_1m", 1.5, 0.25, True, -1.0),
        ):
            footprints = buildings if not shift else buildings.set_geometry(buildings.geometry.map(lambda g: translate(g, xoff=shift)))
            start = time.perf_counter()
            graph = build_medial_axis_gap_graph(poly, footprints, alleys, sample_step_m=step,
                                               snap_tol_m=snap, enable_bridge_fallback=bridges)
            metrics = candidate_metrics(graph, poly, footprints, streets)
            metrics["seconds"] = round(time.perf_counter() - start, 3)
            if shift:
                metrics["parcel_change"], _ = parcel_metrics(footprints, poly, reference)
            row["candidate_variants"][tag] = metrics
            if tag == "nominal":
                result = solve_hierarchical_reblocking(poly, footprints, corridor_graph=graph, civic=civic,
                                                       time_limit=args.time_limit, threads=1)
                row["selected_linework_endpoint_experiment"] = reconcile_endpoints(result, poly, footprints, streets)
        rows.append(row)
        print(name, row["candidate_variants"]["nominal"]["edges"], flush=True)
    hashes = {}
    for path in inputs:
        with path.open("rb") as stream:
            hashes[str(path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name)] = (
                hashlib.file_digest(stream, "sha256").hexdigest()
            )
    payload = {"commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "time_limit_seconds": args.time_limit, "threads": 1, "input_sha256": hashes,
               "software": {"geopandas": gpd.__version__, "shapely": shapely.__version__, "networkx": nx.__version__},
               "synthetic_checks": synthetic_checks(), "sites": rows}
    if args.kibera_zip:
        payload["kibera_package_schema"] = package_schema(args.kibera_zip)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(json_finite(payload), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    plot_sensitivity(rows, args.out.with_suffix(".png"))


if __name__ == "__main__":
    main()
