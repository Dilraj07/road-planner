from pathlib import Path
import sys

import networkx as nx
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from corridor_graph import with_parcel_boundaries  # noqa: E402


def test_hybrid_nodes_crossings_and_keeps_only_observed_alley_credit():
    gaps = nx.Graph()
    gaps.add_edge((0, 0), (4, 0), geometry=LineString([(0, 0), (4, 0)]), is_existing_alley=True)
    boundary = LineString([(2, -2), (2, 2)])
    hybrid = with_parcel_boundaries(gaps, [boundary, boundary])

    assert hybrid.number_of_edges() == 4
    assert hybrid.degree[(2, 0)] == 4
    assert nx.shortest_path_length(hybrid, (0, 0), (2, 2), weight="weight") == 4
    assert hybrid[(0, 0)][(2, 0)]["is_existing_alley"]
    assert not hybrid[(2, 0)][(2, 2)]["is_existing_alley"]
    assert hybrid[(2, 0)][(2, 2)]["edge_type"] == "parcel_boundary"
