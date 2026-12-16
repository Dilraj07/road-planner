"""Add travel-saving links to an existing access plan within impact limits."""

import networkx as nx


def add_shortcuts(initial, roots, edges, lengths, edge_hits, evaluate_plan, max_length, extra_hits=0, *,
                  allow_extensions=False, max_severe=None, max_overlap_m2=None, prioritize_saving=False,
                  max_evaluations=None, min_added_length_m=0.0):
    """Join already-served routes within explicit road length and footprint limits."""
    chosen = list(initial)
    allowed_hits = set().union(*(edge_hits[i] for i in initial))
    hit_cap = len(allowed_hits) + extra_hits
    built = set(roots)
    built.update(node for i in chosen for node in edges[i])
    by_edge = {frozenset(pair): i for i, pair in enumerate(edges)}
    current = evaluate_plan(chosen)
    severe_cap = current["severe_impacts"] if max_severe is None else max_severe
    added = []
    evaluations = 0
    while True:
        remaining = max_length - sum(lengths[i] for i in chosen)
        if remaining <= 0:
            break
        built_hits = set().union(*(edge_hits[i] for i in chosen))
        free = nx.Graph()
        free.add_weighted_edges_from((*edge, lengths[i]) for i, edge in enumerate(edges)
                                     if i not in chosen and len(built_hits | edge_hits[i]) <= hit_cap)
        paths = set()
        if allow_extensions:
            paths.update((by_edge[frozenset((a, b))],) for a, b in free.edges if a in built or b in built)
        for start in (node for node in free if node in built):
            # Stop at the first existing road node so each candidate is one useful connection.
            routes = nx.single_source_dijkstra_path(
                free, start, cutoff=remaining,
                weight=lambda a, b, data: None if a != start and a in built else data["weight"],
            )
            for stop, route in routes.items():
                if stop == start or stop not in built:
                    continue
                ids = tuple(by_edge[frozenset(pair)] for pair in zip(route, route[1:]))
                paths.add(min(ids, ids[::-1]))
        best = None
        for ids in sorted(paths):
            if max_evaluations is not None and evaluations >= max_evaluations:
                break
            added_length = sum(lengths[i] for i in ids)
            if (not prioritize_saving and added_length <= 0) or added_length < min_added_length_m or added_length > remaining + 1e-8:
                continue
            if len(built_hits.union(*(edge_hits[i] for i in ids))) > hit_cap:
                continue
            score = evaluate_plan(chosen + list(ids))
            evaluations += 1
            saving = current["mean_travel_m"] - score["mean_travel_m"]
            if saving <= 1e-6 or score["severe_impacts"] > severe_cap:
                continue
            if max_overlap_m2 is not None and score["overlap_m2"] > max_overlap_m2 + 1e-8:
                continue
            value = saving if prioritize_saving else saving / added_length
            if best is None or value > best[0]:
                best = value, ids, score
        if best is None:
            break
        _, ids, current = best
        chosen.extend(ids)
        added.extend(ids)
        built.update(node for i in ids for node in edges[i])
    return added
