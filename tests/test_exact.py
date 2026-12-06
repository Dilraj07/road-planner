import itertools
import pathlib
import random
import sys

import networkx as nx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from exact_steiner import solve_group_steiner  # noqa: E402


def _brute(E, L, H, roots, groups, lam):
    best = None
    for r in range(len(E) + 1):
        for comb in itertools.combinations(range(len(E)), r):
            T = nx.Graph(); T.add_nodes_from(roots); T.add_edges_from(E[k] for k in comb)
            T.add_edges_from((roots[0], q) for q in roots[1:])
            comp = nx.node_connected_component(T, roots[0])
            if all(g & comp for g in groups):
                val = sum(L[k] for k in comb) + lam * len({H[k][0] for k in comb})
                best = val if best is None else min(best, val)
    return best


def test_exact_matches_brute_force():
    random.seed(1)
    for trial in range(15):
        G = nx.gnm_random_graph(7, 11, seed=trial)
        if not nx.is_connected(G):
            continue
        E = list(G.edges()); L = [random.randint(1, 9) for _ in E]; H = [[random.randint(0, 4)] for _ in E]
        roots = [0, 1] if trial % 2 else [0]; groups = [{3, 4}, {6}, {2, 5}]; lam = random.choice([0, 3, 50])
        best = _brute(E, L, H, roots, groups, lam)
        for directed, aggregate in itertools.product((True, False), repeat=2):
            s = solve_group_steiner(E, L, roots, groups, lam=lam, edge_hits=H, directed=directed,
                                    aggregate_flow=aggregate)
            assert s["status"] == "Optimal"
            assert abs(best - s["objective"]) < 1e-6


def test_aggregate_flow_cannot_satisfy_a_group_across_a_forbidden_edge():
    edges = [("street", "tie"), ("tie", "a"), ("a", "b"), ("b", "c"), ("c", "a")]
    result = solve_group_steiner(edges, [1] * len(edges), ["street"], [{"tie"}, {"b", "c"}],
                                 forbidden=[1], aggregate_flow=True, directed=False)
    assert result["status"] == "Infeasible"
    assert result["chosen"] == []


def test_already_connected_groups_need_no_road():
    s = solve_group_steiner([("R", "a")], [5.0], ["R"], [{"R", "b"}])
    assert s["chosen"] == [] and s["length"] == 0.0


def test_hit_budget_constraint_matches_brute_force():
    def _brute_constrained(E, L, H, roots, groups, max_hits):
        best = None
        for r in range(len(E) + 1):
            for comb in itertools.combinations(range(len(E)), r):
                T = nx.Graph()
                T.add_nodes_from(roots)
                T.add_edges_from(E[k] for k in comb)
                T.add_edges_from((roots[0], q) for q in roots[1:])
                comp = nx.node_connected_component(T, roots[0])
                if all(g & comp for g in groups):
                    hits = len({b for k in comb for b in H[k]})
                    if hits <= max_hits:
                        val = sum(L[k] for k in comb)
                        best = val if best is None else min(best, val)
        return best

    random.seed(42)
    for trial in range(10):
        G = nx.gnm_random_graph(7, 11, seed=trial)
        if not nx.is_connected(G):
            continue
        E = list(G.edges())
        L = [random.randint(1, 9) for _ in E]
        H = [[random.randint(0, 3)] for _ in E]
        roots = [0]
        groups = [{3, 4}, {5, 6}]
        for max_hits in [-1, 0, 1, 2, 4]:
            expected = _brute_constrained(E, L, H, roots, groups, max_hits)
            s = solve_group_steiner(E, L, roots, groups, lam=0.0, edge_hits=H, max_hits=max_hits)
            st = s["status"]
            if expected is None:
                assert st in ("Infeasible", "ModelError")
            else:
                assert st == "Optimal"
                assert abs(expected - s["length"]) < 1e-6
                assert s["n_hit"] <= max_hits

