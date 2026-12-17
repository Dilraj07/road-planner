"""R1 benchmark on the four Tsinghua windows: DRL vs exact Steiner variants, one evaluator.

    python scripts/03_r1_windows.py [--widths 3 4 6] [--repo road-planning-for-slums]

For each window (.mg graph shipped with Zheng et al. 2023, plus its .shp in metres):
  * fits the .mg -> metres map (similarity transform by matching graph vertices to shapefile vertices;
    india is Web Mercator, scaled by cos(latitude) to true metres)
  * solves EXACT group Steiner trees (src/exact_steiner.py): every landlocked place must get a vertex on
    a road connected to the existing road (the DRL environment's own connection rule)
      - steiner_length:   minimum new road length
      - steiner_min_hit:  fewest structures inside the w-metre right-of-way, then minimum length
  * scores every plan with the Tsinghua MyGraph code itself (NR, AD, SC exactly as the paper defines
    them) plus our metrics: structures in the right-of-way and the 45 m emergency-reach share
  * adds the DRL rerun's plan (results/drl/<window>_<cfg>_seed*/plans/*ckpt-best/plan_edges.csv) when
    present, and the paper's reported DRL-GNN numbers.
Structures = the window's place polygons for CapeTown1/2 and india (each place ~ one structure);
Epworth places are plots, so structure metrics are left empty there.
Writes results/r1/r1_windows.csv (metrics only; window geometry is not re-hosted, CLAUDE.md rule 5).
"""
import argparse
import csv
import glob
import math
import os
import pathlib
import pickle
import sys
import time
import types
import warnings

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from exact_steiner import solve_group_steiner  # noqa: E402
from reblock_core import emergency_reach_share  # noqa: E402

WINDOWS = {  # mg name -> (shapefile, has structures, metres-per-CRS-unit)
    "Epworth_Demo": ("Epworth", False, 1.0),
    "CapeTown1": ("CapeTown1", True, 1.0),
    "CapeTown2": ("CapeTown2", True, 1.0),
    "india": ("india", True, math.cos(math.radians(19.049))),  # EPSG:3857 -> true metres (docs/DATA.md)
}
# Zheng et al. 2023, overall results table, DRL-GNN row (NR, AD, SC) per window.
PAPER_DRL = {"Epworth_Demo": (9, 0.50, 4.60), "CapeTown1": (13, 0.93, 8.24),
             "CapeTown2": (31, 1.51, 15.62), "india": (29, 1.51, 22.82)}


def import_tsinghua(repo):
    os.chdir(repo)
    sys.path.insert(0, repo)
    for name, path in [("road_planning", "road_planning"), ("road_planning.envs", "road_planning/envs")]:
        m = types.ModuleType(name); m.__path__ = [os.path.join(repo, path)]; sys.modules[name] = m
    import road_planning.envs.my_graph as mgmod
    sys.modules["my_graph"] = mgmod


def load_mg(slum):
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):          # their init prints node/edge counts
        mg = pickle.loads(open(f"data/{slum}.mg", "rb").read())
        mg.define_roads(); mg.define_interior_parcels(); mg.td_dict_init(); mg.feature_init()
    return mg


def read_shp(name):
    import shapefile
    from shapely.geometry import shape
    return [shape(s.__geo_interface__) for s in shapefile.Reader(shp=open(f"pretreatment/data/{name}.shp", "rb")).shapes()]


def fit_transform(mg, polys, iters=8):
    """Uniform scale s and offset t with shp ~ s * mg + t, from nearest-vertex matches. Returns (s, t, rms)."""
    P = np.array([[n.x, n.y] for n in mg.G.nodes()])
    V = np.unique(np.round(np.array([c for g in polys for c in g.exterior.coords]), 3), axis=0)
    s = np.mean([np.ptp(V[:, i]) / np.ptp(P[:, i]) for i in (0, 1)])
    t = V.min(0) - s * P.min(0)
    tree = cKDTree(V)
    for _ in range(iters):
        d, j = tree.query(s * P + t)
        keep = d <= np.quantile(d, 0.8)                        # robust to vertices with no counterpart
        A, B = P[keep], V[j[keep]]
        Am, Bm = A.mean(0), B.mean(0)
        s = float(((A - Am) * (B - Bm)).sum() / ((A - Am) ** 2).sum())
        t = Bm - s * Am
    d, _ = tree.query(s * P + t)
    return s, t, float(np.sqrt(np.mean(d[d <= np.quantile(d, 0.8)] ** 2)))


def evaluate(slum, chosen_xy, order_known):
    """Build the plan in a fresh MyGraph and read the paper's metrics. chosen_xy: list of ((x0,y0),(x1,y1))."""
    mg = load_mg(slum)
    by_xy = {}
    for e in mg.myedges():
        a, b = e.nodes
        by_xy[frozenset([(round(a.x, 6), round(a.y, 6)), (round(b.x, 6), round(b.y, 6))])] = e
    edges = [by_xy[frozenset([(round(p[0], 6), round(p[1], 6)), (round(q[0], 6), round(q[1], 6))])] for p, q in chosen_xy]
    if not order_known:                                        # Steiner tree: build outward from the road
        built, todo = set(mg.road_nodes), list(edges)
        edges = []
        while todo:
            nxt = next((e for e in todo if built & set(e.nodes)), todo[0])
            todo.remove(nxt); edges.append(nxt); built |= set(nxt.nodes)
    for e in edges:
        mg.add_road_segment(e)
    nr = mg.full_connected_road_num if mg.full_connected_road_num else len(edges)
    order = [((e.nodes[0].x, e.nodes[0].y), (e.nodes[1].x, e.nodes[1].y)) for e in edges]
    return dict(NR=nr, AD=float(mg.face2face_avg()), SC=float(mg.total_cost()),
                places_left=len(mg.interior_parcels), n_built=len(edges)), order


def structure_hits(seg_xy_m, structures, width, tree, min_overlap=0.1):
    """Ids of structures whose overlap with the w-metre right-of-way of a segment is >= min_overlap m².
    (An area floor, not bare intersection: places share boundaries, so a road's flat end would
    otherwise 'hit' every structure meeting at its endpoints.)"""
    buf = shapely.buffer(shapely.linestrings([list(p) for p in seg_xy_m]), width / 2, cap_style="flat")
    seg_i, str_i = tree.query(buf, predicate="intersects")          # (segment, structure) pairs
    return sorted({int(j) for i, j in zip(seg_i, str_i)
                   if shapely.intersection(buf[i], structures[j]).area >= min_overlap})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(ROOT / "road-planning-for-slums"))
    ap.add_argument("--widths", type=float, nargs="+", default=[3.0, 4.0, 6.0])
    ap.add_argument("--out", default=str(ROOT / "results" / "r1" / "r1_windows.csv"))
    ap.add_argument("--time-limit", type=float, default=600.0, help="seconds per MILP; gap is reported")
    ap.add_argument("--windows", nargs="+", default=list(WINDOWS), choices=list(WINDOWS))
    ap.add_argument("--methods", nargs="+", default=["length", "clearance", "min_hit", "drl", "paper"],
                    choices=["length", "clearance", "min_hit", "drl", "paper"])
    ap.add_argument("--threads", type=int, default=0, help="HiGHS threads (0 = HiGHS default)")
    ap.add_argument("--min-hit-formulation", choices=["directed", "undirected"], default="directed",
                    help="fewest-structures solves; 'undirected' reproduces the 6 Oct Kaggle run (shortest and "
                         "clearance always use the bidirected form)")
    a = ap.parse_args()
    a.out = str(pathlib.Path(a.out).resolve())         # import_tsinghua() chdirs into the Tsinghua clone
    import_tsinghua(a.repo)
    rows = []
    for slum in a.windows:
        shp, has_struct, merc = WINDOWS[slum]
        mg = load_mg(slum)
        polys = read_shp(shp)
        s, t, rms = fit_transform(mg, polys)
        to_m = lambda x, y: ((s * x + t[0]) * merc, (s * y + t[1]) * merc)
        scale_m = s * merc
        structures = [shapely.affinity.scale(p, merc, merc, origin=(0, 0)) for p in polys] if has_struct else None
        stree = shapely.STRtree(structures) if has_struct else None
        roots = set(mg.road_nodes)
        cand = [e for e in mg.myedges() if not e.road]
        xy = [((e.nodes[0].x, e.nodes[0].y), (e.nodes[1].x, e.nodes[1].y)) for e in cand]
        lengths_m = [mg.G[e.nodes[0]][e.nodes[1]]["weight"] * scale_m for e in cand]
        groups = [set(f.nodes) for f in mg.interior_parcels]
        existing_road = shapely.MultiLineString([[to_m(e.nodes[0].x, e.nodes[0].y), to_m(e.nodes[1].x, e.nodes[1].y)]
                                                 for e in mg.road_edges])
        print(f"{slum}: {len(cand)} candidate edges, {len(groups)} landlocked places, "
              f"{scale_m:.2f} m/unit (fit rms {rms * merc:.2f} m)")

        def score(method, chosen_xy, order_known, width, extra):
            ev, order = evaluate(slum, chosen_xy, order_known)
            seg_m = [(to_m(*p), to_m(*q)) for p, q in chosen_xy]
            conn_m = sum(math.dist(to_m(*p), to_m(*q)) for p, q in order[:ev["NR"]])
            row = dict(window=slum, method=method, width_m=width, **ev,
                       length_m=round(sum(math.dist(p, q) for p, q in seg_m), 1),
                       length_to_full_connection_m=round(conn_m, 1),
                       AD_m=round(ev["AD"] * scale_m, 2), scale_m_per_unit=round(scale_m, 3),
                       fit_rms_m=round(rms * merc, 2), **extra)
            if has_struct:
                hit = set(structure_hits(seg_m, structures, width, stree)) if seg_m else set()
                lines = list(shapely.linestrings([list(p) for p in seg_m])) if width >= 4.0 else []
                g = __import__("geopandas").GeoDataFrame(geometry=list(structures))
                row.update(structures_hit=len(hit), n_structures=len(structures),
                           share_reach_45m=round(emergency_reach_share(g, [existing_road] + lines, 45.0), 3))
            rows.append(row)
            print(f"   {method:16s} w={width:>3}: NR {row['NR']:>3}  AD {row['AD']:.3f}  SC {row['SC']:.2f}  "
                  f"{row['length_m']:7.1f} m (conn {conn_m:6.1f} m)  hit {row.get('structures_hit', '-')}"
                  f"/{row.get('n_structures', '-')}  reach {row.get('share_reach_45m', '-')}  {extra.get('status', '')}")

        solve = lambda L, **kw: solve_group_steiner([e.nodes for e in cand], L, roots, groups,
                                                    time_limit=a.time_limit, threads=a.threads, **kw)
        min_hit_directed = a.min_hit_formulation == "directed"
        if {"length", "clearance"} & set(a.methods):            # length-only optimum does not depend on width
            t0 = time.time()
            sol_len = solve(lengths_m)
            len_extra = dict(status=sol_len["status"], gap=round(sol_len["gap"], 4), solve_s=round(time.time() - t0, 1))
        if "clearance" in a.methods and has_struct:             # prclz-style: cost = length / max(clearance, 0.5 m)
            seg_lines = shapely.linestrings([[to_m(*p), to_m(*q)] for p, q in xy])
            _, clear = stree.query_nearest(seg_lines, return_distance=True, all_matches=False)
            if np.all(clear < 0.5):                            # places ARE the structures: no gaps to prefer
                sol_clr, clr_extra = sol_len, dict(len_extra, note="zero clearance on every edge: equals steiner_length")
            else:
                t0 = time.time()
                sol_clr = solve([L / max(c, 0.5) for L, c in zip(lengths_m, clear)])
                clr_extra = dict(status=sol_clr["status"], gap=round(sol_clr["gap"], 4), solve_s=round(time.time() - t0, 1))
        best_chosen = sol_len.get("chosen") if "length" in a.methods else None
        for w in a.widths:
            hits = [structure_hits([(to_m(*p), to_m(*q))], structures, w, stree) for p, q in xy] if has_struct else None
            if "length" in a.methods:
                score("steiner_length", [xy[k] for k in sol_len["chosen"]], False, w, len_extra)
            if "clearance" in a.methods and has_struct:
                score("steiner_clearance", [xy[k] for k in sol_clr["chosen"]], False, w, clr_extra)
            if has_struct and "min_hit" in a.methods:
                t0 = time.time()
                sol = solve(lengths_m, lam=sum(lengths_m) + 1.0, edge_hits=hits, directed=min_hit_directed,
                            start=best_chosen)
                if sol.get("status") in ("Optimal", "Feasible") and sol.get("chosen"):
                    best_chosen = sol["chosen"]
                score("steiner_min_hit", [xy[k] for k in sol["chosen"]], False, w,
                      dict(status=sol["status"], gap=round(sol["gap"], 4), solve_s=round(time.time() - t0, 1)))
            drl_files = glob.glob(str(ROOT / "results" / "drl" / f"{slum}_*_seed*" / "plans" / "*ckpt-best" / "plan_edges.csv"))
            for f in sorted(drl_files) if "drl" in a.methods else []:
                seed = pathlib.Path(f).parts[-4].split("seed")[-1]
                built = sorted((int(r["build_order"]), ((float(r["x0"]), float(r["y0"])), (float(r["x1"]), float(r["y1"]))))
                               for r in csv.DictReader(open(f)) if r["build_order"])
                score(f"drl_rerun_seed{seed}", [b[1] for b in built], True, w, {})
            transfer_files = glob.glob(str(ROOT / "results" / "drl" / "transfer_plans" / f"{slum}_transfer_*_seed*" / "plan_edges.csv"))
            for f in sorted(transfer_files) if "drl" in a.methods else []:
                folder_name = pathlib.Path(f).parts[-2]
                seed = folder_name.split("seed")[-1]
                built = sorted((int(r["build_order"]), ((float(r["x0"]), float(r["y0"])), (float(r["x1"]), float(r["y1"]))))
                               for r in csv.DictReader(open(f)) if r["build_order"])
                score(f"drl_transfer_seed{seed}", [b[1] for b in built], True, w, {"source": "transfer_from_epworth"})
            nr, ad, sc = PAPER_DRL[slum]
            if "paper" in a.methods:
                rows.append(dict(window=slum, method="drl_paper_reported", width_m=w, NR=nr, AD=ad, SC=sc,
                             AD_m=round(ad * scale_m, 2), length_m=round(sc * scale_m, 1),
                             scale_m_per_unit=round(scale_m, 3)))
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    print("wrote", out)


if __name__ == "__main__":
    main()
