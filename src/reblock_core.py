"""Displacement-aware reblocking: core pipeline (starter version).

Pipeline for one block:
    buildings + block polygon
      -> morphological tessellation (one cell per building)
      -> planar graph of cell boundaries; block edge contracted into a ROAD node
      -> one terminal per building WITHOUT street frontage (nearest vertex of its cell);
         buildings whose cell already touches the block edge (k = 1) need no new road
      -> per-edge displacement: buildings hit by a road of width w along the edge
      -> Steiner tree on cost = length + lam * displacement, for a sweep of lam
      -> report (new road length, distinct buildings hit) per lam = tradeoff front

Known simplifications (state them in the paper):
  * One terminal per building. "Every parcel touches a road" is formally a group
    Steiner problem; this reduction follows prclz / Soman et al. 2020.
  * Distinct-building objective (length + lam * buildings hit, each building once) is
    handled heuristically: edge-additive Steiner, then re-planning with already-hit
    buildings made free, and pooling candidates across lambda (see plan_distinct).
    penalty="additive" keeps the plain double-counting version for comparison.
  * networkx Mehlhorn Steiner is a (2 - 2/l)-approximation, not exact.
  * The buffer is centred on the edge. Test offset buffers as a sensitivity.

Original code; algorithmic ideas follow Brelsford et al. (2018, 2019) and the
prclz library (Mansueto Institute, GPL-3). No prclz code is copied.
"""
from __future__ import annotations

import numpy as np
import geopandas as gpd
import networkx as nx
import shapely
from shapely import affinity
from shapely.geometry import box
from networkx.algorithms.approximation import steiner_tree as _nx_steiner_tree
import momepy

ROAD = "ROAD"


def steiner_tree(G: nx.Graph, terminals, weight="cost"):
    """networkx Steiner tree restricted to the components that hold a terminal.

    networkx raises KeyError on a component with no terminal (Freetown block 1300 at k <= 2). Such a component can
    never be part of a tree, so dropping it changes no result for a graph that already worked."""
    keep = set()
    for t in terminals:
        if t in G and t not in keep:
            keep |= nx.node_connected_component(G, t)
    return _nx_steiner_tree(G.subgraph(keep), terminals, weight=weight)
_KEY_DECIMALS = 2  # snap vertices to 1 cm in a metric CRS


def synth_block(n: int, seed: int = 0, pitch: float = 12.0, crs: int = 32637):
    """Synthetic dense block of n rotated rectangular structures (metres)."""
    rng = np.random.default_rng(seed)
    g = int(np.ceil(np.sqrt(n)))
    cells = [(i, j) for i in range(g) for j in range(g)]
    rng.shuffle(cells)
    polys = []
    for i, j in cells[:n]:
        cx = (i + 0.5) * pitch + rng.uniform(-1, 1)
        cy = (j + 0.5) * pitch + rng.uniform(-1, 1)
        w, h = rng.uniform(3, 7, 2)
        polys.append(affinity.rotate(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), rng.uniform(0, 30)))
    side = g * pitch
    return gpd.GeoDataFrame(geometry=polys, crs=crs), box(0, 0, side, side)


import warnings


def tessellate(buildings: gpd.GeoDataFrame, block) -> gpd.GeoDataFrame:
    """One cell per building, clipped to the block. Requires a projected (metre) CRS."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*Geometry simplification failed.*")
        try:
            tess = momepy.morphological_tessellation(buildings, clip=block)
        except TypeError:
            # momepy >= 0.10 runs shapely.coverage_simplify on the cells; some layouts (e.g. axis-aligned
            # rectangles on an exact grid) yield a cell type it rejects. Simplification only drops vertices,
            # so retry without it.
            tess = momepy.morphological_tessellation(buildings, clip=block, simplify=False)
    tess = tess.reindex(buildings.index)
    # Clipping can leave a cell as a GeometryCollection (polygon + stray line); keep its polygonal part.
    bad = tess.geom_type == "GeometryCollection"
    if bad.any():
        tess.loc[bad, "geometry"] = [shapely.union_all([p for p in shapely.get_parts(g)
                                                       if p.geom_type in ("Polygon", "MultiPolygon")])
                                     for g in tess.geometry[bad]]
    return tess


def _key(c):
    return (round(c[0], _KEY_DECIMALS), round(c[1], _KEY_DECIMALS))


def _rings(geom):
    parts = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    for p in parts:
        yield list(p.exterior.coords)


def parcel_depth(tess: gpd.GeoDataFrame, block, snap_tol: float = 0.05, min_frontage: float = 1.0) -> np.ndarray:
    """Block-complexity layer of each cell: 1 = shares >= min_frontage m with the block edge (street
    frontage), d+1 = shares >= min_frontage m with a layer-d cell. The block's k is the maximum.
    (Layer peeling on the parcel dual graph, the k-complexity idea of Brelsford et al. 2018; prclz.)"""
    geoms = tess.geometry.values
    n = len(geoms)
    depth = np.full(n, np.inf)
    valid = np.array([g is not None and not g.is_empty for g in geoms])
    if not valid.any():
        return depth
    zone = block.exterior.buffer(snap_tol)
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


def build_graph(buildings: gpd.GeoDataFrame, tess: gpd.GeoDataFrame, block, snap_tol: float = 0.05,
                skip_accessible: bool = True, min_frontage: float = 1.0, max_k: int = 1):
    """Graph of tessellation boundaries. Vertices on the block edge connect to ROAD at zero cost.

    Terminals are buildings whose cell lies deeper than `max_k` layers from the street (parcel_depth):
    max_k = 1 -> every building gets frontage; max_k = 2 -> Soman et al. (2020)'s k <= 2 target, where
    buildings one parcel behind a street-front parcel are left as they are.
    With skip_accessible=False every building is a terminal (the old behaviour).
    """
    depth = parcel_depth(tess, block, snap_tol, min_frontage) if skip_accessible else None
    G = nx.Graph()
    for geom in tess.geometry:
        if geom is None or geom.is_empty:
            continue
        for ring in _rings(geom):
            for a, b in zip(ring, ring[1:]):
                ka, kb = _key(a), _key(b)
                if ka != kb:
                    G.add_edge(ka, kb, weight=float(np.hypot(a[0] - b[0], a[1] - b[1])))
    boundary = block.exterior
    for v in list(G.nodes):
        if boundary.distance(shapely.Point(v)) < snap_tol:
            G.add_edge(ROAD, v, weight=0.0)
    terminals = {ROAD}
    for i, (bgeom, tgeom) in enumerate(zip(buildings.geometry, tess.geometry)):
        if tgeom is None or tgeom.is_empty:
            continue
        if skip_accessible and depth[i] <= max_k:   # already within the access target: no new road
            continue
        c = bgeom.centroid
        verts = [_key(q) for ring in _rings(tgeom) for q in ring]
        best = min(verts, key=lambda k: (k[0] - c.x) ** 2 + (k[1] - c.y) ** 2)
        if best in G:
            terminals.add(best)
    return G, sorted(terminals, key=str)


def cut_off_terminals(G: nx.Graph, terminals) -> list:
    """Terminals (ROAD excluded) with no path to ROAD in G. A plan cannot reach them; callers report, never patch."""
    if ROAD not in G:
        return [t for t in terminals if t != ROAD]
    reach = nx.node_connected_component(G, ROAD)
    return [t for t in terminals if t != ROAD and t not in reach]


def add_connectors(G: nx.Graph, terminals) -> list:
    """Link every street-cut-off component that holds a terminal to the street component by one straight edge
    between their nearest vertices (weight = its length). Returns [(u, v, length_m)]. METHOD CHANGE, opt-in only
    (tradeoff_front connect_cut_off=True): the edge is a candidate road like any other, so its length and the
    buildings it crosses are paid for in the plan. Nothing is linked when G has no ROAD node."""
    from scipy.spatial import cKDTree
    if ROAD not in G:
        return []
    reach = nx.node_connected_component(G, ROAD)
    street = [n for n in reach if n != ROAD]
    if not street:
        return []
    tree = cKDTree(np.array(street, dtype=float))
    added, seen = [], set()
    for t in cut_off_terminals(G, terminals):
        if t in seen:
            continue
        comp = nx.node_connected_component(G, t)
        seen |= comp
        pts = list(comp)
        d, j = tree.query(np.array(pts, dtype=float))
        i = int(np.argmin(d))
        u, v = pts[i], street[int(j[i])]
        G.add_edge(u, v, weight=float(d[i]))
        added.append((u, v, float(d[i])))
    return added


def edge_displacement(G: nx.Graph, buildings: gpd.GeoDataFrame, width: float, min_share: float = 0.0,
                      with_share: bool = False, buffer_mode: str = "best"):
    """Attach 'disp' (buildings hit by a road of `width` metres) to every non-ROAD edge.

    Hit = the edge's right-of-way intersects the footprint (min_share = 0) or covers at least
    `min_share` of its area. with_share=True also returns each pair's covered share.
    buffer_mode="best" (Intelligent Offset Buffers): evaluates centred, left and right buffers for each
    candidate edge and picks the one touching the fewest buildings; ties keep the centred road, so a road
    is shifted only when that strictly helps. buffer_mode="centred": the right-of-way is centred on the
    parcel boundary (the conventional model; the sensitivity baseline).

    Returns (edges, edge_idx, bldg_idx): the spatial-join pairs, reused by `evaluate`
    to count DISTINCT buildings for a chosen tree.
    """
    edges = [(u, v) for u, v in G.edges if ROAD not in (u, v)]
    if not edges:
        if with_share:
            return ([], np.zeros(0, dtype=int), np.zeros(0, dtype=int), np.zeros(0))
        return ([], np.zeros(0, dtype=int), np.zeros(0, dtype=int))
    lines = shapely.linestrings([[u, v] for u, v in edges])
    
    buf_c = shapely.buffer(lines, width / 2.0, cap_style="flat")
    buf_l = shapely.buffer(lines, width, cap_style="flat", single_sided=True)
    lines_rev = shapely.linestrings([[v, u] for u, v in edges])
    buf_r = shapely.buffer(lines_rev, width, cap_style="flat", single_sided=True)
    
    geoms = buildings.geometry.values
    tree = shapely.STRtree(geoms)
    
    idx_c, bld_c = tree.query(buf_c, predicate="intersects")
    idx_l, bld_l = tree.query(buf_l, predicate="intersects")
    idx_r, bld_r = tree.query(buf_r, predicate="intersects")
    
    count_c = np.bincount(idx_c, minlength=len(edges))
    count_l = np.bincount(idx_l, minlength=len(edges))
    count_r = np.bincount(idx_r, minlength=len(edges))
    
    best_counts = np.minimum(count_c, np.minimum(count_l, count_r))

    # Construct the chosen buffer for each edge: centred unless an offset is strictly better
    if buffer_mode not in ("best", "centred"):
        raise ValueError(f"buffer_mode must be 'best' or 'centred', not {buffer_mode!r}")
    best_bufs = buf_c.copy()
    if buffer_mode == "best":
        for i in range(len(edges)):
            if best_counts[i] < count_c[i]:
                best_bufs[i] = buf_l[i] if count_l[i] == best_counts[i] else buf_r[i]

    edge_idx, bldg_idx = tree.query(best_bufs, predicate="intersects")
    share = (shapely.area(shapely.intersection(best_bufs[edge_idx], geoms[bldg_idx]))
             / np.maximum(shapely.area(geoms[bldg_idx]), 1e-9)) if len(edge_idx) else np.zeros(0)
             
    if min_share > 0:  # a building counts as hit only if the right-of-way covers >= min_share of it
        keep = share >= min_share
        edge_idx, bldg_idx, share = edge_idx[keep], bldg_idx[keep], share[keep]
        
    _set_disp(G, edges, edge_idx)
    return (edges, edge_idx, bldg_idx, share) if with_share else (edges, edge_idx, bldg_idx)


def _set_disp(G: nx.Graph, edges, edge_idx):
    counts = np.bincount(edge_idx, minlength=len(edges)) if len(edge_idx) else np.zeros(len(edges))
    for (u, v), d in zip(edges, counts):
        G[u][v]["disp"] = float(d)
    for u, v in G.edges(ROAD):
        G[u][v]["disp"] = 0.0


def plan(G: nx.Graph, terminals, lam: float):
    """Steiner tree on cost = length + lam * displacement."""
    for _, _, d in G.edges(data=True):
        d["cost"] = d["weight"] + lam * d.get("disp", 0.0)
    return steiner_tree(G, terminals, weight="cost")


def evaluate(T: nx.Graph, edges, edge_idx, bldg_idx):
    """New road length (m) and number of DISTINCT buildings inside the right-of-way."""
    length = T.size(weight="weight")
    chosen = np.array([T.has_edge(u, v) for u, v in edges])
    hit = np.unique(bldg_idx[chosen[edge_idx]]) if len(edge_idx) else np.array([], dtype=int)
    return float(length), int(hit.size)


def plan_distinct(G: nx.Graph, terminals, lam: float, edges, edge_idx, bldg_idx, iters: int = 2):
    """Candidate trees for the DISTINCT-building objective  length + lam * |buildings hit|.

    Starts from the edge-additive tree, then re-plans with buildings the current tree already hits
    made free for other edges (a building is displaced at most once), up to `iters` times.
    Returns [(length, n_hit, chosen_mask, connected)]; the caller picks by the true objective.
    """
    lengths = np.array([G[u][v]["weight"] for u, v in edges])
    disp = np.bincount(edge_idx, minlength=len(edges)).astype(float)
    for u, v in G.edges(ROAD):
        G[u][v]["cost"] = 0.0
    cands = []
    for _ in range(iters + 1):
        for (u, v), d, w in zip(edges, disp, lengths):
            G[u][v]["cost"] = w + lam * d
        T = steiner_tree(G, terminals, weight="cost")
        mask = np.array([T.has_edge(u, v) for u, v in edges], dtype=bool)
        hit = np.unique(bldg_idx[mask[edge_idx]]) if len(edge_idx) else np.array([], dtype=int)
        cands.append((float(lengths[mask].sum()), int(hit.size), mask, all(t in T for t in terminals)))
        new_disp = np.bincount(edge_idx[~np.isin(bldg_idx, hit)], minlength=len(edges)).astype(float)
        if np.array_equal(new_disp, disp):
            break
        disp = new_disp
    return cands


def edge_clearance(edges, buildings: gpd.GeoDataFrame) -> np.ndarray:
    """Distance (m) from each candidate edge to the nearest building footprint."""
    if not edges or len(buildings) == 0:
        return np.full(len(edges), np.inf)
    lines = shapely.linestrings([[u, v] for u, v in edges])
    _, dist = shapely.STRtree(buildings.geometry.values).query_nearest(lines, return_distance=True,
                                                                         all_matches=False)
    return np.asarray(dist)


def tradeoff_front(buildings, block, width: float = 4.0, lams=None, skip_accessible: bool = True,
                   penalty: str = "distinct", reach_m: float = 45.0, min_passable_width: float = 4.0,
                   min_clearance: float = 0.5, hit_share: float = 0.0, max_k: int = 1,
                   return_geoms: bool = False, buffer_mode: str = "best", skip_cut_off: bool = False,
                   connect_cut_off: bool = False):
    """Full pipeline for one block. Returns a list of dicts, one per lambda.

    penalty="distinct" (default): candidate trees from every lambda (plan_distinct) are pooled and,
    for each lambda, the one minimising length + lam * distinct buildings hit is reported. Picking
    from one fixed pool makes buildings_hit non-increasing in lambda.
    penalty="additive": the plain edge-additive Steiner tree per lambda (double counts; for comparison).
    penalty="clearance": prclz-style baseline, cost = length / max(clearance, min_clearance), where
    clearance is the edge's distance to the nearest building; one plan, reported with lam = NaN.
    max_k: access target (1 = every building gets street frontage; 2 = Soman et al.'s k <= 2).
    hit_share: definition of "hit" used by the optimiser (0 = any overlap; 0.1 = right-of-way covers >= 10%
    of the footprint). Every row also reports the plan under all three definitions (hit_any/10pct/50pct).
    n_cut_off: terminals with no path to ROAD. skip_cut_off=True returns one unsolved row (lam = NaN) instead of
    planning when any exist (R3 Freetown); the default keeps the earlier behaviour (Bengaluru CSVs).
    connect_cut_off=True (method change, opt-in) first links each cut-off component to the street with one straight
    candidate edge (add_connectors); rows then carry n_connectors and connector_m. It wins over skip_cut_off.
    """
    if lams is None:
        lams = np.r_[0.0, np.logspace(-1, 2, 10)]  # log-spaced: results saturate at high lambda
    tess = tessellate(buildings, block)
    G, terms = build_graph(buildings, tess, block, skip_accessible=skip_accessible, max_k=max_k)
    connectors = add_connectors(G, terms) if connect_cut_off else []
    depth = parcel_depth(tess, block)
    finite = depth[np.isfinite(depth)]
    block_k = int(finite.max()) if finite.size else 0
    edges, ei_all, bi_all, share = edge_displacement(G, buildings, width, with_share=True, buffer_mode=buffer_mode)
    sel = share >= hit_share if hit_share > 0 else np.ones(len(share), dtype=bool)
    ei, bi = ei_all[sel], bi_all[sel]
    _set_disp(G, edges, ei)                       # optimiser sees the chosen hit definition
    n_term = len(terms) - 1  # minus ROAD
    n_cut_off = len(cut_off_terminals(G, terms))
    if n_cut_off and skip_cut_off and not connect_cut_off:   # unresolved: report it, solve nothing, patch nothing
        return [dict(lam=float("nan"), n_buildings=len(buildings), n_inaccessible=n_term, width_m=width,
                     max_k=max_k, block_k=block_k, penalty=penalty, buffer_mode=buffer_mode,
                     all_terminals_connected=False, n_cut_off=n_cut_off)]
    if penalty == "clearance":                    # one plan, lambda does not apply
        lams = [float("nan")]
        clear = edge_clearance(edges, buildings)
        for (u, v), c in zip(edges, clear):
            G[u][v]["cost"] = G[u][v]["weight"] / max(c, min_clearance)
        for u, v in G.edges(ROAD):
            G[u][v]["cost"] = 0.0
    pool = {}
    if n_term and penalty == "distinct":
        for lam in lams:
            for c in plan_distinct(G, terms, float(lam), edges, ei, bi):
                pool[c[2].tobytes()] = c
    edge_lines = shapely.linestrings([[u, v] for u, v in edges]) if edges else np.array([])
    # Existing streets are assumed emergency-passable (OSM rarely tags width); planned roads count
    # only if their width meets the standard.
    reach_before = emergency_reach_share(buildings, [block.exterior], reach_m)
    rows = []
    for lam in lams:
        mask = np.zeros(len(edges), dtype=bool)
        if n_term == 0:  # every building already has street frontage: no new road needed
            length, hit, connected = 0.0, 0, True
        elif penalty == "distinct":
            length, hit, mask, connected = min(pool.values(), key=lambda c: (c[0] + lam * c[1], c[1]))
        else:
            T = (steiner_tree(G, terms, weight="cost") if penalty == "clearance"
                 else plan(G, terms, float(lam)))
            length, hit = evaluate(T, edges, ei, bi)
            mask = np.array([T.has_edge(u, v) for u, v in edges], dtype=bool)
            connected = all(t in T for t in terms)
        roads = [block.exterior] + (list(edge_lines[mask]) if width >= min_passable_width else [])
        chosen_edges = [edges[i] for i, m in enumerate(mask) if m]
        on = mask[ei_all] if len(ei_all) else np.zeros(0, dtype=bool)
        n_hit = lambda t: int(np.unique(bi_all[on & (share >= t)]).size) if t > 0 else int(np.unique(bi_all[on]).size)
        rows.append(dict(lam=float(lam), length_m=round(length, 1), buildings_hit=hit,
                         n_buildings=len(buildings), n_inaccessible=n_term, width_m=width,
                         max_k=max_k, block_k=block_k, n_k1=int((depth == 1).sum()),
                         hit_any=n_hit(0), hit_10pct=n_hit(0.10), hit_50pct=n_hit(0.50), hit_share=hit_share,
                         share_reach_before=round(reach_before, 4),
                         share_reach=round(emergency_reach_share(buildings, roads, reach_m), 4),
                         share_network_reach=round(network_reach_share(G, terms, chosen_edges, reach_m), 4),
                         penalty=penalty, buffer_mode=buffer_mode, all_terminals_connected=connected,
                         n_cut_off=n_cut_off, n_connectors=len(connectors),
                         connector_m=round(sum(c[2] for c in connectors), 1)))
        if return_geoms:  # planned road lines and the buildings they hit (any overlap), for maps
            rows[-1]["roads"] = list(edge_lines[mask]) if len(edges) else []
            rows[-1]["hit_ids"] = sorted({int(b) for b in bi_all[on]})
            rows[-1]["hit50_ids"] = sorted({int(b) for b in bi_all[on & (share >= 0.5)]})
    return rows


def emergency_reach_share(buildings: gpd.GeoDataFrame, roads, reach_m: float = 45.0) -> float:
    """Share of buildings whose ENTIRE footprint lies within `reach_m` of an emergency-passable road.

    Follows IFC 503.1.1 ("all portions of the exterior walls" within 150 ft = 45.7 m; we use 45 m):
    the farthest footprint vertex must be within reach. Straight-line distance, so it is an upper
    bound on hose-path reach (a network-distance version is a sensitivity case).
    """
    if len(buildings) == 0:
        return 1.0
    net = shapely.unary_union([r for r in roads if r is not None and not r.is_empty])
    if net.is_empty:
        return 0.0
    polygons, part_owner = shapely.get_parts(buildings.geometry.values, return_index=True)
    coords, part = shapely.get_coordinates(shapely.get_exterior_ring(polygons), return_index=True)
    d = shapely.distance(shapely.points(coords), net)
    farthest = np.zeros(len(buildings))
    np.maximum.at(farthest, part_owner[part], d)
    return float((farthest <= reach_m).mean())


def network_reach_share(G: nx.Graph, terminals, chosen_edges, reach_m: float = 45.0) -> float:
    """Share of terminal buildings within walking distance of the road network on the cell graph."""
    if len(terminals) <= 1:
        return 1.0
    H = G.copy()
    for u, v in chosen_edges:
        if H.has_edge(u, v):
            H[u][v]["weight"] = 0.0
    for u, v in H.edges(ROAD):
        H[u][v]["weight"] = 0.0
        
    try:
        lengths = nx.single_source_dijkstra_path_length(H, ROAD, weight="weight")
    except nx.NodeNotFound:
        return 0.0
        
    n_reached = 0
    for t in terminals:
        if t == ROAD:
            continue
        if lengths.get(t, float("inf")) <= reach_m:
            n_reached += 1
            
    return float(n_reached / (len(terminals) - 1))
