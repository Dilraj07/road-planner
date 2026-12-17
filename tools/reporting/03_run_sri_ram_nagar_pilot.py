"""Compare Sri Ram Nagar access options and export locations for site review."""

import argparse
import importlib
import json
import math
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import sys

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
_cml = importlib.import_module("03_compare_mapped_layouts")
ROOT, draw, street_contact_review = _cml.ROOT, _cml.draw, _cml.street_contact_review
from entrance_access import ENTRANCE_STATES
from geometry_audit import VEHICLE_PROFILES
from hierarchical_plan import solve_hierarchical_reblocking
from medial_graph import build_medial_axis_gap_graph
_fw = importlib.import_module("05_sri_ram_nagar_fieldwork")
CRS, STREET_SNAPSHOT, accepted_survey, load_site_reference = (
    _fw.CRS, _fw.STREET_SNAPSHOT, _fw.accepted_survey, _fw.load_site_reference
)


def externally_connected_streets(street_geometry, boundary, crs):
    """Keep noded street lines connected to a segment extending outside the pilot boundary."""
    links = [line for line in shapely.get_parts(street_geometry) if line.geom_type == "LineString" and not line.is_empty]
    graph = nx.Graph()
    graph.add_edges_from((line.coords[0], line.coords[-1]) for line in links)
    external_nodes = {line.coords[0] for line in links if line.difference(boundary).length > 0}
    retained = {node for group in nx.connected_components(graph) if group & external_nodes for node in group}
    return gpd.GeoDataFrame(geometry=[line for line in links if line.coords[0] in retained], crs=crs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--streets", type=Path, help="Override the frozen street GeoParquet")
    parser.add_argument("--field-survey", type=Path, help="Edited Sri Ram Nagar fieldwork GeoPackage")
    parser.add_argument("--check-survey", action="store_true", help="Validate the field package without running a solve")
    parser.add_argument("--allowed-area", type=Path, help="Georeferenced polygons where proposed works are allowed")
    parser.add_argument("--protected-barriers", type=Path, help="Georeferenced protected lines and polygons")
    parser.add_argument("--entrance-approaches", type=Path, help="Georeferenced LineStrings from doors to the network")
    parser.add_argument("--exclude-footprint-crossings", action="store_true",
                        help="test removing street lines inside footprints and isolated street fragments")
    parser.add_argument("--hybrid", action="store_true", help="include modeled parcel boundaries as costed road candidates")
    parser.add_argument("--walking-shortcut-budget", type=float, default=0.0, metavar="METRES",
                        help="extra walking length to reduce trips without increasing modeled footprint overlap")
    parser.add_argument("--vehicle-profile", choices=VEHICLE_PROFILES, required=True)
    parser.add_argument("--width", type=float, default=4.0, help="Nominal vehicle right-of-way width in metres")
    parser.add_argument("--time-limit", type=float, default=20.0, help="Seconds per solve")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/sri_ram_nagar_pilot")
    args = parser.parse_args()
    vehicle = VEHICLE_PROFILES[args.vehicle_profile]
    if not math.isfinite(args.width) or args.width < vehicle.width_m:
        parser.error("the nominal vehicle right-of-way must fit the selected screening envelope")
    if not math.isfinite(args.time_limit) or args.time_limit <= 0:
        parser.error("--time-limit must be positive and finite")
    if not math.isfinite(args.walking_shortcut_budget) or args.walking_shortcut_budget < 0:
        parser.error("--walking-shortcut-budget must be finite and nonnegative")

    buildings, boundary, footprint_path, boundary_path = load_site_reference()
    crs = CRS
    survey_review = None
    street_path = args.streets or STREET_SNAPSHOT
    if args.check_survey and not args.field_survey:
        parser.error("--check-survey requires --field-survey")
    if args.field_survey:
        if any((args.streets, args.allowed_area, args.protected_barriers, args.entrance_approaches)):
            parser.error("put the accepted evidence in the field GeoPackage when using --field-survey")
        try:
            streets, approaches, barriers, allowed, survey_review = accepted_survey(
                args.field_survey, buildings, vehicle.width_m,
            )
        except (ValueError, OSError) as error:
            parser.error(str(error))
        connected = externally_connected_streets(streets.union_all(), boundary, crs)
        survey_review["observed_streets"]["connected_eligible_length_m"] = connected.union_all().length
        if args.check_survey:
            print(json.dumps(survey_review, indent=2))
            return
        if streets.empty:
            parser.error("the field package has no accepted street segments wide enough for the selected envelope")
        if connected.empty:
            parser.error("connect the eligible surveyed street segments to accepted street geometry outside the study boundary")
        street_path = None
    else:
        streets = gpd.read_parquet(street_path).to_crs(crs)
        allowed = gpd.read_file(args.allowed_area).to_crs(crs).union_all() if args.allowed_area else None
        barriers = gpd.read_file(args.protected_barriers).to_crs(crs).union_all() if args.protected_barriers else None
        approaches = (list(gpd.read_file(args.entrance_approaches).to_crs(crs).geometry)
                      if args.entrance_approaches else None)
    mapped_streets = streets[streets.intersects(boundary.buffer(45))]
    if buildings.empty or mapped_streets.empty:
        parser.error("the pilot needs both mapped buildings and nearby streets")
    if args.exclude_footprint_crossings:
        cleared = mapped_streets.union_all().difference(buildings.union_all())
        streets = externally_connected_streets(cleared, boundary, crs)
    elif args.field_survey:
        streets = connected[connected.intersects(boundary.buffer(45))]
    else:
        streets = mapped_streets
    if streets.empty:
        parser.error("no externally connected street sections remained after the source geometry check")

    options = dict(vehicular_width_m=args.width, existing_street_lines=list(streets.geometry),
                   time_limit=args.time_limit, threads=1, terminal_rule="frontage",
                   allowed_area=allowed, protected_barriers=barriers, preserve_footprints=True, max_severe=0,
                   entrance_approaches=approaches)
    graph = build_medial_axis_gap_graph(boundary, buildings)
    plans = {
        "existing": solve_hierarchical_reblocking(boundary, buildings, nx.Graph(), pedestrian_only=True, **options),
        "walking": solve_hierarchical_reblocking(
            boundary, buildings, graph, pedestrian_only=True, add_boundary_candidates=args.hybrid, **options,
            walking_shortcut_budget_m=args.walking_shortcut_budget,
        ),
        "screened": solve_hierarchical_reblocking(
            boundary, buildings, graph, require_vehicle_check=True, vehicle_profile=vehicle,
            add_boundary_candidates=args.hybrid, **options,
            walking_shortcut_budget_m=args.walking_shortcut_budget,
        ),
    }
    inputs = dict(footprints=footprint_path, boundary=boundary_path, streets=street_path, field_survey=args.field_survey,
                  allowed_area=args.allowed_area, protected_barriers=args.protected_barriers,
                  entrance_approaches=args.entrance_approaches)
    report = {
        "site": "Sri Ram Nagar", "crs": f"EPSG:{crs}", "building_count": len(buildings),
        "review_status": ("Screened concept using accepted survey features. Design review pending."
                          if args.field_survey else "Desktop concept. Field verification pending."),
        "survey_review": survey_review,
        "vehicle_profile": asdict(vehicle), "nominal_vehicle_width_m": args.width,
        "nominal_walking_width_m": 1.5, "seconds_per_solve": args.time_limit,
        "exclude_footprint_crossings": args.exclude_footprint_crossings,
        "hybrid_candidates": args.hybrid,
        "mapped_street_length_m": mapped_streets.union_all().length,
        "street_length_used_m": streets.union_all().length,
        "planner_source_sha256": {
            name: sha256((ROOT / "src" / name).read_bytes()).hexdigest()
            for name in ("hierarchical_plan.py", "geometry_audit.py", "exact_steiner.py", "medial_graph.py")
        },
        "field_checks_pending": ["street entry and exit alignment", "usable width", "grade", "drainage",
                                 "legal passage", "on-site vehicle movements"],
        "inputs": {name: {"file": path.name, "sha256": sha256(path.read_bytes()).hexdigest()} if path else None
                   for name, path in inputs.items()},
        "options": {},
    }
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.8), layout="constrained")
    labels = ("Existing access", "Walking upgrade", "Vehicle screening")
    street_union = mapped_streets.union_all()
    street_conflicts = []
    observations = []
    for index, footprint in enumerate(buildings.geometry):
        if not street_union.relate_pattern(footprint, "T********"):
            continue
        crossing = street_union.intersection(footprint)
        street_conflicts.append(crossing)
        observations.append(dict(option="input", kind="mapped_street_crosses_footprint", field_status="unverified",
                                 building_index=index, geometry=crossing.representative_point()))
    report["mapped_street_footprint_conflicts"] = dict(
        footprint_count=len(street_conflicts), overlapping_centerline_m=shapely.union_all(street_conflicts).length,
    )
    for ax, title, (key, plan) in zip(axes, labels, plans.items(), strict=True):
        review = street_contact_review(plan, streets, buildings)
        screen = plan["vehicle_screen"] or {}
        entry_states = Counter((plan.get("entrance_status") or {}).values())
        if approaches is None:
            entry_states["unknown"] = len(buildings)
        report["options"][key] = dict(
            status="baseline" if key == "existing" else plan["status"],
            vehicle_road_m=plan["total_vehicular_length_m"], walking_path_m=plan["total_pedestrian_length_m"],
            selected_boundary_sections={"vehicle": plan["n_vehicle_boundary_sections"],
                                        "walking": plan["n_walking_boundary_sections"]},
            walking_shortcuts=plan["walking_shortcuts"],
            unserved_modeled_frontage=plan["n_unserved_k1"],
            entrance_buildings={state: entry_states[state] for state in ENTRANCE_STATES},
            geometry_review=review, vehicle_screen=plan["vehicle_screen"],
        )
        contacts = review["contacts"]
        draw(ax, boundary, buildings, streets, plan, contacts)
        if key == "existing" and street_conflicts:
            gpd.GeoSeries(street_conflicts, crs=crs).plot(ax=ax, color="#734db3", linewidth=2.1, zorder=4)
        if plan.get("rejected_vehicle_lines"):
            gpd.GeoSeries(plan["rejected_vehicle_lines"], crs=crs).plot(
                ax=ax, color="#146786", linestyle="--", linewidth=1.1, zorder=4,
            )
        for item in contacts:
            observations.append(dict(option=key, kind="proposed_street_contact", field_status="unverified",
                                     geometry=shapely.Point(item["xy"])))
        failures = screen.get("candidate_failures", []) + screen.get("maneuver_failures", [])
        failures.extend(item for item in screen.get("retried_entry_failures", []) if item not in failures)
        for item in failures:
            x, y = item["xy"]
            ax.scatter(x, y, marker="x", color="#9b2226", s=25, linewidths=1, zorder=6)
            observations.append(dict(option=key, kind=item["kind"], field_status="unverified", radius_m=item.get("radius_m"),
                                     distance_to_exit_m=item.get("distance_to_exit_m"), geometry=shapely.Point(x, y)))
        if screen.get("fallback") == "pedestrian_only":
            title += " · walking fallback"
        ax.set_title(f"{title}\n{plan['n_unserved_k1']} buildings lack modeled frontage", fontsize=10)

    subtitle = " · street geometry sensitivity" if args.exclude_footprint_crossings else " · access planning pilot"
    fig.suptitle(f"Sri Ram Nagar{subtitle}", fontsize=15)
    status_caption = ("Survey inputs · Design review pending" if args.field_survey
                      else "Desktop concept · Field verification pending")
    fig.legend(handles=[
        Line2D([], [], color="#263238", label="Mapped street"),
        Line2D([], [], color="#734db3", label="Street crosses footprint"),
        Patch(facecolor="#e39323", label="Proposed walking path"),
        Patch(facecolor="none", edgecolor="#a12065", label="Unserved frontage"),
        Line2D([], [], color="#235c36", marker="o", linestyle="none", label="Street contact"),
        Line2D([], [], color="#9b2226", marker="x", linestyle="none", label="Vehicle screen constraint"),
        *([Patch(facecolor="#146786", label="Screened vehicle corridor")] if plans["screened"]["spine_lines"] else []),
        *([Line2D([], [], color="#146786", linestyle="--", label="Rejected vehicle alignment")]
          if plans["screened"].get("rejected_vehicle_lines") else []),
    ], loc="outside lower center", ncol=3, frameon=False,
        title=status_caption + (" · Street data © OpenStreetMap contributors" if not args.field_survey else ""))
    args.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out / "options.png", dpi=200)
    plt.close(fig)
    (args.out / "scorecard.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    features = (gpd.GeoDataFrame(observations, crs=crs).to_crs(4326).to_json() if observations
                else json.dumps({"type": "FeatureCollection", "features": []}))
    (args.out / "field_review_points.geojson").write_text(features, encoding="utf-8")
    print(f"Wrote pilot options and field-review points to {args.out}")


if __name__ == "__main__":
    main()
