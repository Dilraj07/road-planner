"""Run the Mshini Wam pilot on pre-reblocking roof and street traces."""

import argparse
import importlib
import json
from pathlib import Path
import sys

import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image
from pyproj import Transformer
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

street_contact_review = importlib.import_module("03_compare_mapped_layouts").street_contact_review
from geometry_audit import vehicle_for_width
from hierarchical_plan import solve_hierarchical_reblocking
from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--imagery", type=Path, default=ROOT / "reports/site_screen/mshini_wam")
    parser.add_argument("--traces", type=Path, default=ROOT / "results/audit/mshini_wam/pilot_traces.json")
    parser.add_argument("--out", type=Path, default=ROOT / "results/audit/mshini_wam")
    parser.add_argument("--vehicle-width", type=float, default=4.0)
    args = parser.parse_args()
    if not np.isfinite(args.vehicle_width) or args.vehicle_width <= 0:
        parser.error("--vehicle-width must be finite and positive")
    traces = json.loads(args.traces.read_text(encoding="utf-8"))
    sources = json.loads((args.imagery / "imagery_sources.json").read_text(encoding="utf-8"))
    before, after = [Image.open(args.imagery / entry["path"]) for entry in sources]
    west, south, east, north = sources[0]["bounds"]
    if sources[0]["bounds"] != sources[1]["bounds"] or before.size != after.size:
        parser.error("The two source images must share one footprint and pixel grid.")
    to_utm = Transformer.from_crs(3857, 32734, always_xy=True)
    to_image = Transformer.from_crs(32734, 3857, always_xy=True)

    def project(pixels):
        return [to_utm.transform(west + x * (east - west) / before.width,
                                 north - y * (north - south) / before.height) for x, y in pixels]

    def pixel_line(geometry):
        x, y = to_image.transform(*np.asarray(geometry.coords).T)
        return (x - west) * before.width / (east - west), (north - y) * before.height / (north - south)

    boundary = shapely.Polygon(project(traces["window"]))
    buildings = gpd.GeoDataFrame(geometry=[shapely.Polygon(project(roof)) for roof in traces["roofs_2011"]],
                                 crs=32734)
    buildings = buildings[buildings.geometry.representative_point().within(boundary)].reset_index(drop=True)
    street = shapely.LineString(project(traces["street_2011"]))
    streets = gpd.GeoDataFrame(geometry=[street], crs=32734)
    reference = shapely.LineString(project(traces["corridor_2013"])).intersection(boundary)
    obstacles = buildings.geometry.union_all()
    envelope = boundary.buffer(4.0)
    plan_rows = []
    evaluated = {}
    for name, preserve in (("preserve_roofs", True), ("capped_overlap", False)):
        barriers = obstacles if preserve else None
        graph = build_medial_axis_gap_graph(boundary, buildings, enable_bridge_fallback=not preserve)
        graph = add_clearance_shortcuts(graph, envelope, obstacles, args.vehicle_width)
        graph = add_clearance_curves(graph, envelope, obstacles, args.vehicle_width)
        plan = solve_hierarchical_reblocking(
            boundary, buildings, graph, existing_street_lines=[street], allowed_area=envelope,
            protected_barriers=barriers, require_vehicle_check=True, max_severe=None if preserve else 2,
            vehicular_width_m=args.vehicle_width,
            time_limit=15, threads=1,
        )
        contacts = street_contact_review(plan, streets, buildings)
        evaluated[name] = (plan, contacts)
        for role, lines in (("vehicle_centerline", plan["spine_lines"]),
                            ("walking_centerline", plan["spur_lines"])):
            plan_rows.extend({"role": role, "scenario": name, "geometry": line} for line in lines)
        print(name, plan["status"], plan["vehicle_screen"], plan["n_unserved_k1"], flush=True)

    reference_parts = list(shapely.get_parts(reference))
    transects = [shapely.LineString(project(pair)) for pair in traces["roof_edge_transects_2013"]]
    reference_footprint_overlap = reference.buffer(args.vehicle_width / 2, cap_style="flat")
    report = {
        "scope": traces["method"], "imagery": sources,
        "n_traced_2011_roof_patches": len(buildings),
        "vehicle_width_m": args.vehicle_width,
        "screen_vehicle_profile": vehicle_for_width(args.vehicle_width).name,
        "capped_scenario_max_severely_overlapped_patches": 2,
        "reference_in_window_m": reference.length,
        "approximate_2013_roof_edge_gaps_m": [round(line.length, 1) for line in transects],
        "width_limit": "Sampled image roof-edge separations, not surveyed carriageway width or a corridor minimum.",
        "2011_roof_patches_intersecting_test_width_buffer_on_2013_reference": int(
            buildings.intersection(reference_footprint_overlap).area.gt(0.01).sum()
        ),
        "runs": {
            name: {
                **{key: plan[key] for key in (
                    "status", "plan_mode", "vehicle_screen", "stage1", "stage2", "n_unserved_k1",
                    "total_vehicular_length_m", "total_pedestrian_length_m", "severe_demolitions"
                )},
                "geometry_review": contacts,
                "reference_within_4m_of_proposed_vehicle_m": reference.intersection(
                    shapely.union_all(plan["spine_lines"]).buffer(4)
                ).length,
            } for name, (plan, contacts) in evaluated.items()
        },
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "pilot_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    plan_rows.extend({"role": "traced_2013_corridor", "scenario": "reference_only", "geometry": line}
                     for line in reference_parts)
    plan_rows.extend({"role": "2013_roof_edge_transect", "scenario": "reference_only", "geometry": line}
                     for line in transects)
    plan_rows.extend({"role": "roof_patch", "scenario": "2011_input", "geometry": roof}
                     for roof in buildings.geometry)
    plan_rows.extend([
        {"role": "study_window", "scenario": "2011_input", "geometry": boundary},
        {"role": "street", "scenario": "2011_input", "geometry": street},
    ])
    gpd.GeoDataFrame(plan_rows, crs=32734).to_crs(4326).to_file(args.out / "pilot_layers.geojson")

    fig, axes = plt.subplots(2, 2, figsize=(9, 8), layout="constrained")
    for ax in axes.flat:
        ax.set(xlim=(145, 498), ylim=(618, 285))
        ax.set_axis_off()

    def render_base(ax, image, title):
        ax.imshow(image)
        ax.plot(*pixel_line(boundary.exterior), color="white", linestyle="--", linewidth=1.1)
        ax.set_title(title)

    render_base(axes[0, 0], before, "2011 roof and street traces")
    for roof in buildings.geometry:
        axes[0, 0].plot(*pixel_line(roof.exterior), color="#57ddac", linewidth=0.8)
    render_base(axes[0, 1], after, "2013 visible corridor")
    for line in reference_parts:
        axes[0, 1].plot(*pixel_line(line), color="#e655bc", linewidth=2.3)
    for line in transects:
        axes[0, 1].plot(*pixel_line(line), color="white", linewidth=1.4)
    for ax, (name, (plan, _)) in zip(axes[1], evaluated.items(), strict=True):
        title = "Proposal with roofs protected" if name == "preserve_roofs" else "Proposal with limited overlap"
        render_base(ax, before, title)
        for line in plan["spine_lines"]:
            ax.plot(*pixel_line(line), color="#25b6ff", linewidth=2.1)
        for line in plan["spur_lines"]:
            ax.plot(*pixel_line(line), color="#ffae25", linewidth=1.6)
    for ax in (axes[0, 0], *axes[1]):
        ax.plot(*pixel_line(street), color="white", linewidth=1.8)
    fig.legend(handles=[
        Line2D([], [], color="#218861", label="Traced roof patch"),
        Line2D([], [], color="#e655bc", label="2013 corridor"),
        Line2D([], [], color="#25b6ff", label="Vehicle proposal"),
        Line2D([], [], color="#ffae25", label="Walking proposal"),
    ], loc="outside lower center", ncol=2, frameon=False, title="Municipal imagery © City of Cape Town")
    suffix = "" if args.vehicle_width == 4.0 else f"_{args.vehicle_width:g}m"
    fig.savefig(args.imagery / f"mshini_wam_pilot_comparison{suffix}.png", dpi=185)
    plt.close(fig)


if __name__ == "__main__":
    main()
