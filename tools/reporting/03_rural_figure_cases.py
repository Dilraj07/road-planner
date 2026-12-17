"""Evaluate fixed windows of rural Nepal using frozen OpenStreetMap extracts."""

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

_cml = importlib.import_module("03_compare_mapped_layouts")
draw, street_contact_review = _cml.draw, _cml.street_contact_review
from data_loader import clean_buildings
from hierarchical_plan import access_depth, solve_hierarchical_reblocking
from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph
from reblock_core import tessellate

SITES = {
    "Barpak": (84.74451, 28.20291),
    "Laprak": (84.80140, 28.21915),
    "Gumda": (84.82240, 28.19400),
    "Saurpani": (84.72036, 28.17134),
    "Keraunja": (84.89940, 28.23934),
    "Ghandruk": (83.80780, 28.37690),
    "Sikles": (84.10500, 28.35796),
    "Kagbeni": (83.78312, 28.83664),
    "Marpha": (83.68613, 28.75092),
}
DRIVE = {"primary", "secondary", "tertiary", "unclassified", "residential", "service", "living_street"}
WALK = {"path", "footway", "pedestrian", "steps", "track"}
UTM = 32645
TILE = 150
VEHICLE_WIDTH = 4.0
FRONTAGE_HALF_WIDTH = 0.75


def read_osm(path):
    root = ET.parse(path).getroot()
    nodes = {node.get("id"): (float(node.get("lon")), float(node.get("lat")))
             for node in root.findall("node")}
    layers = {key: [] for key in ("buildings", "drive", "walk", "barriers")}
    dropped_relations = 0
    for relation in root.findall("relation"):
        tags = {tag.get("k"): tag.get("v") for tag in relation.findall("tag")}
        if tags.get("type") == "multipolygon" and "building" in tags:
            parts = []
            for member in relation.findall("member"):
                if member.get("role") not in {"outer", ""}:
                    continue
                way = root.find(f"way[@id='{member.get('ref')}']")
                if way is not None:
                    refs = [nd.get("ref") for nd in way.findall("nd")]
                    if len(refs) > 1 and all(ref in nodes for ref in refs):
                        parts.append(LineString([nodes[ref] for ref in refs]))
            # Protect the complete exterior, including any mapped courtyard.
            polygons = list(polygonize(unary_union(parts)))
            layers["buildings"].extend(polygons)
            dropped_relations += not polygons
    for way in root.findall("way"):
        tags = {tag.get("k"): tag.get("v") for tag in way.findall("tag")}
        refs = [node.get("ref") for node in way.findall("nd")]
        if len(refs) < 2 or not all(ref in nodes for ref in refs):
            continue
        coords = [nodes[ref] for ref in refs]
        if tags.get("building", "no") != "no" and len(refs) >= 4 and refs[0] == refs[-1]:
            layers["buildings"].append(Polygon(coords))
        surface = tags.get("bridge", "no") == tags.get("tunnel", "no") == "no"
        public = tags.get("access") not in {"no", "private"}
        road = tags.get("highway")
        if surface and public and road in DRIVE | WALK:
            layers["drive" if road in DRIVE else "walk"].append(LineString(coords))
        if tags.get("railway") in {"rail", "narrow_gauge"} or tags.get("waterway") in {"river", "stream", "canal"}:
            layers["barriers"].append(LineString(coords))
    return (
        {name: gpd.GeoDataFrame(geometry=geoms, crs=4326).to_crs(UTM)
         for name, geoms in layers.items()}, dropped_relations,
    )


def measured_frontage(tessellation, lines):
    # Give mapped and proposed centerlines the same frontage reach.
    return access_depth(tessellation, lines, snap_tol=FRONTAGE_HALF_WIDTH)


def screen_windows(center, buildings, drive, walk):
    x, y = Transformer.from_crs(4326, UTM, always_xy=True).transform(*center)
    points = buildings.geometry.representative_point()
    entries = []
    records = []
    for col in (-1, 0, 1):
        for row in (-1, 0, 1):
            xmin, ymin = x + (col - 0.5) * TILE, y + (row - 0.5) * TILE
            window = box(xmin, ymin, xmin + TILE, ymin + TILE)
            roofs = buildings.loc[points.within(window)].reset_index(drop=True)
            local_drive = drive[drive.intersects(window.buffer(3))]
            local_walk = walk[walk.intersects(window.buffer(3))]
            info = {"window": f"{col:+d},{row:+d}", "bounds_utm_m": window.bounds,
                    "mapped_roofs": len(roofs), "input_status": "eligible"}
            if not 12 <= len(roofs) <= 85:
                info["input_status"] = "outside_building_count"
            elif not local_drive.intersects(window.buffer(1.5)).any():
                info["input_status"] = "no_nearby_driving_street"
            else:
                baseline = list(local_drive.geometry) + list(local_walk.geometry)
                depth = measured_frontage(tessellate(roofs, window), baseline)
                info["unserved_before"] = int((depth != 1).sum())
                if info["unserved_before"] < 5:
                    info["input_status"] = "fewer_than_five_unserved_targets"
                else:
                    entries.append((info, window, roofs, local_drive, local_walk, depth))
            records.append(info)
    entries.sort(key=lambda case: (-case[0]["unserved_before"], case[0]["window"]))
    return entries[:2], records


def evaluate(case, buildings, barriers):
    info, window, roofs, drive, walk, depth = case
    envelope = window.buffer(3)
    surrounding_roofs = buildings[buildings.intersects(envelope)].geometry.union_all()
    obstacles = surrounding_roofs.union(barriers.geometry.union_all().intersection(envelope))
    graph = build_medial_axis_gap_graph(window, roofs, walk, enable_bridge_fallback=False)
    augmented = add_clearance_shortcuts(graph, envelope, obstacles, VEHICLE_WIDTH)
    augmented = add_clearance_curves(augmented, envelope, obstacles, VEHICLE_WIDTH)
    plan = solve_hierarchical_reblocking(
        window, roofs, augmented, vehicular_width_m=VEHICLE_WIDTH,
        existing_street_lines=list(drive.geometry), allowed_area=envelope,
        protected_barriers=obstacles, require_vehicle_check=True, time_limit=10, threads=1,
    )
    contacts = street_contact_review(plan, drive, roofs)
    rows = plan["row_spine"] + plan["row_spur"]
    after = measured_frontage(
        tessellate(roofs, window),
        list(drive.geometry) + list(walk.geometry) + plan["spine_lines"] + plan["spur_lines"],
    )
    counts = {
        **info,
        "candidate_nodes": graph.number_of_nodes(),
        "candidate_edges": graph.number_of_edges(),
        "unserved_after": int((after != 1).sum()),
        "newly_served": int(np.count_nonzero((depth != 1) & (after == 1))),
        "vehicle_status": plan["vehicle_screen"]["status"],
        "vehicle_length_m": plan["total_vehicular_length_m"],
        "walking_length_m": plan["total_pedestrian_length_m"],
        "overlap_m2": unary_union(rows).intersection(surrounding_roofs).area,
        "ungrounded_components": contacts["components_without_street_contact"],
        "plan_status": plan["status"],
    }
    return counts, case, plan, after, contacts


def plot_cases(out, displays):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    fig, axes = plt.subplots(len(displays), 2, figsize=(7.5, 2.85 * len(displays) + 0.65),
                             squeeze=False, layout="constrained")
    for (name, result), (before, after_ax) in zip(displays.items(), axes, strict=True):
        counts, (_, window, roofs, drive, walk, depth), plan, after, contacts = result
        # Draw evaluation targets using the same before/after network definition.
        report_plan = {**plan, "unserved_k1": []}
        for ax, plan_view, access in ((before, None, depth), (after_ax, report_plan, after)):
            draw(ax, window, roofs, drive, plan_view, contacts["contacts"] if plan_view else ())
            if not walk.empty:
                walk.plot(ax=ax, color="#767e87", linewidth=0.85, linestyle="dashed", zorder=3)
            if np.any(access != 1):
                roofs.loc[access != 1].boundary.plot(ax=ax, color="#a12065", linewidth=0.8, zorder=4)
            ax.annotate("N", xy=(0.95, 0.96), xytext=(0.95, 0.86), xycoords="axes fraction",
                        ha="center", va="center", fontsize=8, arrowprops={"arrowstyle": "->"})
        before.set_title(f"{name}  |  {counts['unserved_before']} unserved", loc="left", fontsize=10)
        after_ax.set_title(f"Proposed network  |  {counts['unserved_after']} unserved", loc="left", fontsize=10)
    fig.legend(handles=[
        Patch(facecolor="#cbd2d8", edgecolor="#67717c", label="Mapped footprint"),
        Line2D([], [], color="#263238", label="Existing driving street"),
        Line2D([], [], color="#767e87", linestyle="dashed", label="Existing path / track"),
        Patch(facecolor="#e39323", label="Proposed walking corridor"),
        Patch(facecolor="#146786", label="Proposed vehicle corridor"),
        Patch(facecolor="none", edgecolor="#a12065", label="Unserved modeled frontage"),
    ], loc="outside lower center", ncol=2, frameon=False, fontsize=8,
        title="Data: © OpenStreetMap contributors", title_fontsize=8)
    fig.savefig(out / "rural_settlement_maps.png", dpi=300)
    fig.savefig(out / "rural_settlement_maps.svg")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Directory containing named .osm extracts")
    parser.add_argument("--download", action="store_true", help="Fetch missing source extracts")
    parser.add_argument("--inputs", type=Path, help="Source extract directory, defaults to --out")
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    inputs = args.inputs or out
    inputs.mkdir(parents=True, exist_ok=True)
    results, samples, displays = [], {}, {}
    for name, center in SITES.items():
        source = inputs / f"{name.lower()}.osm"
        x, y = center
        bbox = f"{x - 0.006:.6f},{y - 0.005:.6f},{x + 0.006:.6f},{y + 0.005:.6f}"
        source_url = f"https://api.openstreetmap.org/api/0.6/map?bbox={bbox}"
        if args.download and not source.exists():
            import requests

            response = requests.get(source_url, timeout=45,
                                    headers={"User-Agent": "Research Reblocking Reproducibility Audit (RVCE)"})
            response.raise_for_status()
            source.write_bytes(response.content)
        layers, lost = read_osm(source)
        buildings = clean_buildings(layers["buildings"]).drop_duplicates(subset="geometry")
        candidates, windows = screen_windows(center, buildings, layers["drive"], layers["walk"])
        samples[name] = {
            "center_lon_lat": center, "source_url": source_url,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "unassembled_building_relations": lost, "windows": windows,
            "evaluated_windows": [case[0]["window"] for case in candidates],
        }
        print(name, "sample", [(w["window"], w["mapped_roofs"], w["input_status"]) for w in windows], flush=True)
        for candidate in candidates:
            try:
                result = evaluate(candidate, buildings, layers["barriers"])
            except MemoryError as error:
                row = {"settlement": name, **candidate[0], "plan_status": "SOLVER_MEMORY_ERROR",
                       "error": str(error)}
                results.append(row)
                print(row, flush=True)
                continue
            row = {"settlement": name, **result[0]}
            results.append(row)
            print(row, flush=True)
            best = displays.get(name)
            if (row["newly_served"] and row["ungrounded_components"] == 0 and row["overlap_m2"] < 1e-6
                    and (best is None or row["newly_served"] > best[0]["newly_served"])):
                displays[name] = result
    record = {"frontage_half_width_m": FRONTAGE_HALF_WIDTH, "samples": samples, "results": results,
              "illustrated_windows": {name: result[0]["window"] for name, result in displays.items()}}
    (out / "rural_run_record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if results:
        with (out / "rural_all_runs.csv").open("w", newline="", encoding="utf-8") as file:
            fields = list(dict.fromkeys(key for result in results for key in result))
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(results)
    if displays:
        plot_cases(out, displays)


if __name__ == "__main__":
    main()
