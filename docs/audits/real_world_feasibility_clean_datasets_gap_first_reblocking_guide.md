# Making Reblocking Physically Feasible in the Real World
## Curated Datasets, Site Eligibility Filtering, Gap-First Routing & Feasibility Testing Manual

**Companion Document to:** `ROADMAP_VERIFICATION_AND_UPGRADE_GUIDE.md`  
**Core Problem Solved:** Bridging the gap between *"100% mathematically connected on a centroid Voronoi graph"* and *"a road network an engineer can actually build and a fire truck can actually drive."*

---

# 1. Diagnosis: Why the Current Model Scores 100% Mathematically Yet Fails in Practice

When you apply a pure graph-theoretic Steiner solver to raw administrative slum polygons and satellite footprints, four structural mismatches produce solutions that are mathematically optimal ($0\%$ MIP gap) yet physically unbuildable:

| Failure Mode | What Your Current Pipeline Does | What Happens in the Real World | How We Fix It (Section Reference) |
| :--- | :--- | :--- | :--- |
| **1. Already-Planned Sites** | Runs on all $509$ BBMP polygons using OSM `network_type="drive"`. | Formalized blocks and narrow $2\text{–}3\text{ m}$ paved residential lanes (`living_street`, `service`, `footway`) are invisible to `drive`, so the solver carves new roads across existing houses. | **Site Eligibility Gate** (Section 3) + **Curated Informal Datasets** (Section 2). |
| **2. Noisy / Merged Roof Blobs** | Treats every Google/MS satellite polygon as one equal house. | Adjacent shacks merge into giant blobs ($>150\text{ m}^2$), while sheds and tarps become "houses," corrupting parcel counts and Voronoi seeds. | **Community-Mapped Datasets** (Section 2) + **Footprint Quality Filter** (Section 3). |
| **3. Centroid Voronoi Cuts Through Walls** | Builds candidate roads from Voronoi bisectors of building **centroids**. | When a large building sits next to a small shack, the centroid bisector slashes directly through the large building's roof even when an open alley exists $3\text{ m}$ away. | **Polygon-Boundary Medial-Axis Gap Graph** (Section 4). |
| **4. Zero Physical Constraints** | Optimizes length + binary touch; ignores existing alleys, schools/temples, and turning radius. | Produces zig-zagging "Voronoi spaghetti" that bulldozes permanent civic buildings and contains $90^\circ$ hairpin turns every $4\text{ m}$. | **Alley-Widening Priority + Hard Feasibility Rules** (Section 5 & 6). |

> **Research Reframing Tip:** Do **not** hide this discovery! Showing that prior literature (Brelsford et al. 2018; Soman et al. 2020; Zheng et al. KDD 2023) achieves $100\%$ *topological* connectivity while failing *physical* clearance, drivability, and civic-preservation checks is a **major publishable contribution** in itself.

---

# 2. Proper Real-World Datasets Where Your Model Truly Applies

Stop applying the planner blindly to arbitrary city polygons. Build a **3-tier benchmark portfolio** combining community-mapped ground-truth settlements (where every shack and footpath is real) with strictly filtered Bengaluru blocks.

## 2.1 Recommended Gold-Standard Datasets

| Tier | Dataset / Location | What Makes It Real-World Suitable | Exact Area / Target Neighborhoods | Metric UTM CRS |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1 (Gold Ground Truth)** | **Dar es Salaam — Ramani Huria (Tanzania)** | Over $300,000$ community-mapped individual dwellings, mapped drainage channels, schools, clinics, mosques, and internal footpaths; genuinely dense unplanned interiors with zero vehicular access. | **Tandale**, **Kigogo**, **Msimbazi Valley** | `EPSG:32737` (UTM 37S) |
| **Tier 1 (Gold Ground Truth)** | **Nairobi — Map Kibera & Mathare (Kenya)** | Human-digitized shacks + exact pedestrian footpath networks + building-use tags (`amenity`, `shop`, `school`, `water_point`). Directly validates your Week-6 Kibera audit. | **Kisumu Ndogo**, **Kianda**, **Soweto East**, **Mathare 4A** | `EPSG:32737` (UTM 37S) |
| **Tier 2 (Active Municipal Reblocking)** | **Cape Town Informal Settlements (South Africa)** | Official City of Cape Town GIS portal provides verified informal dwelling footprints, cadastral boundaries, and fire-risk overlays; directly links to KDD 2023 Cape Town 1 & 2. | **Imizamo Yethu**, **Monwabisi Park**, **Khayelitsha (Enkanini)** | `EPSG:32734` (UTM 34S) |
| **Tier 2 (High-$k$ Complexity Filter)** | **Million Neighborhoods (`prclz`) Blocks** | Pre-computed block complexity ($k$-depth) across sub-Saharan Africa. Lets you filter directly for the top $5\%$ most landlocked blocks ($k \ge 5$). | **Freetown (`EPSG:32628`)**, **Monrovia (`EPSG:32629`)**, **Lusaka (`EPSG:32735`)** | City-specific UTM |
| **Tier 3 (Local Capstone Anchor)** | **Filtered Bengaluru Slums (India)** | Keeps your local RVCE/BBMP impact, **strictly after** applying the 4-rule Site Eligibility Gate (Section 3) and visual satellite confirmation to remove already-paved/formalized blocks. | Top $15\text{–}30$ verified high-$k$ unserviced BBMP blocks (e.g., **Sri Ram Nagar**, **Lakshman Rao Nagar**, etc.) | `EPSG:32643` (UTM 43N) |

## 2.2 Step-by-Step Script to Fetch Clean Ground-Truth Data (`scripts/fetch_clean_sites.py`)

Use OSMnx (v2.x) to download **four distinct physical layers** for any clean community-mapped site: (1) drivable external roads, (2) existing narrow alleys/footpaths, (3) individual building footprints, and (4) non-demolishable civic anchors & drains.

```python
# scripts/fetch_clean_sites.py
from pathlib import Path
import geopandas as gpd
import osmnx as ox
from shapely.geometry import box

CLEAN_SITES = {
    "dar_tandale": {
        "bbox": (39.2360, -6.7975, 39.2470, -6.7885),  # (west, south, east, north)
        "crs": "EPSG:32737",
    },
    "nairobi_kibera_kianda": {
        "bbox": (36.7740, -1.3145, 36.7845, -1.3075),
        "crs": "EPSG:32737",
    },
    "cape_town_imizamo_yethu": {
        "bbox": (18.3565, -34.0345, 18.3660, -34.0270),
        "crs": "EPSG:32734",
    },
}

CIVIC_AMENITIES = [
    "school", "kindergarten", "college", "hospital", "clinic",
    "doctors", "pharmacy", "place_of_worship", "toilets",
    "drinking_water", "water_point", "community_centre",
]

def download_site(site_name: str, out_dir: Path = Path("data/clean_sites")):
    cfg = CLEAN_SITES[site_name]
    west, south, east, north = cfg["bbox"]
    poly = box(west, south, east, north)
    target_crs = cfg["crs"]

    site_dir = out_dir / site_name
    site_dir.mkdir(parents=True, exist_ok=True)

    # 1. External Drivable Road Network
    G_drive = ox.graph_from_polygon(poly, network_type="drive", simplify=True)
    _, edges_drive = ox.graph_to_gdfs(G_drive)
    edges_drive.to_crs(target_crs).to_file(site_dir / "roads_drive.gpkg", driver="GPKG")

    # 2. Existing Internal Footpaths, Alleys & Service Lanes
    alley_tags = {"highway": ["footway", "path", "pedestrian", "living_street", "service", "track", "alley"]}
    alleys = ox.features_from_polygon(poly, tags=alley_tags)
    alleys = alleys[alleys.geometry.type.isin(["LineString", "MultiLineString"])]
    alleys.to_crs(target_crs).to_file(site_dir / "existing_alleys.gpkg", driver="GPKG")

    # 3. Individual Building Footprints
    bldgs = ox.features_from_polygon(poly, tags={"building": True})
    bldgs = bldgs[bldgs.geometry.type.isin(["Polygon", "MultiPolygon"])].copy()
    bldgs = bldgs.to_crs(target_crs)
    bldgs["area_m2"] = bldgs.geometry.area
    bldgs = bldgs[bldgs["area_m2"] >= 4.0]  # remove micro-artifacts
    bldgs.to_file(site_dir / "buildings.gpkg", driver="GPKG")

    # 4. Non-Demolishable Civic Anchors & Open Drains
    civic = ox.features_from_polygon(poly, tags={"amenity": CIVIC_AMENITIES})
    if not civic.empty:
        civic.to_crs(target_crs).to_file(site_dir / "civic_anchors.gpkg", driver="GPKG")

    drains = ox.features_from_polygon(poly, tags={"waterway": ["drain", "ditch", "stream", "canal"]})
    if not drains.empty:
        drains.to_crs(target_crs).to_file(site_dir / "waterways.gpkg", driver="GPKG")

    print(f"[{site_name}] Saved {len(bldgs)} buildings, {len(alleys)} alleys, {len(civic)} civic anchors.")

if __name__ == "__main__":
    for name in CLEAN_SITES:
        download_site(name)
```

---

# 3. The 4-Rule Site Eligibility Gate (Stop Running on Already-Planned Blocks)

Before your reblocking solver ever touches a block (especially in Bengaluru's $509$ BBMP polygons), run every candidate block through an automated **Site Eligibility Gate**. Record the exclusion reason for every dropped block so you can report a clean **Data Selection Funnel** in your paper (just like a clinical trial CONSORT diagram).

## 3.1 The 4 Quantitative Eligibility Rules

| Rule | Metric Computed | Rejection Criterion (Drop Block) | Physical Justification |
| :--- | :--- | :--- | :--- |
| **Rule 1: Existing Internal Paved Access** | Length density of mapped `service` / `living_street` / `residential` lanes strictly inside the block interior ($> 5\text{ m}$ from perimeter). | Internal vehicular/service road density $> 80\text{ m/ha}$ **OR** $> 70\%$ of interior buildings already within $15\text{ m}$ of a mapped $\ge 3\text{ m}$ lane. | The block is **already planned/regularized**; cutting new roads here is nonsensical. |
| **Rule 2: Genuine Landlocked Deficit** | Building count $N$, maximum topological depth $k_{\max}$, and share of structures with $k > 1$. | $N < 20$ **OR** $k_{\max} < 3$ **OR** $\text{share}(k > 1) < 30\%$. | Small or shallow blocks ($k \le 2$) already have courtyard access and do not require intrusive reblocking. |
| **Rule 3: Footprint Quality (Anti-Blob Check)** | Median footprint area $\tilde{A}$ and share of giant polygons ($A_i > 250\text{ m}^2$). | $\tilde{A} > 120\text{ m}^2$ **OR** $\text{share}(A_i > 250\text{ m}^2) > 15\%$. | Satellite footprints merged multiple roofs into blobs or captured formal apartments/factories instead of informal dwellings. |
| **Rule 4: Informal Morphology Check** | Built-up area coverage $\rho = \frac{\sum A_i}{A_{\text{block}}}$ and building orientation Shannon entropy $H_\theta$ (across $18$ bins of $10^\circ$ modulo $90^\circ$). | $\rho < 0.20$ (mostly vacant land) **OR** ($H_\theta < 1.2$ AND $\text{mean gap} > 4.0\text{ m}$). | Vacant plots or crisp formal subdivisions with wide setbacks should be planned as greenfield grids, not informal reblocking. |

## 3.2 Implementation (`src/site_eligibility.py`)

```python
# src/site_eligibility.py
import math
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon

def compute_orientation_entropy(buildings_gdf: gpd.GeoDataFrame, n_bins: int = 18) -> float:
    """
    Computes Shannon entropy of dominant building orientations modulo 90 degrees.
    Formal grids cluster tightly around 0 deg (low entropy); organic slums have higher entropy.
    """
    angles = []
    for geom in buildings_gdf.geometry:
        rect = geom.minimum_rotated_rectangle
        coords = list(rect.exterior.coords)
        if len(coords) < 4:
            continue
        dx = coords[1][0] - coords[0][0]
        dy = coords[1][1] - coords[0][1]
        ang = abs(math.degrees(math.atan2(dy, dx))) % 90.0
        angles.append(ang)
    if len(angles) < 5:
        return 0.0
    hist, _ = np.histogram(angles, bins=n_bins, range=(0.0, 90.0))
    probs = hist[hist > 0] / float(np.sum(hist))
    return float(-np.sum(probs * np.log(probs)))

def evaluate_block_eligibility(
    block_poly: Polygon,
    buildings_gdf: gpd.GeoDataFrame,
    internal_lanes_gdf: gpd.GeoDataFrame,
    k_depths: dict,
) -> dict:
    """
    Returns {'eligible': bool, 'reason': str, 'metrics': dict}.
    """
    n_bldgs = len(buildings_gdf)
    block_area_m2 = max(block_poly.area, 1.0)
    block_ha = block_area_m2 / 10000.0
    areas = buildings_gdf.geometry.area.to_numpy()

    # Rule 2: Minimum scale & genuine landlocked depth
    k_vals = list(k_depths.values()) if k_depths else [1]
    k_max = max(k_vals)
    inaccessible_share = sum(1 for k in k_vals if k > 1) / max(len(k_vals), 1)

    # Rule 3: Footprint sanity
    median_area = float(np.median(areas)) if n_bldgs > 0 else 0.0
    giant_share = float(np.mean(areas > 250.0)) if n_bldgs > 0 else 1.0

    # Rule 1: Existing internal vehicular/service lane density
    interior_zone = block_poly.buffer(-5.0)
    internal_len_m = 0.0
    if not interior_zone.is_empty and internal_lanes_gdf is not None and not internal_lanes_gdf.empty:
        clipped = internal_lanes_gdf.geometry.intersection(interior_zone)
        internal_len_m = float(clipped.length.sum())
    lane_density_m_per_ha = internal_len_m / max(block_ha, 1e-4)

    # Rule 4: Density & informal morphology
    built_ratio = float(np.sum(areas) / block_area_m2) if n_bldgs > 0 else 0.0
    orient_entropy = compute_orientation_entropy(buildings_gdf)

    metrics = {
        "n_bldgs": n_bldgs,
        "k_max": k_max,
        "inaccessible_share": round(inaccessible_share, 3),
        "median_area_m2": round(median_area, 1),
        "giant_blob_share": round(giant_share, 3),
        "internal_lane_m_per_ha": round(lane_density_m_per_ha, 1),
        "built_ratio": round(built_ratio, 3),
        "orientation_entropy": round(orient_entropy, 3),
    }

    if n_bldgs < 20 or k_max < 3 or inaccessible_share < 0.30:
        return {"eligible": False, "reason": "RULE2_LOW_DEPTH_OR_SMALL", "metrics": metrics}
    if lane_density_m_per_ha > 80.0:
        return {"eligible": False, "reason": "RULE1_ALREADY_SERVICED", "metrics": metrics}
    if median_area > 120.0 or giant_share > 0.15:
        return {"eligible": False, "reason": "RULE3_MERGED_FOOTPRINTS_OR_FORMAL", "metrics": metrics}
    if built_ratio < 0.20:
        return {"eligible": False, "reason": "RULE4_LOW_DENSITY_VACANT", "metrics": metrics}

    return {"eligible": True, "reason": "PASS", "metrics": metrics}
```

---

# 4. Gap-First Routing: Replacing Centroid Voronoi with the Medial-Axis Skeleton

This is the single biggest algorithmic change for real-world usability.

## 4.1 Why Centroid Voronoi Fails vs. Why Medial-Axis Succeeds

* **Old Approach (Centroid Voronoi):** Places $1$ seed point at each building's centroid $c_i$. The bisector between a $100\text{ m}^2$ building and a $15\text{ m}^2$ shack sits closer to the small shack's wall—often slicing straight through the $100\text{ m}^2$ building's interior!
* **New Approach (Boundary-Sampled Medial-Axis Skeleton):**
  1. Sample points every $\Delta s = 1.5\text{ m}$ along the **exterior walls** of every building polygon $B_i$ and along the block boundary $\partial \Omega$.
  2. Compute the 2D Voronoi diagram of all wall points.
  3. Discard every Voronoi edge that lies **inside** any building polygon or outside the block boundary.
  4. The surviving edges form the exact **Medial Axis of the unbuilt void space**: every candidate edge runs down the exact centerline of real open gaps and alleys between walls!
  5. Compute the true physical **Clearance Width** of every candidate edge $e$:
     $$w_{\text{gap}}(e) = 2 \cdot \min_{p \in e, \; B_i \in \mathcal{B}} \text{dist}(p, B_i)$$
  6. **Connectivity Bridge Safeguard:** If two shacks physically touch (zero gap), the pure void skeleton could split into multiple disconnected components. Whenever that happens, insert **minimum-length bridge edges** (tagged `edge_type="wall_bridge"`, $w_{\text{gap}} = 0$) only across the narrowest points needed to reconnect disconnected components, with a steep penalty in the solver.

## 4.2 Ready-to-Drop Python Implementation (`src/medial_graph.py`)

```python
# src/medial_graph.py
import numpy as np
import networkx as nx
from scipy.spatial import Voronoi
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

def sample_polygon_boundary(poly: Polygon, step_m: float = 1.5) -> list[tuple[float, float]]:
    """Densely samples points along a polygon's exterior ring."""
    ring = poly.exterior
    length = ring.length
    n_pts = max(4, int(np.ceil(length / step_m)))
    dists = np.linspace(0.0, length, n_pts, endpoint=False)
    return [(ring.interpolate(d).x, ring.interpolate(d).y) for d in dists]

def build_medial_axis_gap_graph(
    block_poly: Polygon,
    buildings_gdf,
    existing_alleys_gdf=None,
    sample_step_m: float = 1.5,
    snap_tol_m: float = 0.25,
) -> nx.Graph:
    """
    Constructs a gap-first candidate road graph whose edges follow the true
    centerlines of open space between building walls, annotated with exact
    physical clearance width w_gap (meters) and existing-alley overlap flags.
    """
    bldg_geoms = list(buildings_gdf.geometry)
    bldg_union = unary_union(bldg_geoms)
    prep_bldgs = prep(bldg_union)
    prep_block = prep(block_poly)
    bldg_tree = STRtree(bldg_geoms)

    # 1. Collect dense wall points from all buildings + block boundary
    pts = sample_polygon_boundary(block_poly, step_m=sample_step_m * 1.5)
    for geom in bldg_geoms:
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for p in polys:
            pts.extend(sample_polygon_boundary(p, step_m=sample_step_m))

    pts_arr = np.unique(np.round(np.asarray(pts), 3), axis=0)
    vor = Voronoi(pts_arr)

    # Prepare optional existing alley buffer (2.0m corridor match)
    alley_zone = None
    if existing_alleys_gdf is not None and not existing_alleys_gdf.empty:
        alley_zone = prep(unary_union(existing_alleys_gdf.geometry).buffer(2.0))

    G = nx.Graph()
    node_map = {}

    def get_node_id(xy):
        key = (round(xy[0] / snap_tol_m) * snap_tol_m, round(xy[1] / snap_tol_m) * snap_tol_m)
        if key not in node_map:
            nid = len(node_map)
            node_map[key] = nid
            G.add_node(nid, x=key[0], y=key[1], pos=key)
        return node_map[key]

    # 2. Extract strictly unbuilt Voronoi ridge segments inside the block
    for v1, v2 in vor.ridge_vertices:
        if v1 < 0 or v2 < 0:
            continue
        p1, p2 = vor.vertices[v1], vor.vertices[v2]
        line = LineString([p1, p2])
        if line.length < 0.2:
            continue
        if not prep_block.contains(line):
            continue
        # Reject segments inside building interiors
        if prep_bldgs.intersects(line):
            continue

        u = get_node_id(p1)
        v = get_node_id(p2)
        if u == v:
            continue

        # Exact physical clearance width w_gap = 2 * distance to nearest wall
        nearest_idx = bldg_tree.nearest(line)
        min_wall_dist = float(line.distance(bldg_geoms[nearest_idx]))
        w_gap = round(2.0 * min_wall_dist, 3)

        # Check if edge follows an existing pedestrian alley/footpath
        is_existing_alley = bool(alley_zone is not None and alley_zone.intersects(line))

        # Check if either endpoint touches the block perimeter (external street gateway)
        on_boundary = (block_poly.exterior.distance(Point(p1)) < 1.5) or (
            block_poly.exterior.distance(Point(p2)) < 1.5
        )

        G.add_edge(
            u, v,
            geometry=line,
            length_m=float(line.length),
            w_gap_m=w_gap,
            is_existing_alley=is_existing_alley,
            edge_type="void_medial",
            is_gateway_edge=on_boundary,
        )

    # 3. Simplify degree-2 micro-chains while preserving geometry & min clearance
    return _merge_short_degree2_chains(G, min_seg_len_m=2.0)

def _merge_short_degree2_chains(G: nx.Graph, min_seg_len_m: float = 2.0) -> nx.Graph:
    """
    Contracts tiny Voronoi stair-step vertices of degree 2 into clean polyline edges
    so HiGHS sees 5x-10x fewer variables and straighter corridors.
    """
    H = G.copy()
    changed = True
    while changed:
        changed = False
        for node in list(H.nodes()):
            if node not in H or H.degree(node) != 2:
                continue
            nbrs = list(H.neighbors(node))
            if len(nbrs) != 2 or nbrs[0] == nbrs[1]:
                continue
            e1 = H[nbrs[0]][node]
            e2 = H[node][nbrs[1]]
            if e1["length_m"] + e2["length_m"] > 12.0:
                continue
            if e1["is_existing_alley"] != e2["is_existing_alley"]:
                continue
            if H.has_edge(nbrs[0], nbrs[1]):
                continue
            # Merge geometries cleanly
            p0 = H.nodes[nbrs[0]]["pos"]
            pm = H.nodes[node]["pos"]
            p2 = H.nodes[nbrs[1]]["pos"]
            merged_line = LineString([p0, pm, p2]).simplify(0.35, preserve_topology=True)
            H.add_edge(
                nbrs[0], nbrs[1],
                geometry=merged_line,
                length_m=float(merged_line.length),
                w_gap_m=min(e1["w_gap_m"], e2["w_gap_m"]),
                is_existing_alley=e1["is_existing_alley"],
                edge_type=e1["edge_type"],
                is_gateway_edge=e1["is_gateway_edge"] or e2["is_gateway_edge"],
            )
            H.remove_node(node)
            changed = True
    return H
```

---

# 5. Making Routes Physically Feasible Inside the HiGHS MILP Solver

Upgrade your objective and constraints in `src/exact_steiner.py` so the solver **cannot** return an unbuildable network and label it `"100% Optimal"`.

## 5.1 Four Physical Feasibility Rules Encoded Directly in Math

1. **Alley-Widening Priority (Discount Real Footpaths):**
   Multiply edge construction length $c_e$ by an alley-reuse weight $\eta_e$:
   $$\tilde{c}_e = \eta_e \cdot c_e, \quad \eta_e = \begin{cases} 0.50 & \text{if } e \text{ follows an existing OSM alley/footpath} \\ 0.75 & \text{if } w_{\text{gap}}(e) \ge 2.0\text{ m (wide natural open gap)} \\ 1.00 & \text{if } 0.5\text{ m} \le w_{\text{gap}}(e) < 2.0\text{ m} \\ 3.00 & \text{if } w_{\text{gap}}(e) < 0.5\text{ m (forced squeeze / wall bridge)} \end{cases}$$
   *Result:* The solver organically **widens existing community footpaths** first instead of cutting arbitrary paths through housing clusters.

2. **Hard Non-Demolishable Civic Anchors & Drains ($x_e = 0$):**
   For every edge $e \in E$, check if its statutory buffer $\mathcal{B}_w(e)$ intersects any protected civic anchor (school, clinic, mosque/temple, public toilet, water point, open drain, or concrete multi-story structure $> 150\text{ m}^2$).
   * **Hard Mode (Default):** Fix $x_{uv} = x_{vu} = 0$ (prune edge before solve).
   * **Feasibility Diagnostic:** If pruning makes a terminal unreachable at $w = 6.0\text{ m}$, **do not cheat**—log `"INFEASIBLE_AT_6M_WITHOUT_CIVIC_LOSS"` and automatically test $w = 4.0\text{ m}$ or $k \le 2$. Reporting *"Block X is physically infeasible at $6\text{ m}$ without demolishing a school, but $100\%$ feasible at $4\text{ m}$"* is pure gold for urban planning reviewers!

3. **Area-Weighted & Livable-Residual Displacement (Replaces Binary Touch):**
   For every edge $e$ (using flat caps `cap_style=2`) and building $i$ with area $A_i$:
   $$\alpha_{i,e} = \frac{\text{Area}\big(B_i \cap \mathcal{B}_w(e)\big)}{A_i}$$
   Classify **True Uninhabitable Demolition** ($d_i = 1$) only when $\alpha_i \ge 0.45$ **OR** remaining usable footprint $A_i(1 - \alpha_i) < 12\text{ m}^2$:
   $$\min \left( \sum_{e \in E} \tilde{c}_e x_e + \lambda_{\text{area}} \sum_{i \in \mathcal{B}} A_i z_i + \lambda_{\text{demo}} \sum_{i \in \mathcal{B}} d_i + \beta_{\text{turn}} \sum_{(e_1, e_2)} p_{\theta}(e_1, e_2) t_{e_1, e_2} \right)$$
   where $z_i \ge \alpha_{i,e} x_e$ tracks fractional area loss and $t_{e_1, e_2} \ge x_{e_1} + x_{e_2} - 1$ penalizes sharp turns ($\theta > 45^\circ$) using only continuous variables (zero extra integer overhead).

4. **Two-Tier Hierarchical Network ($4\text{ m}$ Spine + $1.5\text{ m}$ Footpath Spurs):**
   * **Stage 1:** Route a smooth, drivable $4.0\text{ m}$ (or $6.0\text{ m}$) vehicular spine to reach $k \le 2$ (and $\le 30\text{ m}$ network hose distance).
   * **Stage 2:** Connect the remaining $k = 2$ dwellings to the Stage 1 spine via $1.5\text{ m}$ pedestrian/water/sewer spurs along existing gaps ($w_{\text{gap}} \ge 1.0\text{ m}$).

---

# 6. Separating "Mathematical Connectivity" from "Physical Feasibility"

Stop showing a single `"100% Connected"` column. Present **two side-by-side scorecards** so teachers and reviewers immediately see the dramatic jump from *"toy graph math"* to *"buildable engineering"*:

| Metric | Old Centroid-Voronoi Model (v1) | New Gap-First Feasible Model (v2) | Pass Threshold for "Real-World Usable" |
| :--- | :---: | :---: | :---: |
| **Topological Connectivity** | $100\%$ *(misleading)* | $100\%$ *(or honest infeasibility flag)* | $100\%$ of eligible terminals |
| **Physical Feasibility Rate** *(passes clearance + civic + turning checks)* | Low *(report exact %)* | **High** *(target $\ge 85\%$)* | $\ge 80\%$ of planned corridors |
| **Existing Alley Reuse Rate** *(share of road following mapped paths/gaps $\ge 1.5\text{ m}$)* | Low *(cuts across interiors)* | **High** *(widens real alleys)* | Maximize |
| **Civic Anchors Preserved** *(schools/clinics/drains untouched)* | Unchecked | **$100\%$** *(hard constraint)* | Strictly $100\%$ |
| **True Severe Demolitions** *($\ge 45\%$ loss or $< 12\text{ m}^2$ left)* | High | **Minimized** *(Pareto optimal)* | Report exact count + $\text{m}^2$ lost |
| **Turning-Radius Compliance** *($R_k \ge 5.5\text{ m}$ for mini fire tender)* | Low *(Voronoi zig-zag)* | **High** *(turn-penalized + smoothed)* | $\ge 85\%$ of junctions |

---

# 7. Step-by-Step Implementation & Testing Protocol

Follow this exact 5-step workflow to build, test, and visually prove the upgraded system.

## Step 1: Download & Inspect 3 Gold-Standard Blocks + Filter Bengaluru
```bash
# 1. Fetch clean community-mapped sites (Dar es Salaam, Kibera, Cape Town)
python scripts/fetch_clean_sites.py

# 2. Run the 4-rule Site Eligibility Gate across all 509 Bengaluru BBMP polygons
#    Save the exclusion audit funnel to results/audit/bengaluru_eligibility_funnel.csv
python scripts/run_eligibility_gate.py --city bengaluru --out results/audit/bengaluru_eligibility_funnel.csv
```
**Checkpoint 1:** Open `bengaluru_eligibility_funnel.csv`. You should see exact counts for how many BBMP polygons were dropped due to `RULE1_ALREADY_SERVICED`, `RULE2_LOW_DEPTH_OR_SMALL`, `RULE3_MERGED_FOOTPRINTS_OR_FORMAL`, and `RULE4_LOW_DENSITY_VACANT`. Pick the top $5$ `PASS` Bengaluru blocks and inspect them on Google Satellite imagery to confirm they are genuinely unplanned informal settlements.

## Step 2: Build & Compare Centroid Voronoi vs. Medial-Axis Gap Graph
Run both graph builders on **one Dar es Salaam (Tandale) block**, **one Kibera (Kianda) block**, and **one filtered Bengaluru block**. Compare:
1. Share of candidate edges lying completely inside unbuilt void space ($100\%$ for Medial-Axis void layer vs. low for Centroid Voronoi).
2. Median edge clearance width $w_{\text{gap}}$ (meters).
3. Overlap with real mapped footpaths (`is_existing_alley`).

## Step 3: Run Automated Feasibility & Invariant Tests (`tests/test_physical_feasibility.py`)
Create this test file and run `pytest -v tests/test_physical_feasibility.py`. **Every single test must pass before generating paper figures.**

```python
# tests/test_physical_feasibility.py
import pytest
import geopandas as gpd
from shapely.geometry import Polygon, LineString
from src.site_eligibility import evaluate_block_eligibility
from src.medial_graph import build_medial_axis_gap_graph

def test_eligibility_gate_rejects_already_planned_block():
    """A block bisected by formal internal streets must be rejected by Rule 1."""
    block = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])  # 1 hectare
    # 25 small houses
    bldgs = gpd.GeoDataFrame(
        geometry=[Polygon([(x, y), (x + 6, y), (x + 6, y + 6), (x, y + 6)])
                  for x in range(10, 85, 15) for y in range(10, 85, 15)]
    )
    # Two 90m internal paved streets -> 180 m/ha (> 80 m/ha threshold)
    lanes = gpd.GeoDataFrame(
        geometry=[LineString([(5, 50), (95, 50)]), LineString([(50, 5), (50, 95)])]
    )
    k_depths = {i: 3 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, lanes, k_depths)
    assert res["eligible"] is False
    assert res["reason"] == "RULE1_ALREADY_SERVICED"

def test_eligibility_gate_rejects_merged_satellite_blobs():
    """Blocks with giant merged polygons (median > 120 m2) must be rejected by Rule 3."""
    block = Polygon([(0, 0), (150, 0), (150, 150), (0, 150)])
    # 20 giant 20x15m (300 m2) merged blobs
    bldgs = gpd.GeoDataFrame(
        geometry=[Polygon([(x, y), (x + 20, y), (x + 20, y + 15), (x, y + 15)])
                  for x in range(5, 125, 25) for y in range(5, 105, 25)]
    )
    k_depths = {i: 3 for i in range(len(bldgs))}
    res = evaluate_block_eligibility(block, bldgs, None, k_depths)
    assert res["eligible"] is False
    assert res["reason"] == "RULE3_MERGED_FOOTPRINTS_OR_FORMAL"

def test_medial_axis_edges_never_cut_through_building_interiors():
    """
    Core Geometric Invariant: Every 'void_medial' edge must lie strictly outside
    building interiors and report non-negative wall clearance w_gap_m >= 0.
    """
    block = Polygon([(0, 0), (60, 0), (60, 40), (0, 40)])
    # Large building next to a small shack with a clear 4m alley between them (x=25..29)
    large_bldg = Polygon([(5, 5), (25, 5), (25, 35), (5, 35)])
    small_shack = Polygon([(29, 15), (35, 15), (35, 21), (29, 21)])
    bldgs = gpd.GeoDataFrame(geometry=[large_bldg, small_shack])

    G = build_medial_axis_gap_graph(block, bldgs, sample_step_m=1.5)
    assert G.number_of_edges() > 0

    for _, _, data in G.edges(data=True):
        if data["edge_type"] == "void_medial":
            line = data["geometry"]
            assert not line.intersects(large_bldg)
            assert not line.intersects(small_shack)
            assert data["w_gap_m"] >= 0.0

def test_civic_anchor_hard_lockout(sample_tandale_block):
    """
    Core Feasibility Invariant: Planned road polygons must have ZERO overlap
    with protected civic anchors (schools, clinics, mosques, water points).
    """
    plan = solve_feasible_reblocking(sample_tandale_block, width=4.0, protect_civic=True)
    if plan["status"] == "OPTIMAL":
        road_poly = plan["corridor_polygon"]
        for anchor in sample_tandale_block.civic_anchors.geometry:
            assert road_poly.intersection(anchor).area < 1e-3

def test_alley_widening_preference(sample_tandale_block):
    """
    Alley-priority routing must reuse strictly >= existing footpath length
    compared to naive unguided shortest Steiner routing.
    """
    naive = solve_feasible_reblocking(sample_tandale_block, width=4.0, alley_discount=1.0)
    guided = solve_feasible_reblocking(sample_tandale_block, width=4.0, alley_discount=0.5)
    assert guided["alley_reuse_pct"] >= naive["alley_reuse_pct"]
```

## Step 4: Visual "Civil Engineer Sanity Check" (Do This Before Showing Teachers!)
For your 3 hero demo blocks (**Tandale**, **Kibera Kianda**, and **1 filtered Bengaluru block**), overlay your v1 (Centroid Voronoi) and v2 (Medial-Axis + Feasibility) outputs side-by-side directly onto **high-resolution satellite imagery** and verify all 5 visual checks:
1. **No phantom roads on existing streets:** Does the satellite photo confirm the block truly lacks internal vehicular access?
2. **Roads follow real gaps:** Do the cyan/navy vehicular corridors visually trace the open dirt paths between actual roofs instead of slicing across large roofs?
3. **4-Color Severity Honesty:** Are minor roof-edge clips colored **Soft Amber ($<20\%$)** rather than alarming Crimson Red, reserving **Crimson Red ($\ge 45\%$ or $<12\text{ m}^2$)** strictly for true full demolitions?
4. **Civic Landmarks Highlighted:** Are schools, temples/mosques, clinics, and water points drawn with distinct **Blue Star / Shield icons** showing the road cleanly bends around them?
5. **Drivable Smoothness:** Can you visually trace a truck driving from the external perimeter street all the way down the smoothed spine without hitting a sharp zig-zag hairpin?

## Step 5: Export to QGIS / GeoJSON for Real-World Proof of Usage
Add a 5-line export at the end of your solver so any output saves a ready-to-open GIS package (`plan_export.gpkg`) containing 4 clean layers:
- `vehicular_spine_4m` (smoothed drivable carriageway polygon + centerline)
- `pedestrian_spurs_1_5m` (utility & address lane lines)
- `building_impact_tiers` (every dwelling tagged with exact `area_m2`, `overlap_m2`, `overlap_pct`, `remaining_m2`, and `tier`)
- `protected_civic_anchors` (preserved community structures)

Opening that `.gpkg` live in **QGIS** (or your Streamlit/HTML viewer) over Google Satellite imagery during your faculty defense immediately proves your tool is no longer an abstract math script—it is a **real-world urban planning decision-support engine**.