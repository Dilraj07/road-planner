"""Compare the CapeTown1 DRL rollout and displacement-aware plans on one graph."""

import argparse
import csv
from functools import lru_cache
from hashlib import sha256
import json
import importlib
import math
from pathlib import Path
import sys

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy.sparse.csgraph import floyd_warshall
from shapely.ops import polygonize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
_r1 = importlib.import_module("03_r1_windows")  # noqa: E402
evaluate, fit_transform, import_tsinghua, load_mg, read_shp, structure_hits = (
    _r1.evaluate, _r1.fit_transform, _r1.import_tsinghua, _r1.load_mg, _r1.read_shp, _r1.structure_hits
)
from exact_steiner import is_severe, solve_group_steiner  # noqa: E402
from hierarchical_plan import solve_hierarchical_reblocking  # noqa: E402
from medial_graph import build_medial_axis_gap_graph  # noqa: E402
from network_shortcuts import add_shortcuts  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rollout", type=Path, required=True, help="plan_edges.csv from a CapeTown1 DRL rollout")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/capetown1_network_comparison")
    parser.add_argument("--time-limit", type=float, default=90)
    parser.add_argument("--matched-budget", action="store_true",
                        help="test independent access seeds with the DRL length and impact caps, and write JSON only")
    args = parser.parse_args()
    rollout_path, out = args.rollout.resolve(), args.out.resolve()
    with rollout_path.open(newline="") as handle:
        rows = sorted((row for row in csv.DictReader(handle) if row["build_order"]),
                      key=lambda row: int(row["build_order"]))
    if not rows:
        parser.error("the rollout contains no built road segments")

    import_tsinghua(str(ROOT / "road-planning-for-slums"))
    site = "CapeTown1"
    width = 4.0
    mg = load_mg(site)
    polygons = read_shp(site)
    scale, offset, rms = fit_transform(mg, polygons)
    roots = set(mg.road_nodes)
    groups = [set(face.nodes) for face in mg.interior_parcels]
    edges = [tuple(e.nodes) for e in mg.myedges() if not e.road]
    xy = [tuple((node.x, node.y) for node in edge) for edge in edges]
    metres = lambda point: tuple(scale * coordinate + shift for coordinate, shift in zip(point, offset))
    segments = [tuple(map(metres, edge)) for edge in xy]
    lengths = [math.dist(*edge) for edge in segments]
    lines = shapely.linestrings(segments)
    tree = shapely.STRtree(polygons)
    hits = [set(structure_hits([edge], polygons, width, tree)) for edge in segments]
    buffers = shapely.buffer(lines, width / 2, cap_style="flat")
    # Cache exact build orders because the upstream evaluator updates the road network step by step.
    def score(ids):
        return score_order(tuple(ids))

    @lru_cache(maxsize=2048)
    def score_order(ids):
        result, _ = evaluate(site, [xy[i] for i in ids], True)
        return dict(**impact_metrics(ids), mean_travel_m=result["AD"] * scale,
                    connected_places=len(mg.inner_facelist) - result["places_left"])

    def impact_metrics(ids):
        impacted = set().union(*(hits[i] for i in ids))
        corridor = shapely.union_all(buffers[list(ids)])
        footprint_loss = [p.intersection(corridor).area for p in polygons]
        return dict(road_m=sum(lengths[i] for i in ids), hit_plots=len(impacted), overlap_m2=sum(footprint_loss),
                    severe_impacts=sum(
                        is_severe(loss / p.area, p.area) for loss, p in zip(footprint_loss, polygons)
                    ))

    def key(points):
        return frozenset(tuple(round(c, 6) for c in p) for p in points)

    indices = {key(points): i for i, points in enumerate(xy)}
    drl = [indices[key([(float(row["x0"]), float(row["y0"])), (float(row["x1"]), float(row["y1"]))])]
           for row in rows]
    access_length = sum(row["stage"] == "connecting" for row in rows)
    if not 0 < access_length <= len(drl) or score(drl[:access_length])["connected_places"] != len(mg.inner_facelist):
        raise ValueError("the DRL rollout did not reach full connection during its access stage")

    shortest = solve_group_steiner(edges, lengths, roots, groups, time_limit=30, threads=1)
    solution = solve_group_steiner(edges, lengths, roots, groups, lam=sum(lengths) + 1, edge_hits=hits,
                                   start=shortest["chosen"], deterministic_start=True,
                                   time_limit=args.time_limit, threads=1)
    _, access_order = evaluate(site, [xy[i] for i in solution["chosen"]], False)
    chosen = [indices[key(points)] for points in access_order]
    if not chosen or score(chosen)["connected_places"] != len(mg.inner_facelist):
        raise ValueError(f"our solver returned no fully connected plan ({solution['status']})")
    budget = sum(lengths[i] for i in drl)
    if args.matched_budget:
        reference = score(drl)
        node_ids = {node: i for i, node in enumerate(mg.node_list)}
        sentinel = len(node_ids)
        faces = [[node_ids[node] for node in face.nodes] for face in mg.inner_facelist]
        max_vertices = max(map(len, faces))
        face_ids = np.array([face + [sentinel] * (max_vertices - len(face)) for face in faces])
        existing_weights = np.zeros((sentinel + 1, sentinel + 1))
        for edge in mg.road_edges:
            u, v = edge.nodes
            existing_weights[node_ids[u], node_ids[v]] = existing_weights[node_ids[v], node_ids[u]] = mg.G[u][v]["weight"]
        new_u, new_v = np.array([[node_ids[u], node_ids[v]] for u, v in edges]).T
        new_weights = np.array([mg.G[u][v]["weight"] for u, v in edges])

        @lru_cache(maxsize=8192)
        def fast_score(ids):
            indices = list(ids)
            matrix = existing_weights.copy()
            u, v = new_u[indices], new_v[indices]
            matrix[u, v] = matrix[v, u] = new_weights[indices]
            inactive = np.flatnonzero(~matrix.any(axis=0))
            distances = floyd_warshall(matrix, directed=False)
            distances[inactive, inactive] = np.inf
            trips = distances[face_ids[:, None, :, None], face_ids[None, :, None, :]].min(axis=(2, 3))
            np.fill_diagonal(trips, 0)
            return dict(**impact_metrics(ids), mean_travel_m=float(trips.sum() * scale / (len(faces) * (len(faces) - 1))))

        if not math.isclose(fast_score(tuple(sorted(drl)))["mean_travel_m"], reference["mean_travel_m"], abs_tol=1e-6):
            raise RuntimeError("candidate distance scorer disagrees with the DRL replay")
        _, shortest_order = evaluate(site, [xy[i] for i in shortest["chosen"]], False)
        seeds = {"least_footprint_hits": chosen,
                 "shortest_access": [indices[key(points)] for points in shortest_order]}
        runs = []
        for name, seed in seeds.items():
            start = score(seed)
            if start["connected_places"] != reference["connected_places"] or any(
                start[m] > reference[m] for m in ("road_m", "hit_plots", "overlap_m2", "severe_impacts")
            ):
                continue
            for prioritize_saving in (False, True):
                additions = add_shortcuts(
                    seed, roots, edges, lengths, hits, lambda ids: fast_score(tuple(sorted(ids))), budget,
                    extra_hits=reference["hit_plots"] - start["hit_plots"], allow_extensions=True,
                    max_severe=reference["severe_impacts"], max_overlap_m2=reference["overlap_m2"],
                    prioritize_saving=prioritize_saving,
                )
                final = score(seed + additions)
                if final["connected_places"] != reference["connected_places"] or any(
                    final[m] > reference[m] + 1e-8 for m in ("road_m", "hit_plots", "overlap_m2", "severe_impacts")
                ):
                    raise RuntimeError("the matched-budget search returned a plan outside the benchmark limits")
                runs.append(dict(access_seed=name, rank_by="trip_saving" if prioritize_saving else "trip_saving_per_metre",
                                 initial_metrics=start, metrics=final, added_edge_count=len(additions),
                                 access_edges=[xy[i] for i in seed], added_edges=[xy[i] for i in additions]))
        ranked = sorted(runs, key=lambda run: (run["metrics"]["mean_travel_m"], run["metrics"]["road_m"]))
        result = dict(site=site, corridor_width_m=width, rollout=str(rollout_path),
                      rollout_sha256=sha256(rollout_path.read_bytes()).hexdigest(),
                      reference=reference, solver_status=solution["status"], runs=ranked)
        out.mkdir(parents=True, exist_ok=True)
        output = out / "matched_budget.json"
        output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"Reference mean trip: {reference['mean_travel_m']:.2f} m")
        for run in ranked:
            print(f"{run['access_seed']} / {run['rank_by']}: {run['metrics']['mean_travel_m']:.2f} m")
        print(f"Wrote {output}")
        return
    strict = add_shortcuts(chosen, roots, edges, lengths, hits, score, budget)
    added = add_shortcuts(chosen, roots, edges, lengths, hits, score, budget, extra_hits=2)
    plans = {
        "drl_access": ("Zheng et al. · access stage", drl[:access_length], []),
        "drl_final": ("Zheng et al. · final network", drl[:access_length], drl[access_length:]),
        "ours_access": ("Ours · displacement-aware access", chosen, []),
        "ours_shortcuts": ("Ours · shortcuts, at most 2 new hits", chosen, added),
    }
    scores = {name: score(initial + later) for name, (_, initial, later) in plans.items()}
    scores["ours_zero_new_hits"] = score(chosen + strict)
    existing = gpd.GeoSeries([shapely.LineString([metres((node.x, node.y)) for node in e.nodes]) for e in mg.road_edges])
    outer_edges = [shapely.LineString([metres((node.x, node.y)) for node in e.nodes]) for e in mg.outerface.ordered_edges]
    boundary = max(polygonize(outer_edges), key=lambda geometry: geometry.area)
    footprints = gpd.GeoDataFrame(geometry=polygons, crs=32734)
    medial = build_medial_axis_gap_graph(boundary, footprints)
    native = solve_hierarchical_reblocking(boundary, footprints, medial, existing_street_lines=list(existing),
                                           require_vehicle_check=True, time_limit=20, threads=1)
    native_score = {key: native[key] for key in (
        "status", "plan_mode", "n_unserved_k1", "total_vehicular_length_m", "total_pedestrian_length_m",
        "destroyed_area_m2", "vehicle_screen", "n_street_roots", "n_candidate_edges",
    )}
    native_score["medial_edges_before_street_linking"] = medial.number_of_edges()
    out.mkdir(parents=True, exist_ok=True)
    (out / "scores.json").write_text(json.dumps(dict(width_m=width, graph_fit_rms_m=rms, place_count=len(polygons),
                                                   our_solver_status=solution["status"], our_solver_gap=solution["gap"],
                                                   rollout=str(rollout_path), plans=scores, current_medial=native_score),
                                               indent=2), encoding="utf-8")

    fig, axes = plt.subplots(2, 3, figsize=(14.5, 8.5), layout="constrained")
    west, south, east, north = gpd.GeoSeries([*polygons, *existing]).total_bounds
    for ax, (name, (title, initial, later)) in zip(axes[:, :2].flat, plans.items(), strict=True):
        impact = set().union(*(hits[i] for i in initial + later))
        gpd.GeoSeries(polygons).plot(ax=ax, color=["#e99c88" if i in impact else "#dbe4eb" for i in range(len(polygons))],
                                       edgecolor="#6d7e8e", linewidth=.45)
        existing.plot(ax=ax, color="#26364a", linewidth=1.6)
        gpd.GeoSeries(shapely.get_parts(shapely.union_all(buffers[initial + later]))).plot(
            ax=ax, facecolor="#e9b06e", alpha=.19, edgecolor="none",
        )
        gpd.GeoSeries(lines[initial]).plot(ax=ax, color="#167780", linewidth=2.1)
        if later:
            gpd.GeoSeries(lines[later]).plot(ax=ax, color="#b8580e", linewidth=2.2, linestyle="--")
        s = scores[name]
        ax.set_title(f"{title}\n{s['road_m']:.1f} m new road  ·  {s['mean_travel_m']:.1f} m mean trip  ·  {s['hit_plots']} footprint hits",
                     fontsize=10, loc="left")
        ax.set(xlim=(west-1.5,east+1.5), ylim=(south-1.5,north+1.5), aspect="equal")
        ax.set_axis_off()
    gpd.GeoSeries([d["geometry"] for _, _, d in medial.edges(data=True)]).plot(
        ax=axes[0, 2], color="#90a2b5", linewidth=.55,
    )
    for ax in axes[:, 2]:
        gpd.GeoSeries(polygons).plot(ax=ax, color="#dbe4eb", edgecolor="#6d7e8e", linewidth=.45, zorder=0)
        existing.plot(ax=ax, color="#26364a", linewidth=1.6)
        ax.set(xlim=(west-1.5,east+1.5), ylim=(south-1.5,north+1.5), aspect="equal")
        ax.set_axis_off()
    axes[0, 2].set_title(f"Current planner · {medial.number_of_edges()} gap-based candidate edges",
                        fontsize=10, loc="left")
    for key, color in (("spine_lines", "#167780"), ("spur_lines", "#7057a8")):
        if native[key]:
            gpd.GeoSeries(native[key]).plot(ax=axes[1, 2], color=color, linewidth=2.1)
    axes[1, 2].set_title(f"Current planner · selected routes\n{native['total_vehicular_length_m']:.1f} m vehicle  ·  "
                        f"{native['total_pedestrian_length_m']:.1f} m walking  ·  {native['n_unserved_k1']} lack frontage",
                        fontsize=10, loc="left")
    x, y = west - .5, south - 1
    axes[1, 2].plot([x, x + 5], [y, y], color="#26364a", linewidth=1.4)
    axes[1, 2].text(x + 2.5, y + .25, "5 m", ha="center", fontsize=8, color="#26364a")
    fig.suptitle("CapeTown1 · Shared settlement, two candidate graphs", weight="bold", fontsize=17)
    fig.legend(handles=[
        Line2D([], [], color="#26364a", label="Existing road"),
        Line2D([], [], color="#167780", label="Access road"),
        Line2D([], [], color="#b8580e", linestyle="--", label="Later additions"),
        Line2D([], [], color="#7057a8", label="Walking route"),
        Patch(facecolor="#e99c88", label="Footprint intersects 4 m corridor"),
    ], loc="outside lower center", ncol=5, frameon=False)
    fig.savefig(out / "side_by_side.png", dpi=200)
    print(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
