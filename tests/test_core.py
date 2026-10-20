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


def test_emergency_reach_uses_farthest_point():
    import geopandas as gpd
    from shapely.geometry import LineString, box
    from reblock_core import emergency_reach_share
    road = LineString([(-100, 0), (100, 0)])
    bld = gpd.GeoDataFrame(geometry=[box(0, 10, 5, 20), box(0, 40, 5, 50)], crs=32637)
    assert emergency_reach_share(bld, [road], 45.0) == 0.5   # 2nd: near wall 40 m, far wall 50 m -> out
    assert emergency_reach_share(bld, [road], 50.0) == 1.0


def test_reach_counts_planned_roads_only_if_wide_enough():
    bld, block = synth_block(400, seed=4)                       # ~240 m block: interior beyond 45 m
    narrow = tradeoff_front(bld, block, width=3.0, lams=[0.0])[0]
    wide = tradeoff_front(bld, block, width=4.0, lams=[0.0])[0]
    assert narrow["share_reach"] == narrow["share_reach_before"] < 1.0
    assert wide["share_reach"] > wide["share_reach_before"]


def test_clearance_baseline_single_connected_plan():
    bld, block = synth_block(120, seed=3)
    rows = tradeoff_front(bld, block, width=4.0, penalty="clearance")
    assert len(rows) == 1 and rows[0]["all_terminals_connected"]
    base = tradeoff_front(bld, block, width=4.0, lams=[0.0], penalty="additive")[0]
    assert rows[0]["length_m"] >= base["length_m"] * 0.99      # detours for clearance never shorten the tree much


def test_hit_definitions_are_nested():
    bld, block = synth_block(150, seed=6)
    for r in tradeoff_front(bld, block, width=4.0, lams=[0.0, 100.0]):
        assert r["hit_any"] == r["buildings_hit"]                  # default optimiser definition = any overlap
        assert r["hit_any"] >= r["hit_10pct"] >= r["hit_50pct"]
    r10 = tradeoff_front(bld, block, width=4.0, lams=[100.0], hit_share=0.10)[0]
    assert r10["buildings_hit"] == r10["hit_10pct"]


def test_parcel_depth_and_k2_target():
    import geopandas as gpd
    from shapely.geometry import box
    from reblock_core import parcel_depth, tessellate, build_graph
    block = box(0, 0, 50, 50)          # 5x5 grid of buildings: ring depths 1, 2, 3 from outside in
    jit = lambda x, y: (((x // 10) * 7 + (y // 10) * 3) % 5) * 0.13                 # break the grid's exact symmetry
    bld = gpd.GeoDataFrame(geometry=[box(x + 3 + jit(x, y), y + 3 + jit(y, x), x + 7 + jit(x, y), y + 7 + jit(y, x))
                                     for x in range(0, 50, 10) for y in range(0, 50, 10)], crs=32637)
    tess = tessellate(bld, block)
    d = parcel_depth(tess, block)
    assert sorted(set(d.tolist())) == [1.0, 2.0, 3.0] and (d == 1).sum() == 16 and (d == 3).sum() == 1
    _, t1 = build_graph(bld, tess, block, max_k=1)
    _, t2 = build_graph(bld, tess, block, max_k=2)
    assert len(t1) - 1 in (8, 9) and len(t2) - 1 == 1          # k=1: inner 9 need roads; k<=2: only the centre
    r = tradeoff_front(bld, block, width=4.0, lams=[0.0], max_k=2)[0]
    assert r["block_k"] == 3 and r["n_inaccessible"] == 1 and r["all_terminals_connected"]


def test_buffer_mode_best_never_touches_more_than_centred():
    from reblock_core import edge_displacement
    b, blk = synth_block(150, seed=4)
    disp = {}
    for mode in ("centred", "best"):
        G, _ = build_graph(b, tessellate(b, blk), blk)
        edge_displacement(G, b, 4.0, buffer_mode=mode)
        disp[mode] = {tuple(sorted((u, v), key=str)): d["disp"] for u, v, d in G.edges(data=True) if ROAD not in (u, v)}
    assert disp["centred"].keys() == disp["best"].keys()
    assert all(disp["best"][e] <= disp["centred"][e] for e in disp["centred"])
    rows = tradeoff_front(b, blk, width=4.0, lams=[0.0], buffer_mode="centred")
    assert rows[0]["buffer_mode"] == "centred"
