"""Screen the visible 2013 corridor without treating imagery as a road survey."""

import json
import sys
from pathlib import Path

import networkx as nx
import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from geometry_audit import VehicleProfile, audit_corridor_drivability, audit_vehicle_alignment


def main():
    imagery = ROOT / "reports/site_screen/mshini_wam"
    out = ROOT / "results/audit/mshini_wam"
    inputs = json.loads((out / "pilot_traces.json").read_text(encoding="utf-8"))
    observed = json.loads((out / "observed_2013_traces.json").read_text(encoding="utf-8"))
    source = json.loads((imagery / "imagery_sources.json").read_text(encoding="utf-8"))[1]
    xmin, ymin, xmax, ymax = source["bounds"]
    with Image.open(imagery / source["path"]) as image:
        width, height = image.size
    transformer = Transformer.from_crs(3857, 32734, always_xy=True)

    def project(coords):
        return [transformer.transform(xmin + x * (xmax - xmin) / width,
                                      ymax - y * (ymax - ymin) / height) for x, y in coords]

    street = LineString(project(observed["street_at_entry_px"]))
    route = LineString(project([observed["entry_px"], *inputs["corridor_2013"]]))
    walls = [LineString(project(coords)) for key in ("western_roof_edges_px", "eastern_roof_edges_px")
             for coords in observed[key]]
    graph = nx.Graph()
    graph.add_node("entry", pos=route.coords[0])
    graph.add_node("end_of_trace", pos=route.coords[-1])
    graph.add_edge("entry", "end_of_trace", geometry=route, length_m=route.length)
    cases = {}
    root_point = Point(route.coords[0])
    root_distance = street.project(root_point)
    for width_m in (2.2, 3.0, 4.0):
        vehicle = VehicleProfile("Illustrative passenger car", width_m, 2.65, 5.0)
        interior = audit_corridor_drivability([route], graph, None, vehicle)
        route_sweep = interior["road_polygon"]
        entry_directions = []
        for direction, end in (("west", 0), ("east", street.length)):
            # Keep one side of the street at a time so the result represents an approach direction.
            approach = substring(street, min(root_distance, end), max(root_distance, end))
            audit = audit_vehicle_alignment(graph, None, vehicle, {"entry"}, [approach])
            entry_directions.append({"from": direction, "failing_turns": audit["junction_turn_failures"]})
        cases[str(width_m)] = {
            "envelope_width_m": width_m,
            "within_route_failing_bends": interior["noncompliant_bends"],
            "passing_bends": int(interior["total_bends"] - interior["noncompliant_bends"]),
            "traced_roof_edges_intersecting_interior_sweep": sum(route_sweep.intersects(wall) for wall in walls),
            "entry_direction_checks": entry_directions,
        }
    report = {
        "vehicle_assumptions": {"wheelbase_m": 2.65, "min_turn_radius_m": 5.0,
                                "source": "Illustrative dimensions for a sensitivity test, not a vehicle specification"},
        "observed_trace_length_m": route.length,
        "entry_distance_to_traced_street_m": root_point.distance(street),
        "imagery": source,
        "sample_roof_edge_gaps_m": [
            round(LineString(project(pair)).length, 2) for pair in inputs["roof_edge_transects_2013"]
        ],
        "scope": observed["method"],
        "grades_obstructions_and_turnaround": "Unknown",
        "cases": cases,
    }
    (out / "observed_2013_screen.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
