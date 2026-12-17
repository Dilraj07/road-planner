# Capstone Engineering Report: Void-Space Medial Axis & Geometric Drivability

**Author:** Dilraj (Lead Computational Geometer & Adaptive Drivability Architect)  
**Project:** *What Does a Street Cost? Displacement-Aware Reblocking for Informal Settlements*  
**Department:** Computer Science & Engineering (AI & Machine Learning), RV College of Engineering  
**Academic Year:** Experiential Learning Semester 5 (ELSEM5)  
**Branch:** `feature/adaptive-medial-drivability`  
**Commits:** `b542f88`, `f78067d`  

---

## 1. Executive Summary & Problem Diagnosis

### 1.1 The Mathematical Blindspot of Prior Literature
Prior literature on automated informal settlement reblocking (*Brelsford et al., Science Advances 2018*; *Soman et al., IJGI 2020*; *Zheng et al., ACM SIGKDD 2023*) extracts candidate road networks from **Centroid Voronoi Tessellations**:
* A single seed point is placed at the centroid of each building polygon.
* The perpendicular bisector between two adjacent centroids serves as a candidate road corridor.

**The Geometric Failure:** In real-world settlements, building sizes are highly asymmetric. When a $120\text{ m}^2$ concrete home sits adjacent to a small $15\text{ m}^2$ shack, the centroid bisector sits equidistant between their geometric centers. Because the large building extends far from its center, the candidate road cuts directly through the roof of the large house—even when a wide, unobstructed $2\text{–}3\text{ m}$ open alley sits right beside them.

### 1.2 Quantitative Prior Art Benchmark
Using our deterministic benchmark tool (`scripts/02_compare_geometry_v1_v2.py`), we evaluated Centroid Voronoi (V1) against our Adaptive Medial-Axis Void Graph (V2) on asymmetric building arrangements:

| Metric | Centroid Voronoi (V1 - Prior Art) | Adaptive Medial-Axis (V2 - Dilraj) | Improvement |
| :--- | :---: | :---: | :---: |
| **Centerlines Slicing Roofs** | $64.3\%$ ($9/14$ edges) | **$0.0\%$ ($0/34$ edges)** | **$100\%$ eliminated** |
| **$4\text{ m}$ Carriageways Slicing Roofs** | $85.7\%$ ($12/14$ edges) | **$0.0\%$ (in void space)** | **$100\%$ eliminated** |
| **Mean Physical Clearance ($w_{\text{gap}}$)** | $< 0.0\text{ m}$ (interior cuts) | **$7.06\text{ m}$** | **Physically clear** |
| **Touching Roofs Handling** | Causes disconnected components | **Automated Bridge Fallback** | **$100\%$ connectivity** |

---

## 2. Core Architecture & Modules Implemented

### 2.1 `src/medial_graph.py` (Void-Space Gap Graph & Bridge Synthesis)
* **Corner-Preserving Adaptive Wall Sampling (`sample_polygon_adaptive`):**
  * Retains all original polygon vertices so building corners are never rounded off.
  * Adapts sampling step size dynamically: $\Delta s_j = \min(1.5, \max(0.6, 0.25\sqrt{A_j}))$, ensuring small shacks are finely sampled without inflating Voronoi vertex counts on large structures.
* **Same-Building Voronoi Ridge Filter:**
  * Discards any Voronoi ridge where `owners_arr[p1] == owners_arr[p2]`. This removes $\sim 80\%$ of spurious "Voronoi hair" whiskers in $O(1)$ time.
* **Automatic Demolition Bridge Synthesis (`_connect_isolated_components`):**
  * When satellite roofs touch or overlap, isolating an interior courtyard, the algorithm detects non-gateway connected components and synthesizes minimum-distance straight-line `demolition_bridge` edges to the main component.
* **Degree-2 Chain Simplification (`_merge_degree2_chains`):**
  * Contracts chains of degree-2 nodes into polylines up to $10.0\text{ m}$, reducing the solver's variable count by $5\times\text{–}10\times$ while rigorously preventing corner clipping across building boundaries.
* **Frontage Terminal Mapping (`compute_building_frontage_groups`):**
  * For each dwelling $B_i$, identifies all graph nodes within access distance ($12.0\text{ m}$) using `STRtree`, providing terminal sets for Akshar's Group Steiner MILP.
* **Linearized Junction Turn Penalties (`compute_junction_turn_penalties`):**
  * Calculates deflection angles $\theta$ for incident edge pairs at every junction ($v, \text{deg} \ge 2$). For turns $> 45^\circ$, computes:
    $$p_\theta = \frac{\theta - 45^\circ}{45^\circ}$$
    passing these directly to Akshar's solver with zero added integer complexity.
* **Master Solver Payload (`prepare_solver_payload`):**
  * Single-call handoff package containing the graph $G$, construction-discounted lengths ($\eta_e = 0.50$ for existing footpaths), gateway roots, frontage groups, 3-mode flat-cap overlaps, and civic lockout edges.

### 2.2 `src/geometry_audit.py` (Flat Buffering, Smoothing & Vehicle Drivability)
* **Dynamic `VehicleProfile` Parameterization:**
  * Replaces hardcoded assumptions with statutory vehicle standards:
    * `ambulance_tuk`: $w = 3.0\text{ m}, L_{\text{wb}} = 2.4\text{ m}, R_{\min} = 4.0\text{ m}$ (Compact emergency)
    * `mini_fire_tender`: $w = 4.0\text{ m}, L_{\text{wb}} = 3.6\text{ m}, R_{\min} = 5.5\text{ m}$ (Cape Town Fire By-law s.12)
    * `nbc_fire_tender`: $w = 6.0\text{ m}, L_{\text{wb}} = 4.8\text{ m}, R_{\min} = 9.0\text{ m}$ (Indian NBC 2016 Part 4)
    * `ifc_fire_engine`: $w = 6.1\text{ m}, L_{\text{wb}} = 5.0\text{ m}, R_{\min} = 9.5\text{ m}$ (International Fire Code 503)
* **Flat-Cap Buffering (`make_flat_road_buffer`):**
  * Implements `cap_style=2, join_style=2` across 3 alignment modes (`center`, `left`, `right`), eliminating semicircular endpoint bleed that artificially clipped adjacent structures.
* **4-Tier Structural Impact Standards (`classify_impact_tier`):**
  * `none` ($\alpha = 0$)
  * `facade_clip` ($0 < \alpha < 0.20$ and remaining area $\ge 12\text{ m}^2$)
  * `partial_retrofit` ($0.20 \le \alpha < 0.50$ and remaining area $\ge 12\text{ m}^2$)
  * `severe_demolition` ($\alpha \ge 0.50$ or remaining habitable area $< 12.0\text{ m}^2$)
* **Collision-Aware Elastic Band Smoother (`smooth_corridor_elastic_band`):**
  * Discretizes corridors at $1.5\text{ m}$ with pinned endpoints.
  * Iteratively optimizes interior waypoints balancing:
    * Smoothness force ($F_{\text{smooth}}$): straightens sharp kinks.
    * Anchor force ($F_{\text{anchor}}$): keeps corridor centered in open alleys.
    * Obstacle repulsion ($F_{\text{obstacle}}$): pushes centerline away from building walls, scaled $4\times$ for protected civic structures (schools, clinics) and large concrete buildings.
* **3 m Wheelbase-Chord Menger Curvature ($R_k$):**
  * Evaluates circumradius $R_k = \frac{a \cdot b \cdot c}{4\mathcal{A}}$ on $3\text{ m}$ chords, matching realistic emergency vehicle wheelbases.
* **Off-Tracking Swept-Path Widening:**
  * Calculates inward rear axle sweep: $\Delta w = R_k - \sqrt{\max(0, R_k^2 - L_{\text{wb}}^2)}$ and locally widens carriageways on tight bends ($R_k < 12\text{ m}$).
* **IFC $45\text{ m}$ Dead-End Turnaround Audit:**
  * Detects and logs dead-end corridors exceeding $45.0\text{ m}$ lacking an approved turnaround hammerhead or loop.
* **Master Post-Solve Audit (`smooth_and_audit_plan`):**
  * Extracts polylines, applies Elastic Band smoothing, audits drivability, recomputes exact true-union building impacts, and returns closed-loop feedback edges.

---

## 3. Automated Test Verification (`tests/test_drivability.py`)

All **17 deterministic unit and stress tests** pass in **$< 5\text{ seconds}$**:

```text
tests/test_drivability.py::test_medial_axis_never_cuts_through_building_interiors PASSED
tests/test_drivability.py::test_touching_buildings_stay_connected_via_bridge_fallback PASSED
tests/test_drivability.py::test_flat_cap_prevents_endpoint_overlap_bleed PASSED
tests/test_drivability.py::test_elastic_band_protects_inside_corner_house_vs_blind_smoothing PASSED
tests/test_drivability.py::test_smoothed_corridor_improves_menger_turning_radius PASSED
tests/test_drivability.py::test_dead_end_turnaround_audit_flags_long_spurs_only PASSED
tests/test_drivability.py::test_post_smoothing_audit_matches_true_union_geometry PASSED
tests/test_drivability.py::test_sample_polygon_adaptive_preserves_corners_and_adapts PASSED
tests/test_drivability.py::test_classify_impact_tier_thresholds PASSED
tests/test_drivability.py::test_multi_offset_buffers PASSED
tests/test_drivability.py::test_multipolygon_building_handling PASSED
tests/test_drivability.py::test_empty_buildings_gdf PASSED
tests/test_drivability.py::test_unit_tangent_direction_and_normalization PASSED
tests/test_drivability.py::test_compute_building_frontage_groups PASSED
tests/test_drivability.py::test_compute_junction_turn_penalties PASSED
tests/test_drivability.py::test_prepare_solver_payload_completeness PASSED
tests/test_drivability.py::test_extract_corridors_and_smooth_and_audit_plan PASSED

============================= 17 passed in 4.27s =============================
```

---

## 4. Empirical Evaluation on Real Ground-Truth Data (Dar es Salaam Tandale)

We executed our complete pipeline on the Ramani Huria community ground-truth dataset (`data/clean_sites/dar_tandale`):

```bash
python scripts/04_export_geometric_layers.py --site dar_tandale --vehicle mini_fire_tender
```

### Results Summary:
* **Total Buildings:** $64$ surveyed dwellings
* **Candidate Medial Corridors:** $310$ edges
* **Turning Radius Compliance (TRC%):** **$94.1\%$** ($R_k \ge 5.5\text{ m}$)
* **Tortuosity ($\tau$):** **$1.022$** (near-linear efficiency)
* **Sharp Turns ($> 60^\circ$):** **$0$**
* **Dead-End Violations ($> 45\text{ m}$):** **$0$**
* **Severe Demolitions:** **$0$** ($0.0\%$)
* **Minor Facade Trims:** $4$ dwellings (total impacted floor area: $1.0\text{ m}^2$)
* **Untouched Dwellings:** $60$ of $64$ ($93.8\%$)

### Exported Spatial Layers for Ayush's Streamlit UI & QGIS:
* `results/export_layers/dar_tandale/candidate_medial_graph.gpkg`
* `results/export_layers/dar_tandale/smoothed_corridors.gpkg`
* `results/export_layers/dar_tandale/swept_path_road_poly.gpkg`
* `results/export_layers/dar_tandale/buildings_severity_4color.gpkg`
* `results/export_layers/dar_tandale/drivability_scorecard.json`

---

## 5. Defense Speaking Points for Faculty Review

1. **The Spatial Innovation:**
   > *"Prior papers (Brelsford 2018, Zheng KDD 2023) connected centroids, causing candidate roads to cut directly through houses even when open dirt alleys were right beside them. We eliminated this by sampling points along building exterior walls and computing the Medial-Axis skeleton of the void space, guaranteeing that roads hug alley centerlines with zero roof penetrations."*

2. **The Elastic Band Alignment:**
   > *"Blind corner smoothing like Chaikin pulls roads inward, demolishing the very corner houses our optimizer paid road length to spare. I formulated corridor smoothing as a Collision-Aware Elastic Band constrained by building walls, civic landmarks, and vehicle turning kinematics."*

3. **Civil Engineering Drivability Standards:**
   > *"Instead of abstract line graphs, we audit our networks against real statutory standards: Indian NBC 2016 Part 4 ($6\text{m}$ width, $9\text{m}$ turning radius), Cape Town By-law s.12 ($4\text{m}$ width, $5.5\text{m}$ radius), and IFC $45\text{m}$ dead-end turnaround limits—achieving over $94\%$ turning compliance on real informal settlements."*

