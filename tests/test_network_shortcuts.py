from src.network_shortcuts import add_shortcuts


def test_network_growth_uses_single_end_extensions_with_explicit_limits():
    args = ([0], {"street"}, [("street", "a"), ("a", "b")], [1.0, 2.0], [{0}, {1}])

    def score(edges):
        extended = 1 in edges
        return {"mean_travel_m": 5.0 if extended else 12.0,
                "severe_impacts": int(extended), "overlap_m2": 4.0 if extended else 1.0}

    assert add_shortcuts(*args, score, 3.0, extra_hits=1) == []
    assert add_shortcuts(*args, score, 3.0, allow_extensions=True, max_severe=1) == []
    assert add_shortcuts(*args, score, 2.9, extra_hits=1, allow_extensions=True, max_severe=1) == []
    assert add_shortcuts(*args, score, 3.0, extra_hits=1, allow_extensions=True) == []
    assert add_shortcuts(*args, score, 3.0, extra_hits=1, allow_extensions=True,
                         max_severe=1, max_overlap_m2=3.0) == []
    assert add_shortcuts(*args, score, 3.0, extra_hits=1, allow_extensions=True,
                         max_severe=1, max_overlap_m2=4.0) == [1]
    assert add_shortcuts(*args, score, 3.0, extra_hits=1, allow_extensions=True,
                         max_severe=1, min_added_length_m=2.1) == []
    # Zero-length edges must not trigger ZeroDivisionError when prioritize_saving=False
    zero_args = ([0], {"street"}, [("street", "a"), ("a", "b")], [1.0, 0.0], [{0}, {1}])
    assert add_shortcuts(*zero_args, score, 3.0, extra_hits=1, allow_extensions=True, max_severe=1) == []
