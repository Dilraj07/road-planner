"""Screen community-mapped Kibera blocks for a follow-up road-planning case."""

import argparse
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import geopandas as gpd
import matplotlib.pyplot as plt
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


def layer(archive, name):
    path = f"Kibera_GIS_Package/geojson/{name}.geojson"
    return gpd.GeoDataFrame.from_features(json.loads(archive.read(path)), crs=4326).to_crs(32737)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    with ZipFile(args.archive) as archive:
        roads = layer(archive, "roads")
        roofs = clean_buildings(layer(archive, "buildings"))
        villages = layer(archive, "villages")
        water = layer(archive, "waterways")
        rail = layer(archive, "railway")
    drive = roads[roads.highway.isin(
        ("residential", "service", "unclassified", "living_street", "primary", "secondary", "tertiary")
    ) & roads.bridge.fillna("").isin(("", "no", "false"))]
    walk = roads[roads.highway.isin(("footway", "path", "pedestrian"))]
    frame = shapely.box(*villages.total_bounds).buffer(25)
    blocks = polygonize_blocks(drive.geometry, frame)
    village_union = villages.geometry.union_all()
    roof_points = roofs.geometry.representative_point()

    shortlist = []
    for block_id, row in blocks.iterrows():
        boundary = row.geometry
        if row.edge_block or boundary.intersection(village_union).area < 0.8 * boundary.area:
            continue
        buildings = roofs.loc[roof_points.within(boundary)].reset_index(drop=True)
        if not 15 <= len(buildings) <= 90:
            continue
        local_drive = drive[drive.intersects(boundary.buffer(12))]
        depth = access_depth(tessellate(buildings, boundary), list(local_drive.geometry))
        unmet_spine = int((depth > 2).sum())
        if not unmet_spine:
            continue
        local_walk = walk[walk.intersects(boundary)]
        graph = build_medial_axis_gap_graph(boundary, buildings, local_walk, enable_bridge_fallback=False)
        envelope = boundary.buffer(3.0)
        obstacles = shapely.union_all([
            *roofs.geometry[roofs.intersects(envelope)],
            *water.geometry[water.intersects(envelope)],
            *rail.geometry[rail.intersects(envelope)],
        ])
        clear_length = sum(
            data["length_m"] for _, _, data in graph.edges(data=True)
            if not data["geometry"].buffer(2.0, cap_style="flat").intersects(obstacles)
        )
        if clear_length > 0:
            shortlist.append((clear_length, int(block_id), unmet_spine, boundary, buildings, local_drive,
                              graph, envelope, obstacles))

    results = []
    passing = []
    for clear_length, block_id, unmet_spine, boundary, buildings, local_drive, graph, envelope, obstacles in sorted(
        shortlist, key=lambda item: (-item[0], item[1])
    )[:args.limit]:
        graph = add_clearance_shortcuts(graph, envelope, obstacles, 4.0)
        graph = add_clearance_curves(graph, envelope, obstacles, 4.0)
        plan = solve_hierarchical_reblocking(
            boundary, buildings, graph, existing_street_lines=list(local_drive.geometry),
            allowed_area=envelope, protected_barriers=obstacles, require_vehicle_check=True,
            time_limit=8, threads=1,
        )
        contact = street_contact_review(plan, local_drive, buildings)
        point = gpd.GeoSeries([boundary.representative_point()], crs=32737).to_crs(4326).iloc[0]
        matching_villages = villages[villages.intersects(boundary)].copy()
        matching_villages["overlap"] = matching_villages.geometry.intersection(boundary).area
        village = matching_villages.sort_values("overlap", ascending=False).iloc[0].get("name")
        summary = dict(block_id=block_id, village=village, latitude=point.y, longitude=point.x,
                       buildings=len(buildings), initial_beyond_spine_target=unmet_spine,
                       clear_candidate_length_m=clear_length, vehicle_m=plan["total_vehicular_length_m"],
                       walking_m=plan["total_pedestrian_length_m"], unserved_frontage=plan["n_unserved_k1"],
                       status=plan["status"], stage1=plan["stage1"], stage2=plan["stage2"],
                       vehicle_screen=plan["vehicle_screen"], geometry_review=contact)
        results.append(summary)
        print(block_id, village, len(buildings), unmet_spine, summary["vehicle_screen"]["status"],
              round(summary["vehicle_m"], 1), flush=True)
        if (plan["spine_lines"] and plan["vehicle_screen"]["status"] == "passed"
                and all(item["contact_count"] for item in contact["components"])):
            passing.append((summary, boundary, buildings, local_drive, plan))

    args.out.mkdir(parents=True, exist_ok=True)
    chosen = passing[0] if passing else None
    report = {
        "archive_sha256": sha256(args.archive.read_bytes()).hexdigest(),
        "study": "Exploratory screening of frozen community-map data, with no observed entrances",
        "ranked_by": "4 m clear medial candidate length, then block ID",
        "eligible_blocks": len(shortlist),
        "evaluated": results,
        "chosen_block_id": chosen[0]["block_id"] if chosen else None,
    }
    (args.out / "screen.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if chosen:
        summary, boundary, buildings, streets, plan = chosen
        fig, axes = plt.subplots(1, 2, figsize=(9, 4.8), layout="constrained")
        draw(axes[0], boundary, buildings, streets)
        draw(axes[1], boundary, buildings, streets, plan, summary["geometry_review"]["contacts"])
        axes[0].set_title("Existing conditions")
        axes[1].set_title("Screened proposal")
        fig.suptitle(f"Kibera block {summary['block_id']}, {summary['village'] or 'Nairobi'}")
        fig.text(0.5, 0.01, "Black: mapped street   Blue: proposed vehicle corridor   Orange: walking path",
                 ha="center", fontsize=8)
        fig.savefig(args.out / "candidate.png", dpi=190)
        plt.close(fig)


if __name__ == "__main__":
    main()
