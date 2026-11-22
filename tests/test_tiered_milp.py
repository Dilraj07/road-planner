"""Version 2 MILP (area-weighted loss, severe demolition, turn penalty, alley discount, civic lockout)."""
import itertools
import pathlib
import random
import sys

import networkx as nx
import numpy as np
import pytest
import shapely

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from exact_steiner import (block_v2_inputs, is_severe, model_loss, realised_displacement,  # noqa: E402
                           solve_group_steiner, turn_pairs_for, turn_penalty, v2_kwargs)


def _connects(E, comb, roots, groups):
    T = nx.Graph(); T.add_nodes_from(roots); T.add_edges_from(E[k] for k in comb)
    T.add_edges_from((roots[0], q) for q in roots[1:])
    comp = nx.node_connected_component(T, roots[0])
    return all(g & comp for g in groups)


def _v2_cost(comb, L, ov, atoms, area, la, ld, turns, beta, alley, disc):
    on = set(comb)
    if atoms is None:                     # the spec's model: largest single-edge overlap
        z = {}
        for k in comb:
            for b, a in ov[k]:
                z[b] = max(z.get(b, 0.0), a)
    else:                                 # exact model: share of the footprint any chosen edge covers
        z = {}
        for b, q, cov in atoms:
            if on & set(cov):
                z[b] = z.get(b, 0.0) + q
    return (sum(L[k] * (disc if alley[k] else 1.0) for k in comb)
            + la * sum(area[b] * a for b, a in z.items())
            + ld * sum(is_severe(a, area[b]) for b, a in z.items())
            + beta * sum(p for k1, k2, p in turns if k1 in on and k2 in on))


def test_v2_matches_brute_force():
    """Every Version 2 term at once (exact atom loss and the spec's max loss, severity, turns, alleys, a
    civic-locked edge), on random graphs with pendant leaves so the PACE reduction re-indexes every per-edge
    input: the MILP optimum equals exhaustive enumeration."""
    rng = random.Random(7)
    checked = 0
    for trial in range(30):
        G = nx.gnm_random_graph(7, 11, seed=trial)
        if not nx.is_connected(G):
            continue
        # non-terminal leaves listed FIRST: the PACE reduction prunes them, shifting every later edge index
        E = [(7, rng.randrange(7)), (8, rng.randrange(7))] + list(G.edges()); nE = len(E)
        L = [rng.randint(1, 9) for _ in E]
        area = {b: rng.choice([8.0, 14.0, 40.0, 100.0]) for b in range(6)}
        if trial % 4 == 0:                                   # the spec's max model, from per-edge overlaps
            atoms = None
            ov = [[(b, rng.choice([0.02, 0.2, 0.45, 0.9])) for b in rng.sample(range(6), rng.randint(0, 2))]
                  for _ in E]
        else:                                                # atoms: faces covered by 1-3 edges each
            atoms = []
            for b in range(6):
                left = 1.0
                for _ in range(rng.randint(0, 3)):
                    q = min(left, rng.choice([0.02, 0.1, 0.25, 0.4]))
                    left -= q
                    atoms.append((b, q, rng.sample(range(nE), rng.randint(1, 3))))
            ov = [[] for _ in E]
            for b in range(6):
                for k in range(nE):
                    a = sum(q for bb, q, cov in atoms if bb == b and k in cov)
                    if a > 0:
                        ov[k].append((b, a))
        adj = [(k1, k2) for k1, k2 in itertools.combinations(range(nE), 2) if set(E[k1]) & set(E[k2])]
        turns = [(k1, k2, rng.choice([0.3, 1.0, 3.0])) for k1, k2 in rng.sample(adj, min(10, len(adj)))]
        alley = [rng.random() < 0.3 for _ in E]
        forbidden = [rng.randrange(nE)] if trial % 3 else []
        roots = [0, 1] if trial % 2 else [0]
        groups = [{3, 4}, {6}, {2, 5}]
        la, ld, beta = rng.choice([(0.0, 0.0, 0.0), (0.5, 0.0, 0.0), (0.0, 20.0, 0.0), (0.2, 10.0, 2.0), (1.0, 50.0, 8.0)])

        best = None
        allowed = [k for k in range(nE) if k not in forbidden]
        for r in range(len(allowed) + 1):
            for comb in itertools.combinations(allowed, r):
                if _connects(E, comb, roots, groups):
                    c = _v2_cost(comb, L, ov, atoms, area, la, ld, turns, beta, alley, 0.5)
                    best = c if best is None else min(best, c)

        s = solve_group_steiner(E, L, roots, groups, edge_overlaps=ov, loss_atoms=atoms, building_area=area,
                                lambda_area=la,
                                lambda_demo=ld, turn_pairs=turns, beta_turn=beta, alley=alley, forbidden=forbidden)
        if best is None:
            assert s["status"] == "Infeasible"
            continue
        assert s["status"] == "Optimal"
        assert abs(best - s["objective"]) < 1e-6
        # the reported plan is the one the objective describes
        assert not set(s["chosen"]) & set(forbidden)
        assert _connects(E, s["chosen"], roots, groups)
        assert s["n_detached"] == 0
        assert abs(_v2_cost(s["chosen"], L, ov, atoms, area, la, ld, turns, beta, alley, 0.5) - best) < 1e-6
        checked += 1
    assert checked >= 10


def _two_routes():
    """Root R to terminal T by route A (R-a-T, 10 m, trims 3 porches by 3 %) or route B (R-b-T, 10.5 m,
    takes 60 % of one house). Every house is 40 m2."""
    E = [("R", "a"), ("a", "T"), ("R", "b"), ("b", "T")]
    L = [5.0, 5.0, 5.25, 5.25]
    ov = [[(0, 0.03), (1, 0.03)], [(2, 0.03)], [(3, 0.60)], []]
    hits = [[b for b, _ in o] for o in ov]
    area = {b: 40.0 for b in range(4)}
    return E, L, ov, hits, area


def test_area_weighting_separates_porch_trims_from_demolition():
    E, L, ov, hits, area = _two_routes()
    v1 = solve_group_steiner(E, L, ["R"], [{"T"}], lam=5.0, edge_hits=hits, edge_overlaps=ov, building_area=area)
    v2 = solve_group_steiner(E, L, ["R"], [{"T"}], edge_overlaps=ov, building_area=area,
                             lambda_area=5.0, lambda_demo=50.0)
    assert sorted(v1["chosen"]) == [2, 3]          # any-touch: 1 house hit < 3 houses hit, so it demolishes one
    assert v1["n_severe"] == 1
    assert sorted(v2["chosen"]) == [0, 1]          # area-weighted: three 3 % trims, nobody loses their home
    assert v2["n_severe"] == 0 and v2["n_touched"] == 3
    assert v2["destroyed_area_m2"] == pytest.approx(3 * 40 * 0.03)
    assert v2["destroyed_area_m2"] < v1["destroyed_area_m2"]


@pytest.mark.parametrize("alpha, area, severe", [
    (0.0, 10.0, False),     # untouched is never severe, however small
    (0.05, 10.0, True),     # a 10 m2 house cannot lose anything and keep 12 m2
    (0.10, 14.0, False),    # 12.6 m2 left
    (0.20, 14.0, True),     # 11.2 m2 left
    (0.45, 100.0, False),   # retrofit, not severe (team tiers, 22 Nov 2026)
    (0.49, 100.0, False),
    (0.50, 100.0, True),    # the 50 % threshold is inclusive
    (1.00, 100.0, True),
])
def test_severity_rule(alpha, area, severe):
    assert is_severe(alpha, area) is severe


@pytest.mark.parametrize("alpha, area, tier", [
    (0.0, 50.0, None),
    (0.05, 50.0, "facade_clip"),
    (0.19, 50.0, "facade_clip"),
    (0.20, 50.0, "partial_retrofit"),     # inclusive, as geometry_audit.classify_impact_tier
    (0.49, 100.0, "partial_retrofit"),
    (0.50, 100.0, "severe_demolition"),
    (0.30, 16.0, "severe_demolition"),    # 11.2 m2 left
    (0.05, 10.0, "severe_demolition"),
])
def test_damage_tiers_match_geometry_audit(alpha, area, tier):
    from exact_steiner import damage_tier
    assert damage_tier(alpha, area) == tier
    ga = pytest.importorskip("geometry_audit")
    if alpha > 0:
        assert ga.classify_impact_tier(alpha, area * (1 - alpha)) == tier


def test_untouched_small_house_is_not_counted_severe():
    """The spec's d_i >= (z_i - tau_i) / (1 - tau_i) with tau_i = 1 - 12/A_i < 0 would force d_i = 1 for a 10 m2
    house even at z_i = 0. Here the small house sits only on the unused route, so no demolition is charged."""
    E = [("R", "T"), ("R", "b"), ("b", "T")]
    L = [3.0, 2.0, 2.0]
    ov = [[], [(0, 0.05)], []]
    s = solve_group_steiner(E, L, ["R"], [{"T"}], edge_overlaps=ov, building_area={0: 10.0}, lambda_demo=50.0)
    assert s["chosen"] == [0] and s["n_severe"] == 0
    assert s["objective"] == pytest.approx(3.0)


def test_civic_lockout():
    E = [("R", "a"), ("a", "T"), ("R", "b"), ("b", "T")]
    L = [1.0, 1.0, 2.0, 2.0]
    assert sorted(solve_group_steiner(E, L, ["R"], [{"T"}])["chosen"]) == [0, 1]
    s = solve_group_steiner(E, L, ["R"], [{"T"}], forbidden=[0])
    assert sorted(s["chosen"]) == [2, 3] and s["length"] == 4.0
    assert solve_group_steiner(E, L, ["R"], [{"T"}], forbidden=[0, 3])["status"] == "Infeasible"


def test_existing_alley_discount():
    E = [("R", "T"), ("R", "a"), ("a", "T")]
    L = [10.0, 9.0, 9.0]
    assert solve_group_steiner(E, L, ["R"], [{"T"}])["chosen"] == [0]
    s = solve_group_steiner(E, L, ["R"], [{"T"}], alley=[False, True, True])
    assert sorted(s["chosen"]) == [1, 2]          # 18 m of alley at half cost beats 10 m of new cut
    assert s["length"] == 18.0 and s["objective"] == pytest.approx(9.0)


@pytest.mark.parametrize("theta, p", [(0, 0.0), (30, 0.0), (45, 0.0), (90, 1.0), (135, 2.0), (180, 3.0)])
def test_turn_penalty_curve(theta, p):
    assert turn_penalty(theta) == pytest.approx(p)


def _zigzag_vs_straight():
    """S=(0,0) to T=(4,0): a straight road through (2,0), 4.4 m, or a 4.0 m zig-zag with three sharp turns."""
    S, T = (0.0, 0.0), (4.0, 0.0)
    G = nx.Graph()
    G.add_edge("ROAD", S, weight=0.0)
    G.add_edge(S, (2.0, 0.0), weight=2.2); G.add_edge((2.0, 0.0), T, weight=2.2)
    zz = [S, (1.0, 1.0), (2.0, -1.0), (3.0, 1.0), T]
    for a, b in zip(zz, zz[1:]):
        G.add_edge(a, b, weight=1.0)
    return G, T


def test_turn_pairs_geometry():
    G, _ = _zigzag_vs_straight()
    edges = [(u, v) for u, v in G.edges if "ROAD" not in (u, v)]
    pairs = turn_pairs_for(G, edges, roots=["ROAD"])
    at = lambda v: [p for k1, k2, p in pairs if set(edges[k1]) & set(edges[k2]) == {v}]
    assert at((2.0, 0.0)) == []                                   # straight through: no penalty
    assert at((1.0, 1.0))[0] == pytest.approx(turn_penalty(180 - np.degrees(np.arccos(1 / np.sqrt(10)))))
    assert len(at((2.0, -1.0))) == 1 and len(at((3.0, 1.0))) == 1


def test_turn_penalty_prefers_straight_road_with_no_new_binaries():
    G, T = _zigzag_vs_straight()
    bld = __import__("geopandas").GeoDataFrame(geometry=[shapely.box(10, 10, 11, 11)])   # far away: no overlaps
    inp = block_v2_inputs(G, bld, 4.0)
    kw = dict(edge_overlaps=inp["edge_overlaps"], building_area=inp["building_area"], turn_pairs=inp["turn_pairs"])
    raw = solve_group_steiner(inp["edges"], inp["lengths"], inp["roots"], [{T}], beta_turn=0.0, **kw)
    smooth = solve_group_steiner(inp["edges"], inp["lengths"], inp["roots"], [{T}], beta_turn=8.0, **kw)
    assert raw["length"] == pytest.approx(4.0) and raw["n_sharp_turns"] == 3
    assert smooth["length"] == pytest.approx(4.4) and smooth["n_sharp_turns"] == 0
    assert smooth["n_binaries"] == raw["n_binaries"] and smooth["n_turn_vars"] > 0


# ---------------------------------------------------------------- a synthetic block, end to end

@pytest.fixture(scope="module")
def block():
    from reblock_core import build_graph, synth_block, tessellate
    bld, poly = synth_block(30, seed=3, pitch=8.0)   # 1-5 m gaps: roads clip houses
    tess = tessellate(bld, poly)
    G, terms = build_graph(bld, tess, poly, max_k=1)
    inp = block_v2_inputs(G, bld, 4.0)
    return bld, G, [{t} for t in terms if t != "ROAD"], inp


def _solve(block, **kw):
    bld, G, groups, inp = block
    return solve_group_steiner(inp["edges"], inp["lengths"], inp["roots"], groups, time_limit=120,
                               **{**v2_kwargs(inp), "forbidden": None}, **kw)


def test_overlaps_match_reblock_core(block):
    from reblock_core import edge_displacement
    bld, G, _, inp = block
    edges, ei, bi, share = edge_displacement(G.copy(), bld, 4.0, with_share=True, buffer_mode="centred")
    ref = {(int(e), int(b)): s for e, b, s in zip(ei, bi, share) if s * inp["building_area"][int(b)] > 1e-4}
    mine = {(k, b): a for k, ov in enumerate(inp["edge_overlaps"]) for b, a in ov}
    assert edges == inp["edges"][:len(edges)]
    assert mine.keys() == ref.keys()
    assert all(abs(mine[p] - ref[p]) < 1e-9 and 0 < mine[p] <= 1 for p in mine)


def test_overlaps_are_nonempty(block):
    _, _, _, inp = block
    assert sum(map(len, inp["edge_overlaps"])) > 100 and len(inp["loss_atoms"]) > 100


def test_area_weighted_never_worse_than_shortest(block):
    """Against the shortest network, the displacement-aware optimum can only lower the weighted displacement
    lambda_area * area + lambda_demo * severe (it pays extra length for it). Each term alone can only fall
    when it is the only one switched on."""
    short = _solve(block)
    aware = _solve(block, lambda_area=5.0, lambda_demo=50.0)
    area_only = _solve(block, lambda_area=5.0)
    demo_only = _solve(block, lambda_demo=50.0)
    for s in (short, aware, area_only, demo_only):
        assert s["status"] == "Optimal"
    pen = lambda s: 5.0 * s["destroyed_area_m2"] + 50.0 * s["n_severe"]
    assert pen(aware) <= pen(short) + 1e-6
    assert aware["length"] >= short["length"] - 1e-6
    assert area_only["destroyed_area_m2"] <= short["destroyed_area_m2"] + 1e-6
    assert demo_only["n_severe"] <= short["n_severe"]


def test_atom_loss_equals_the_exact_union(block):
    """The atom model's loss is the exact union of the chosen right-of-ways (per building); the spec's
    max-overlap model is far below it (consecutive short edges each clip a slice)."""
    bld, _, _, inp = block
    A = inp["building_area"]
    for kw in ({}, dict(lambda_area=5.0), dict(lambda_area=5.0, lambda_demo=50.0, beta_turn=8.0)):
        s = _solve(block, **kw)
        assert s["status"] == "Optimal" and s["n_detached"] == 0
        real = realised_displacement(s["chosen"], inp, bld)
        assert s["z"].keys() == real["loss"].keys()
        assert all(abs(s["z"][b] - real["loss"][b]) * A[b] < 0.01 for b in s["z"])     # within 0.01 m2
        assert s["n_severe"] == real["n_severe"]
        spec_max = sum(A[b] * a for b, a in model_loss(s["chosen"], inp["edge_overlaps"]).items())
        assert spec_max < 0.8 * real["destroyed_area_m2"]


def test_atom_loss_is_monotone(block):
    """Adding an edge never lowers any building's modelled loss (a second-order inclusion-exclusion correction
    fails this, and the solver then buys detached edges to lower its penalty)."""
    _, _, _, inp = block
    rng = random.Random(0)
    touching = [k for k, o in enumerate(inp["edge_overlaps"]) if o]
    for _ in range(200):
        S = rng.sample(touching, rng.randint(1, 12))
        k = rng.choice(touching)
        before = model_loss(S, inp["edge_overlaps"], inp["loss_atoms"])
        after = model_loss(S + [k], inp["edge_overlaps"], inp["loss_atoms"])
        assert all(after[b] >= before[b] - 1e-12 for b in before)


def test_civic_geometry_locks_edges_out(block):
    bld, G, groups, _ = block
    short = _solve(block)
    k = short["chosen"][0]
    civic = [shapely.centroid(block[3]["buffers"][k]).buffer(0.05)]       # a shrine on the shortest road
    inp = block_v2_inputs(G, bld, 4.0, civic=civic)
    assert k in inp["forbidden"]
    s = solve_group_steiner(inp["edges"], inp["lengths"], inp["roots"], groups, forbidden=inp["forbidden"],
                            time_limit=120)
    assert s["status"] in ("Optimal", "Infeasible")
    if s["status"] == "Optimal":
        assert not set(s["chosen"]) & set(inp["forbidden"])
        assert s["length"] >= short["length"] - 1e-6


def test_detached_edges_are_found_and_only_those():
    """A component not linked to the root is detached (a time-limit incumbent's flowless edges); the solver drops
    exactly those."""
    from exact_steiner import _detached
    edges = [("R", "a"), ("a", "b"), ("c", "d"), ("d", "e"), ("b", "R")]
    assert _detached(edges, "R") == {2, 3}
    assert _detached([("c", "d")], "R") == {0}
    assert _detached([], "R") == set()


def test_polyline_edges_are_buffered_and_measured_along_their_geometry():
    """Medial-axis edges are polylines: the right-of-way follows the polyline (not the chord between its ends), and
    the construction length is length_m."""
    G = nx.Graph()
    G.add_node("a", pos=(0.0, 0.0)); G.add_node("b", pos=(10.0, 10.0))
    G.add_edge("a", "b", geometry=shapely.LineString([(10, 10), (10, 0), (0, 0)]), length_m=20.0)   # stored b -> a
    G.add_edge("ROAD", "a", weight=0.0)
    house = shapely.box(9.5, 4.0, 12.0, 6.0)          # on the polyline's corner leg, 3.5 m off the chord
    import geopandas as gpd
    inp = block_v2_inputs(G, gpd.GeoDataFrame(geometry=[house]), 2.0)
    k = inp["edges"].index(("a", "b"))
    assert inp["lengths"][k] == 20.0
    assert [b for b, _ in inp["edge_overlaps"][k]] == [0]
    assert inp["edge_overlaps"][k][0][1] == pytest.approx(0.6, abs=1e-6)       # 1.5 of its 2.5 m inside x = 9..11


def test_turns_on_polyline_edges_use_the_segment_at_the_junction():
    """Chords a-v-b are collinear, but edge v-b leaves v at a right angle: a 90 deg turn (p = 1), not 0."""
    from exact_steiner import turn_pairs_for
    G = nx.Graph()
    for n, p in {"a": (-10.0, 0.0), "v": (0.0, 0.0), "b": (10.0, 0.0)}.items():
        G.add_node(n, pos=p)
    G.add_edge("a", "v")
    G.add_edge("v", "b", geometry=shapely.LineString([(0, 0), (0, 5), (10, 5), (10, 0)]))
    edges = [("a", "v"), ("v", "b")]
    assert turn_pairs_for(G, edges) == [(0, 1, pytest.approx(1.0))]
    G["v"]["b"].pop("geometry")
    assert turn_pairs_for(G, edges) == []
