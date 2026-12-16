import itertools
import pathlib
import random
import sys

import networkx as nx
import highspy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from exact_steiner import solve_group_steiner  # noqa: E402


def test_memory_limit_preserves_checked_start(monkeypatch):
    def exhaust_memory(_):
        raise MemoryError

    monkeypatch.setattr(highspy.Highs, "run", exhaust_memory)
    result = solve_group_steiner([(0, 1), (1, 2)], [1, 1], {0}, [{2}], deterministic_start=True)
    assert result["status"] == "Memory limit reached"
    assert result["chosen"] == [0, 1]
    assert result["coverage_served"] == 1 and result["used_start_as_result"]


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


def test_incompatible_turn_uses_alternate_route_after_pruning():
    edges = [("a", "leaf"), ("street", "a"), ("a", "target"),
             ("street", "b"), ("b", "target")]
    for directed, aggregate in itertools.product((True, False), repeat=2):
        result = solve_group_steiner(
            edges, [1, 1, 1, 4, 4], ["street"], [{"target"}],
            incompatible_pairs=[(1, 2)], deterministic_start=True, start=[1, 2],
            directed=directed, aggregate_flow=aggregate,
        )
        assert result["status"] == "Optimal"
        assert result["chosen"] == [3, 4]


def test_aggregate_flow_cannot_satisfy_a_group_across_a_forbidden_edge():
    edges = [("street", "tie"), ("tie", "a"), ("a", "b"), ("b", "c"), ("c", "a")]
    result = solve_group_steiner(edges, [1] * len(edges), ["street"], [{"tie"}, {"b", "c"}],
                                 forbidden=[1], aggregate_flow=True, directed=False)
    assert result["status"] == "Infeasible"
    assert result["chosen"] == []


def test_severe_cap_maximizes_coverage_before_route_cost_even_without_demolition_penalty():
    plan = dict(edges=[("street", "a"), ("street", "b"), ("street", "c")],
                lengths=[2, 100, 5], roots=["street"], groups=[{"a"}, {"b"}, {"c"}],
                edge_overlaps=[[(0, 0.8)], [], [(0, 0.3)]], building_area={0: 100},
                loss_atoms=[(0, 0.5, [0]), (0, 0.3, [0, 2])], aggregate_flow=True)
    capped = solve_group_steiner(**plan, max_severe=0, lambda_demo=0)
    assert capped["status"] == "Optimal"
    assert set(capped["chosen"]) == {1, 2}
    assert capped["n_severe"] == 0
    permissive = solve_group_steiner(**plan, max_severe=1)
    assert set(permissive["chosen"]) == {0, 1, 2}
    assert permissive["n_severe"] == 1


def test_time_limit_retains_a_deterministic_feasible_start_with_coverage():
    edges = [("street", "tie"), ("tie", "a"), ("tie", "b"), ("street", "b")]
    kwargs = dict(roots=["street"], groups=[{"street"}, {"a"}, {"b"}], forbidden=[3],
                  deterministic_start=True, time_limit=0)
    first = solve_group_steiner(edges, [1, 2, 3, 0], **kwargs)
    assert first["start_feasible"]
    assert set(first["chosen"]) == {0, 1, 2}
    assert first["coverage_served"] == first["coverage_upper_bound"] == first["coverage_targets"] == 3
    assert solve_group_steiner(edges, [1, 2, 3, 0], **kwargs)["chosen"] == first["chosen"]


def test_capped_deterministic_start_omits_a_severe_route_at_the_time_limit():
    result = solve_group_steiner(
        [("street", "a"), ("street", "b")], [1, 2], ["street"], [{"a"}, {"b"}],
        building_area={0: 100}, edge_overlaps=[[(0, 0.7)], []], loss_atoms=[(0, 0.7, [0])],
        deterministic_start=True, time_limit=0, max_severe=0,
    )
    assert result["chosen"] == [1]
    assert result["n_severe"] == 0
    assert result["coverage_served"] == 1
    assert 1 <= result["coverage_upper_bound"] <= 2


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

