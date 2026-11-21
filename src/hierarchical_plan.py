"""Two-tier hierarchical reblocking: a vehicular spine (k <= 2) plus pedestrian / utility spurs (k = 1).

    res = solve_hierarchical_reblocking(block_poly, buildings_gdf)

Stage 1 (vehicular spine, default 4 m): the Version 2 MILP (exact_steiner: area-weighted loss, severe demolition,
  turn penalty, alley discount, civic lockout) connects every building deeper than k = 2 to the street, i.e. the
  k <= 2 target of Soman et al. (2020) / Bettencourt & Marchio (Nature 2025): every home is at most one parcel
  away from a drivable road.
Stage 2 (spurs, default 1.5 m): the spine's vertices become roots (it is existing road now); the same MILP at the
  pedestrian width connects every remaining building that still lacks street frontage (k = 1). Turns are free
  by default on foot (spur_beta_turn = 0).

Terminals follow the rest of the pipeline (reblock_core.build_graph): a building is a terminal if its parcel
lies deeper than the target layer, and is served when the network reaches the cell vertex nearest its centroid.
Access is then MEASURED, not assumed: access_depth recomputes every parcel's layer against the block edge plus
the planned roads (frontage = >= min_frontage m of the cell boundary on a road), so 'k_after_spine' and
'share_k1' are geometric outcomes.

Lost floor area and severe demolitions are the exact union of the spine's and the spurs' right-of-ways
(exact_steiner.realised_displacement), not the MILP's model value.
"""
from __future__ import annotations

import time

import numpy as np
import shapely

from exact_steiner import block_v2_inputs, is_severe, solve_group_steiner, v2_kwargs
from reblock_core import ROAD, build_graph, parcel_depth, tessellate


def access_depth(tess, roads, snap_tol: float = 0.05, min_frontage: float = 1.0) -> np.ndarray:
    """Parcel layer of each cell against a road network (lines / the block exterior): 1 = shares >= min_frontage m
    of its boundary with a road, d + 1 = shares >= min_frontage m with a layer-d cell (reblock_core.parcel_depth,
    with the planned roads added to the street)."""
    geoms = tess.geometry.values
    n = len(geoms)
    depth = np.full(n, np.inf)
    valid = np.array([g is not None and not g.is_empty for g in geoms])
    net = shapely.union_all([r for r in roads if r is not None and not r.is_empty])
    if not valid.any() or net.is_empty:
        return depth
    zone = net.buffer(snap_tol)
    front = np.zeros(n)
    front[valid] = shapely.length(shapely.intersection(shapely.boundary(geoms[valid]), zone))
    depth[valid & (front >= min_frontage)] = 1
    idx = np.flatnonzero(valid)
    i, j = shapely.STRtree(geoms[idx]).query(geoms[idx], predicate="intersects")
    i, j = idx[i], idx[j]
    keep = i < j
    i, j = i[keep], j[keep]
    shared = shapely.length(shapely.intersection(shapely.boundary(geoms[i]), shapely.boundary(geoms[j])))
    nbrs = [[] for _ in range(n)]
    for a, b in zip(i[shared >= min_frontage], j[shared >= min_frontage]):
        nbrs[a].append(b); nbrs[b].append(a)
    frontier = list(np.flatnonzero(depth == 1))
    while frontier:
        nxt = []
        for a in frontier:
            for b in nbrs[a]:
                if depth[b] == np.inf:
                    depth[b] = depth[a] + 1; nxt.append(b)
        frontier = nxt
    return depth


def _status(*sols) -> str:
    st = [s["status"] for s in sols]
    if all(x in ("Optimal", "trivial") for x in st):
        return "OPTIMAL"
    if any(x == "Infeasible" for x in st):
        return "INFEASIBLE"
    if all(s["chosen"] or s["status"] in ("Optimal", "trivial") for s in sols):
        return "FEASIBLE"                 # time limit with an incumbent: see the per-stage gaps
    return "FAILED"


def _served(edges, chosen, roots, terminals) -> float:
    """Share of terminals reached from a root by the chosen edges (1.0 when there are none)."""
    import networkx as nx
    if not terminals:
        return 1.0
    H = nx.Graph(); H.add_nodes_from(roots); H.add_edges_from(edges[k] for k in chosen)
    H.add_edges_from((roots[0], q) for q in roots[1:])
    comp = nx.node_connected_component(H, roots[0])
    return float(np.mean([t in comp for t in terminals]))


def solve_hierarchical_reblocking(
    block_poly,
    buildings_gdf,
    corridor_graph=None,
    vehicular_width_m: float = 4.0,
    pedestrian_width_m: float = 1.5,
    lambda_area: float = 5.0,
    lambda_demo: float = 50.0,
    beta_turn: float = 8.0,
    *,
    spur_beta_turn: float = 0.0,
    civic=None,
    buffer_mode: str = "centred",
    time_limit: float = 300.0,
    threads: int = 0,
    compare_flat: bool = False,
    warm_start_flat: bool = True,
) -> dict:
    """Two-stage hierarchical reblocking (module docstring). Buildings in a projected (metre) CRS.

    corridor_graph: candidate road graph with a ROAD node linked to the street-front vertices (default: the
      tessellation-boundary graph of reblock_core.build_graph). Its vertices must include the cell vertices that
      build_graph picks as terminals (true for the tessellation graph; Dilraj's medial-axis graph needs a
      terminal mapping before it can be passed here).
    compare_flat: also solve the single-tier plan (every building to k = 1 at the vehicular width, same weights)
      and report its vehicular length, for the spine-vs-flat comparison.
    warm_start_flat: start the flat solve from the hierarchical plan's edges (spine + spurs built at the vehicular
      width reach every k = 1 terminal, so they are a feasible flat plan). Only helps the flat side; the optimum
      is unchanged.

    Returns dict(spine_edges, spur_edges (indices into 'edges'), edges, spine_lines, spur_lines,
      total_vehicular_length_m, total_pedestrian_length_m, destroyed_area_m2, severe_demolitions,
      building_loss {building index: share lost}, n_terminals_k2, n_terminals_k1, served_k2, served_k1,
      block_k, k_after_spine, k_after_spurs, share_k1, stage1 / stage2 (status, gap, objective, solve_s),
      flat_vehicular_length_m (compare_flat), status: OPTIMAL | FEASIBLE | INFEASIBLE | FAILED).
    """
    bld = buildings_gdf.reset_index(drop=True)
    tess = tessellate(bld, block_poly)
    G1, terms_k1 = build_graph(bld, tess, block_poly, max_k=1)
    _, terms_k2 = build_graph(bld, tess, block_poly, max_k=2)
    G = corridor_graph if corridor_graph is not None else G1
    terms_k1 = [t for t in terms_k1 if t != ROAD and t in G]
    terms_k2 = [t for t in terms_k2 if t != ROAD and t in G]
    depth0 = parcel_depth(tess, block_poly)
    finite = depth0[np.isfinite(depth0)]

    veh = block_v2_inputs(G, bld, vehicular_width_m, civic=civic, buffer_mode=buffer_mode)
    ped = block_v2_inputs(G, bld, pedestrian_width_m, civic=civic, buffer_mode=buffer_mode)
    edges = veh["edges"]
    assert edges == ped["edges"]
    common = dict(time_limit=time_limit, threads=threads, lambda_area=lambda_area, lambda_demo=lambda_demo)

    # Stage 1: vehicular spine to k <= 2
    t0 = time.time()
    s1 = solve_group_steiner(edges, veh["lengths"], veh["roots"], [{t} for t in terms_k2], beta_turn=beta_turn,
                             **v2_kwargs(veh), **common)
    s1["solve_s"] = time.time() - t0
    spine = [k for k in s1["chosen"] if ROAD not in edges[k]]

    # Stage 2: spurs to k = 1, with the spine as existing road
    spine_v = {v for k in spine for v in edges[k]}
    roots2 = [ROAD] + sorted(spine_v, key=str)
    t0 = time.time()
    s2 = solve_group_steiner(edges, ped["lengths"], roots2, [{t} for t in terms_k1], beta_turn=spur_beta_turn,
                             **v2_kwargs(ped), **common)
    s2["solve_s"] = time.time() - t0
    spur = [k for k in s2["chosen"] if ROAD not in edges[k] and k not in set(spine)]

    # Measured outcome: exact union loss of both tiers, and parcel layers against the new network
    bufs = [veh["buffers"][k] for k in spine] + [ped["buffers"][k] for k in spur]
    loss = _union_loss(bufs, bld, veh["building_area"])
    severe = [b for b, a in loss.items() if is_severe(a, veh["building_area"][b])]
    line = lambda k: shapely.LineString(edges[k])
    spine_lines, spur_lines = [line(k) for k in spine], [line(k) for k in spur]
    d_spine = access_depth(tess, [block_poly.exterior] + spine_lines)
    d_all = access_depth(tess, [block_poly.exterior] + spine_lines + spur_lines)
    fin = lambda d: d[np.isfinite(d)]
    out = dict(
        spine_edges=spine, spur_edges=spur, edges=edges, spine_lines=spine_lines, spur_lines=spur_lines,
        total_vehicular_length_m=float(sum(veh["lengths"][k] for k in spine)),
        total_pedestrian_length_m=float(sum(ped["lengths"][k] for k in spur)),
        destroyed_area_m2=float(sum(veh["building_area"][b] * a for b, a in loss.items())),
        severe_demolitions=len(severe), severe_ids=sorted(severe), building_loss=loss,
        n_buildings=len(bld), n_terminals_k2=len(terms_k2), n_terminals_k1=len(terms_k1),
        served_k2=_served(edges, s1["chosen"], veh["roots"], terms_k2),
        served_k1=_served(edges, s1["chosen"] + s2["chosen"], [ROAD], terms_k1),   # s1 keeps its ROAD links
        block_k=int(finite.max()) if finite.size else 0,
        k_after_spine=int(fin(d_spine).max()) if fin(d_spine).size else 0,
        k_after_spurs=int(fin(d_all).max()) if fin(d_all).size else 0,
        share_k1=float(np.mean(d_all == 1)) if len(d_all) else 1.0,
        share_k2_after_spine=float(np.mean(d_spine <= 2)) if len(d_spine) else 1.0,
        stage1={k: s1[k] for k in ("status", "gap", "objective", "solve_s", "n_binaries", "n_detached")},
        stage2={k: s2[k] for k in ("status", "gap", "objective", "solve_s", "n_binaries", "n_detached")},
        widths_m=(vehicular_width_m, pedestrian_width_m),
        stage1_chosen=list(s1["chosen"]), stage2_chosen=list(s2["chosen"]), roots2=roots2,
        terminals_k1=terms_k1, terminals_k2=terms_k2,
        status=_status(s1, s2),
    )
    if compare_flat:
        t0 = time.time()
        start = sorted(set(s1["chosen"]) | set(s2["chosen"])) if warm_start_flat else None
        sf = solve_group_steiner(edges, veh["lengths"], veh["roots"], [{t} for t in terms_k1],
                                 beta_turn=beta_turn, start=start, **v2_kwargs(veh), **common)
        flat = [k for k in sf["chosen"] if ROAD not in edges[k]]
        floss = _union_loss([veh["buffers"][k] for k in flat], bld, veh["building_area"])
        out.update(flat_status=sf["status"], flat_gap=sf["gap"], flat_vehicular_length_m=float(sum(veh["lengths"][k] for k in flat)),
                   flat_destroyed_area_m2=float(sum(veh["building_area"][b] * a for b, a in floss.items())),
                   flat_severe_demolitions=sum(is_severe(a, veh["building_area"][b]) for b, a in floss.items()),
                   flat_objective=sf["objective"], flat_n_detached=sf["n_detached"],
                   flat_solve_s=time.time() - t0)
    return out


def _union_loss(bufs, bld, area) -> dict:
    bufs = [b for b in bufs if b is not None]
    if not bufs:
        return {}
    row = shapely.union_all(bufs)
    geoms = bld.geometry.values
    cand = shapely.STRtree(geoms).query(row, predicate="intersects")
    inter = shapely.area(shapely.intersection(geoms[cand], row))
    return {int(b): float(min(1.0, a / max(area[int(b)], 1e-9))) for b, a in zip(cand, inter) if a > 1e-4}
