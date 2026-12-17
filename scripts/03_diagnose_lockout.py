"""Why is a curated-site block infeasible under a civic lockout? Lists the locked anchors in the block, how many
candidate edges each forbids (right-of-way at the spur width touches it), and which buildings lose every route to
the street once those edges are removed: the buildings the lockout cuts off.

    python scripts/03_diagnose_lockout.py --site dar_tandale --block 2 --civic structures

Same block, graph and terminals as scripts/03_hierarchical_eval.py (medial graph, frontage rule).
"""
import argparse
import importlib
import pathlib
import sys

import networkx as nx
import numpy as np
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from exact_steiner import block_v2_inputs  # noqa: E402
_he = importlib.import_module("03_hierarchical_eval")  # noqa: E402
_clip, load_clean_site, select_civic = _he._clip, _he.load_clean_site, _he.select_civic
from hierarchical_plan import ROAD, frontage_groups, link_street, split_for_frontage  # noqa: E402
from medial_graph import build_medial_axis_gap_graph  # noqa: E402
from reblock_core import parcel_depth, tessellate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="dar_tandale")
    ap.add_argument("--block", type=float, required=True)
    ap.add_argument("--civic", default="structures", choices=["all", "structures"])
    ap.add_argument("--width", type=float, default=1.5, help="right-of-way width tested (the narrowest tier)")
    a = ap.parse_args()

    blocks, bld, alleys_all, civic_all = load_clean_site(a.site)
    poly = blocks.loc[a.block].geometry
    b = bld[bld.block_id == a.block].reset_index(drop=True)
    locked = _clip(select_civic(civic_all, a.civic), poly)
    print(f"{a.site} block {a.block:g}: {len(b)} buildings, {0 if locked is None else len(locked)} locked anchors "
          f"(--civic {a.civic})")
    if locked is None:
        return
    G = link_street(build_medial_axis_gap_graph(poly, b, existing_alleys_gdf=_clip(alleys_all, poly),
                                                sample_step_m=1.5), poly)
    tess = tessellate(b, poly)
    need = np.flatnonzero(parcel_depth(tess, poly) > 1)
    G, fr = split_for_frontage(G, tess, need, a.width, row=True)
    lacking = [int(i) for i in need if not fr[int(i)]]
    fr.update(dict(zip(lacking, frontage_groups(G, b, lacking))))
    inp = block_v2_inputs(G, b, a.width, civic=list(locked.geometry))
    edges, bufs = inp["edges"], inp["buffers"]
    forb = set(int(k) for k in inp["forbidden"])
    cols = [c for c in ("amenity", "name", "building", "man_made") if c in locked]
    for _, row in locked.iterrows():
        n = sum(1 for k in forb if bufs[k] is not None and bufs[k].intersects(row.geometry))
        desc = ", ".join(f"{c}={row[c]}" for c in cols if row[c] is not None and row[c] == row[c])
        print(f"  locked: {row.geometry.geom_type} {desc or '(no tags)'}; forbids {n} candidate edges")
    H = nx.Graph()
    H.add_nodes_from(G.nodes)
    H.add_edges_from(e for k, e in enumerate(edges) if k not in forb)
    comp = nx.node_connected_component(H, ROAD)
    cut = [int(i) for i in need if comp.isdisjoint(fr[int(i)])]
    print(f"  buildings needing access: {len(need)}; cut off from the street by the lockout: {len(cut)}")
    for i in cut:
        c = b.geometry.iloc[i].centroid
        d = min(shapely.distance(c, g) for g in locked.geometry)
        print(f"    building {i}: {b.geometry.iloc[i].area:.0f} m2, {d:.1f} m from the nearest locked anchor")


if __name__ == "__main__":
    main()
