"""Render matched street-connection comparisons from frozen Bengaluru vectors."""

import argparse
import json
import subprocess
import sys
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from hierarchical_plan import solve_hierarchical_reblocking
from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph


def street_contact_review(plan, streets, buildings):
    """Check selected centerlines against source geometry, independent of solver roots."""
    lines = shapely.union_all(plan["spine_lines"] + plan["spur_lines"])
    street_union = streets.geometry.union_all()
    footprint_union = buildings.geometry.union_all()
    graph = nx.Graph()
    for line in shapely.get_parts(lines):
        graph.add_edges_from(
            (a, b, {"length": Point(a).distance(Point(b))})
            for a, b in zip(line.coords, list(line.coords)[1:])
        )
    contacts = []
    component_lengths = []
    for nodes in nx.connected_components(graph):
        component = graph.subgraph(nodes)
        length = sum(data["length"] for _, _, data in component.edges(data=True))
        points = [Point(node) for node in sorted(nodes)]
        ties = [point for point in points if point.distance(street_union) <= 0.01]
        component_lengths.append({"length_m": length, "contact_count": len(ties)})
        contacts.extend({
            "xy": [point.x, point.y],
            "within_footprint": bool(footprint_union.covers(point)),
            "component_length_m": length,
        } for point in ties)
    contacts.sort(key=lambda item: (item["within_footprint"], -item["component_length_m"], item["xy"]))
    right_of_way = shapely.union_all(plan["row_spine"] + plan["row_spur"])
    return {
        "contact_tolerance_m": 0.01,
        "components": component_lengths,
        "contacts": contacts,
        "components_without_street_contact": sum(not item["contact_count"] for item in component_lengths),
        "length_without_street_contact_m": sum(
            item["length_m"] for item in component_lengths if not item["contact_count"]
        ),
        "footprint_overlap_m2": right_of_way.intersection(footprint_union).area,
    }


def draw(ax, boundary, buildings, streets, plan=None, contacts=(), extent=None):
    gpd.GeoSeries([boundary], crs=buildings.crs).boundary.plot(
        ax=ax, color="#727981", linestyle="--", linewidth=0.8
    )
    buildings.plot(ax=ax, color="#cbd2d8", edgecolor="#67717c", linewidth=0.35)
    streets.plot(ax=ax, color="#263238", linewidth=1.4)
    if plan is not None:
        for zone, color in (("row_spine", "#146786"), ("row_spur", "#e39323")):
            polygons = [geometry for geometry in plan[zone] if not geometry.is_empty]
            if polygons:
                gpd.GeoSeries(polygons, crs=buildings.crs).plot(ax=ax, color=color, alpha=0.83)
        unserved = list(plan["unserved_k1"])
        if unserved:
            buildings.iloc[unserved].plot(ax=ax, facecolor="none", edgecolor="#a12065", linewidth=1.2)
    for contact in contacts:
        x, y = contact["xy"]
        color = "#a12065" if contact["within_footprint"] else "#235c36"
        ax.scatter(x, y, marker="o", s=16, color=color, edgecolor="white", linewidth=0.6, zorder=5)
    x0, y0, x1, y1 = boundary.bounds
    xlo, ylo, xhi, yhi = extent or (x0 - 12, y0 - 12, x1 + 12, y1 + 12)
    ax.set(xlim=(xlo, xhi), ylim=(ylo, yhi), aspect="equal")
    ax.set_axis_off()
    scale = 10 if extent else 20
    xscale = xlo + (xhi - xlo) * 0.06
    yscale = ylo + (yhi - ylo) * 0.05
    ax.plot([xscale, xscale + scale], [yscale, yscale], color="#263238", linewidth=1.5)
    ax.text(xscale + scale / 2, yscale + 1, f"{scale} m", ha="center", va="bottom", fontsize=7)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--footprints", type=Path, required=True)
    parser.add_argument("--boundaries", type=Path, required=True)
    parser.add_argument("--streets", type=Path, required=True, help="Frozen drive-network GeoParquet")
    parser.add_argument("--out", type=Path, required=True, help="Output path without extension")
    parser.add_argument("--no-pdf", action="store_true", help="Write PNG and JSON only")
    parser.add_argument("--preserve-footprints", action="store_true",
                        help="Exclude any mapped route whose right-of-way touches a building footprint")
    alternatives = parser.add_mutually_exclusive_group()
    alternatives.add_argument("--alternative-alignments", action="store_true",
                              help="Compare the same mapped planner with and without clearance shortcuts")
    alternatives.add_argument("--curved-alignments", action="store_true",
                              help="Compare straight shortcuts with and without added curves")
    alternatives.add_argument("--extended-curves", action="store_true",
                              help="Compare curves using immediate approaches with curves using longer approaches")
    alternatives.add_argument("--screening-ablation", action="store_true",
                              help="Compare boundary roots, mapped roots, and mapped roots with vehicle screening")
    args = parser.parse_args()
    footprints = gpd.read_file(args.footprints).to_crs(32643)
    boundaries = gpd.read_file(args.boundaries).to_crs(32643)
    street_layer = gpd.read_parquet(args.streets).to_crs(32643)
    if street_layer.empty:
        parser.error("The frozen drive-network layer is empty")
    review = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "planner_source_sha256": {
            name: sha256((ROOT / "src" / name).read_bytes()).hexdigest()
            for name in ("hierarchical_plan.py", "geometry_audit.py", "exact_steiner.py", "medial_graph.py")
        },
        "inputs_sha256": {
            path.name: sha256(path.read_bytes()).hexdigest()
            for path in (args.footprints, args.boundaries, args.streets)
        },
        "crs": "EPSG:32643",
        "software": {name: version(name) for name in ("geopandas", "shapely", "highspy", "networkx")},
        "seconds_per_solve": 20,
        "threads": 1,
        "vehicle_width_m": 4.0,
        "walking_width_m": 1.5,
        "terminal_rule": "frontage",
        "preserve_footprints": args.preserve_footprints,
        "alternative_alignments": args.alternative_alignments,
        "curved_alignments": args.curved_alignments,
        "extended_curves": args.extended_curves,
        "screening_ablation": args.screening_ablation,
        "cases": {},
    }
    fig, axes = plt.subplots(2, 4 if args.screening_ablation else 3,
                             figsize=(13 if args.screening_ablation else 10, 6.9), layout="constrained")
    detail, detail_axes = plt.subplots(1, 2, figsize=(8, 4.6), layout="constrained")
    for row, name in enumerate(("SRI_RAM_NAGAR", "JCW_NAGAR")):
        boundary = boundaries.loc[boundaries.Slum_Name == name, "geometry"].iloc[0]
        buildings = footprints[footprints.Slum_Name == name].reset_index(drop=True)
        streets = street_layer[street_layer.intersects(boundary.buffer(45))]
        graph = build_medial_axis_gap_graph(boundary, buildings)
        options = dict(corridor_graph=graph, time_limit=20, threads=1, terminal_rule="frontage")
        footprints_union = buildings.geometry.union_all()
        mapped_options = dict(existing_street_lines=list(streets.geometry), require_vehicle_check=True,
                              protected_barriers=footprints_union if args.preserve_footprints else None)
        if args.screening_ablation:
            barriers = mapped_options["protected_barriers"]
            baseline = solve_hierarchical_reblocking(boundary, buildings, protected_barriers=barriers, **options)
            mapped_unscreened = solve_hierarchical_reblocking(
                boundary, buildings, **{**mapped_options, "require_vehicle_check": False}, **options,
            )
            mapped = solve_hierarchical_reblocking(boundary, buildings, **mapped_options, **options)
            n_added = 0
        elif args.curved_alignments or args.extended_curves:
            straight = add_clearance_shortcuts(graph, boundary, footprints_union, 4.0)
            curve_base = (
                add_clearance_curves(straight, boundary, footprints_union, 4.0, extend_approaches=False)
                if args.extended_curves else straight
            )
            baseline = solve_hierarchical_reblocking(
                boundary, buildings, **mapped_options, **{**options, "corridor_graph": curve_base},
            )
            expanded = add_clearance_curves(
                straight, boundary, footprints_union, 4.0, extend_approaches=args.extended_curves,
            )
            mapped = solve_hierarchical_reblocking(
                boundary, buildings, **mapped_options, **{**options, "corridor_graph": expanded},
            )
            n_added = expanded.number_of_edges() - curve_base.number_of_edges()
        elif args.alternative_alignments:
            baseline = solve_hierarchical_reblocking(boundary, buildings, **mapped_options, **options)
            expanded = add_clearance_shortcuts(graph, boundary, footprints_union, 4.0)
            mapped = solve_hierarchical_reblocking(
                boundary, buildings, **mapped_options, **{**options, "corridor_graph": expanded},
            )
            n_added = expanded.number_of_edges() - graph.number_of_edges()
        else:
            baseline = solve_hierarchical_reblocking(boundary, buildings, **options)
            mapped = solve_hierarchical_reblocking(boundary, buildings, **mapped_options, **options)
            n_added = 0
        panels = (None, baseline, mapped_unscreened, mapped) if args.screening_ablation else (None, baseline, mapped)
        for ax, plan in zip(axes[row], panels, strict=True):
            draw(ax, boundary, buildings, streets, plan)
        label = ("Sri Ram Nagar", "JCW Nagar")[row]
        axes[row, 0].set_title(f"{label}\nExisting conditions")
        baseline_title = "Mapped streets\nOriginal candidate alignments" if args.alternative_alignments else (
            "Boundary-rooted baseline"
        )
        if args.curved_alignments:
            baseline_title = "Mapped streets\nWith straight shortcuts"
        if args.extended_curves:
            baseline_title = "Curves at immediate approaches"
        axes[row, 1].set_title(baseline_title)
        fallback = (mapped["vehicle_screen"] or {}).get("fallback")
        mapped_title = "Footprints protected" if args.preserve_footprints else "Mapped streets"
        if args.alternative_alignments:
            mapped_title = "Added clearance shortcuts"
        if args.curved_alignments:
            mapped_title = "Added curved alignments"
        if args.extended_curves:
            mapped_title = "Curves with longer approaches"
        mode_title = "Walking-only fallback" if fallback else "Vehicle screening enabled"
        axes[row, -1].set_title(f"{mapped_title}\n{mode_title}")
        if args.screening_ablation:
            axes[row, 2].set_title("Mapped streets\nVehicle screening off")
        configurations = (
            (("boundary", baseline), ("mapped_unscreened", mapped_unscreened), ("mapped", mapped))
            if args.screening_ablation else
            (("mapped_original" if args.alternative_alignments or args.curved_alignments
              or args.extended_curves else "boundary", baseline), ("mapped", mapped))
        )
        review["cases"][name] = {
            mode: {**{key: plan.get(key) for key in (
                "status", "plan_mode", "walking_target_basis", "n_buildings", "n_unserved_k1",
                "n_street_roots", "total_vehicular_length_m", "total_pedestrian_length_m",
                "n_tight_vehicle_bend_edges",
                "n_incompatible_vehicle_turns",
                "n_vehicle_shortcut_sections", "n_walking_shortcut_sections",
                "n_vehicle_curve_sections", "n_walking_curve_sections",
                "vehicle_screen", "stage1", "stage2",
            )}, "geometry_review": street_contact_review(plan, streets, buildings)}
            for mode, plan in configurations
        }
        contacts = review["cases"][name]["mapped"]["geometry_review"]
        review["cases"][name]["mapped"]["n_added_alignments"] = n_added
        if args.curved_alignments or args.extended_curves:
            review["cases"][name]["mapped"]["n_added_curved_alignments"] = n_added - (
                expanded.number_of_nodes() - curve_base.number_of_nodes()
            )
        ax = detail_axes[row]
        if contacts["contacts"]:
            x, y = contacts["contacts"][0]["xy"]
            extent = (x - 22, y - 22, x + 22, y + 22)
            draw(ax, boundary, buildings, streets, mapped, contacts["contacts"], extent)
            ax.annotate(
                "Proposed street contact", xy=(x, y), xytext=(x - 20, y + 17),
                fontsize=8, arrowprops={"arrowstyle": "->", "color": "#263238"},
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9}, zorder=6,
            )
        else:
            draw(ax, boundary, buildings, streets, mapped)
            ax.text(0.5, 0.02, "No street contact found", transform=ax.transAxes, ha="center")
        ax.set_title(label)

    fig.legend(handles=[
        Patch(facecolor="#cbd2d8", edgecolor="#67717c", label="Mapped footprint"),
        Line2D([], [], color="#263238", label="Mapped street"),
        Line2D([], [], color="#727981", linestyle="--", label="Study boundary"),
        Patch(facecolor="#146786", label="4 m vehicle proposal"),
        Patch(facecolor="#e39323", label="1.5 m walking proposal"),
        Patch(facecolor="none", edgecolor="#a12065", label="Unserved frontage"),
    ], loc="outside lower center", ncol=3, frameon=False,
        title="Street data © OpenStreetMap contributors · Footprints: VIDA-derived snapshots")
    detail.legend(handles=[
        Line2D([], [], color="#263238", label="Mapped street"),
        Patch(facecolor="#e39323", label="Walking proposal"),
        Line2D([], [], marker="o", color="#235c36", linestyle="none", label="Contact outside a footprint"),
        Line2D([], [], marker="o", color="#a12065", linestyle="none", label="Contact inside a footprint"),
        Patch(facecolor="none", edgecolor="#a12065", label="Unserved frontage"),
    ], loc="outside lower center", ncol=2, frameon=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out.with_suffix(".png"), dpi=200)
    if not args.no_pdf:
        fig.savefig(args.out.with_suffix(".pdf"))
    detail.savefig(args.out.with_name(f"{args.out.name}_street_contacts.png"), dpi=200)
    args.out.with_suffix(".json").write_text(json.dumps(review, indent=2), encoding="utf-8")
    plt.close(fig)


if __name__ == "__main__":
    main()
