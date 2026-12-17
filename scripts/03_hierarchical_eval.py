"""Two-tier hierarchical reblocking vs the flat single-tier plan on blocks with k >= 3.

    python scripts/03_hierarchical_eval.py --sample 45 --shard 0/4        # resumable; run shards in parallel
    python scripts/03_hierarchical_eval.py --summarise    # merges mapped shards -> results/hierarchical/mapped/summary.json
    python scripts/03_hierarchical_eval.py --retry --time-limit 1800 --out results/hierarchical/mapped/hier_blocks_retry.csv
        # re-solve only the blocks not yet proven optimal (any earlier CSV); the summary keeps, per block, the
        # solved row with the longest time limit
    python scripts/03_hierarchical_eval.py --eligible --sample 0 --graph medial --out results/hierarchical/mapped_eligible_medial/hier_blocks.csv
        # benchmark set: every k >= 3 block of the slums that pass the site eligibility gate, on the medial graph
    python scripts/03_hierarchical_eval.py --site dar_tandale --graph medial --out results/hierarchical/mapped_tandale/hier_blocks.csv
        # a curated site (scripts/01_fetch_clean_sites.py -> data/clean_sites/<site>): its k >= 3 street blocks

Blocks (Bengaluru): the k >= 3 blocks of the R3 table (results/r3/bengaluru_r3_k1_best.csv, 4 m rows), at most
--max-inaccessible landlocked buildings; --eligible keeps only slums the 4-rule site eligibility gate passes
(results/audit/bengaluru_eligibility_funnel.csv, team decision 22 Nov 2026); --sample N draws a seeded sample
stratified by block k (3 / 4 / >= 5), --sample 0 takes every block. Blocks with k <= 2 need no vehicular spine
(stage 1 is empty), so the spine-vs-flat comparison is only informative here.
Blocks (--site): street blocks polygonised from the site's drive network inside its bbox (blocks cut by the bbox
are skipped), its OSM buildings, existing alleys (alley discount on the medial graph) and civic anchors (never
cut; --civic all | structures | none, select_civic); k from the tessellation (reblock_core.parcel_depth). A block
whose terminals the lockout cuts off is reported INFEASIBLE, never patched. Each row also counts what the plan's
right-of-way (spine at 4 m + spurs at 1.5 m) does to the site's movable features (civic_impacts): culvert sites
(separate places where it crosses a mapped drain, ditch or stream), taps to relocate (amenity=drinking_water) and
public toilets / pit latrines under it (amenity=toilets, reported apart from taps), plus locked anchors (must be 0).
Unserved buildings (parcel not at layer 1 after the plan) are split by reason: hierarchical_plan.unserved_reasons.
--blocks restricts a run to listed blocks (e.g. "1,12" for a site, "SLUM:block" for Bengaluru).

Candidate roads (--graph): 'tess' = tessellation parcel edges; 'medial' = the medial-axis gap graph.
Mapped mode uses street tie-ins and measured frontage on either graph. Boundary mode preserves
the historical perimeter-root and terminal assumptions.

Per block (src/hierarchical_plan.solve_hierarchical_reblocking, compare_flat=True, same weights in all solves):
  hierarchical: 4 m spine to k <= 2 (turn-penalised Version 2 MILP), then 1.5 m spurs to k = 1;
  flat:         every building to k = 1 at 4 m (one Version 2 MILP).
Lost floor area and the damage tiers (facade clip < 20 %, partial retrofit 20-50 %, severe >= 50 % or < 12 m2 left)
are the exact union of each plan's right-of-ways. Every row records the solver status and gap of each stage; the
summary pools only blocks where all three solves are proven optimal.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
import pathlib
import subprocess
import sys
import time
import warnings

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from data_loader import assign_buildings, clean_buildings, load_area, polygonize_blocks  # noqa: E402
from entrance_access import ENTRANCE_STATES  # noqa: E402
from exact_steiner import TAU_DEMO  # noqa: E402
from geometry_audit import VEHICLE_PROFILES  # noqa: E402
from hierarchical_plan import UNSERVED_REASONS, solve_hierarchical_reblocking  # noqa: E402
from metrics import compute_network_access_metrics  # noqa: E402
from reblock_core import parcel_depth, tessellate  # noqa: E402

OUT_DIR = ROOT / "results" / "hierarchical"
COLUMNS = [
    "slum_name", "slum_code", "block_id", "n_buildings", "n_buildings_r3", "block_k_r3", "block_k",
    "n_terminals_k2", "n_terminals_k1", "spine_m", "spur_m", "flat_m", "lost_m2", "flat_lost_m2",
    "severe", "flat_severe", "retrofit", "flat_retrofit", "clip", "flat_clip",
    "k_after_spine", "k_after_spurs", "share_k1", "served_k1", "n_unreachable_k1", "n_frontage_fallback",
    "status", "stage1_status", "stage1_gap", "stage2_status", "stage2_gap", "flat_status", "flat_gap",
    "stage1_targets", "stage1_covered", "stage1_coverage_upper", "stage1_start_used",
    "stage2_targets", "stage2_covered", "stage2_coverage_upper", "stage2_start_used",
    "require_vehicle_check", "vehicle_profile", "vehicle_screen", "flat_vehicle_screen",
    "walking_shortcut_budget_m", "walking_shortcuts",
    "stage1_s", "stage2_s", "flat_s", "detached_edges", "graph", "terminal_rule", "n_candidate_edges",
    "civic_mode", "n_civic", "vehicular_width_m", "pedestrian_width_m", "lambda_area", "lambda_demo", "beta_turn",
    "tau_demo", "n_unserved_k1", "unserved_no_cell", "unserved_no_frontage_edge", "unserved_vertex_rule",
    "unserved_no_street_path", "unserved_no_admissible_path", "unserved_not_selected_under_cap",
    "n_screened_out_k1", "n_screened_out_k2",
    "unserved_other", "culvert_sites", "drains_crossed", "taps_in_row", "toilets_in_row", "locked_in_row",
    "street_root_mode", "plan_mode", "walking_target_basis", "max_severe", "n_street_roots", "flat_share_k1",
    "evidence_id",
    "n_spatially_forbidden_vehicular", "n_spatially_forbidden_pedestrian",
    "access_basis", "network_reach_30m_share", "n_network_unreachable", "n_without_entrance_evidence",
    *(f"entrance_{state}" for state in ENTRANCE_STATES),
    "entrance_approach_outcomes",
    "time_limit_s", "commit", "note",
]


def commit_id() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain", "src", "scripts"], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        return (sha.stdout.strip() + ("-dirty" if dirty else "")) if sha.returncode == 0 else "no-git"
    except OSError:
        return "no-git"


def eligible_slums(funnel_csv) -> set:
    f = pd.read_csv(funnel_csv)
    return set(f[f.eligible.astype(str).str.lower() == "true"].slum_name)


def sample_k3_blocks(r3_csv, n: int, max_inaccessible: int, seed: int, eligible=None) -> pd.DataFrame:
    d = pd.read_csv(r3_csv)
    d = d[d.error.isna() & d.note.isna() & (d.width_m == 4.0) & (d.lam == 0.0) & (d.block_k >= 3)
          & (d.n_inaccessible <= max_inaccessible)]
    if eligible is not None:
        d = d[d.slum_name.isin(eligible)]
    d = d.drop_duplicates(["slum_name", "block_id"])
    if n <= 0:                                        # every block, in a fixed order
        return d.sort_values(["slum_name", "block_id"]).reset_index(drop=True)
    strata = {"k3": d[d.block_k == 3], "k4": d[d.block_k == 4], "k5+": d[d.block_k >= 5]}
    quota = n // 3
    take = {s: min(len(g), quota) for s, g in strata.items()}
    take["k3"] = min(len(strata["k3"]), n - take["k4"] - take["k5+"])     # k3 fills what k4 / k5+ cannot
    parts = [g.sample(take[s], random_state=seed) for s, g in strata.items() if take[s]]
    return pd.concat(parts).sample(frac=1.0, random_state=seed).reset_index(drop=True)


def load_slum(slums, name, *, include_streets=False):
    s = slums.loc[name]
    geom = s.geometry.iloc[0] if isinstance(s.geometry, gpd.GeoSeries) else s.geometry
    x0, y0, x1, y1 = geom.bounds
    return load_area((x0 - 0.003, y0 - 0.003, x1 + 0.003, y1 + 0.003), include_streets=include_streets)


def load_clean_site(site: str, *, include_streets=False):
    """(blocks, buildings, alleys, civic) of a curated site (scripts/01_fetch_clean_sites.py -> data/clean_sites/site),
    in the site's UTM CRS: blocks polygonised from its drive streets inside the site bbox, buildings assigned."""
    sys.path.insert(0, str(ROOT / "scripts"))
    _fcs = importlib.import_module("01_fetch_clean_sites")
    CLEAN_SITES, is_mock_site = _fcs.CLEAN_SITES, _fcs.is_mock_site

    d = ROOT / "data" / "clean_sites" / site
    read = lambda f: gpd.read_file(d / f) if (d / f).exists() and (d / f).stat().st_size else None
    roads = read("roads_drive.gpkg")
    if roads is None or roads.empty:
        raise FileNotFoundError(f"{d / 'roads_drive.gpkg'}: run scripts/01_fetch_clean_sites.py --site {site}")
    buildings = read("buildings.gpkg")
    if buildings is None or buildings.empty:
        raise ValueError(f"{site}: no mapped building footprints are available")
    if is_mock_site(site, buildings):
        raise ValueError(f"{site}: local inputs match the synthetic fixture; supply a mapped snapshot")
    crs = roads.crs
    frame = gpd.GeoSeries([shapely.box(*CLEAN_SITES[site]["bbox"])], crs=4326).to_crs(crs).iloc[0]
    blocks = polygonize_blocks(roads.geometry, frame)
    bld = assign_buildings(clean_buildings(buildings.to_crs(crs)), blocks)
    blocks["n_buildings"] = bld.groupby("block_id").size().reindex(blocks.index).fillna(0).astype(int)
    to_crs = lambda g: None if g is None or g.empty else g.to_crs(crs)
    layers = (blocks, bld, to_crs(read("existing_alleys.gpkg")), to_crs(read("civic_anchors.gpkg")))
    return (*layers, roads) if include_streets else layers


MOVABLE_AMENITIES = ("toilets", "drinking_water")       # can be relocated with the lane they stand in


def select_civic(civic, mode: str):
    """Civic anchors the plan may never cut. 'all': every anchor of the site layer (structures, water points,
    toilets, drains); 'structures': schools, clinics, worship places, community centres (drains can be culverted,
    water points and toilets moved); 'none': no lockout."""
    if civic is None or civic.empty or mode == "none":
        return None
    if mode == "all":
        return civic
    keep = civic.copy()
    if "waterway" in keep:
        keep = keep[keep.waterway.isna()]
    if "amenity" in keep:
        keep = keep[~keep.amenity.isin(MOVABLE_AMENITIES)]
    return keep if len(keep) else None


def civic_impacts(civic, row_polys, locked=None) -> dict:
    """What a plan's right-of-way (row_polys) does to a site's civic layer (all anchors, before select_civic):
    culvert_sites = connected pieces of right-of-way overlap with waterway lines/areas (one culvert or bridge each),
    drains_crossed = waterway features touched, taps_in_row = amenity=drinking_water features inside it (to relocate),
    toilets_in_row = amenity=toilets (public toilets / pit latrines: a sanitation issue, not a simple move),
    locked_in_row = locked anchors (select_civic) touched, which the lockout makes impossible (sanity check)."""
    keys = ("culvert_sites", "drains_crossed", "taps_in_row", "toilets_in_row", "locked_in_row")
    row_polys = [g for g in (row_polys or []) if g is not None and not g.is_empty]
    if civic is None or civic.empty or not row_polys:
        return dict.fromkeys(keys, 0)
    row = shapely.union_all(row_polys)
    hit = civic[civic.intersects(row)]
    col = lambda c: hit[c] if c in hit else pd.Series(None, index=hit.index, dtype=object)
    water = hit[col("waterway").notna()]
    pieces = shapely.intersection(shapely.union_all(list(water.geometry)), row) if len(water) else None
    n_pieces = 0 if pieces is None or pieces.is_empty else len(shapely.get_parts(shapely.buffer(pieces, 0.5)))
    lk = 0
    if locked is not None and not locked.empty:
        lk = int(locked.intersects(row).sum())
    return dict(culvert_sites=n_pieces, drains_crossed=len(water),
                taps_in_row=int((col("amenity") == "drinking_water").sum()),
                toilets_in_row=int((col("amenity") == "toilets").sum()), locked_in_row=lk)


def site_targets(site, blocks, bld, max_inaccessible: int) -> pd.DataFrame:
    """The site's k >= 3 blocks with at most max_inaccessible landlocked buildings (blocks cut by the bbox skipped)."""
    rows = []
    for bid, blk in blocks.iterrows():
        if blk.edge_block or blk.n_buildings < 3:
            continue
        b = bld[bld.block_id == bid].reset_index(drop=True)
        dep = parcel_depth(tessellate(b, blk.geometry), blk.geometry)
        fin = dep[np.isfinite(dep)]
        k, n_inacc = (int(fin.max()) if fin.size else 0), int((dep > 1).sum())
        if k >= 3 and n_inacc <= max_inaccessible:
            rows.append(dict(slum_name=site, slum_code="", block_id=float(bid), n_buildings=len(b), block_k=k,
                             block_area_m2=float(blk.area_m2), n_inaccessible=n_inacc))
    return pd.DataFrame(rows, columns=["slum_name", "slum_code", "block_id", "n_buildings", "block_k",
                                       "block_area_m2", "n_inaccessible"])


def find_block(blocks, bld, row, area_tol: float = 0.01):
    """The R3 block in a freshly loaded area. Block ids come from polygonising OSM streets at load time and can
    shift between runs, so a block counts as found only if its area (within 1 %) and building count match the
    R3 row: first under the same id, else the unique block in the area that matches. None otherwise."""
    counts = bld.groupby("block_id").size()
    ok = lambda i: (abs(blocks.loc[i].area_m2 - row.block_area_m2) <= area_tol * row.block_area_m2
                    and int(counts.get(i, 0)) == int(row.n_buildings))
    bid = float(row.block_id)
    if bid in blocks.index and ok(bid):
        return bid
    hits = [i for i in blocks.index if ok(i)]
    return float(hits[0]) if len(hits) == 1 else None


def shard_path(out, shard: str) -> pathlib.Path:
    """One CSV per shard (parallel shards never share a file): hier_blocks.csv -> hier_blocks_s1of4.csv."""
    out = pathlib.Path(out)
    si, sn = shard.split("/")
    return out if sn == "1" else out.with_name(f"{out.stem}_s{si}of{sn}{out.suffix}")


def _clip(gdf, poly, pad: float = 2.0):
    if gdf is None or gdf.empty:
        return None
    g = gdf[gdf.intersects(poly.buffer(pad))]
    return g if len(g) else None


def mapped_street_lines(streets, poly):
    """Local drive lines, excluding marked non-surface and inaccessible features."""
    local = _clip(streets, poly)
    if local is None:
        return []
    for column in ("bridge", "tunnel", "layer"):
        if column in local:
            surface = local[column].fillna("").astype(str).str.lower().isin(("", "0", "0.0", "no", "false"))
            local = local[surface]
    if "access" in local:
        local = local[~local.access.isin(("no", "private"))]
    return list(local.geometry)


def load_spatial_evidence(a):
    """Read optional project layers and fingerprint the evidence for resumable runs."""
    specs = {
        "allowed_area": (a.allowed_area, {"Polygon", "MultiPolygon"}),
        "protected_barriers": (a.protected_barriers, {"LineString", "MultiLineString", "Polygon", "MultiPolygon"}),
        "entrance_approaches": (a.entrance_approaches, {"LineString"}),
    }
    layers, fingerprint = {}, hashlib.sha256()
    for key, (filename, types) in specs.items():
        if filename is None:
            continue
        layer = gpd.read_file(filename)
        if layer.crs is None or not layer.geom_type.isin(types).all() or not layer.is_valid.all():
            raise ValueError(f"{filename}: expected valid {', '.join(sorted(types))} features with a CRS")
        layers[key] = layer
        fingerprint.update(f"{key}:{layer.crs.to_wkt()}".encode())
        for wkb in layer.geometry.to_wkb():
            fingerprint.update(wkb)
    return layers, fingerprint.hexdigest() if layers else "none"


def run(a):
    evidence, evidence_id = load_spatial_evidence(a)
    plan_mode = "pedestrian_only" if a.pedestrian_only else "two_tier"
    target_basis = "entrance_approaches" if a.entrance_targets else "parcel_frontage"
    projected_evidence = {}
    out = shard_path(a.out, a.shard)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    fields = COLUMNS
    if out.exists() and out.stat().st_size:
        prev = pd.read_csv(out, dtype=str)       # solved or definitively unmatched; load errors are retried
        cap_key = "" if a.max_severe is None else str(a.max_severe)
        optional = set()
        if not a.vehicle_profile and "vehicle_profile" not in prev:
            optional.add("vehicle_profile")
        if not a.walking_shortcut_budget and "walking_shortcut_budget_m" not in prev:
            optional.update(("walking_shortcut_budget_m", "walking_shortcuts"))
        fields = [field for field in COLUMNS if field not in optional]
        profiles_match = ("vehicle_profile" not in fields
                          or ("vehicle_profile" in prev and prev.vehicle_profile.fillna("").eq(a.vehicle_profile or "").all()))
        if (list(prev.columns) != fields or set(prev.street_root_mode.dropna()) - {a.street_roots}
                or set(prev.graph.dropna()) - {a.graph}
                or set(prev.plan_mode.dropna()) - {plan_mode}
                or set(prev.walking_target_basis.dropna()) - {target_basis}
                or prev.require_vehicle_check.fillna("False").ne(str(a.require_vehicle_check)).any()
                or not profiles_match
                or ("walking_shortcut_budget_m" in prev and pd.to_numeric(
                    prev.walking_shortcut_budget_m, errors="coerce").fillna(0).ne(a.walking_shortcut_budget).any())
                or prev.max_severe.fillna("").ne(cap_key).any()
                or set(prev.evidence_id.dropna()) - {evidence_id}):
            raise ValueError(f"{out} has a different schema, plan settings or evidence; choose a new --out")
        fin = prev.status.notna() | prev.note.fillna("").str.startswith("block not matched")
        done = set(zip(prev.slum_name[fin], prev.block_id[fin]))
    site = None
    if a.site:
        site = load_clean_site(a.site, include_streets=True)
        civic_full = site[3]
        site = site[:3] + (select_civic(site[3], a.civic), site[4])
        targets = site_targets(a.site, site[0], site[1], a.max_inaccessible)
    else:
        elig = eligible_slums(a.eligible_csv) if a.eligible else None
        targets = sample_k3_blocks(a.r3_csv, a.sample, a.max_inaccessible, a.seed, elig)
    si, sn = (int(x) for x in a.shard.split("/"))
    if a.retry:                                       # only blocks some earlier run solved but did not prove optimal
        prev_all = load_rows(a.out)
        bad = prev_all[prev_all.status.notna() & ~is_pooled(prev_all)]
        keys = set(zip(bad.slum_name.astype(str), bad.block_id.astype(float)))
        targets = targets[[(str(n), float(b)) in keys for n, b in zip(targets.slum_name, targets.block_id)]]
    if a.blocks:
        want = {x.strip() for x in a.blocks.split(",") if x.strip()}
        keyf = (lambda n, b: f"{float(b):g}") if a.site else (lambda n, b: f"{n}:{float(b):g}")
        targets = targets[[keyf(n, b) in want for n, b in zip(targets.slum_name, targets.block_id)]]
    targets = targets.iloc[si::sn]
    slums = None if a.site else gpd.read_file(a.slums).set_index("Slum_Name")
    commit = commit_id()
    print(f"hierarchical eval shard {a.shard}: {len(targets)} blocks, graph {a.graph}, commit {commit}", flush=True)
    fh = open(out, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(fh, fieldnames=fields)
    if out.stat().st_size == 0:
        w.writeheader()
    areas = {}
    if a.prefetch:                                    # one download at a time: parallel shards then read the cache
        for name in ([] if a.site else targets.slum_name.unique()):
            for attempt in range(4):
                try:
                    load_slum(slums, name); print(f"prefetched {name}", flush=True); break
                except Exception as e:
                    print(f"prefetch {name} attempt {attempt + 1}: {type(e).__name__}", flush=True)
                    time.sleep(30 * (attempt + 1))
        return
    for _, row in targets.iterrows():
        key = (str(row.slum_name), str(row.block_id))
        if key in done:
            continue
        base = dict(slum_name=row.slum_name, slum_code=row.slum_code, block_id=row.block_id,
                    n_buildings_r3=int(row.n_buildings), block_k_r3=int(row.block_k), graph=a.graph,
                    vehicular_width_m=a.width, pedestrian_width_m=a.ped_width, lambda_area=a.lambda_area,
                    lambda_demo=a.lambda_demo, beta_turn=a.beta_turn, tau_demo=TAU_DEMO, civic_mode=a.civic,
                    time_limit_s=a.time_limit, commit=commit, street_root_mode=a.street_roots, plan_mode=plan_mode,
                    evidence_id=evidence_id, max_severe=a.max_severe, walking_target_basis=target_basis,
                    require_vehicle_check=a.require_vehicle_check)
        if "vehicle_profile" in fields:
            base["vehicle_profile"] = a.vehicle_profile
        if "walking_shortcut_budget_m" in fields:
            base["walking_shortcut_budget_m"] = a.walking_shortcut_budget
        try:
            alleys = civic = None
            if site is not None:
                blocks, bld, alleys_all, civic_all, streets = site
                bid = float(row.block_id)
            else:
                if row.slum_name not in areas:
                    areas = {row.slum_name: load_slum(slums, row.slum_name, include_streets=True)}
                blocks, bld, streets = areas[row.slum_name]
                bid = find_block(blocks, bld, row)
                if bid is None:                               # never guess: a wrong block is worse than none
                    w.writerow({**base, "note": "block not matched (id, area, building count)"}); fh.flush(); continue
                base["note"] = None if bid == float(row.block_id) else f"matched as block {bid:g}"
            poly = blocks.loc[bid].geometry
            b = bld[bld.block_id == bid].reset_index(drop=True)
            existing = mapped_street_lines(streets, poly) if a.street_roots == "mapped" else None
            if b.crs not in projected_evidence:
                projected = {key: layer.to_crs(b.crs) for key, layer in evidence.items()}
                projected_evidence[b.crs] = {
                    key: layer if key == "entrance_approaches" else layer.geometry.union_all()
                    for key, layer in projected.items()
                }
            spatial = projected_evidence[b.crs]
            allowed_area, barriers = spatial.get("allowed_area"), spatial.get("protected_barriers")
            approaches = spatial.get("entrance_approaches")
            if approaches is not None:
                approach_indices = sorted(approaches.sindex.query(poly.buffer(2), predicate="intersects").tolist())
                approaches = list(approaches.geometry.iloc[approach_indices])
            if site is not None:
                alleys, civic_g = _clip(alleys_all, poly), _clip(civic_all, poly)
                civic_block = _clip(civic_full, poly)
                civic = None if civic_g is None else list(civic_g.geometry)
                base["n_civic"] = 0 if civic is None else len(civic)
            G = None
            if a.graph in ("medial", "medial-shortcuts", "medial-curves", "hybrid"):
                from medial_graph import add_clearance_curves, add_clearance_shortcuts, build_medial_axis_gap_graph
                G = build_medial_axis_gap_graph(poly, b, existing_alleys_gdf=alleys, sample_step_m=1.5)
                if a.graph in ("medial-shortcuts", "medial-curves"):
                    obstacles = shapely.union_all([barriers, *b.geometry, *(civic or [])])
                    envelope = poly if allowed_area is None else allowed_area
                    G = add_clearance_shortcuts(G, envelope, obstacles, a.width)
                    if a.graph == "medial-curves":
                        G = add_clearance_curves(G, envelope, obstacles, a.width)
            t0 = time.time()
            r = solve_hierarchical_reblocking(poly, b, corridor_graph=G, vehicular_width_m=a.width,
                                              pedestrian_width_m=a.ped_width, lambda_area=a.lambda_area,
                                              lambda_demo=a.lambda_demo, beta_turn=a.beta_turn, civic=civic,
                                              time_limit=a.time_limit, threads=a.threads, compare_flat=True,
                                              existing_street_lines=existing, allowed_area=allowed_area,
                                              protected_barriers=barriers, pedestrian_only=a.pedestrian_only,
                                              max_severe=a.max_severe,
                                              entrance_approaches=approaches if a.entrance_targets else None,
                                              require_vehicle_check=a.require_vehicle_check,
                                              vehicle_profile=VEHICLE_PROFILES.get(a.vehicle_profile),
                                              add_boundary_candidates=a.graph == "hybrid",
                                              walking_shortcut_budget_m=a.walking_shortcut_budget)
            if "walking_shortcuts" in fields:
                base["walking_shortcuts"] = json.dumps(r["walking_shortcuts"])
            tiers, ftiers = r["damage_tiers"], r["flat_damage_tiers"]
            why = list(r["unserved_k1"].values())
            extra = {"n_unserved_k1": r["n_unserved_k1"],
                     **{f"unserved_{k}": why.count(k) for k in UNSERVED_REASONS}}
            for stage in ("stage1", "stage2"):
                outcome = r[stage]
                extra.update({
                    f"{stage}_targets": outcome["coverage_targets"],
                    f"{stage}_covered": outcome["coverage_served"],
                    f"{stage}_coverage_upper": outcome["coverage_upper_bound"],
                    f"{stage}_start_used": outcome["used_start_as_result"],
                })
            if a.require_vehicle_check:
                extra["vehicle_screen"] = json.dumps(r["vehicle_screen"])
                extra["flat_vehicle_screen"] = json.dumps(r["flat_vehicle_screen"])
            if r["entrance_status"] is not None:
                outcomes = list(r["entrance_status"].values())
                extra.update({f"entrance_{state}": outcomes.count(state) for state in ENTRANCE_STATES})
                extra["entrance_approach_outcomes"] = json.dumps([
                    {"source_index": approach_indices[index], **outcome}
                    for index, outcome in r["entrance_approach_status"].items()
                ])
            if existing is not None:
                reach = compute_network_access_metrics(
                    b, existing, r["spine_lines"], r["spur_lines"], vehicular_width_m=a.width,
                    entrance_approaches=approaches, protected_barriers=barriers,
                )
                extra.update(access_basis=reach.access_basis, network_reach_30m_share=round(reach.network_reach_share, 4),
                             n_network_unreachable=reach.n_unreachable_buildings,
                             n_without_entrance_evidence=reach.n_buildings_without_entrance_evidence)
            if site is not None and r["status"] in ("OPTIMAL", "FEASIBLE", "PARTIAL"):
                extra.update(civic_impacts(civic_block, r["row_spine"] + r["row_spur"], civic_g))
            w.writerow({**base, "n_buildings": r["n_buildings"], "block_k": r["block_k"],
                        "n_terminals_k2": r["n_terminals_k2"], "n_terminals_k1": r["n_terminals_k1"],
                        "spine_m": round(r["total_vehicular_length_m"], 2),
                        "spur_m": round(r["total_pedestrian_length_m"], 2),
                        "flat_m": round(r["flat_vehicular_length_m"], 2),
                        "lost_m2": round(r["destroyed_area_m2"], 2), "flat_lost_m2": round(r["flat_destroyed_area_m2"], 2),
                        "severe": r["severe_demolitions"], "flat_severe": int(r["flat_severe_demolitions"]),
                        "retrofit": tiers["partial_retrofit"], "flat_retrofit": ftiers["partial_retrofit"],
                        "clip": tiers["facade_clip"], "flat_clip": ftiers["facade_clip"],
                        "k_after_spine": r["k_after_spine"], "k_after_spurs": r["k_after_spurs"],
                        "share_k1": round(r["share_k1"], 4), "served_k1": round(r["served_k1"], 4),
                        "n_street_roots": r["n_street_roots"], "flat_share_k1": r.get("flat_share_k1"),
                        "n_spatially_forbidden_vehicular": r["n_spatially_forbidden_vehicular"],
                        "n_spatially_forbidden_pedestrian": r["n_spatially_forbidden_pedestrian"],
                        "n_screened_out_k1": r["n_screened_out_k1"], "n_screened_out_k2": r["n_screened_out_k2"],
                        "n_unreachable_k1": r["n_unreachable_k1"], "n_frontage_fallback": r["n_frontage_fallback"],
                        "status": r["status"], "stage1_status": r["stage1"]["status"], "stage1_gap": r["stage1"]["gap"],
                        "stage2_status": r["stage2"]["status"], "stage2_gap": r["stage2"]["gap"],
                        "flat_status": r["flat_status"], "flat_gap": r["flat_gap"],
                        "stage1_s": round(r["stage1"]["solve_s"], 2), "stage2_s": round(r["stage2"]["solve_s"], 2),
                        "flat_s": round(r["flat_solve_s"], 2), "terminal_rule": r["terminal_rule"],
                        "n_candidate_edges": r["n_candidate_edges"], **extra,
                        "detached_edges": r["stage1"]["n_detached"] + r["stage2"]["n_detached"] + r["flat_n_detached"]})
            print(f"{row.slum_name} {row.block_id}: k{r['block_k']} spine {r['total_vehicular_length_m']:.0f} + spur "
                  f"{r['total_pedestrian_length_m']:.0f} m vs flat {r['flat_vehicular_length_m']:.0f} m, "
                  f"{r['status']}/{r['flat_status']}, {time.time() - t0:.0f}s", flush=True)
        except Exception as e:                                # record, never silently drop
            w.writerow({**base, "note": f"error: {type(e).__name__}: {e}"[:200]})
            print(f"{row.slum_name} {row.block_id}: ERROR {e}", flush=True)
        fh.flush()
    fh.close()


def result_files(out):
    d = OUT_DIR if pathlib.Path(out).parent == OUT_DIR else pathlib.Path(out).parent
    return sorted(d.glob("hier_blocks*.csv"))


def load_rows(out):
    """Every block's best row across all result CSVs: a solved row beats an error / unmatched row, and among
    solved rows the one with the longest time limit wins (a --retry run supersedes the first pass)."""
    files = result_files(out)
    if not files:
        return pd.DataFrame(columns=COLUMNS)
    dfs = [df.dropna(axis=1, how="all") for f in files if f.stat().st_size for df in [pd.read_csv(f)] if not df.empty]
    if not dfs:
        return pd.DataFrame(columns=COLUMNS)
    d = pd.concat(dfs, ignore_index=True).reindex(columns=COLUMNS)
    d["street_root_mode"] = d.street_root_mode.fillna("boundary")
    d["plan_mode"] = d.plan_mode.fillna("two_tier")
    d["walking_target_basis"] = d.walking_target_basis.fillna("parcel_frontage")
    d["require_vehicle_check"] = d.require_vehicle_check.astype("boolean").fillna(False).astype(bool)
    d["evidence_id"] = d.evidence_id.fillna("none")
    if (d.street_root_mode.nunique() > 1 or d.plan_mode.nunique() > 1 or d.evidence_id.nunique() > 1
            or d.walking_target_basis.nunique() > 1
            or d.require_vehicle_check.nunique() > 1
            or d.vehicle_profile.fillna("").nunique() > 1
            or d.walking_shortcut_budget_m.fillna(0).nunique() > 1
            or d.max_severe.fillna(-1).nunique() > 1):
        raise ValueError("Results with different plan settings or spatial evidence need separate directories")
    d["_solved"] = d.status.notna().astype(int)
    d["_tl"] = pd.to_numeric(d.time_limit_s, errors="coerce").fillna(0)
    d = d.reset_index().sort_values(["_solved", "_tl", "index"], kind="stable")
    return (d.drop_duplicates(["slum_name", "block_id"], keep="last").drop(columns=["_solved", "_tl", "index"])
            .sort_values(["slum_name", "block_id"]).reset_index(drop=True))


def is_pooled(d):
    return (d.status == "OPTIMAL") & d.flat_status.isin(["Optimal", "trivial"])


def summarise(a):
    files = result_files(a.out)
    d = load_rows(a.out)
    solved = d.status.notna()
    ok = d[solved & is_pooled(d)]
    spine_needed = ok[ok.spine_m > 0]
    col = lambda c: ok[c] if c in ok else pd.Series(dtype=float)
    s = dict(
        sources=[str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else str(f) for f in files], commits=sorted(d.commit.dropna().unique().tolist()),
        graphs=sorted(d.graph.dropna().unique().tolist()) if "graph" in d else ["tess"],
        street_root_modes=sorted(d.street_root_mode.dropna().unique()),
        plan_modes=sorted(d.plan_mode.dropna().unique()),
        walking_target_bases=sorted(d.walking_target_basis.dropna().unique()),
        n_rows=len(d), n_not_matched_or_error=int((~solved).sum()),
        n_matched_under_other_id=int(d.note.fillna("").str.startswith("matched as").sum()),
        n_not_proven_optimal=int((solved & ~d.index.isin(ok.index)).sum()), n_blocks_optimal=len(ok),
        not_proven_optimal=[f"{r.slum_name} {r.block_id:g} (k{r.block_k_r3:g}): stage1 {r.stage1_status}, "
                            f"flat {r.flat_status} gap {r.flat_gap:.3f}, limit {r.time_limit_s:g}s"
                            for r in d[solved & ~d.index.isin(ok.index)].itertuples()],
        time_limits_s=sorted(pd.to_numeric(d.time_limit_s, errors="coerce").dropna().unique().tolist()),
        solved_blocks_by_k={k: int(v) for k, v in d[solved].block_k_r3.clip(upper=5).value_counts().items()},
        detached_edges_pooled=int(ok.detached_edges.fillna(0).sum()),          # must be 0: pooled plans are optimal
        detached_edges_all_rows=int(d.detached_edges.fillna(0).sum()),        # time-limit incumbents (dropped from plans)
        n_k_differs_from_r3=int((solved & (d.block_k != d.block_k_r3)).sum()),
        n_blocks_spine_nonempty=len(spine_needed),
        share_k1_all_blocks_is_1=bool((ok.share_k1 == 1.0).all()) if len(ok) else None,
        share_k1_pooled=round(float((ok.share_k1 * ok.n_buildings).sum() / ok.n_buildings.sum()), 4) if len(ok) else None,
        n_unreachable_k1_pooled=int(col("n_unreachable_k1").fillna(0).sum()),
        n_frontage_fallback_pooled=int(col("n_frontage_fallback").fillna(0).sum()),
        max_k_after_spine=int(ok.k_after_spine.max()) if len(ok) else None,
        vehicular_m_hier=round(float(ok.spine_m.sum()), 1), pedestrian_m_hier=round(float(ok.spur_m.sum()), 1),
        vehicular_m_flat=round(float(ok.flat_m.sum()), 1),
        pooled_vehicular_reduction_pct=round(100 * (1 - ok.spine_m.sum() / ok.flat_m.sum()), 1) if len(ok) else None,
        median_block_vehicular_reduction_pct=round(float(np.median(100 * (1 - ok.spine_m / ok.flat_m))), 1)
        if len(ok) else None,
        total_length_change_pct=round(100 * ((ok.spine_m.sum() + ok.spur_m.sum()) / ok.flat_m.sum() - 1), 1)
        if len(ok) else None,
        lost_m2_hier=round(float(ok.lost_m2.sum()), 1), lost_m2_flat=round(float(ok.flat_lost_m2.sum()), 1),
        severe_hier=int(ok.severe.sum()), severe_flat=int(ok.flat_severe.sum()),
        retrofit_hier=int(col("retrofit").fillna(0).sum()), retrofit_flat=int(col("flat_retrofit").fillna(0).sum()),
        clip_hier=int(col("clip").fillna(0).sum()), clip_flat=int(col("flat_clip").fillna(0).sum()),
        tau_demo=sorted(pd.to_numeric(d.tau_demo, errors="coerce").dropna().unique().tolist()) if "tau_demo" in d
        else [0.45],
        median_solve_s_hier=round(float((ok.stage1_s + ok.stage2_s).median()), 2) if len(ok) else None,
        median_solve_s_flat=round(float(ok.flat_s.median()), 2) if len(ok) else None,
    )
    for k in ("k3", "k4", "k5+"):
        g = ok[ok.block_k_r3 == 3] if k == "k3" else ok[ok.block_k_r3 == 4] if k == "k4" else ok[ok.block_k_r3 >= 5]
        s[f"{k}_n"] = len(g)
        s[f"{k}_pooled_vehicular_reduction_pct"] = (round(100 * (1 - g.spine_m.sum() / g.flat_m.sum()), 1)
                                                    if len(g) else None)
    path = OUT_DIR / "summary.json" if pathlib.Path(a.out).parent == OUT_DIR else pathlib.Path(a.out).with_name("summary.json")
    path.write_text(json.dumps(s, indent=2))
    print(json.dumps(s, indent=2))


def main():
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--r3-csv", default=str(ROOT / "results" / "r3" / "bengaluru_r3_k1_best.csv"))
    ap.add_argument("--slums", default=str(ROOT / "data" / "raw" / "bengaluru" / "slum_boundaries.geojson"))
    ap.add_argument("--eligible", action="store_true", help="only slums that pass the site eligibility gate")
    ap.add_argument("--eligible-csv", default=str(ROOT / "results" / "audit" / "bengaluru_eligibility_funnel.csv"))
    ap.add_argument("--site", default=None, help="curated site in data/clean_sites (e.g. dar_tandale)")
    ap.add_argument("--graph", choices=["tess", "medial", "medial-shortcuts", "medial-curves", "hybrid"], default="tess")
    ap.add_argument("--street-roots", choices=["mapped", "boundary"], default="mapped",
                    help="use mapped street ties, or the historical perimeter assumption")
    ap.add_argument("--allowed-area", help="polygon layer covering permitted works and street tie-ins")
    ap.add_argument("--protected-barriers", help="line or polygon layer of hard obstacles (e.g. protected drains)")
    ap.add_argument("--entrance-approaches", help="walking LineStrings digitized from doors towards the road network")
    ap.add_argument("--entrance-targets", action="store_true", help="use mapped door approaches as walking targets")
    ap.add_argument("--pedestrian-only", action="store_true", help="build only walking paths tied to mapped streets")
    ap.add_argument("--walking-shortcut-budget", type=float, default=0.0, metavar="METRES",
                    help="extra walking length to reduce trips without increasing modeled footprint overlap")
    ap.add_argument("--civic", choices=["all", "structures", "none"], default="all",
                    help="--site: which civic anchors are never cut (select_civic)")
    ap.add_argument("--sample", type=int, default=45, help="stratified sample size; 0 = every block")
    ap.add_argument("--max-inaccessible", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--width", type=float, default=4.0)
    ap.add_argument("--ped-width", type=float, default=1.5)
    ap.add_argument("--lambda-area", type=float, default=5.0)
    ap.add_argument("--lambda-demo", type=float, default=50.0)
    ap.add_argument("--max-severe", type=int, help="cap severe footprint impacts across the proposed rights-of-way")
    ap.add_argument("--require-vehicle-check", action=argparse.BooleanOptionalAction, default=None,
                    help="screen vehicle maneuvers and use a walking plan if the spine fails (default for mapped runs)")
    ap.add_argument("--vehicle-profile", choices=VEHICLE_PROFILES,
                    help="select a vehicle screening envelope independently of --width")
    ap.add_argument("--beta-turn", type=float, default=8.0)
    ap.add_argument("--time-limit", type=float, default=120.0, help="seconds per MILP solve")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--out", help="result CSV (default: results/hierarchical/<street-roots>/hier_blocks.csv)")
    ap.add_argument("--summarise", action="store_true")
    ap.add_argument("--blocks", default=None, help='only these blocks: "1,12" (--site) or "SLUM:block,..."')
    ap.add_argument("--retry", action="store_true", help="re-solve only blocks not proven optimal in earlier CSVs")
    ap.add_argument("--prefetch", action="store_true", help="download every sampled slum's data, then exit")
    a = ap.parse_args()
    if a.require_vehicle_check is None:
        a.require_vehicle_check = a.street_roots == "mapped"
    if a.entrance_approaches and a.street_roots != "mapped":
        ap.error("--entrance-approaches requires mapped streets")
    if a.entrance_targets and not a.entrance_approaches:
        ap.error("--entrance-targets requires --entrance-approaches")
    if a.pedestrian_only and a.street_roots != "mapped":
        ap.error("--pedestrian-only requires mapped streets")
    if not np.isfinite(a.walking_shortcut_budget) or a.walking_shortcut_budget < 0:
        ap.error("--walking-shortcut-budget must be finite and nonnegative")
    if a.walking_shortcut_budget and a.street_roots != "mapped":
        ap.error("--walking-shortcut-budget requires mapped streets")
    if a.require_vehicle_check and a.street_roots != "mapped":
        ap.error("--require-vehicle-check requires mapped streets")
    if a.vehicle_profile and (not a.require_vehicle_check or VEHICLE_PROFILES[a.vehicle_profile].width_m > a.width):
        ap.error("--vehicle-profile requires screening and an envelope no wider than --width")
    if a.max_severe is not None and a.max_severe < 0:
        ap.error("--max-severe requires a nonnegative integer")
    if a.out is None:
        run_mode = a.street_roots
        if a.pedestrian_only:
            run_mode += "_pedestrian"
        if a.allowed_area or a.protected_barriers or a.entrance_approaches:
            run_mode += "_evidence"
        if a.entrance_targets:
            run_mode += "_entrance_targets"
        if a.max_severe is not None:
            run_mode += f"_severe_{a.max_severe}"
        if a.require_vehicle_check:
            run_mode += "_vehicle_checked"
        if a.vehicle_profile:
            run_mode += f"_{a.vehicle_profile}"
        if a.graph == "hybrid":
            run_mode += "_hybrid"
        if a.walking_shortcut_budget:
            run_mode += f"_walk_shortcuts_{a.walking_shortcut_budget:g}m"
        a.out = str(OUT_DIR / run_mode / "hier_blocks.csv")
    summarise(a) if a.summarise else run(a)


if __name__ == "__main__":
    main()
