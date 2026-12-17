"""Evaluate and draw planning proposals on community-mapped Kibera blocks."""

import argparse
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

_cml = importlib.import_module("03_compare_mapped_layouts")
draw, street_contact_review = _cml.draw, _cml.street_contact_review
from data_loader import clean_buildings, polygonize_blocks
from hierarchical_plan import access_depth, solve_hierarchical_reblocking
from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph
from reblock_core import tessellate


def read_layer(archive, name):
    source = json.loads(archive.read(f"Kibera_GIS_Package/geojson/{name}.geojson"))
    return gpd.GeoDataFrame.from_features(source, crs=4326).to_crs(32737)


def render_case(out, boundary, buildings, streets, graph, plan, summary):
    fig, axes = plt.subplots(1, 3, figsize=(10, 4.2), layout="constrained")
    for ax in axes:
        draw(ax, boundary, buildings, streets)
        ax.annotate("N", xy=(0.94, 0.96), xytext=(0.94, 0.86), xycoords="axes fraction",
                    ha="center", va="center", fontsize=8,
                    arrowprops={"arrowstyle": "->", "color": "#263238"})
    gpd.GeoSeries([data["geometry"] for _, _, data in graph.edges(data=True)], crs=buildings.crs).plot(
        ax=axes[1], color="#007885", linewidth=0.55, alpha=0.65,
    )
    draw(axes[2], boundary, buildings, streets, plan, summary["geometry"]["contacts"])
    axes[0].set_title("Mapped roof footprints and streets", fontsize=10)
    axes[1].set_title("Candidate network", fontsize=10)
    mode = "Vehicle and walking proposal" if plan["spine_lines"] else "Walking proposal after screening"
    axes[2].set_title(mode, fontsize=10)
    fig.suptitle(f"{summary['village']}, Kibera | block {summary['block_id']} | "
                 f"{summary['width_m']:g} m vehicle setting", fontsize=12)
    fig.legend(handles=[
        Patch(facecolor="#cbd2d8", edgecolor="#67717c", label="Mapped roof footprint"),
        Line2D([], [], color="#263238", label="Existing mapped street"),
        Line2D([], [], color="#007885", label="Candidate alignment"),
        Patch(facecolor="#146786", label="Proposed vehicle corridor"),
        Patch(facecolor="#e39323", label="Proposed walking corridor"),
        Patch(facecolor="none", edgecolor="#a12065", label="Unserved frontage"),
    ], loc="outside lower center", ncol=3, frameon=False, fontsize=8,
        title="Source: Kibera Community Map and © OpenStreetMap contributors", title_fontsize=8)
    fig.savefig(out.with_suffix(".png"), dpi=300)
    fig.savefig(out.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.archive) as archive:
        roads = read_layer(archive, "roads")
        roofs = clean_buildings(read_layer(archive, "buildings"))
        villages = read_layer(archive, "villages")
        barriers = read_layer(archive, "waterways").geometry.union_all().union(
            read_layer(archive, "railway").geometry.union_all(),
        )

    drive = roads[roads.highway.isin(
        ("residential", "service", "unclassified", "living_street", "primary", "secondary", "tertiary")
    ) & roads.bridge.fillna("").isin(("", "no", "false"))]
    walk = roads[roads.highway.isin(("footway", "path", "pedestrian")) &
                 roads.bridge.fillna("").isin(("", "no", "false"))]
    frame = shapely.box(*villages.total_bounds).buffer(25)
    blocks = polygonize_blocks(roads.loc[drive.index.union(walk.index)].geometry, frame)
    village_area = villages.geometry.union_all()
    roof_points = roofs.geometry.representative_point()
    cases = []
    for block_id, row in blocks.iterrows():
        boundary = row.geometry
        if row.edge_block or boundary.intersection(village_area).area < 0.95 * boundary.area:
            continue
        buildings = roofs.loc[roof_points.within(boundary)].reset_index(drop=True)
        if not 8 <= len(buildings) <= 80:
            continue
        local_streets = drive[drive.intersects(boundary.buffer(10))]
        if local_streets.empty or not local_streets.intersects(boundary.buffer(1.5)).any():
            continue
        depth = access_depth(tessellate(buildings, boundary), list(local_streets.geometry))
        initial_unserved = int((depth != 1).sum())
        if initial_unserved < 3:
            continue
        site = villages.loc[villages.geometry.intersection(boundary).area.idxmax()]
        cases.append((int((depth > 2).sum()), initial_unserved, int(block_id), str(site["name"]),
                      boundary, buildings, local_streets))

    results = []
    render = []
    for deep, initial, block_id, village, boundary, buildings, streets in sorted(
        cases, key=lambda case: (-case[0], -case[1], case[2]),
    )[:args.limit]:
        envelope = boundary.buffer(3)
        local_roofs = roofs[roofs.intersects(envelope)].geometry.union_all()
        obstacles = local_roofs.union(barriers.intersection(envelope))
        graph = build_medial_axis_gap_graph(
            boundary, buildings, walk[walk.intersects(boundary)], enable_bridge_fallback=False,
        )
        centroid = gpd.GeoSeries([boundary.representative_point()], crs=32737).to_crs(4326).iloc[0]
        for width in (4.0, 3.0):
            expanded = add_clearance_shortcuts(graph, envelope, obstacles, width)
            expanded = add_clearance_curves(expanded, envelope, obstacles, width)
            plan = solve_hierarchical_reblocking(
                boundary, buildings, expanded, vehicular_width_m=width,
                existing_street_lines=list(streets.geometry), allowed_area=envelope,
                protected_barriers=obstacles, require_vehicle_check=True, time_limit=8, threads=1,
            )
            geometry = street_contact_review(plan, streets, buildings)
            geometry["all_roof_overlap_m2"] = shapely.union_all(
                plan["row_spine"] + plan["row_spur"],
            ).intersection(local_roofs).area
            summary = {
                "block_id": block_id, "village": village, "width_m": width, "n_roofs": len(buildings),
                "latitude": centroid.y, "longitude": centroid.x, "initial_unserved_frontage": initial,
                "initial_beyond_vehicle_depth": deep, "unserved_frontage": plan["n_unserved_k1"],
                "vehicle_length_m": plan["total_vehicular_length_m"],
                "walking_length_m": plan["total_pedestrian_length_m"],
                "status": plan["status"], "vehicle_screen": plan["vehicle_screen"],
                "stage1": plan["stage1"], "stage2": plan["stage2"], "geometry": geometry,
            }
            results.append(summary)
            print(village, block_id, width, initial, summary["unserved_frontage"],
                  round(summary["vehicle_length_m"], 1), round(summary["walking_length_m"], 1),
                  summary["vehicle_screen"]["status"], flush=True)
            if geometry["components_without_street_contact"] == 0 and geometry["all_roof_overlap_m2"] <= 1e-6:
                if plan["spine_lines"] and summary["vehicle_screen"]["status"] == "passed":
                    render.append(("vehicle", boundary, buildings, streets, expanded, plan, summary))
                elif plan["spur_lines"] and summary["unserved_frontage"] < initial and width == 4.0:
                    render.append(("walking", boundary, buildings, streets, expanded, plan, summary))
    chosen = []
    for label in ("vehicle", "walking"):
        examples = [item for item in render if item[0] == label]
        if examples:
            _, boundary, buildings, streets, graph, plan, summary = max(
                examples, key=lambda item: (
                    (item[-1]["initial_unserved_frontage"] - item[-1]["unserved_frontage"])
                    / item[-1]["initial_unserved_frontage"],
                    item[-1]["initial_unserved_frontage"] - item[-1]["unserved_frontage"],
                ),
            )
            render_case(args.out / label, boundary, buildings, streets, graph, plan, summary)
            chosen.append({"figure": label, "block_id": summary["block_id"], "width_m": summary["width_m"]})
    report = {
        "source_url": "https://kibrayouthnetwork.org/kibera-map/",
        "archive_sha256": sha256(args.archive.read_bytes()).hexdigest(),
        "eligible_windows": len(cases), "evaluated": results, "selected_figures": chosen,
        "selection": "Polygonize mapped driving and walking lines. Require 95% village overlap, 8 to 80 mapped roofs, "
                     "a drive street within 1.5 m and at least 3 unserved frontage targets. Rank by count beyond depth 2, "
                     "then baseline unserved, then block ID. Choose illustrations by coverage gain among connected, "
                     "zero-overlap outcomes. These illustrations are outcome-selected. All tested outcomes are retained.",
        "scope": "Plan-view screening only. No observed building entrances, measured vehicle movement or field approval.",
    }
    serializable = json.loads(json.dumps(report, default=float), parse_constant=lambda _: None)
    (args.out / "case_results.json").write_text(json.dumps(serializable, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
