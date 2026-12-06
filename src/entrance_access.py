"""Shared evidence checks for walking approaches from mapped building doors."""
from __future__ import annotations

import math

import numpy as np
import shapely
from shapely.geometry import Point
from shapely.strtree import STRtree

ENTRANCE_STATES = ("served", "unknown", "blocked", "no_network_contact", "no_admissible_path", "not_selected")


def match_entrance_approaches(footprints, approaches, barriers=None, match_m=0.25):
    """Return indexed clear paths by footprint and the footprint match for each observed input."""
    if not math.isfinite(match_m) or match_m < 0:
        raise ValueError("entrance_match_m must be finite and nonnegative")
    roofs = np.asarray(footprints, dtype=object)
    building_tree = STRtree(roofs)
    boundary_tree = STRtree(shapely.boundary(roofs))
    matched_inputs, clear = {}, {}
    for index, path in enumerate(approaches):
        if path is None or path.is_empty:
            continue
        if path.geom_type != "LineString" or not path.is_valid or path.length == 0:
            raise ValueError("entrance approaches must be nonempty LineStrings from door to network")
        door = Point(path.coords[0][:2])
        matched = boundary_tree.query(door, predicate="dwithin", distance=match_m)
        if len(matched) != 1:
            continue
        building = int(matched[0])
        matched_inputs[index] = building
        hit = building_tree.query(path)
        if (barriers is not None and path.intersects(barriers)) or np.any(
            shapely.relate_pattern(path, roofs[hit], "T********")
        ):
            continue
        clear.setdefault(building, []).append((index, path))
    return clear, matched_inputs
