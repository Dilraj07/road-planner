"""Exact group Steiner tree with displacement penalties, as a MILP solved by HiGHS.

    sol = solve_group_steiner(edges, lengths, roots, groups, lam=0.0, edge_hits=None)          # Version 1
    sol = solve_group_steiner(edges, lengths, roots, groups, edge_overlaps=..., building_area=...,
                              lambda_area=5.0, lambda_demo=50.0, turn_pairs=..., beta_turn=8.0,
                              alley=..., forbidden=...)                                       # Version 2

Problem: choose edges so that every group (e.g. a landlocked parcel's vertex set) has at least one
vertex connected to the existing road (`roots`).

Version 1 objective: sum(length) + lam * |buildings hit|, where a building is hit if any chosen edge's
right-of-way touches it (`edge_hits[k]` = its ids).

Version 2 objective (all terms optional, each off by default):
    sum_k eta_k * length_k * y_k                       eta_k = alley_discount on existing alleys, else 1
  + lambda_area * sum_i A_i * z_i                      z_i  = fractional footprint loss of building i
  + lambda_demo * sum_i d_i                            d_i  = 1 if building i is severely demolished
  + beta_turn   * sum_(k1,k2) p_(k1,k2) * t_(k1,k2)    t    = 1 if both edges of a sharp turn are chosen
  with y_k = 0 for every `forbidden` edge (civic lockout), and
    loss_atoms given (exact):  z_i >= sum_a s_a u_a,  u_a >= y_k for every edge k whose right-of-way covers atom a
    otherwise (the spec):      z_i >= alpha_(i,k) * y_k for every edge k overlapping building i
    d_i >= (z_i - tau_i) / M_i,  tau_i = max(0, min(tau_demo, 1 - 12 / A_i)),  M_i = max(1, sum_k alpha) - tau_i
    d_i >= y_k                                     every edge k whose overlap alone makes i severe (a valid cut)
    t_(k1,k2) >= y_k1 + y_k2 - 1,  0 <= t <= 1     (continuous: no new binaries)
  z, u and t are continuous, so the only binaries are y (edges) and d (one per building that can become severe).
  Loss model. A building beside a road is usually clipped by several consecutive candidate edges (tessellation
  boundaries are short segments), so the spec's z_i >= max_k alpha_(i,k) y_k undercounts its loss: on synthetic
  dense blocks the shortest network's lost floor area came out 40-50 % below the exact union, and plans that
  demolished a house were reported as demolishing none. Summing the slices overcounts (buffers overlap at bends),
  and a second-order inclusion-exclusion correction is not monotone: with three or more overlapping buffers,
  adding an edge can LOWER it, and the solver then builds detached loops of edges to shrink its area penalty
  (seen on real Bengaluru blocks). The atom model is exact and monotone: block_v2_inputs cuts each building into
  the faces ("atoms") of the arrangement of the right-of-ways that overlap it, s_a = atom area / A_i; an atom is
  lost iff any chosen edge covers it (u_a = OR of its edges, linear because u_a is minimised), so z_i is the exact
  share of the footprint inside the union of the chosen right-of-ways, equal to realised_displacement.
  "Severe" (is_severe): loss >= tau_demo (default 0.50) OR the remaining floor area A_i (1 - loss) is below
  min_habitable_m2 (default 12 m2): the team's damage tiers (damage_tier; Dilraj's
  geometry_audit.classify_impact_tier): facade clip < 20 %, partial retrofit 20-50 %, severe demolition. tau_i is clamped at 0: the spec's unclamped tau_i = 1 - 12/A_i < 0 for
  A_i < 12 m2 would force d_i = 1 on an untouched small house.

Formulation (bidirected multi-commodity flow, whose LP relaxation matches the directed-cut bound): all
root vertices are contracted into one source; each edge k gets two arc variables a_uv + a_vu <= y_k;
commodity g carries one unit from the source to any vertex of group g with f^g_uv <= a_uv;
hit_b >= y_k for every building b hit by edge k (Version 1). (The undirected variant f^g_uv + f^g_vu <= y_k has
the weaker undirected-cut bound: on the R1 windows it left 14-16 % gaps after 10 h on the shortest network, which
the bidirected form proves optimal in seconds. With a large lam the structure count dominates and neither bound is
tight (15 min on 2 threads: bidirected gaps 20 % / 42 % vs undirected 26 % / 46 % on CapeTown2 / india);
`directed=False` keeps the undirected form to reproduce the 6 Oct Kaggle run.)
Sized for the R1 windows and blocks of a few hundred edges. Status and gap are returned so a
time-limited, non-optimal solve is visible rather than silent.
"""
from __future__ import annotations

import math

import numpy as np

TAU_DEMO = 0.50                  # severe demolition: >= 50 % of the footprint lost (team decision, 22 Nov 2026)
TAU_RETROFIT = 0.20              # partial retrofit: 20-50 %; below 20 % a facade clip
MIN_HABITABLE_M2 = 12.0
SEVERE_EPS = 1e-4                # tau margin, far outside the solver's feasibility tolerance (severe_threshold)
DAMAGE_TIERS = ("facade_clip", "partial_retrofit", "severe_demolition")


def is_severe(alpha: float, area: float, tau_demo: float = TAU_DEMO,
              min_habitable_m2: float = MIN_HABITABLE_M2) -> bool:
    """A building losing share `alpha` of its footprint `area` (m2) is severely demolished: it loses at least
    `tau_demo` of its footprint, or less than `min_habitable_m2` of floor area remains. Untouched is never severe."""
    if alpha <= 0:
        return False
    return alpha > severe_threshold(area, tau_demo, min_habitable_m2)


def severe_threshold(area: float, tau_demo: float = TAU_DEMO, min_habitable_m2: float = MIN_HABITABLE_M2) -> float:
    """tau_i: a loss share strictly above it is severe. min(tau_demo, 1 - 12/A_i), clamped at 0. tau_demo is
    lowered by SEVERE_EPS (1e-4, 0.01 % of a footprint) so that exactly 50 % counts AND the solver's Big-M row sees
    it: a margin within HiGHS's 1e-6 MIP feasibility tolerance let a building at exactly 50 % (two 25 % faces)
    go uncharged. The 12 m2 branch stays strict (exactly 12 m2 left is habitable, as classify_impact_tier)."""
    return max(0.0, min(tau_demo - SEVERE_EPS, 1.0 - min_habitable_m2 / area)) if area > 0 else 0.0


def damage_tier(alpha: float, area: float, tau_demo: float = TAU_DEMO, tau_retrofit: float = TAU_RETROFIT,
                min_habitable_m2: float = MIN_HABITABLE_M2):
    """None (untouched), 'facade_clip' (< 20 %), 'partial_retrofit' (20-50 %) or 'severe_demolition' (is_severe):
    the tiers of geometry_audit.classify_impact_tier, applied to the exact union loss of a whole plan."""
    if alpha <= 0:
        return None
    if is_severe(alpha, area, tau_demo, min_habitable_m2):
        return "severe_demolition"
    return "partial_retrofit" if alpha >= tau_retrofit - 1e-9 else "facade_clip"


def tier_counts(loss: dict, area: dict, **kw) -> dict:
    """{tier: number of buildings} for a {building: loss share} map (DAMAGE_TIERS keys, zeros included)."""
    out = dict.fromkeys(DAMAGE_TIERS, 0)
    for b, a in loss.items():
        t = damage_tier(a, area[b], **kw)
        if t:
            out[t] += 1
    return out


def model_loss(chosen, edge_overlaps, loss_atoms=None):
    """The MILP's loss share z_i per touched building for a chosen edge set: with loss_atoms, the summed share of
    its atoms covered by a chosen edge (exact union); without, the largest single-edge overlap (the spec)."""
    on = set(chosen)
    mx = {}
    for k in on:
        for b, a in edge_overlaps[k]:
            mx[b] = max(mx.get(b, 0.0), a)
    if loss_atoms is None:
        return mx
    tot, has = {}, set()
    for b, share, cover in loss_atoms:
        has.add(b)
        if b in mx and not on.isdisjoint(cover):
            tot[b] = tot.get(b, 0.0) + share
    return {b: (tot.get(b, 0.0) if b in has else a) for b, a in mx.items()}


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


def _plan_report(chosen, edge_overlaps, loss_atoms, building_area, turn_pairs, tau_demo, min_habitable_m2,
                 fixed_loss):
    """Version 2 numbers for a chosen edge set under the MILP's loss model (model_loss): loss share per building,
    lost floor area, severe demolitions, and turn penalties paid. Keys are None when the input was not given."""
    out = dict(z=None, destroyed_area_m2=None, severe_ids=None, n_severe=None, n_touched=None,
               turn_penalty=None, n_sharp_turns=None)
    on = set(chosen)
    if edge_overlaps is not None:
        z = model_loss(chosen, edge_overlaps, loss_atoms)
        for b, a in fixed_loss.items():
            z[b] = z.get(b, 0.0) + a
        area = building_area if building_area is not None else {}
        severe = sorted((b for b, a in z.items() if is_severe(a, area.get(b, np.inf), tau_demo, min_habitable_m2)),
                        key=str)
        out.update(z=z, n_touched=len(z), severe_ids=severe, n_severe=len(severe),
                   destroyed_area_m2=(float(sum(area[b] * min(1.0, a) for b, a in z.items()))
                                      if building_area is not None else None))
    if turn_pairs is not None:
        paid = [p for k1, k2, p in turn_pairs if k1 in on and k2 in on and p > 0]
        out.update(turn_penalty=float(sum(paid)), n_sharp_turns=len(paid))
    return out


def _rooted_targets(edges, chosen, roots, groups):
    import networkx as nx

    graph = nx.Graph()
    graph.add_nodes_from(roots)
    graph.add_edges_from(edges[k] for k in chosen)
    reached = set()
    for root in roots:
        if root not in reached:
            reached.update(nx.node_connected_component(graph, root))
    return sum(not reached.isdisjoint(group) for group in groups)


def _initial_routes(edges, weights, roots, groups, admissible, optional):
    import networkx as nx

    graph = nx.Graph()
    graph.add_nodes_from(sorted(roots, key=str))
    for k, (u, v) in enumerate(edges):
        if not graph.has_edge(u, v) or weights[k] < graph[u][v]["weight"]:
            graph.add_edge(u, v, index=k, weight=weights[k])
    distances, paths = nx.multi_source_dijkstra(graph, sorted(roots, key=str))
    choices = []
    for group in groups:
        reachable = group.intersection(distances)
        if not reachable:
            if optional:
                continue
            return None
        node = min(reachable, key=lambda n: (distances[n], str(n)))
        path = paths[node]
        choices.append((distances[node], [graph[u][v]["index"] for u, v in zip(path, path[1:])]))
    chosen = set()
    for _, route in sorted(choices):
        combined = chosen.union(route)
        if not optional or admissible(combined):
            chosen = combined
    return sorted(chosen) if admissible(chosen) else None


def solve_group_steiner(edges, lengths, roots, groups, lam: float = 0.0, edge_hits=None,
                        time_limit: float = 600.0, mip_gap: float = 0.0, threads: int = 0,
                        directed: bool = True, max_hits: int | None = None,
                        start: list[int] | None = None, *,
                        edge_overlaps=None, loss_atoms=None, building_area=None, lambda_area: float = 0.0,
                        lambda_demo: float = 0.0, tau_demo: float = TAU_DEMO,
                        min_habitable_m2: float = MIN_HABITABLE_M2,
                        turn_pairs=None, beta_turn: float = 0.0, incompatible_pairs=(),
                        alley=None, alley_discount: float = 0.5, forbidden=None, aggregate_flow: bool = False,
                        max_severe: int | None = None, fixed_loss=None, deterministic_start: bool = False):
    """Exact (group) Steiner tree; see the module docstring for both objectives.

    Version 2 inputs (keyword-only; omit them for Version 1):
      edge_overlaps[k]: list of (building_id, alpha) for edge k, alpha in (0, 1] = share of the footprint
                        inside edge k's right-of-way.
      loss_atoms:       list of (building_id, share, edge indices): one face of the arrangement of right-of-ways
                        inside the building, its share of the footprint, and the edges whose right-of-way covers it
                        (exact union loss; block_v2_inputs computes it). Without it the loss is the spec's max.
      building_area:    {building_id: footprint area m2}; needed for lambda_area / severity.
      turn_pairs:       list of (k1, k2, p): edges k1, k2 meet at a vertex with turn penalty p > 0.
      incompatible_pairs: pairs of edge indices that cannot both be selected.
      alley:            per-edge bool, True = existing alley (cost multiplied by alley_discount).
      forbidden:        edge indices that may not be built (civic lockout).
      aggregate_flow:   use one flow with one unit of demand per target group. It preserves integer feasibility
                        with fewer rows and columns, but has a weaker continuous relaxation.
      max_severe:       cap the number of severely impacted footprints. Maximize served groups before minimizing
                        the usual cost. Requires exact loss atoms and building areas.
      fixed_loss:       footprint shares already occupied by committed works. Supplied overlap geometry and atoms
                        must represent additional loss outside those works.
      deterministic_start: seed the solve with rooted shortest routes after forbidden-edge pruning, and retain
                           that feasible start if a time limit expires before HiGHS finds an incumbent.
    The result always carries the Version 2 report keys (z, destroyed_area_m2, n_severe, ...), None where the
    matching input was not given. `length` is the true length; `objective` includes the alley discount.
    """
    import highspy
    from scipy.sparse import coo_matrix

    roots = set(roots)
    requested = [set(g) for g in groups]
    groups = [g for g in requested if g.isdisjoint(roots)]             # already-connected groups need nothing
    already_served = len(requested) - len(groups)
    lengths = np.asarray(lengths, dtype=float)
    incompatible_pairs = sorted({(int(min(a, b)), int(max(a, b))) for a, b in incompatible_pairs})
    if any(a < 0 or a == b or b >= len(edges) for a, b in incompatible_pairs):
        raise ValueError("incompatible_pairs must contain two distinct valid edge indices per pair")
    fixed_loss = fixed_loss or {}
    if max_severe is not None:
        if not isinstance(max_severe, (int, np.integer)) or max_severe < 0:
            raise ValueError("max_severe must be a nonnegative integer")
        if edge_overlaps is None or building_area is None or loss_atoms is None:
            raise ValueError("max_severe requires exact loss atoms and building areas")
    report = lambda ch: _plan_report(ch, edge_overlaps, loss_atoms, building_area, turn_pairs, tau_demo,
                                     min_habitable_m2, fixed_loss)
    fail = lambda st: dict(chosen=[], length=np.nan, n_hit=None, status=st, gap=np.nan, objective=np.nan,
                           n_binaries=0, n_turn_vars=0, n_detached=0, coverage_served=already_served,
                           coverage_targets=len(requested), coverage_upper_bound=None,
                           start_feasible=False, used_start_as_result=False, **{k: None for k in report([])})
    if max_severe is not None and report([])["n_severe"] > max_severe:
        return fail("Infeasible")
    if not groups or (max_severe is not None and not len(edges)):
        if max_hits is not None and max_hits < 0:
            return fail("Infeasible")
        return dict(chosen=[], length=0.0, n_hit=0, status="trivial", gap=0.0, objective=0.0,
                    n_binaries=0, n_turn_vars=0, n_detached=0, coverage_served=already_served,
                    coverage_targets=len(requested), coverage_upper_bound=already_served,
                    start_feasible=False, used_start_as_result=False, **report([]))

    # Civic lockout removes edges outright; then the PACE / Steiner leaf reduction. Every per-edge input is
    # re-indexed onto the reduced graph (a missed one silently misaligns costs: see commit fb3c586).
    banned = {int(k) for k in forbidden} if forbidden is not None else set()
    allowed = [k for k in range(len(edges)) if k not in banned]
    active_idx = [allowed[i] for i in prune_steiner_graph([edges[k] for k in allowed], roots, groups)]
    if len(active_idx) < len(edges):
        new = {orig: i for i, orig in enumerate(active_idx)}
        sub = lambda arr: None if arr is None else [arr[k] for k in active_idx]
        res = solve_group_steiner(
            [edges[k] for k in active_idx], lengths[active_idx], roots, groups, lam=lam,
            edge_hits=sub(edge_hits), time_limit=time_limit, mip_gap=mip_gap, threads=threads,
            directed=directed, max_hits=max_hits,
            start=None if start is None else [new[k] for k in start if k in new],
            edge_overlaps=sub(edge_overlaps),
            loss_atoms=None if loss_atoms is None else      # pruned edges are never chosen: drop them from covers
            [(b, q, [new[k] for k in cov if k in new]) for b, q, cov in loss_atoms if any(k in new for k in cov)],
            building_area=building_area, lambda_area=lambda_area,
            lambda_demo=lambda_demo, tau_demo=tau_demo, min_habitable_m2=min_habitable_m2,
            turn_pairs=None if turn_pairs is None else
            [(new[a], new[b], p) for a, b, p in turn_pairs if a in new and b in new],
            beta_turn=beta_turn, alley=sub(alley), alley_discount=alley_discount, forbidden=None,
            incompatible_pairs=[(new[a], new[b]) for a, b in incompatible_pairs if a in new and b in new],
            aggregate_flow=aggregate_flow, max_severe=max_severe, fixed_loss=fixed_loss,
            deterministic_start=deterministic_start)
        res["chosen"] = [active_idx[i] for i in res["chosen"]]
        res["coverage_targets"] += already_served
        res["coverage_served"] += already_served
        if res["coverage_upper_bound"] is not None:
            res["coverage_upper_bound"] += already_served
        return res
    if len(edges) == 0:                  # groups remain but no edge can reach them
        return fail("Infeasible")

    R = "__ROOT__"
    key = lambda v: R if v in roots else v
    E = [(key(u), key(v)) for u, v in edges]
    nodes = sorted({x for e in E for x in e} - {R}, key=str)
    nid = {v: i for i, v in enumerate(nodes)}
    G, nE, nN = len(groups), len(E), len(nodes)
    use_hits = edge_hits is not None and (lam > 0 or max_hits is not None)
    buildings = sorted({b for hs in edge_hits for b in hs}) if use_hits else []
    bid = {b: i for i, b in enumerate(buildings)}

    # Version 2 terms that enter the model (each only when its weight is positive)
    if edge_overlaps is not None and (lambda_area > 0 or lambda_demo > 0) and building_area is None:
        raise ValueError("building_area is required with lambda_area / lambda_demo")
    use_loss = edge_overlaps is not None and (lambda_area > 0 or lambda_demo > 0 or max_severe is not None)
    area_pairs = ([(b, k, float(a)) for k, ov in enumerate(edge_overlaps) for b, a in ov if a > 0]
                  if use_loss else [])
    area_b = sorted({b for b, _, _ in area_pairs} | fixed_loss.keys(), key=str)
    zid = {b: i for i, b in enumerate(area_b)}
    atoms = ([(b, float(q), sorted({int(k) for k in cov})) for b, q, cov in loss_atoms if q > 0 and b in zid and cov]
             if use_loss and loss_atoms is not None else [])
    atom_b = {b for b, _, _ in atoms}
    alpha_sum = dict.fromkeys(area_b, 0.0)
    for b, _, a in area_pairs:
        alpha_sum[b] = alpha_sum.get(b, 0.0) + a
    tau = {b: severe_threshold(building_area[b], tau_demo, min_habitable_m2) for b in area_b}
    # a building gets d_i only if its loss can exceed tau_i (loss <= sum of its overlaps)
    demo_b = [b for b in area_b if alpha_sum[b] + fixed_loss.get(b, 0.0) > tau[b]
              and (lambda_demo > 0 or max_severe is not None)]
    demo_set = set(demo_b)
    severe_pairs = [(b, k) for b, k, a in area_pairs
                    if b in demo_set and a + fixed_loss.get(b, 0.0) > tau[b]]
    turns = ([(k1, k2, float(p)) for k1, k2, p in turn_pairs if p > 0 and k1 != k2]
             if turn_pairs is not None and beta_turn > 0 else [])

    # columns: y[k] | a[k, dir] (directed only) | f[g, k, dir] | x[g, member] | hit[b] | z[i] | u[atom] | d[i]
    #          | t[pair]
    a0 = nE
    acol = lambda k, d: a0 + 2 * k + d
    f0 = a0 + (2 * nE if directed else 0)
    fcol = lambda g, k, d: f0 + (g * nE + k) * 2 + d
    members = [[nid[key(v)] for v in grp if key(v) in nid] for grp in groups]
    x_start = np.cumsum([0] + [len(m) for m in members])
    # Only the contracted root supplies flow. An isolated selected component
    # cannot absorb any demand because its internal flows cancel.
    n_flows = 1 if aggregate_flow else G
    flow_capacity = float(G if aggregate_flow else 1)
    x0 = f0 + 2 * n_flows * nE
    z0 = x0 + int(x_start[-1])
    za0 = z0 + len(buildings)
    w0 = za0 + len(area_b)
    d0 = w0 + len(atoms)
    t0 = d0 + len(demo_b)
    served0 = t0 + len(turns)
    nvar = served0 + (G if max_severe is not None else 0)
    eta = np.ones(nE)
    if alley is not None:
        eta[np.asarray(alley, dtype=bool)] = float(alley_discount)
    cost = np.zeros(nvar); cost[:nE] = lengths * eta; cost[z0:za0] = lam
    cost[za0:w0] = [lambda_area * building_area[b] for b in area_b]
    cost[d0:t0] = lambda_demo
    cost[t0:served0] = [beta_turn * p for _, _, p in turns]
    ub = np.ones(nvar)
    ub[f0:x0] = flow_capacity
    ub[za0:w0] = np.inf                  # z is a loss share, <= 1 on real geometry; left open so odd inputs stay feasible
    lb = np.zeros(nvar)
    lb[za0:w0] = [fixed_loss.get(b, 0.0) for b in area_b]
    if max_severe is not None:
        if np.any(cost < 0) or not np.isfinite(cost).all():
            raise ValueError("capped plans require finite nonnegative costs")
        ub[za0:w0] = [max(1.0, alpha_sum[b] + fixed_loss.get(b, 0.0)) for b in area_b]
        # Make a one-group change count more than the full range of route costs.
        cost /= max(1.0, float(np.dot(cost, ub)))
        cost[served0:] = -2.0

    def respects_budgets(selected):
        if incompatible_pairs:
            chosen_edges = set(selected)
            if any(a in chosen_edges and b in chosen_edges for a, b in incompatible_pairs):
                return False
        if max_hits is not None and edge_hits is not None:
            if len({b for k in selected for b in edge_hits[k]}) > max_hits:
                return False
        return max_severe is None or report(selected)["n_severe"] <= max_severe

    feasible_start = None
    if deterministic_start and roots:
        if start is not None:
            start = sorted({k for k in start if 0 <= k < nE})
            if respects_budgets(start) and _rooted_targets(edges, start, roots, groups) == G:
                feasible_start = start
        if feasible_start is None:
            weights = lengths * eta
            if use_loss:
                weights = weights + np.asarray([
                    sum(max(0.0, lambda_area) * building_area[b] * a for b, a in overlaps)
                    for overlaps in edge_overlaps
                ])
            feasible_start = _initial_routes(edges, weights, roots, groups, respects_budgets, max_severe is not None)
        start = feasible_start

    rows, cols, vals, rlo, rhi = [], [], [], [], []
    r = 0
    tail = np.array([nid.get(u, -1) for u, _ in E]); head = np.array([nid.get(v, -1) for _, v in E])
    for flow in range(n_flows):
        # conservation at each non-root vertex: inflow - outflow - absorbed = 0
        for k in range(nE):
            for d, (s, t) in enumerate(((tail[k], head[k]), (head[k], tail[k]))):
                if s >= 0: rows.append(r + s); cols.append(fcol(flow, k, d)); vals.append(-1.0)
                if t >= 0: rows.append(r + t); cols.append(fcol(flow, k, d)); vals.append(1.0)
        demand_groups = range(G) if aggregate_flow else (flow,)
        for g in demand_groups:
            for j, v in enumerate(members[g]):
                rows.append(r + v); cols.append(x0 + x_start[g] + j); vals.append(-1.0)
        rlo += [0.0] * nN; rhi += [0.0] * nN; r += nN
        for g in demand_groups:
            for j in range(len(members[g])):
                rows.append(r); cols.append(x0 + x_start[g] + j); vals.append(1.0)
            if max_severe is not None:
                rows.append(r); cols.append(served0 + g); vals.append(-1.0)
                rlo.append(0.0); rhi.append(0.0)
            else:
                rlo.append(1.0); rhi.append(1.0)
            r += 1
        for k in range(nE):
            if directed:
                for d in (0, 1):
                    rows += [r, r]; cols += [fcol(flow, k, d), acol(k, d)]; vals += [1.0, -flow_capacity]
                    rlo.append(-np.inf); rhi.append(0.0); r += 1
            else:
                rows += [r, r, r]; cols += [fcol(flow, k, 0), fcol(flow, k, 1), k]
                vals += [1.0, 1.0, -flow_capacity]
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
    for b, k, a in area_pairs:                     # spec model: z_i - alpha_ik * y_k >= 0
        if b in atom_b:
            continue
        rows += [r, r]; cols += [za0 + zid[b], k]; vals += [1.0, -a]
        rlo.append(fixed_loss.get(b, 0.0)); rhi.append(np.inf); r += 1
    if atoms:                                      # exact model: z_i - sum_a s_a u_a >= 0;  u_a - y_k >= 0
        brow = {b: r + i for i, b in enumerate(sorted(atom_b, key=str))}
        for b, row_ in brow.items():
            rows.append(row_); cols.append(za0 + zid[b]); vals.append(1.0)
        for j, (b, q, cov) in enumerate(atoms):
            rows.append(brow[b]); cols.append(w0 + j); vals.append(-q)
        rlo += [fixed_loss.get(b, 0.0) for b in brow]; rhi += [np.inf] * len(brow); r += len(brow)
        for j, (b, q, cov) in enumerate(atoms):
            for k in cov:
                rows += [r, r]; cols += [w0 + j, k]; vals += [1.0, -1.0]
                rlo.append(0.0); rhi.append(np.inf); r += 1
    did = {b: i for i, b in enumerate(demo_b)}
    for b in demo_b:                               # z_i - M_i d_i <= tau_i   (d_i >= (z_i - tau_i) / M_i)
        M = max(1.0, alpha_sum[b] + fixed_loss.get(b, 0.0)) - tau[b]
        rows += [r, r]; cols += [za0 + zid[b], d0 + did[b]]; vals += [1.0, -M]
        rlo.append(-np.inf); rhi.append(tau[b]); r += 1
    for b, k in severe_pairs:                      # d_i - y_k >= 0 (one edge alone makes i severe)
        rows += [r, r]; cols += [d0 + did[b], k]; vals += [1.0, -1.0]
        rlo.append(0.0); rhi.append(np.inf); r += 1
    if max_severe is not None and demo_b:
        rows.extend([r] * len(demo_b)); cols.extend(range(d0, t0)); vals.extend([1.0] * len(demo_b))
        rlo.append(-np.inf); rhi.append(float(max_severe)); r += 1
    for j, (k1, k2, _) in enumerate(turns):        # t - y_k1 - y_k2 >= -1
        rows += [r, r, r]; cols += [t0 + j, k1, k2]; vals += [1.0, -1.0, -1.0]
        rlo.append(-1.0); rhi.append(np.inf); r += 1
    for a, b in incompatible_pairs:
        rows += [r, r]; cols += [a, b]; vals += [1.0, 1.0]
        rlo.append(-np.inf); rhi.append(1.0); r += 1

    A = coo_matrix((vals, (rows, cols)), shape=(r, nvar)).tocsc()
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = nvar, r
    lp.col_cost_, lp.col_lower_, lp.col_upper_ = cost, lb, ub
    lp.row_lower_, lp.row_upper_ = np.array(rlo), np.array(rhi)
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    integ = [highspy.HighsVarType.kContinuous] * nvar
    binary_cols = list(range(nE)) + list(range(d0, t0)) + list(range(served0, nvar))
    for c in binary_cols:
        integ[c] = highspy.HighsVarType.kInteger
    lp.integrality_ = integ
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", float(time_limit))
    h.setOptionValue("mip_rel_gap", float(mip_gap))
    if max_severe is not None:
        h.setOptionValue("mip_feasibility_tolerance", 1e-8)
    if threads:
        h.setOptionValue("threads", int(threads))
    h.passModel(lp)
    start = sorted({k for k in start if 0 <= k < nE}) if start is not None else []
    if start and respects_budgets(start):
        try:
            start_y = np.zeros(nE, dtype=np.float64)
            for k in start:
                if 0 <= k < nE:
                    start_y[k] = 1.0
            idx = np.arange(nE, dtype=np.int32)
            h.setSolution(nE, idx, start_y)
        except Exception:
            pass
    try:
        h.run()
        status = h.modelStatusToString(h.getModelStatus())
        solution = h.getSolution()
        info = h.getInfo()
    except MemoryError:
        if not deterministic_start:
            raise
        del h
        status, solution, info = "Memory limit reached", None, None
    incumbent = solution is not None and solution.value_valid
    used_fallback = (not incumbent and status in ("Time limit reached", "Memory limit reached")
                     and feasible_start is not None)
    if not (incumbent or used_fallback) or status in ("Infeasible", "Unbounded", "ModelError"):
        return fail(status)
    chosen = feasible_start if used_fallback else [k for k in range(nE) if solution.col_value[k] > 0.5]
    dead = _detached([E[k] for k in chosen], R)    # time-limit incumbents can carry flowless edges: drop them
    n_detached = len(dead)
    chosen = [k for i, k in enumerate(chosen) if i not in dead]
    covered = _rooted_targets(edges, chosen, roots, groups)
    if status != "Optimal" and feasible_start is not None and not used_fallback:
        seeded_coverage = _rooted_targets(edges, feasible_start, roots, groups)
        if seeded_coverage > covered:
            chosen, covered, used_fallback = feasible_start, seeded_coverage, True
    hit = {b for k in chosen for b in (edge_hits[k] if edge_hits is not None else [])}
    if status == "Optimal" or max_severe is None:
        coverage_upper = covered
    elif not used_fallback and info.valid and np.isfinite(info.mip_dual_bound):
        # The capped objective is -2 per served group plus a secondary cost in [0, 1].
        coverage_upper = max(covered, min(G, math.floor((1 - info.mip_dual_bound + 1e-7) / 2)))
    else:
        coverage_upper = G
    return dict(chosen=chosen, length=float(lengths[chosen].sum()), n_hit=len(hit), status=status,
                gap=np.nan if used_fallback else float(info.mip_gap),
                objective=np.nan if used_fallback else float(info.objective_function_value),
                coverage_served=covered + already_served, coverage_targets=len(requested),
                coverage_upper_bound=coverage_upper + already_served,
                start_feasible=feasible_start is not None, used_start_as_result=used_fallback,
                n_binaries=len(binary_cols), n_turn_vars=len(turns),
                n_detached=n_detached, **report(chosen))


def _detached(chosen_edges, root) -> set:
    """Positions of chosen edges with no path to the root. They serve no terminal (terminals are reached by flow
    from the root) and every cost term is monotone, so dropping them keeps the plan feasible and never raises its
    cost; the solver does so and reports their count as n_detached ('objective' stays HiGHS's incumbent value).
    An optimal plan has none unless some edge is free or the cost model is non-monotone: expected 0 when Optimal,
    possible in a time-limit incumbent."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, v in chosen_edges:
        parent[find(u)] = find(v)
    r = find(root) if root in parent else None
    return {i for i, (u, _) in enumerate(chosen_edges) if find(u) != r}


# ---------------------------------------------------------------------------------------------------------------
# Version 2 inputs from a planar candidate graph (geometry; shapely is imported lazily)
# ---------------------------------------------------------------------------------------------------------------

def turn_penalty(theta_deg: float, threshold_deg: float = 45.0) -> float:
    """p(theta) = max(0, (theta - threshold) / threshold): 0 up to a 45 deg deflection, 1 at a right angle,
    3 at a U-turn."""
    return max(0.0, (theta_deg - threshold_deg) / threshold_deg)


def _node_xy(G, n):
    if isinstance(n, tuple) and len(n) == 2 and all(isinstance(c, (int, float, np.floating)) for c in n):
        return float(n[0]), float(n[1])
    d = G.nodes[n]
    if "pos" in d:
        return float(d["pos"][0]), float(d["pos"][1])
    return float(d["x"]), float(d["y"])


def edge_line(G, u, v):
    """An edge's centreline oriented u -> v: its 'geometry' attribute when it has one (a polyline, as on the
    medial-axis graph), else the straight segment between the vertex positions (the tessellation graph)."""
    import shapely

    g = G[u][v].get("geometry") if G.has_edge(u, v) else None
    pu, pv = _node_xy(G, u), _node_xy(G, v)
    if g is None or g.is_empty:
        return shapely.LineString([pu, pv])
    c = list(g.coords)
    if math.dist(c[0][:2], pu) > math.dist(c[-1][:2], pu):
        c.reverse()
    return shapely.LineString(c)


def edge_length(G, u, v) -> float:
    """Construction length of an edge: 'weight' (tessellation graph), else 'length_m' (medial-axis graph), else
    the length of its centreline."""
    d = G[u][v]
    if "weight" in d:
        return float(d["weight"])
    if "length_m" in d:
        return float(d["length_m"])
    return float(edge_line(G, u, v).length)


def turn_pairs_for(G, edges, roots=(), threshold_deg: float = 45.0):
    """(k1, k2, p) for every two candidate edges meeting at a non-root vertex with deflection theta > threshold.
    theta = 180 deg - the angle between the two edges at the shared vertex (0 = straight through), measured on
    the first segment of each edge's centreline (edge_line), so polyline edges turn where they actually meet."""
    roots = set(roots)
    inc = {}
    for k, (u, v) in enumerate(edges):
        if u in roots or v in roots:
            continue
        inc.setdefault(u, []).append((k, v))
        inc.setdefault(v, []).append((k, u))
    out = []
    for v, lst in inc.items():
        if len(lst) < 2:
            continue
        vec = []
        for k, w in lst:
            c = edge_line(G, v, w).coords
            (vx, vy), (wx, wy) = c[0][:2], c[1][:2]
            dx, dy = wx - vx, wy - vy
            nrm = math.hypot(dx, dy)
            vec.append((k, dx / nrm, dy / nrm) if nrm > 1e-9 else None)
        for i in range(len(vec)):
            for j in range(i + 1, len(vec)):
                if vec[i] is None or vec[j] is None:
                    continue
                cos = max(-1.0, min(1.0, vec[i][1] * vec[j][1] + vec[i][2] * vec[j][2]))
                theta = 180.0 - math.degrees(math.acos(cos))
                p = turn_penalty(theta, threshold_deg)
                if p > 0:
                    out.append((vec[i][0], vec[j][0], p))
    return out


def blocked_rights_of_way(polygons, allowed_area=None, protected_barriers=None):
    """Screen represented corridor polygons against a supplied land envelope and barriers."""
    import shapely

    blocked = np.zeros(len(polygons), dtype=bool)
    if allowed_area is not None:
        blocked |= ~shapely.covers(allowed_area, polygons)
    if protected_barriers is not None:
        blocked |= shapely.intersects(protected_barriers, polygons)
    return blocked


def block_v2_inputs(G, buildings, width: float, *, root="ROAD", civic=None, buffer_mode: str = "centred",
                    edge_overlaps=None, turn_threshold_deg: float = 45.0, min_overlap_m2: float = 1e-4,
                    allowed_area=None, protected_barriers=None):
    """Everything solve_group_steiner's Version 2 needs, from a candidate graph G (tessellation boundaries, or
    Dilraj's medial-axis graph: edge 'geometry' polylines and 'length_m' are used when present, see edge_line /
    edge_length) whose street-front vertices link to `root` by zero-length edges.

    Edge order follows scripts/03_r2_exact_fronts.py: non-root edges first, then the root links.
      edge_overlaps: given (Dilraj's flat-cap module, {k: [(b, alpha)]} over the non-root edges) or computed
                     here: flat-cap right-of-way of `width` m, centred or, with buffer_mode="best", the centred /
                     left / right buffer that touches the fewest buildings (reblock_core's rule).
      alley:         G edge attribute is_existing_alley (False when absent).
      forbidden:     edges whose right-of-way intersects civic or protected barriers, or leaves allowed_area.
      allowed_area and protected_barriers are geometries in the building CRS. When provided, overlaps are
      recomputed on the admissible buffer selected for each edge.
      loss_atoms:    (b, share, edges): faces of the right-of-way arrangement inside each building (exact loss).
    Returns dict(edges, lengths, roots, edge_overlaps, loss_atoms, building_area, alley, forbidden, turn_pairs,
    buffers); pass all but `buffers` (used by realised_displacement) to solve_group_steiner, e.g. via v2_kwargs.
    """
    import shapely

    core = [(u, v) for u, v in G.edges if root not in (u, v)]
    links = [(root, v if u == root else u) for u, v in G.edges(root)] if root in G else []
    edges = core + links
    lengths = [edge_length(G, u, v) for u, v in core] + [0.0] * len(links)
    geoms = buildings.geometry.values
    areas = shapely.area(geoms)
    lines = np.array([edge_line(G, u, v) for u, v in core], dtype=object) if core else np.array([])
    bufs = shapely.buffer(lines, width / 2.0, cap_style="flat") if core else np.array([])
    tree = shapely.STRtree(geoms)
    screened = allowed_area is not None or protected_barriers is not None
    blocked = blocked_rights_of_way(bufs, allowed_area, protected_barriers)
    if core and buffer_mode == "best":
        side_l = shapely.buffer(lines, width, cap_style="flat", single_sided=True)
        side_r = shapely.buffer(shapely.reverse(lines), width, cap_style="flat", single_sided=True)
        options = np.stack((bufs, side_l, side_r))
        counts = np.stack([np.bincount(tree.query(b, predicate="intersects")[0], minlength=len(core))
                           for b in options])
        if screened:
            permitted = ~np.stack([blocked, blocked_rights_of_way(side_l, allowed_area, protected_barriers),
                                   blocked_rights_of_way(side_r, allowed_area, protected_barriers)])
            counts = np.where(permitted, counts, np.inf)
            blocked = ~permitted.any(axis=0)
        bufs = options[counts.argmin(axis=0), np.arange(len(core))]
    elif buffer_mode not in ("centred", "best"):
        raise ValueError(f"buffer_mode must be 'centred' or 'best', not {buffer_mode!r}")

    if edge_overlaps is None or screened:
        ov = [[] for _ in core]
        if core:
            ei, bi = tree.query(bufs, predicate="intersects")
            inter = shapely.area(shapely.intersection(bufs[ei], geoms[bi]))
            for e, b, a in zip(ei, bi, inter):
                if a > min_overlap_m2:
                    ov[e].append((int(b), float(min(1.0, a / max(areas[b], 1e-9)))))
    else:
        ov = [list(edge_overlaps.get(k, [])) for k in range(len(core))]
    atoms = loss_atoms_for(ov, bufs, geoms, areas, min_overlap_m2)
    ov += [[] for _ in links]

    alley = [bool(G[u][v].get("is_existing_alley", False)) for u, v in core] + [False] * len(links)
    forbidden = set(np.flatnonzero(blocked).tolist())
    forbidden.update(i for i, (u, v) in enumerate(core)
                     if G[u][v].get("is_street_connector") and ov[i])
    if civic is not None and core:
        cg = np.asarray(list(civic.geometry) if hasattr(civic, "geometry") else list(civic), dtype=object)
        if len(cg):
            forbidden.update(int(e) for e in shapely.STRtree(cg).query(bufs, predicate="intersects")[0])
    return dict(edges=edges, lengths=lengths, roots=[root], edge_overlaps=ov, loss_atoms=atoms,
                building_area={i: float(a) for i, a in enumerate(areas)}, alley=alley, forbidden=sorted(forbidden),
                turn_pairs=turn_pairs_for(G, edges, roots=[root], threshold_deg=turn_threshold_deg),
                buffers=list(bufs) + [None] * len(links), n_spatially_forbidden=int(blocked.sum()))


def loss_atoms_for(edge_overlaps, bufs, geoms, areas, min_area_m2: float = 1e-4):
    """Cut each building into the faces of the arrangement of the right-of-ways that overlap it. Returns
    [(b, share, [edges covering the face])]; summing the shares of the faces any chosen edge covers gives the exact
    share of the footprint inside the union of the chosen right-of-ways."""
    import shapely

    by_b = {}
    for k, o in enumerate(edge_overlaps):
        for b, _ in o:
            by_b.setdefault(b, []).append(k)
    out = []
    for b, ks in by_b.items():
        pieces = shapely.intersection(np.asarray(bufs, dtype=object)[np.array(ks)], geoms[b])
        if len(ks) == 1:
            faces = [pieces[0]]
        else:
            faces = list(shapely.get_parts(shapely.polygonize([shapely.union_all(shapely.boundary(pieces))])))
        for f in faces:
            fa = f.area
            if fa <= min_area_m2:
                continue
            pt = f.point_on_surface()
            cover = [k for k, pc in zip(ks, pieces) if pc.contains(pt)]
            if cover:
                out.append((int(b), float(fa / max(areas[b], 1e-9)), cover))
    return out


def realised_displacement(chosen, inputs, buildings, tau_demo: float = TAU_DEMO,
                          min_habitable_m2: float = MIN_HABITABLE_M2):
    """Exact loss of a plan: each building intersected with the UNION of the chosen right-of-ways (the MILP's z
    is the largest single-edge overlap, a lower bound). Returns dict(loss={b: share}, destroyed_area_m2,
    n_severe, severe_ids, n_touched)."""
    import shapely

    bufs = [inputs["buffers"][k] for k in chosen if inputs["buffers"][k] is not None]
    if not bufs:
        return dict(loss={}, destroyed_area_m2=0.0, n_severe=0, severe_ids=[], n_touched=0)
    row = shapely.union_all(bufs)
    geoms = buildings.geometry.values
    cand = shapely.STRtree(geoms).query(row, predicate="intersects")
    inter = shapely.area(shapely.intersection(geoms[cand], row))
    area = inputs["building_area"]
    loss = {int(b): float(min(1.0, a / max(area[int(b)], 1e-9))) for b, a in zip(cand, inter) if a > 1e-4}
    severe = sorted(b for b, a in loss.items() if is_severe(a, area[b], tau_demo, min_habitable_m2))
    return dict(loss=loss, destroyed_area_m2=float(sum(area[b] * a for b, a in loss.items())),
                n_severe=len(severe), severe_ids=severe, n_touched=len(loss))


def v2_kwargs(inputs) -> dict:
    """The block_v2_inputs entries that solve_group_steiner takes as keyword arguments."""
    return {k: inputs[k] for k in ("edge_overlaps", "loss_atoms", "building_area", "turn_pairs", "alley",
                                   "forbidden")}
