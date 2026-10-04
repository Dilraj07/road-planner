import sys
import pathlib
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from reblock_core import synth_block, tradeoff_front, tessellate, build_graph, ROAD  # noqa: E402


def test_one_cell_per_building():
    bld, block = synth_block(40, seed=1)
    tess = tessellate(bld, block)
    assert len(tess) == len(bld)
    assert tess.geometry.notna().all()


def test_graph_has_road_and_terminals():
    bld, block = synth_block(40, seed=1)
    G, terms = build_graph(bld, tessellate(bld, block), block)
    assert ROAD in G and ROAD in terms
    assert len(terms) > 1


def test_front_connects_everyone_and_trades_off():
    bld, block = synth_block(80, seed=2)
    rows = tradeoff_front(bld, block, width=4.0)
    assert all(r["all_terminals_connected"] for r in rows)
    first, last = rows[0], rows[-1]
    # Heavier displacement weight should not increase buildings hit, and may cost length.
    assert last["buildings_hit"] <= first["buildings_hit"]
    assert last["length_m"] >= first["length_m"] * 0.99


def test_zero_width_displaces_nothing():
    bld, block = synth_block(40, seed=3)
    rows = tradeoff_front(bld, block, width=0.01, lams=[0.0])
    # Tessellation edges sit between buildings, so a near-zero-width road hits ~nothing.
    assert rows[0]["buildings_hit"] <= 1


def test_distinct_front_is_monotone_and_no_worse_than_additive():
    for seed in (2, 5, 7):
        bld, block = synth_block(120, seed=seed)
        d = tradeoff_front(bld, block, width=4.0, penalty="distinct")
        a = tradeoff_front(bld, block, width=4.0, penalty="additive")
        hits = [r["buildings_hit"] for r in d]
        assert all(h2 <= h1 for h1, h2 in zip(hits, hits[1:])), hits      # more weight never hits more
        for rd, ra in zip(d, a):
            assert rd["all_terminals_connected"]
            j = lambda r: r["length_m"] + r["lam"] * r["buildings_hit"]
            assert j(rd) <= j(ra) + 0.2                                    # true objective (rounding slack)
