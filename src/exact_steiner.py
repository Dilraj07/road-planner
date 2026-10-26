"""Exact group Steiner tree with a distinct-building penalty, as a MILP solved by HiGHS.

    sol = solve_group_steiner(edges, lengths, roots, groups, lam=0.0, edge_hits=None)

Problem: choose edges so that every group (e.g. a landlocked parcel's vertex set) has at least one
vertex connected to the existing road (`roots`), minimising  sum(length) + lam * |buildings hit|,
where a building is hit if any chosen edge's right-of-way touches it (`edge_hits[k]` = its ids).

Formulation (bidirected multi-commodity flow, whose LP relaxation matches the directed-cut bound): all
root vertices are contracted into one source; each edge k gets two arc variables a_uv + a_vu <= y_k;
commodity g carries one unit from the source to any vertex of group g with f^g_uv <= a_uv;
z_b >= y_k for every building b hit by edge k. (The undirected variant f^g_uv + f^g_vu <= y_k has the
weaker undirected-cut bound: on the R1 windows it left 14-16 % gaps after 10 h on the shortest network, which
the bidirected form proves optimal in seconds. With a large lam the structure count dominates and neither bound is
tight (15 min on 2 threads: bidirected gaps 20 % / 42 % vs undirected 26 % / 46 % on CapeTown2 / india);
`directed=False` keeps the undirected form to reproduce the 6 Oct Kaggle run.)
Sized for the R1 windows and blocks of a few hundred edges. Status and gap are returned so a
time-limited, non-optimal solve is visible rather than silent.
"""
from __future__ import annotations

import numpy as np


def prune_steiner_graph(edges, roots, groups):
    """Prunes self-loops on roots and degree <= 1 non-terminal leaves.
    Returns sorted list of active edge indices."""
    roots = set(roots)
    terms = set().union(*groups) if groups else set()
    R = "__ROOT__"
    key = lambda v: R if v in roots else v

    active = set(range(len(edges)))
    for i, (u, v) in enumerate(edges):
        if key(u) == R and key(v) == R:
            active.discard(i)

    while True:
        adj = {}
        for i in active:
            u, v = key(edges[i][0]), key(edges[i][1])
            adj.setdefault(u, set()).add(i)
            adj.setdefault(v, set()).add(i)

        pruned = 0
        for node, inc_edges in list(adj.items()):
            if node != R and node not in terms:
                if len(inc_edges) <= 1:
                    for i in inc_edges:
                        if i in active:
                            active.discard(i)
                            pruned += 1
        if pruned == 0:
            break
    return sorted(active)


def solve_group_steiner(edges, lengths, roots, groups, lam: float = 0.0, edge_hits=None,
                        time_limit: float = 600.0, mip_gap: float = 0.0, threads: int = 0,
                        directed: bool = True, max_hits: int | None = None,
                        start: list[int] | None = None):
    import highspy
    from scipy.sparse import coo_matrix

    roots = set(roots)
    groups = [set(g) for g in groups if not (set(g) & roots)]          # already-connected groups need nothing
    lengths = np.asarray(lengths, dtype=float)
    if not groups:
        if max_hits is not None and max_hits < 0:
            return dict(chosen=[], length=np.nan, n_hit=None, status="Infeasible", gap=np.nan, objective=np.nan)
        return dict(chosen=[], length=0.0, n_hit=0, status="trivial", gap=0.0, objective=0.0)

    # Pre-processing graph reductions (PACE / Steiner reduction rule)
    active_idx = prune_steiner_graph(edges, roots, groups)
    if len(active_idx) < len(edges):
        edges_sub = [edges[i] for i in active_idx]
        lengths_sub = lengths[active_idx]
        hits_sub = [edge_hits[i] for i in active_idx] if edge_hits is not None else None
        # Map warm-start edge indices to reduced graph if provided
        start_sub = None
        if start is not None:
            active_set = {orig_k: new_k for new_k, orig_k in enumerate(active_idx)}
            start_sub = [active_set[k] for k in start if k in active_set]

        res = solve_group_steiner(edges_sub, lengths_sub, roots, groups, lam=lam,
                                  edge_hits=hits_sub, time_limit=time_limit,
                                  mip_gap=mip_gap, threads=threads, directed=directed,
                                  max_hits=max_hits, start=start_sub)
        res["chosen"] = [active_idx[i] for i in res["chosen"]]
        return res

    R = "__ROOT__"
    key = lambda v: R if v in roots else v
    E = [(key(u), key(v)) for u, v in edges]
    nodes = sorted({x for e in E for x in e} - {R}, key=str)
    nid = {v: i for i, v in enumerate(nodes)}
    G, nE, nN = len(groups), len(E), len(nodes)
    use_hits = edge_hits is not None and (lam > 0 or max_hits is not None)
    buildings = sorted({b for hs in edge_hits for b in hs}) if use_hits else []
    bid = {b: i for i, b in enumerate(buildings)}

    # columns: y[k] | a[k, dir] (directed only) | f[g, k, dir] | x[g, member] | z[b]
    a0 = nE
    acol = lambda k, d: a0 + 2 * k + d
    f0 = a0 + (2 * nE if directed else 0)
    fcol = lambda g, k, d: f0 + (g * nE + k) * 2 + d
    members = [[nid[key(v)] for v in grp if key(v) in nid] for grp in groups]
    x_start = np.cumsum([0] + [len(m) for m in members])
    x0 = f0 + 2 * G * nE
    z0 = x0 + int(x_start[-1])
    nvar = z0 + len(buildings)
    cost = np.zeros(nvar); cost[:nE] = lengths; cost[z0:] = lam
    ub = np.ones(nvar)

    rows, cols, vals, rlo, rhi = [], [], [], [], []
    r = 0
    tail = np.array([nid.get(u, -1) for u, _ in E]); head = np.array([nid.get(v, -1) for _, v in E])
    for g in range(G):
        # conservation at each non-root vertex: inflow - outflow - absorbed = 0
        for k in range(nE):
            for d, (s, t) in enumerate(((tail[k], head[k]), (head[k], tail[k]))):
                if s >= 0: rows.append(r + s); cols.append(fcol(g, k, d)); vals.append(-1.0)
                if t >= 0: rows.append(r + t); cols.append(fcol(g, k, d)); vals.append(1.0)
        for j, v in enumerate(members[g]):
            rows.append(r + v); cols.append(x0 + x_start[g] + j); vals.append(-1.0)
        rlo += [0.0] * nN; rhi += [0.0] * nN; r += nN
        # commodity g is absorbed exactly once
        for j in range(len(members[g])):
            rows.append(r); cols.append(x0 + x_start[g] + j); vals.append(1.0)
        rlo.append(1.0); rhi.append(1.0); r += 1
        for k in range(nE):
            if directed:     # capacity per direction: f^g_uv - a_uv <= 0
                for d in (0, 1):
                    rows += [r, r]; cols += [fcol(g, k, d), acol(k, d)]; vals += [1.0, -1.0]
                    rlo.append(-np.inf); rhi.append(0.0); r += 1
            else:            # undirected capacity: f^g_uv + f^g_vu - y_k <= 0
                rows += [r, r, r]; cols += [fcol(g, k, 0), fcol(g, k, 1), k]; vals += [1.0, 1.0, -1.0]
                rlo.append(-np.inf); rhi.append(0.0); r += 1
    if directed:             # each chosen edge is used in at most one direction: a_uv + a_vu - y_k <= 0
        for k in range(nE):
            rows += [r, r, r]; cols += [acol(k, 0), acol(k, 1), k]; vals += [1.0, 1.0, -1.0]
            rlo.append(-np.inf); rhi.append(0.0); r += 1
    if use_hits:
        for k, hs in enumerate(edge_hits):
            for b in hs:
                rows += [r, r]; cols += [z0 + bid[b], k]; vals += [1.0, -1.0]
                rlo.append(0.0); rhi.append(np.inf); r += 1
    if max_hits is not None and use_hits:
        if len(buildings) > 0:
            for b_idx in range(len(buildings)):
                rows.append(r); cols.append(z0 + b_idx); vals.append(1.0)
            rlo.append(-np.inf); rhi.append(float(max_hits)); r += 1
        elif max_hits < 0:
            rows.append(r); cols.append(0); vals.append(0.0)
            rlo.append(1.0); rhi.append(0.0); r += 1

    A = coo_matrix((vals, (rows, cols)), shape=(r, nvar)).tocsc()
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = nvar, r
    lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, np.zeros(nvar), ub
    lp.row_lower_, lp.row_upper_ = np.array(rlo), np.array(rhi)
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    lp.integrality_ = [highspy.HighsVarType.kInteger] * nE + [highspy.HighsVarType.kContinuous] * (nvar - nE)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", float(time_limit))
    h.setOptionValue("mip_rel_gap", float(mip_gap))
    if threads:
        h.setOptionValue("threads", int(threads))
    h.passModel(lp)
    if start is not None and len(start) > 0:
        try:
            start_y = np.zeros(nE, dtype=np.float64)
            for k in start:
                if 0 <= k < nE:
                    start_y[k] = 1.0
            idx = np.arange(nE, dtype=np.int32)
            h.setSolution(nE, idx, start_y)
        except Exception:
            pass
    h.run()
    status = h.modelStatusToString(h.getModelStatus())
    sol = np.asarray(h.getSolution().col_value)
    if sol.size == 0 or status in ("Infeasible", "Unbounded", "ModelError"):
        return dict(chosen=[], length=np.nan, n_hit=None, status=status, gap=np.nan, objective=np.nan)
    chosen = [k for k in range(nE) if sol[k] > 0.5]
    hit = {b for k in chosen for b in (edge_hits[k] if edge_hits is not None else [])}
    info = h.getInfo()
    return dict(chosen=chosen, length=float(lengths[chosen].sum()), n_hit=len(hit), status=status,
                gap=float(getattr(info, "mip_gap", np.nan)), objective=float(info.objective_function_value))
