"""Join candidate corridor geometries at their physical intersections."""

import networkx as nx
import shapely

from exact_steiner import edge_line
from reblock_core import ROAD


def with_parcel_boundaries(gap_graph, boundaries):
    """Add modeled parcel-boundary alignments without treating them as existing roads."""
    gaps, alleys = [], []
    for u, v, data in gap_graph.edges(data=True):
        if ROAD in (u, v):
            continue
        line = edge_line(gap_graph, u, v)
        gaps.append(line)
        if data.get("is_existing_alley"):
            alleys.append(line)

    precision_m = 0.01
    # A single noding operation joins true intersections and removes duplicate shared boundaries.
    noded = shapely.line_merge(shapely.union_all([*gaps, *boundaries], grid_size=precision_m))
    gap_band = shapely.union_all(gaps).buffer(precision_m)
    alley_band = shapely.union_all(alleys).buffer(precision_m)
    graph = nx.Graph()
    for line in shapely.get_parts(noded):
        if line.is_empty:
            continue
        coords = list(line.coords)
        # Preserve rings and parallel alignments in a simple graph by splitting at an interior vertex.
        start, end = coords[0], coords[-1]
        if start == end or graph.has_edge(start, end):
            if len(coords) > 2:
                middle = len(coords) // 2
                parts = [shapely.LineString(coords[:middle + 1]), shapely.LineString(coords[middle:])]
            else:
                split = line.interpolate(0.5, normalized=True).coords[0]
                parts = [shapely.LineString([start, split]), shapely.LineString([split, end])]
        else:
            parts = [line]
        for part in parts:
            a, b = part.coords[0], part.coords[-1]
            graph.add_node(a, pos=a)
            graph.add_node(b, pos=b)
            graph.add_edge(a, b, geometry=part, length_m=part.length, weight=part.length,
                           is_existing_alley=alley_band.covers(part),
                           edge_type="gap" if gap_band.covers(part) else "parcel_boundary")
    return graph
