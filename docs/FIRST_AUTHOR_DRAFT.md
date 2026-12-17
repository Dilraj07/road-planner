# What Does a Street Cost? Displacement-Aware, Vehicle-Screened Street Access Planning for Informal Settlements

**Target Venue:** Taylor & Francis Urban Planning Journal (e.g., *Planning Practice & Research* / *Journal of Urban Design* / *Urban Policy and Research*)  
**Draft Status:** First-Author Draft (Simple English, Audit-Verified)  
**Authors:** [First Author Name]^1\*, [Co-Author 2]^1, [Co-Author 3]^1, [Co-Author 4]^1, [Faculty Advisor]^1  
^1 Department of Computer Science and Engineering (AI & Machine Learning), RV College of Engineering, Bengaluru, India  
\*Corresponding author: [email@rvce.edu.in] | ORCID: [0000-0000-0000-0000]

---

## Abstract

When planners design new streets inside an informal settlement, every metre of road takes up space. If a road is too narrow, fire trucks and ambulances cannot enter. If a road is wide enough for emergency vehicles, it can overlap homes and force people to move. Most automated street-planning tools draw roads as zero-width lines, place candidate routes using building centres that cut across large roofs, or treat the outside boundary of a study area as if it were already a connected street. In this paper, we present an end-to-end, displacement-aware street access planning framework and test it across synthetic geometry checks, published benchmark windows, citywide inventories in Bengaluru (India) and Freetown (Sierra Leone), civic-constrained blocks in Dar es Salaam (Tanzania), and a historical pilot in Mshini Wam (Cape Town, South Africa). Our pipeline combines a four-rule site eligibility screen, an exterior wall-sampled void-space medial-axis candidate graph, exact Group Steiner Mixed-Integer Linear Programming (MILP) with exact union footprint-loss accounting, four-tier architectural damage levels, collision-aware elastic-band corridor smoothing, and vehicle maneuver screening. On the four published benchmark windows, exact Steiner optimization proves optimal shortest networks in 0.3 to 42.6 seconds, compared with 10.7 hours of training for deep reinforcement learning on a single window, while generating shorter connection networks at first full access. Across 335 Bengaluru slums (2,163 blocks), penalizing building overlap avoids 1,695 any-overlap structure intersections at 4.0 m width for 5.9 km (+3.5%) of extra road length, whereas widening roads from 4.0 m to 6.0 m increases severe (≥50%) edge-level overlaps 6.78-fold (from 385 to 2,612). On 48 jointly optimal Bengaluru blocks, a two-tier design (4.0 m vehicle spine plus 1.5 m walking spurs) cuts vehicular road length by 36.6% and modelled footprint loss from 15,674.4 m² to 10,940.9 m² compared with flat 4.0 m roads. Finally, matched tests in Bengaluru (Sri Ram Nagar and JCW Nagar) and Mshini Wam show that switching from assumed boundary connections to mapped street tie-ins and vehicle maneuver screening exposes sharp bends, bad junctions, and dead-end violations—rejecting unworkable vehicle spines and returning walking-only plans with visible unserved gaps for field review.

**Keywords:** informal settlements; urban reblocking; street connectivity; emergency vehicle access; Group Steiner optimization; spatial decision support

---

## 1. Introduction

More than 1.16 billion people live in informal settlements around the world (UN-Habitat, 2026). Many of these neighbourhoods grew without formal street grids. Homes are packed closely together, and interior houses often sit several plots away from any paved road. Without street access, fire tenders and ambulances cannot reach the interior during emergencies, and cities struggle to lay water pipes, sewers, or drainage lines (Brelsford et al., 2018, 2019; Bettencourt & Marchio, 2025).

Urban *reblocking* tries to solve this problem by opening a small network of lanes and roads inside an existing settlement so that every home can reach a street. Earlier computational studies framed reblocking as a network design problem on parcel maps (Brelsford et al., 2018, 2019; Soman et al., 2020), and recent work has used Deep Reinforcement Learning (DRL) to place road segments one by one (Zheng et al., 2023). In practice, however, turning a computer-generated line map into a usable urban plan runs into four everyday problems:

1. **Candidate lines can cut through buildings.** Many automated tools build candidate roads from *centroid Voronoi* diagrams, which draw bisectors halfway between building centres. When a large building sits next to a small shack, the midpoint lies inside the large building's roof, even when an open dirt alley sits right beside it.
2. **Line length is not the whole cost.** A road is not a zero-width line. At 4.0 m or 6.0 m wide, a new road overlaps real structures. Planners need to know how much building area is touched, whether a building only loses a small front porch or faces full demolition, and how much of that overlap can be avoided by choosing slightly longer routes.
3. **Smooth curves and vehicle turns matter.** Raw graph paths have sharp zigzags that a fire truck cannot turn around. At the same time, simple geometric smoothing (like blind corner cutting) pulls curved corners inward into the very corner houses that the optimizer worked hard to spare.
4. **Assumed street connections hide real failures.** If a planner assumes the outer border of a polygon is a drivable road, it can claim 100% access even when new lines end in open dirt, cross a drain, or fail to meet a real mapped street at a safe turning angle.

In this paper, we ask a simple, practical question: **At a given road width, how many structures end up inside new access corridors, how much of that overlap can smarter routing and two-tier design avoid, and what happens when proposed plans are checked against mapped streets and real vehicle turning rules?**

To answer this, we built and audited an end-to-end reblocking workflow (`src/reblock_core.py`, `src/medial_graph.py`, `src/exact_steiner.py`, `src/hierarchical_plan.py`, `src/geometry_audit.py`, and `src/site_eligibility.py`). Rather than claiming that any algorithm replaces field engineers or community negotiation, we treat the software as a transparent screening and decision-support tool. Following a strict internal research audit, every number reported in this paper is traced to frozen scripts and committed outputs, and we separate synthetic geometry demonstrations from real-city inventories and historical imagery pilots.

---

## 2. Related Work and Planning Standards

### 2.1 Algorithmic Reblocking and Access Depth

Brelsford et al. (2018, 2019) introduced a topological measure of settlement isolation called *block complexity* or *layer depth* ($k$). A parcel on an existing road has depth $k = 1$; a parcel behind it has depth $k = 2$, and so on. Using morphological tessellation on building footprints, they showed how minimal street extensions can reduce parcel depth across entire neighbourhoods. Soman et al. (2020) scaled this idea (`prclz`) to millions of OpenStreetMap (OSM) blocks across 120 low- and middle-income countries, estimating that Freetown and Monrovia need "several additional hundreds of kilometers" of new access lanes to bring all parcels to $k \le 2$. Bettencourt and Marchio (2025) measured infrastructure deficits across 9.8 million blocks in sub-Saharan Africa using the same depth metric.

While these studies mapped the scale of the access gap, they treated roads mainly as zero-width topological links or down-weighted narrow gaps heuristically, without reporting physical building overlaps at statutory road widths or testing whether vehicles can turn into the proposed lanes. Parallel work in highway and railway alignment optimization has long included right-of-way and demolition area inside mixed-integer linear programs (e.g., Jha & Schonfeld, 2000), and recent decision-support work in Yaoundé, Cameroon, uses multi-criteria and GIS resource-allocation tools to weigh rehabilitation against clearance (Fandjio Yonzou et al., 2024). Our work brings explicit union-based overlap accounting, four-tier architectural severity, and vehicle maneuver checks directly into informal-settlement Group Steiner reblocking.

### 2.2 Learned vs. Exact Combinatorial Optimization

Zheng et al. (2023) proposed a deep reinforcement learning (DRL) planner that builds slum road layouts step by step on a parcel graph. They compared DRL against greedy, random, minimum-spanning-tree, and genetic-algorithm baselines, but not against an exact Group Steiner solver—the formal mathematical statement of minimum-cost street access. As Accorsi et al. (2022) note, machine-learning solvers for combinatorial problems should be tested against strong mathematical programming baselines with optimality gaps reported. In this study, we run a head-to-head comparison on the exact four benchmark windows from Zheng et al. (2023) using the HiGHS branch-and-cut solver (Huangfu & Hall, 2018) and compare bi-objective heuristic fronts against exact $\varepsilon$-constraint optima (Leitner et al., 2015).

### 2.3 Statutory Road Widths and Fire Access Codes

To ground our corridor widths and geometry checks in real municipal standards, we parameterize our models using three published references:
* **City of Cape Town Community Fire Safety By-law (2002), Section 12:** Requires a minimum 4.0 m fire-lane width (with vertical clearance and turnaround provisions for long cul-de-sacs over 90 m). For our *Mini Fire Tender* screen, we pair this 4.0 m width with a 3.6 m wheelbase and 5.5 m minimum turning radius as scenario engineering parameters.
* **National Building Code of India (NBC 2016), Part 4:** Specifies a 6.0 m access road width for standard fire tenders (paired in our *Heavy Fire Engine* profile with a 4.8 m wheelbase and 9.0 m turning radius).
* **International Fire Code (IFC 2021), Section 503:** Sets a 6.1 m (20 ft) apparatus road width and limits dead-end fire access roads without approved turnarounds to 45.7 m (150 ft; screened at 45.0 m in our pipeline).

We also test a 3.0 m *Compact Ambulance* profile (2.4 m wheelbase, 4.0 m turning radius) and a 1.5 m pedestrian/utility lane width for two-tier planning. Throughout this paper, these turning radii and dead-end checks act as planar geometric screens; actual site approval still depends on road grade, surface strength, overhead wires, drainage, and local authority review.

---

## 3. Methodology

Figure 1 summarizes the overall pipeline, from raw building footprints and street maps to optimization, smoothing, and vehicle checks.

```
[1] Raw Footprints, Block Outline & Mapped Streets (UTM Metric CRS)
        │
        ▼
[2] 4-Rule Physical Feasibility Site Gate (src/site_eligibility.py)
        │  Filters out already-serviced, shallow, merged-blob, or formal blocks
        ▼
[3] Candidate Graph Generation
        ├── Tessellation Boundary Graph (src/reblock_core.py, for R2/R3 scale)
        └── Wall-Sampled Void-Space Medial Axis (src/medial_graph.py, + bridges)
        │
        ▼
[4] Exact Group Steiner Optimization (HiGHS MILP, src/exact_steiner.py)
        ├── Version 1: Length + structure hit count (R1 / R2 exact check)
        └── Version 2: Length + exact union loss atoms + severe demo + turn penalty
            (Two-Tier Hierarchy: 4.0 m vehicle spine -> 1.5 m pedestrian spurs)
        │
        ▼
[5] Elastic-Band Smoothing & Vehicle Maneuver Screen (src/geometry_audit.py)
        ├── Wall-repulsion curve smoothing (pinned endpoints)
        ├── 3 m chord Menger curvature & swept-path off-tracking widening
        ├── IFC 45 m dead-end check & 4-tier building impact scorecard
        └── Fallback to walking-only plan if vehicle spine fails screen
```

### 3.1 Spatial Preprocessing and Block Depth ($k$)

All spatial layers are projected into the local metric Universal Transverse Mercator (UTM) coordinate system (for example, `EPSG:32643` for Bengaluru, `EPSG:32628` for Freetown, `EPSG:32737` for Dar es Salaam, and `EPSG:32734` for Cape Town). Building footprints are cleaned and assigned to street-enclosed blocks. Using `momepy`, we compute a morphological tessellation that partitions each block into approximate parcel cells around every footprint. A cell sharing at least 1.0 m of boundary with a street receives layer depth $k = 1$; cells sharing at least 1.0 m with a $k = 1$ cell receive $k = 2$, and so on (`parcel_depth` in `src/reblock_core.py`).

### 3.2 Four-Rule Site Eligibility Gate

Citywide administrative slum boundaries often include neighbourhoods that already have paved lanes, open vacant land, or merged satellite footprints where separate houses are fused into one giant polygon. To prevent these artefacts from distorting benchmarks, `src/site_eligibility.py` defines four screening rules:
1. **Rule 1 (Already Serviced):** Excludes blocks with more than 80 m/ha of internal lanes (>5 m inside the perimeter) or more than 70% of buildings within 15 m of existing lanes.
2. **Rule 2 (Genuine Landlocked Deficit):** Requires at least 20 buildings ($N \ge 20$), maximum depth $k_{\max} \ge 3$, and at least 30% of buildings at $k > 1$.
3. **Rule 3 (Footprint Anti-Blob Filter):** Rejects poorly segmented masks where median footprint area exceeds 120 m² or polygons larger than 250 m² exceed 15% of all footprints (in the documented specification, large merged blobs >250–300 m² are capped at 15%).
4. **Rule 4 (Informal Morphology):** Requires built-up coverage ratio $\ge 0.20$ and checks orientation Shannon entropy $H_\theta$ (binned across 18 five-degree intervals in $[0^\circ, 90^\circ)$) so regular formal grids with wide building gaps ($H_\theta < 1.2$ and mean gap $> 4.0$ m) are excluded.

### 3.3 Wall-Sampled Void-Space Medial-Axis Candidate Graph

To prevent candidate roads from cutting through building roofs, `src/medial_graph.py` replaces centroid Voronoi with an exterior wall-sampled medial-axis skeleton:
* **Corner-Preserving Adaptive Wall Sampling:** Every polygon corner vertex is kept, and wall segments are sampled at step $\Delta s_j = \min(1.5,\; \max(0.6,\; 0.25\sqrt{A_j}))$ metres, giving fine detail around small shacks without blowing up point counts on large structures.
* **Void-Space Filtering and Same-Owner Pruning:** A planar Voronoi diagram is built from all wall and block-boundary sample points. Ridges whose two generating points belong to the *same* building ($B(p_1) = B(p_2)$) are immediately removed, eliminating roughly 80% of spurious "Voronoi hair" spurs, and any edge intersecting a building interior is dropped. Each surviving void edge stores its minimum clearance width $w_{\text{gap}}$.
* **Demolition-Bridge Fallback:** When touching roofs split the open courtyard space into isolated pockets, `_connect_isolated_components` inserts minimum-distance straight edges (up to 25 m) tagged as `demolition_bridge` so every courtyard remains reachable.
* **Chain Merging and Frontage Groups:** Degree-2 chains up to 10 m are merged into clean polylines without clipping corners, reducing solver size 5× to 10×. Each building $B_i$ is assigned a terminal group $T_i$ of graph vertices within 12.0 m of its walls (or fallback nearest vertices if needed).

### 3.4 Exact Group Steiner Optimization and Four-Tier Damage

Given a candidate graph $G = (V, E)$, existing street connections are contracted into a root node `ROAD`. In *boundary-rooted* mode (used in historical baselines and citywide R3), perimeter vertices connect to `ROAD` at zero weight. In *mapped-street* mode (`link_mapped_streets` in `src/hierarchical_plan.py`), candidate lines are noded at intersections with actual mapped drive streets, and short tie-in connectors (up to `max_connector_m`) carry real length and footprint checks.

We solve the Group Steiner problem as a mixed-integer linear program (MILP) in HiGHS using **bidirected multi-commodity flow** (`src/exact_steiner.py`). Each undirected edge $e = \{u,v\}$ has binary selection variable $y_e \in \{0,1\}$ and two directed arc variables $a_{uv} + a_{vu} \le y_e$; one unit of commodity flows from `ROAD` to at least one vertex in each target group $T_g$. The bidirected relaxation matches the tight directed-cut bound and solves small-to-medium blocks to proven optimality in seconds, whereas the weaker undirected flow formulation left 14–16% optimality gaps after 10 hours on our hardest R1 benchmark windows.

We implement two cost models:
* **Version 1 (Structure-Hit Trade-off, for R1 and R2):** Minimizes $\sum_e l_e y_e + \lambda \sum_i h_i$, where $h_i \ge y_e$ flags whether building $i$ touches the $w$-metre right-of-way of any chosen edge. For citywide R3, a fast Steiner heuristic (`reblock_core.py`) sweeps $\lambda \in \{0, 1, 10, 100\}$ using both centred buffers and directional 3-mode flat-cap buffers (`center`, `left`, `right`, `cap_style=2`).
* **Version 2 (Exact Floor-Area Loss, Severe Demolition, and Turn Penalty, for Hierarchical Planning):** Minimizes:
  $$\min \sum_{e \in E} \eta_e l_e y_e + \lambda_{\text{area}} \sum_i A_i z_i + \lambda_{\text{demo}} \sum_i d_i + \beta_{\text{turn}} \sum_{(e_1,e_2)} p_{e_1 e_2} t_{e_1 e_2}$$
  where $\eta_e = 0.5$ on mapped existing alleys and $1.0$ otherwise; civic anchors (schools, clinics, places of worship, community centres) can be locked out ($y_e = 0$). To avoid undercounting multi-edge clips or overcounting overlapping corners, each footprint is cut into disjoint arrangement faces ("atoms") $a$ with area share $s_a$, so $z_i \ge \sum_a s_a u_a$ equals the **exact union** share of building $B_i$ inside the chosen corridors. Default weights are $\lambda_{\text{area}} = 5.0$, $\lambda_{\text{demo}} = 50.0$, and $\beta_{\text{turn}} = 8.0$, with deflection penalties $p_{e_1 e_2} = \max(0, (\theta - 45^\circ)/45^\circ)$ for turns sharper than $45^\circ$.

Building overlaps are grouped into four civil-engineering tiers (`classify_impact_tier` in `src/geometry_audit.py`):
1. **Untouched (`none`):** $0\%$ overlap.
2. **Facade / Porch Clip (`facade_clip`):** $>0\%$ and $<20\%$ overlap, with $\ge 12\text{ m}^2$ remaining.
3. **Partial Retrofit (`partial_retrofit`):** $20\%$ to $<50\%$ overlap, with $\ge 12\text{ m}^2$ remaining.
4. **Severe Demolition (`severe_demolition`):** $\ge 50\%$ overlap *or* $<12\text{ m}^2$ of remaining habitable area.

In the **two-tier hierarchical planner** (`src/hierarchical_plan.py`), Stage 1 builds a 4.0 m vehicular spine until every parcel is within $k \le 2$ (at most one parcel away from a drivable road), and Stage 2 treats that spine as an existing road and adds 1.5 m pedestrian/utility spurs until every parcel reaches $k = 1$.

### 3.5 Collision-Aware Elastic-Band Smoothing and Vehicle Maneuver Screening

Selected degree-2 corridor polylines are resampled at 1.5 m intervals with pinned junction endpoints (`smooth_corridor_elastic_band` in `src/geometry_audit.py`). Over 25 gradient steps, interior points balance a smoothness force (straightening sharp kinks), an anchor force (keeping the line near the alley centre), and an obstacle repulsion force that pushes away from walls within $d_{\text{safe}} = w/2 + 0.5\text{ m}$ (weighted $4\times$ stronger for civic landmarks and large $>100\text{ m}^2$ structures). In mapped-street evaluation, any smoothed vehicle corridor that adds new building overlap or violates site constraints is automatically reverted to its unsmoothed alignment.

Finally, proposed vehicle alignments undergo a four-part planar geometric screen (`audit_vehicle_alignment`):
* **Menger Curvature:** Evaluates circumradius $R_k$ on 3 m chords against $R_{\min}$ (e.g., 5.5 m for the 4.0 m Mini Fire Tender).
* **Junction Turns:** Checks deflection angles and turning radii where corridors meet each other or tie into mapped streets.
* **Swept-Path Off-Tracking Widening:** Widens tight bends ($R_k < 12\text{ m}$) inward using the rear-axle off-tracking formula $\Delta w = R_k - \sqrt{\max(0, R_k^2 - L_{\text{wb}}^2)}$ and re-checks the swept polygon against building footprints and severe-impact caps.
* **IFC Dead-End Check:** Flags degree-1 vehicle spurs longer than `max_dead_end_m` (45.0 m for fire tenders).

If the proposed vehicle spine fails the screen in mapped mode, the workflow can retry alternative street entries or fall back to a **walking-only (1.5 m) plan** from mapped streets, keeping any unserved targets visible.

---

## 4. Study Areas and Datasets

To test both algorithm efficiency and real-world limits without mixing synthetic tests with field evidence, we organize our evaluation across five distinct data sources:

| Dataset / Site | Role in Study | Scale & Provenance | CRS |
|---|---|---|---|
| **Synthetic Asymmetric Cluster** (`02_compare_geometry_v1_v2.py`) | Controlled geometry test (Centroid Voronoi vs. Medial Axis) | 3 polygons (20×30 m, 6×6 m, 12×12 m) + 1 alley inside 60×40 m box | Local metric |
| **Synthetic 64-Building Tandale Fixture** (`data/clean_sites/dar_tandale`) | Reproducible geometry & GIS export negative control (matches mock generator) | 64 buildings, 2 drive lines, 2 alleys, 1 civic polygon | `EPSG:32737` |
| **Tsinghua R1 Benchmark Windows** (Zheng et al., 2023) | Head-to-head Exact Steiner vs. DRL comparison | 4 parcel-graph windows: Epworth, CapeTown1 (34), CapeTown2 (59), Mumbai/`india` (88) | Fitted metric scale |
| **Bengaluru Citywide & Case Sites** (BBMP + VIDA + OSM) | R2 Pareto front, R3 citywide width/displacement, 48-block hierarchy, mapped-street ablations | 509 BBMP slum polygons (335 solved / 2,163 blocks); Sri Ram Nagar (45 footprints) & JCW Nagar (126 footprints) | `EPSG:32643` |
| **Freetown Citywide Blocks** (OSM + VIDA / `prclz`) | Multi-city R3 replication & width scaling | 236,228 block footprints; 1,203 eligible blocks (1,200 solved at $k=1$) | `EPSG:32628` |
| **Dar es Salaam Tandale Real Blocks** (`results/hierarchical/dar_paper`) | Civic lockout and large-block MILP scaling on real OSM blocks | 8 real blocks (32 to 860 buildings, $k=3$ to $10$) | `EPSG:32737` |
| **Mshini Wam Historical Pilot** (Cape Town, 2011 vs. 2013) | Retrospective pilot against observed reblocking path | 57 traced 2011 roof patches + 51.6 m observed 2013 path from municipal orthophotos | `EPSG:32734` |

**Important provenance note:** As established in our technical audit, the 64-building fixture stored under `data/clean_sites/dar_tandale` is generated by the same formulas as the project's mock site builder and serves strictly as a reproducible geometry and GIS-export demonstration. Real-site Tandale evaluation is conducted separately on the 8 OSM blocks in `results/hierarchical/dar_paper/`. Similarly, footprint polygons from VIDA/Google-Microsoft represent overhead *roof patches* rather than surveyed ground walls or door locations; therefore, all overlap counts measure plan-view footprint intersection, not verified household evictions.

---

## 5. Results

### 5.1 Void-Space Medial Axis vs. Centroid Voronoi (Synthetic Check)

In the controlled asymmetric cluster (`scripts/02_compare_geometry_v1_v2.py`), a large 20 m × 30 m structure sits 4 m away from a 6 m × 6 m shack across a mapped alley, alongside a 12 m × 12 m corner structure. Naive Centroid Voronoi generates 14 candidate edges, of which **9 out of 14 (64.3%)** centerlines slice directly through building roofs, and **12 out of 14 (85.7%)** collide with roofs when buffered to a 4.0 m carriageway. By contrast, our wall-sampled Adaptive Medial Axis produces **0 out of 34 (0.0%)** roof cuts in open void space, maintains a mean physical gap clearance of **7.06 m**, inserts **1** `demolition_bridge` where connectivity requires crossing, and achieves **100.0%** turning compliance after elastic-band smoothing.

On the separate 64-building synthetic Tandale geometry demonstration (`scripts/04_export_geometric_layers.py`, Mini Fire Tender 4.0 m profile), the exported largest candidate component (310 candidate edges, 247 nodes, 140 smoothed corridor features) achieves **94.1%** turning radius compliance ($R_k \ge 5.5\text{ m}$), a near-straight tortuosity of **1.022**, **0** sharp turns above $60^\circ$, **0** IFC 45 m dead-end violations, **0** severe demolitions, and only **4** minor facade clips totaling **1.0 m²** (`0.99755 m²` exact swept intersection across 60 untouched structures). All 17 deterministic unit and drivability tests in `tests/test_drivability.py` verify these geometric rules in under 5 seconds.

### 5.2 Exact Group Steiner vs. Deep Reinforcement Learning (R1 Benchmark)

Table 1 reports the replay of exact Group Steiner optimization against the DRL planner of Zheng et al. (2023) across all four published windows at a 4.0 m evaluation width (`results/r1/r1_windows.csv`).

| Window (Structures) | Method | Total Length (m) | Length to 1st Full Access (m) | Mean Travel Distance (m) | Structures Hit (4 m) | Solve / Train Time |
|---|---|---:|---:|---:|---:|---|
| **Epworth** (no structure layer) | Shortest Steiner (Optimal) | **136.3** | **136.3** | 169.26 | — | **0.3 s** |
| | DRL Rerun (Seed 0) | 575.4 | 178.4 | **74.02** | — | ~46 core-h (Kaggle) |
| **CapeTown1** (34) | Shortest Steiner (Optimal) | **43.8** | **43.8** | 41.67 | 17 | **0.7 s** |
| | Min-Hit Steiner (Optimal) | 50.2 | 50.2 | 40.34 | **13** | 82.7 s |
| | DRL Rerun (Seed 0) | 129.9 | 47.9 | **16.59** | 28 | **10.67 h** |
| **CapeTown2** (59) | Shortest Steiner (Optimal) | **103.9** | **103.9** | 62.36 | 37 | **2.6 s** |
| | Min-Hit Steiner (Optimal) | 115.6 | 115.6 | 52.50 | **25** | 409.1 s |
| | DRL Transfer (Seed 0 / Paper) | 254.8 / 260.5 | 120.5 | **28.14 / 25.18** | 49 (transfer) | Transfer |
| **Mumbai / `india`** (88) | Shortest Steiner (Optimal) | **66.5** | **66.5** | 35.55 | 52 | **42.6 s** |
| | Min-Hit Steiner (14.3% gap) | 82.4 | 82.4 | 33.98 | **35** | 36,000.4 s |
| | DRL Transfer (Seed 0 / Paper) | 213.7 / 219.7 | 75.7 | **18.40 / 14.54** | 70 (transfer) | Transfer |

Two clear lessons emerge when both methods are compared fairly:
1. **Optimal connection length and speed:** Exact bidirected Steiner optimization solves shortest networks to certified mathematical optimality in **0.3 s to 42.6 s**, whereas DRL requires roughly **10.7 hours** on CapeTown1 (and ~46 core-hours on Epworth) just to train a single window. Even when measured strictly at the moment DRL first achieves universal connection, DRL builds **9.4% to 30.9% longer** roads than shortest Steiner (47.9 vs. 43.8 m on CapeTown1; 120.5 vs. 103.9 m on CapeTown2; 75.7 vs. 66.5 m on Mumbai; 145.1–178.4 vs. 136.3 m on Epworth).
2. **Different objectives explain final length vs. travel distance:** Because Zheng et al.'s DRL continues adding loop roads in a second phase after universal connection, its final networks are 2.5× to 4.2× longer and intersect far more buildings at 4 m (28 vs. 13–17 on CapeTown1; 49 vs. 25–37 on CapeTown2; 70 vs. 35–52 on Mumbai), but achieve roughly half the mean parcel-to-parcel travel distance (e.g., 16.59 m vs. 40.34–41.67 m on CapeTown1). Thus, shortest Steiner wins on minimum construction and lower building overlap, while DRL trades extra roads and overlaps for shorter internal trips. Across all three windows with structure polygons, every solved plan reached 100% coverage within 45 m.

### 5.3 Trade-off Fronts and Heuristic Quality (R2)

To validate the fast heuristic used at city scale, we computed 503 exact $\varepsilon$-constraint trade-off points across a stratified sample of **160 Bengaluru blocks** (49 small, 52 medium, 59 large; `results/r2/r2_summary.json`). All **503 exact points (100.0%)** were proven optimal by the bidirected HiGHS MILP. Compared against these exact optima, the fast Steiner heuristic achieves a **median gap of 0.07%** and a **mean gap of 2.28%**, with **84.42%** of heuristic points falling within 5% of exact optimality while running in 0.3–3 seconds per block.

### 5.4 Citywide Cost of Universal Access and Width Elasticity (R3)

Table 2 summarizes the citywide R3 runs across **335 solved Bengaluru slums (2,163 blocks)** (`results/r3/table3_city_summary.csv`) and **1,200 solved Freetown blocks** (covering 87,538 of 236,228 block footprints, or 37.06%, under $k=1$ centred; `results/r3/kaggle_2026-11-02/freetown_city_summary.csv`).

| City (Scope) | Access Target | Width (m) | Strategy | New Road (km) | Structures Affected (Any) | Structures Inside ($\ge 50\%$) |
|---|---|---:|---|---:|---:|---:|
| **Bengaluru** (335 slums, 2,163 blocks) | $k=1$ (Centred) | 3.0 | Length-only ($\lambda=0$) | 169.7 | 27,925 | 61 |
| | $k=1$ (Centred) | 4.0 | Length-only ($\lambda=0$) | 169.7 | 28,644 | 385 |
| | $k=1$ (Centred) | 4.0 | Displacement-aware ($\lambda=10$) | 175.6 | **26,949** (-1,695) | 396 |
| | $k=1$ (Centred) | 6.0 | Length-only ($\lambda=0$) | 169.7 | 29,773 | **2,612** |
| | $k=1$ (Offset/Best) | 4.0 | Length-only ($\lambda=0$) | 169.7 | 25,303 | 2,233 |
| | $k=1$ (Offset/Best) | 4.0 | Displacement-aware ($\lambda=10$) | 179.3 | 22,888 | 2,268 |
| | $k \le 2$ (Centred) | 4.0 | Length-only ($\lambda=0$) | **51.6** | **7,948** | **140** |
| **Freetown** (1,200 solved blocks) | $k=1$ (Centred) | 3.0 | Length-only ($\lambda=0$) | 654.3 | 60,146 | 214 |
| | $k=1$ (Centred) | 4.0 | Length-only ($\lambda=0$) | 654.3 | 63,023 | 1,181 |
| | $k=1$ (Centred) | 4.0 | Displacement-aware ($\lambda=10$) | 665.2 | **60,489** (-2,534) | 1,182 |
| | $k=1$ (Centred) | 6.0 | Length-only ($\lambda=0$) | 654.3 | 66,371 | **6,363** |
| | $k \le 2$ (Centred) | 4.0 | Length-only ($\lambda=0$) | **332.1** | **29,928** | **642** |

Three findings stand out clearly:
1. **Smart routing trims minor overlaps, not heavy overlaps:** At 4.0 m width ($k=1$, centred), adding displacement penalty $\lambda=10$ increases Bengaluru road length by just **5.9 km (+3.48%)** while avoiding **1,695 any-overlap structures** (in Freetown, +10.9 km avoids 2,534 structures). However, edge-level $\ge 50\%$ overlaps actually stay flat or nudge upward (385 to 396 in Bengaluru; 1,181 to 1,182 in Freetown).
2. **Road-width policy dominates severe demolition:** Keeping the shortest routes ($\lambda=0$) and simply increasing the road standard from **4.0 m** (Cape Town fire-lane width) to **6.0 m** (Indian NBC standard) causes $\ge 50\%$ structure overlaps to jump **6.78× in Bengaluru (385 to 2,612)** and **5.39× in Freetown (1,181 to 6,363)**, while 45 m emergency reach is already saturated at 4.0 m (100.0% in Bengaluru, 99.99% in Freetown; `results/explainability_summary.json` and `freetown_city_summary.csv`).
3. **Relaxing frontage to $k \le 2$ cuts total cost dramatically:** Moving from universal parcel frontage ($k=1$) to $k \le 2$ at 4.0 m cuts new road length by **69.6%** in Bengaluru (169.7 km to 51.6 km) and **49.2%** in Freetown (654.3 km to 332.1 km).

*Eligibility Screening Note:* Applying the four-rule screening workflow across all 509 BBMP polygons in Bengaluru (`results/audit/bengaluru_eligibility_funnel.csv`) removed 44 blocks as already serviced (Rule 1), 234 for low depth $k_{\max} < 3$ (Rule 2), 5 for merged footprints (Rule 3), and 135 as vacant or formal (Rule 4), yielding an operational shortlist of **91 high-deficit candidate blocks** (21 with $k_{\max} \ge 4$). Because this batch screening CSV relied partly on operational defaults and aggregate proxies rather than individually audited lane widths, we treat the 91 blocks as a prioritized shortlist rather than a certified ground audit.

### 5.5 Two-Tier Hierarchy vs. Flat 4.0 m Roads and Civic Lockouts

Across **48 jointly optimal Bengaluru blocks** on the medial-axis graph (`results/hierarchical/eligible_medial/summary.json`; 28 blocks with $k=3$, 12 with $k=4$, 8 with $k \ge 5$), separating the network into a **4.0 m vehicle spine ($k \le 2$)** and **1.5 m pedestrian spurs ($k=1$)** outperforms building flat 4.0 m roads everywhere:
* **Vehicular road length** drops by **36.6%** pooled (17,948.7 m vs. 28,320.2 m; median block reduction 44.9%), while total combined length falls slightly (-0.8%).
* **Exact union footprint loss** drops by **30.2%**, from **15,674.4 m²** down to **10,940.9 m²**.
* **Architectural damage** decreases across every tier: severe demolitions drop from **290 to 247**, partial retrofits from **509 to 355**, and facade clips from **2,063 to 1,796**, while achieving **99.17%** direct parcel frontage (and 100% within $k \le 2$ after the spine).

On the **8 real OSM blocks in Tandale, Dar es Salaam** (`results/hierarchical/dar_paper/tables.md`), locking out civic structures (schools, clinics, places of worship) reveals practical bottlenecks. Five smaller blocks (32 to 248 buildings) solve to optimality with 97.3%–100% frontage and 30%–52% less modelled footprint loss than flat 4.0 m roads (e.g., Block 1: 691.0 m² vs. 1,087.8 m²). However, **Block 2 (93 buildings)** becomes **infeasible** under the structures mask because forbidding eight candidate edges near a church cuts off 23 of 54 interior terminals. Meanwhile, very large, deep blocks—**Block 0 (860 buildings, $k=10$)** and **Block 7 (442 buildings, $k=8$)**—hit solver time limits with 92.7% and 87.7% optimality gaps.

### 5.6 Mapped Street Connections, Vehicle Screening, and Mshini Wam Pilot

Earlier baselines assumed the study polygon edge was a valid street. To test how real street geometry and vehicle maneuverability alter plans, we ran matched comparisons on **Sri Ram Nagar (45 footprints)** and **JCW Nagar (126 footprints)** in Bengaluru (`docs/MAP_LED_MANUSCRIPT.md`; `results/audit/bengaluru_screening_ablation/comparison.json`) and on a **2011–2013 historical pilot window in Mshini Wam, Cape Town** (`results/audit/mshini_wam/pilot_results.json`, 57 traced 2011 roof patches).

**Bengaluru Matched Cases:**
1. *Allowing costed building overlap (`mapped_layout_comparison.json`):* The boundary-rooted baseline proposes **86.8 m** of 4.0 m vehicle road + 68.9 m walking paths in Sri Ram Nagar, and **67.8 m** vehicle + 264.1 m walking in JCW Nagar, reporting 0 unserved targets. When street connections must come from mapped OSM drive streets and vehicle maneuvers are screened, **both vehicle spines are rejected** on bend, junction, and dead-end checks. The planner returns **walking-only layouts** (181.2 m in Sri Ram Nagar with **2 of 45** targets unserved; 379.9 m in JCW Nagar with **15 of 126** targets unserved).
2. *Protecting all mapped footprints as hard obstacles (`comparison.json`, 0.0 m² overlap):* Boundary-rooted planning becomes **infeasible** in both sites. Mapped planning with vehicle screening *off* proposes 77.7 m vehicle + 105.3 m walking (10 unserved) in Sri Ram Nagar and 128.5 m vehicle + 130.7 m walking (55 unserved) in JCW Nagar. Turning vehicle screening *on* rejects both vehicle spines again and switches to walking-only paths (161.3 m, 11 unserved in Sri Ram Nagar; 225.4 m, 55 unserved in JCW Nagar), with every exported walking component touching a mapped street within 0.01 m.

**Mshini Wam Historical Pilot (Cape Town, 2011 vs. 2013):**
In the 57-patch pilot window digitized from December 2011 municipal orthophotos, an actual access path observed in December 2013 runs **51.6 m** inside the window (55.4 m full trace), with sampled roof-edge separations of 3.5–4.3 m that would intersect 12 of the 2011 roof patches at a 4.0 m buffer (11 patches at 3.0 m). When our planner runs on the 2011 roofs without seeing the 2013 upgrade:
* Under strict roof protection (`preserve_roofs`, 4.0 m Mini Fire Tender), no vehicle spine fits, and walking paths reach only 6 targets (16.7 m total; 51 unserved).
* Under a capped-overlap policy (at most 2 severely overlapped patches), the optimizer proposes a 4.0 m spine, but the **vehicle maneuver screen rejects it** due to **5 swept-path severe demolitions (44.7 m² swept loss)**, **3 noncompliant bends**, **9 junction turn failures**, and **2 dead-end violations**. Falling back to walking-only paths produces **362.7 m** of 1.5 m lanes that serve all **56** targets with 18.7 m² overlap and 0 severe demolitions. Repeating the run for a narrower **3.0 m Compact Ambulance** (`compact_3m/pilot_results.json`) still rejects the vehicle spine (4 swept severe demolitions) and falls back to walking-only access.

---

## 6. Discussion and Limitations

Our results point to three practical lessons for urban planners working on informal settlement upgrading:

* **Geometry and connectivity matter as much as optimization:** Even an optimal MILP solver cannot build a safe street on a flawed candidate graph. Replacing centroid Voronoi with wall-sampled medial axes prevents candidate lines from slicing across large roofs, and reconciling endpoint coordinates across graph vertices repairs fragmented linework (cutting raw geometric components in our spatial audit from 24 to 6 in Sri Ram Nagar and from 56 to 17 in JCW Nagar; `results/audit/spatial_preprocessing_sensitivity.json`).
* **Width standards drive demolition more than routing tricks, making two-tier networks essential:** Across Bengaluru and Freetown, smarter routing ($\lambda=10$) removes roughly 6% of minor overlaps for ~3.5% extra length, whereas jumping from 4.0 m to 6.0 m roads increases severe overlaps more than fivefold. Where full 4.0 m or 6.0 m grids are too destructive, a hierarchical network—bringing 4.0 m emergency spines near homes and finishing with 1.5 m pedestrian/utility spurs—saves over a third of vehicular road length and cuts modelled footprint loss by 30%. Where even a 4.0 m spine fails turning or junction checks, walking-only plans still offer clear improvements while flagging unserved clusters honestly.
* **What the models still cannot verify on their own:** Several strict limits remain before any exported map can guide construction:
  1. *Footprint overlap vs. household displacement:* Overhead roof polygons from VIDA or orthophotos can merge adjacent dwellings, do not record building stories, and do not reveal tenancy, structure value, or whether residents can adjust a porch locally.
  2. *Missing door, grade, and utility layers:* Parcel frontage is a morphological proxy; a roof touching a lane may still have its entrance facing away or blocked by a retaining wall, open drain, or steep slope.
  3. *Planar vehicle checks vs. field clearance:* Our Menger curvature, swept-path widening, and 45 m dead-end checks evaluate planar horizontal geometry. Ground surface bearing, vertical clearance under wires, legal right-of-way, and community consent must be verified in the field.
  4. *Large-block MILP scaling:* Exact HiGHS optimization solves blocks up to ~250 dwellings within seconds to minutes, but dense blocks of 400–860 dwellings ($k \ge 8$) still reach time limits with large gaps and require decomposition or warm-started heuristics.

---

## 7. Conclusion

Automated reblocking only helps municipal planners and communities when its outputs respect physical space, real street connections, and vehicle movement limits. By pairing a four-rule site eligibility screen, an adaptive wall-sampled medial-axis graph, exact union-loss Group Steiner MILP optimization, four-tier damage reporting, collision-aware elastic-band smoothing, and statutory vehicle maneuver checks, our workflow makes every trade-off explicit. Exact optimization outperforms deep reinforcement learning on construction length and speed; two-tier networks sharply lower demolition compared with flat 4 m streets; and mapped-street vehicle screening prevents unworkable spines from being presented as buildable roads. Future work will integrate surveyed door approaches, drainage and elevation constraints, and before-and-after ground surveys in collaboration with local upgrading practitioners.

---

## Acknowledgements and Author Contributions

[To be completed prior to submission: detail individual contributions across data curation & eligibility screening, medial-axis geometry & vehicle drivability auditing, exact MILP solver design, and interactive simulator / cartography, along with faculty mentorship at RV College of Engineering.]

## Disclosure Statement

The authors report there are no competing interests to declare.

## Data Availability Statement

Code, tests, reproducibility scripts, and non-restricted Bengaluru summary tables are maintained in the project repository (`scripts/`, `src/`, `results/`). OpenStreetMap street layers are used under ODbL 1.0 (© OpenStreetMap contributors), VIDA building footprints under ODbL 1.0, and BBMP slum polygons from OpenCity Bengaluru (public domain). Upstream benchmark graphs from Zheng et al. (2023) and City of Cape Town orthophotos remain subject to their respective upstream terms and are not redistributed directly.

---

## References

Accorsi, M., Lodi, A., & Vigo, D. (2022). Guidelines for the computational testing of machine learning methods for combinatorial optimization. *Operations Research Letters*, 50(5), 621–626.

Bettencourt, L. M. A., & Marchio, N. (2025). Infrastructure deficits and informal settlements in sub-Saharan Africa. *Nature*, 645(8080), 399–406. https://doi.org/10.1038/s41586-025-09465-2

Brelsford, C., Martin, T., Hand, J., & Bettencourt, L. M. A. (2018). Toward cities without slums: Topology and the spatial evolution of neighborhoods. *Science Advances*, 4(8), eaar4644.

Brelsford, C., Martin, T., & Bettencourt, L. M. A. (2019). Optimal reblocking as a practical tool for neighborhood development. *Environment and Planning B: Urban Analytics and City Science*, 46(2), 303–321. https://doi.org/10.1177/2399808317712715

Bureau of Indian Standards. (2016). *National Building Code of India 2016 (NBC 2016), Part 4: Fire and Life Safety*. New Delhi: BIS.

City of Cape Town. (2002). *Community Fire Safety By-law*, Provincial Gazette 5832, Section 12. Cape Town: City of Cape Town.

Fandjio Yonzou, C. C., Pettang Nana, U. J. M., Mbiada Mbiada, P. J., & Pettang, C. (2024). Building a resources-modulable approach as appropriate strategy to reduce and rehabilitate spontaneous housing area (SHA) in developing countries cities: The case of Mokolo in Yaoundé, Cameroon city. *Journal of Decision Systems*, 33(sup1). https://doi.org/10.1080/12460125.2024.2345953

Huangfu, Q., & Hall, J. A. J. (2018). Parallelizing the dual revised simplex method. *Mathematical Programming Computation*, 10(1), 119–142. https://doi.org/10.1007/s12532-017-0130-5

International Code Council. (2021). *International Fire Code (IFC 2021), Section 503: Fire Apparatus Access Roads*.

Jha, M. K., & Schonfeld, P. (2000). Geographic information system-based analysis of right-of-way cost for highway alignment optimization. *Transportation Research Record*. https://doi.org/10.3141/1719-32

Leitner, M., Ljubić, I., & Sinnl, M. (2015). A computational study of exact approaches for the bi-objective prize-collecting Steiner tree problem. *INFORMS Journal on Computing*, 27(1), 118–134. https://doi.org/10.1287/ijoc.2014.0614

Soman, S., Beukes, A., Nederhood, C., Marchio, N., & Bettencourt, L. M. A. (2020). Worldwide detection of informal settlements via topological analysis of crowdsourced digital maps. *ISPRS International Journal of Geo-Information*, 9(11), 685. https://doi.org/10.3390/ijgi9110685

UN-Habitat. (2026). *World Cities Report 2026: Enhancing the Value of Urban Life (2024 Baseline)*. Nairobi: United Nations Human Settlements Programme.

Zheng, Y., Su, H., Ding, J., Jin, D., & Li, Y. (2023). Road planning for slums via deep reinforcement learning. *Proceedings of the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD '23)*, pp. 5695–5706. https://doi.org/10.1145/3580305.3599901

---

## Appendix: Verification & Traceability Map (For First-Author Review)

Use this checklist to verify every number and figure in the manuscript against the committed repository files before submission:

* **Synthetic V1 vs. V2 Geometry Check (Section 5.1):** `scripts/02_compare_geometry_v1_v2.py` (`9/14 = 64.3%`, `12/14 = 85.7%`, `0/34 = 0.0%` void cuts, `7.06 m` mean clearance, `1` demolition bridge).
* **64-Building Synthetic Tandale Demo (Section 5.1):** `scripts/04_export_geometric_layers.py` and `results/export_layers/dar_tandale/drivability_scorecard.json` (`94.1%` turning compliance, `1.022` tortuosity, `0` dead-end violations, `0` severe demolitions, `4` clips totaling `~1.0 m²`). Visual: `results/figures/dilraj_geometry_showcase.png`.
* **R1 Benchmark (Section 5.2, Table 1):** `results/r1/r1_windows.csv` and `results/audit/technical_r1_replay.csv`. Visual: `results/figures/fig1_benchmark_exact_vs_drl.png`.
* **R2 Exact Trade-off Front (Section 5.3):** `results/r2/r2_summary.json` (`160` blocks, `503` optimal points, `0.07%` median gap, `2.28%` mean gap, `84.42%` within 5%). Visuals: `results/figures/fig2_pareto_tradeoff_bengaluru.png`, `results/figures/fig4_pareto_fronts.png`.
* **R3 Citywide Tables (Section 5.4, Table 2):** `results/r3/table3_city_summary.csv`, `results/r3/r3_data_checks.json`, `results/explainability_summary.json`, `results/r3/kaggle_2026-11-02/freetown_city_summary.csv`, `results/r3/kaggle_2026-11-02/freetown_coverage.json`. Visual: `results/figures/fig3_width_demolition_vs_reach.png`.
* **Bengaluru 4-Rule Screening Funnel (Section 5.4):** `results/audit/bengaluru_eligibility_funnel.csv` (`509` total -> `44` Rule 1, `234` Rule 2, `5` Rule 3, `135` Rule 4 -> `91` PASS).
* **48-Block Hierarchy & Dar es Salaam Civic Lockouts (Section 5.5):** `results/hierarchical/eligible_medial/summary.json` and `results/hierarchical/dar_paper/tables.md`.
* **Bengaluru Mapped-Street & Screening Ablations (Section 5.6):** `docs/MAP_LED_MANUSCRIPT.md`, `results/figures/mapped_layout_comparison.json`, `results/figures/footprint_protected_layouts.json`, `results/audit/bengaluru_screening_ablation/comparison.json`, `results/audit/spatial_preprocessing_sensitivity.json`. Visuals: `results/figures/mapped_layout_comparison.png`, `results/figures/mapped_layout_comparison_street_contacts.png`, `results/figures/footprint_protected_layouts.png`, `results/audit/bengaluru_screening_ablation/comparison.png`.
* **Mshini Wam 2011–2013 Historical Pilot (Section 5.6):** `results/audit/mshini_wam/pilot_results.json`, `results/audit/mshini_wam/compact_3m/pilot_results.json`, `results/audit/mshini_wam/observed_2013_screen.json`.
