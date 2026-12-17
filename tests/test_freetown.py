import importlib
import pathlib
import sys

import networkx as nx
import pandas as pd
from shapely.geometry import Polygon

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
ft = importlib.import_module("03_r3_freetown")  # noqa: E402
from reblock_core import ROAD, cut_off_terminals  # noqa: E402


def test_cut_off_terminal_in_other_component():
    G = nx.Graph()
    G.add_edge(ROAD, "a", weight=1.0)
    G.add_edge("a", "t1", weight=1.0)
    G.add_edge("x", "t2", weight=1.0)                 # island with a terminal but no street
    assert cut_off_terminals(G, [ROAD, "t1", "t2"]) == ["t2"]


def test_cut_off_when_no_road_node_and_island_without_terminals():
    G = nx.Graph()
    G.add_edge("x", "t2", weight=1.0)
    assert cut_off_terminals(G, [ROAD, "t2"]) == ["t2"]
    G.add_edge(ROAD, "a", weight=1.0)
    G.add_edge("p", "q", weight=1.0)                  # island with no terminals: ignored
    assert cut_off_terminals(G, [ROAD, "t2"]) == ["t2"]
    assert cut_off_terminals(G, [ROAD]) == []


def _fake(monkeypatch, behaviour):
    monkeypatch.setattr(ft, "tradeoff_front", behaviour)


def test_statuses_error_and_unconnected_stay_separate(monkeypatch):
    def fake(b, blk, width, **kw):
        if width == 3.0:
            raise RuntimeError("boom")
        if width == 3.7:
            return [dict(lam=float("nan"), width_m=width, n_cut_off=2, all_terminals_connected=False, n_buildings=5)]
        return [dict(lam=0.0, width_m=width, n_cut_off=0, all_terminals_connected=True, n_buildings=5, length_m=10.0)]
    _fake(monkeypatch, fake)
    rows = ft.solve_block(7, Polygon(), pd.DataFrame(index=range(5)), [3.0, 3.7, 4.0], [0.0], 1, "centred", set(), 100.0)
    st = {r["width_m"]: r["status"] for r in rows}
    assert st == {3.0: "error", 3.7: "unconnected", 4.0: "ok"}
    err = next(r for r in rows if r["status"] == "error")
    assert "length_m" not in err and "boom" in err["error"]       # no zeros fabricated for a failure


def test_resume_skips_done_pairs_and_retries_errors(tmp_path, monkeypatch):
    calls = []

    def fake(b, blk, width, **kw):
        calls.append(width)
        return [dict(lam=0.0, width_m=width, n_cut_off=0, all_terminals_connected=True, n_buildings=1)]
    _fake(monkeypatch, fake)
    out = tmp_path / "o.csv"
    ft.append(out, [dict(block_id=7, width_m=3.0, status="ok"), dict(block_id=7, width_m=3.7, status="unconnected"),
                    dict(block_id=7, width_m=4.0, status="error", error="x")])
    done = ft.load_done(out)
    assert done == {(7, 3.0), (7, 3.7)}
    ft.solve_block(7, Polygon(), pd.DataFrame(index=range(1)), [3.0, 3.7, 4.0], [0.0], 1, "centred", done, 1.0)
    assert calls == [4.0]


def test_shard_ownership_is_fixed_by_block_id():
    assert [ft.owns(i, "1/4") for i in (1, 5, 9)] == [True, True, True]
    assert not ft.owns(2, "1/4")
    owned = [b for b in range(20) if ft.owns(b, "0/4")]
    assert owned == [0, 4, 8, 12, 16]                              # independent of what is already done


def test_add_connectors_links_island_by_nearest_vertices():
    from reblock_core import add_connectors
    G = nx.Graph()
    G.add_edge(ROAD, (0.0, 0.0), weight=0.0)
    G.add_edge((0.0, 0.0), (10.0, 0.0), weight=10.0)
    G.add_edge((13.0, 4.0), (13.0, 10.0), weight=6.0)         # island holding the terminal
    added = add_connectors(G, [ROAD, (13.0, 10.0)])
    assert added == [((13.0, 4.0), (10.0, 0.0), 5.0)]
    assert cut_off_terminals(G, [ROAD, (13.0, 10.0)]) == []


def test_add_connectors_leaves_no_road_graph_alone():
    from reblock_core import add_connectors
    G = nx.Graph()
    G.add_edge((1.0, 1.0), (2.0, 2.0), weight=1.0)
    assert add_connectors(G, [ROAD, (2.0, 2.0)]) == []


def test_connect_flag_reaches_tradeoff_front(monkeypatch):
    seen = {}

    def fake(b, blk, width, **kw):
        seen.update(kw)
        return [dict(lam=0.0, width_m=width, n_cut_off=0, n_connectors=1, connector_m=5.0,
                     all_terminals_connected=True, n_buildings=1)]
    _fake(monkeypatch, fake)
    rows = ft.solve_block(1, Polygon(), pd.DataFrame(index=range(1)), [4.0], [0.0], 1, "centred", set(), 1.0, connect=True)
    assert seen["connect_cut_off"] is True and rows[0]["status"] == "ok"
    assert "connector" in rows[0]["note"]


def test_steiner_ignores_component_without_terminals():
    from reblock_core import steiner_tree
    G = nx.Graph()
    G.add_edge(ROAD, (0.0, 0.0), weight=0.0)
    G.add_edge((0.0, 0.0), (5.0, 0.0), weight=5.0)
    G.add_edge((50.0, 50.0), (60.0, 50.0), weight=10.0)     # island, no terminal: used to raise KeyError
    T = steiner_tree(G, [ROAD, (5.0, 0.0)], weight="weight")
    assert T.has_edge((0.0, 0.0), (5.0, 0.0)) and (50.0, 50.0) not in T


def test_steiner_same_tree_when_graph_is_connected():
    from reblock_core import steiner_tree
    from networkx.algorithms.approximation import steiner_tree as nx_st
    G = nx.grid_2d_graph(4, 4)
    nx.set_edge_attributes(G, 1.0, "w")
    terms = [(0, 0), (3, 3), (0, 3)]
    assert sorted(steiner_tree(G, terms, weight="w").edges) == sorted(nx_st(G, terms, weight="w").edges)
