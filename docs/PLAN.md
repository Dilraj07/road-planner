# Rolling Journal Submission Plan (EPB / CEUS)

**Target Journal:** *Environment and Planning B: Urban Analytics and City Science* (EPB) / *Computers, Environment and Urban Systems* (CEUS)  
**Status:** ✅ **Methodology Upgraded with Adaptive Medial-Axis Geometry, Elastic Band Smoothing & Physical Drivability Audits**

Following the integration of our **Adaptive Void-Space Medial Axis Skeleton** (`src/medial_graph.py`), **Collision-Aware Elastic Band Corridor Smoothing** (`src/geometry_audit.py`), and **4-Rule Site Eligibility Gate** (`src/site_eligibility.py`), the project provides an end-to-end mathematical and civil-engineering pipeline.

---

## 🚀 Key Methodological Upgrades (Completed)

1. **Void-Space Medial Axis (Replaces Centroid Voronoi):**
   * Eliminates the $64.3\%$ roof cuts caused by Centroid Voronoi on asymmetric clusters.
   * Exterior boundary sampling ($1.5\,\text{m}$ step, corner-preserving) + same-building ridge filter + demolition bridge reconnection.
2. **Collision-Aware Elastic Band (EB) Corridor Smoothing:**
   * Actively balances curve smoothness against building wall repulsion potential fields.
   * Reduces centerline tortuosity to $\tau = 1.022$ while protecting inside-corner dwellings.
3. **Statutory Vehicle Kinematics Audits:**
   * Parameterized by dynamic `VehicleProfile` (Indian NBC 2016 Part 4: $6.0\,\text{m}$ width, $9.0\,\text{m}$ turning radius; Cape Town By-law s.12: $4.0\,\text{m}$ width, $5.5\,\text{m}$ turning radius).
   * Menger curvature turning circle audits ($R_k \ge R_{\min}$), AASHTO/IRC swept-path corner widening ($\Delta w = \frac{L^2}{2 R_k}$), and IFC 503.2.5 $45\,\text{m}$ dead-end turnaround audits.
4. **4-Tier Architectural Damage & 3-Mode Flat-Cap Buffers:**
   * Directional flat caps (`center`, `left`, `right`) preventing overlap bleed.
   * Civil-engineering severity classification: Untouched ($0\%$), Facade clip ($<20\%$), Partial retrofit ($20\%-50\%$), Severe demolition ($\ge 50\%$ or $<12\,\text{m}^2$).
5. **4-Rule Physical Feasibility Eligibility Gate:**
   * Eliminates false-positive formal/regular blocks using paved lane exclusion, minimum depth, anti-blob footprint area, and orientation Shannon entropy ($H_\theta \ge 1.2$).

---

## 👥 Subsystem Ownership & Roles

| Team Member | Subsystem Ownership | Core Deliverables |
|---|---|---|
| **Arya** | Data Ingestion, CRS Integrity & Site Eligibility | `src/site_eligibility.py`, `scripts/run_eligibility_gate.py`, curated ground truth (`data/clean_sites/`) |
| **Dilraj** | Computational Geometry & Drivability Architecture | `src/medial_graph.py`, `src/geometry_audit.py`, `scripts/compare_geometry_v1_v2.py`, 4-panel showcase |
| **Akshar** | Exact Optimization & Mathematical Solvers | `src/exact_steiner.py` (HiGHS MILP, bidirected commodity flows, turn penalties, 3-mode area weighting) |
| **Ayush** | Municipal Co-Design Simulator & Cartography | `scripts/export_geometric_layers.py`, Streamlit app (`app_demo.py`), 4-color GeoPackage export layers |

---

## 📅 Revised Roadmap to Submission

| Phase | Milestone & Focus | Status | Deliverables |
|---|---|:---:|---|
| **Phase 1: Geometry & Drivability Upgrades** | Implement void-space medial axis, elastic band smoothing, and kinematic audits. | ✅ Done | `src/medial_graph.py`, `src/geometry_audit.py`, 17 unit tests passing |
| **Phase 2: Solver Payload & Frontage Handoff** | Package 3-mode directional flat-cap overlaps, turn penalties, and frontage terminals for HiGHS MILP. | ✅ Done | `prepare_solver_inputs()`, `compute_building_frontage_groups()` |
| **Phase 3: Multi-City Ground-Truth Audits** | Evaluate pipeline on Dar es Salaam Tandale, Nairobi Kibera, Cape Town, and Bengaluru Hero Blocks. | ✅ Done | `results/export_layers/dar_tandale/`, $94.1\%$ turning compliance, 0 severe demolitions |
| **Phase 4: Co-Design UI & GIS Integration** | Streamlit simulator and standardized 4-color GeoPackage export layers for municipal stakeholders. | ✅ Done | `candidate_medial_graph.gpkg`, `smoothed_carriageways.gpkg`, `swept_path_road_poly.gpkg`, `buildings_severity_4color.gpkg` |
| **Phase 5: Manuscript Finalization** | Synthesize empirical findings into full journal manuscript (EPB/CEUS format). | 🔄 Active | Complete draft in `docs/CONFERENCE_PAPER.md`, publication plan |
