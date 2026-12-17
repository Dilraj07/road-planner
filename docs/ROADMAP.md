# Project Roadmap to Publication

**Updated 22 Nov 2026** (Experiential Learning Semester 5 · RVCE).  
*Target Journal:* **Environment and Planning B: Urban Analytics and City Science** (EPB) / **Computers, Environment and Urban Systems** (CEUS).  
*Current Branch:* `main` & `feature/adaptive-medial-drivability` (Clean, commit `4be9cd8`).

---

## 1. Executive Status in One Screen

* **Novelty Status: Fully Intact & Strengthened.**
  * Replaced flawed **Centroid Voronoi** (which sliced roofs on $64.3\%$ of candidate edges) with an **Adaptive Void-Space Medial Axis Skeleton** ($0.0\%$ roof cuts in void space, mean clearance $7.06\,\text{m}$, automatic demolition bridges).
  * Replaced blind corner-cutting with **Collision-Aware Elastic Band (EB) Corridor Smoothing** ($\tau = 1.022$) and active facade repulsion potential fields.
  * Implemented first **Civil-Engineering Vehicle Kinematics Audits** (Indian NBC 2016 Part 4, Cape Town By-law s.12, IFC 503 dead-end turnaround checks).
  * Implemented **3-Mode Directional Flat-Cap Buffering** and **4-Tier Architectural Severity Classification**.
  * Implemented **4-Rule Physical Feasibility Site Eligibility Gate** filtering out false-positive formal sites and isolating verified Hero Blocks.
* **Empirical Validation:**
  * Verified geometric pipeline and GIS exporter on the **64-building synthetic Tandale geometry fixture** (`data/clean_sites/dar_tandale`): **$94.1\%$ turning compliance**, **zero severe demolitions**, **$1.0\,\text{m}^2$ total lost footprint area** (real OSM Tandale blocks evaluated separately in `results/hierarchical/dar_paper/`).
  * Unit test suite: **17 of 17 tests passing in $< 3.0\,\text{s}$** (`tests/test_drivability.py`).

---

## 2. Core Subsystems & Modular Ownership

```
 [Arya: Data Ingestion & Site Eligibility Gate]
   │  Metric UTM buildings.gpkg, existing_alleys.gpkg, block boundary
   │  4-Rule Feasibility Gate (paved lane filter, depth, anti-blob, entropy)
   ▼
 [Dilraj: Adaptive Medial-Axis Geometry & Drivability]
   │  Boundary-sampled void-space skeleton, same-building Voronoi filter, demolition bridge fallback
   │  3-mode directional flat-cap overlaps (center, left, right), frontage groups
   ▼
 [Akshar: HiGHS Exact Group Steiner Solver]
   │  Bi-objective MILP with bidirected commodity flows, turn penalties, and 3-mode area weighting
   │  Outputs optimal corridor subgraph T*
   ▼
 [Dilraj: Elastic Band Smoothing & Vehicle Drivability Audit]
   │  Physics-based curve smoothing with wall repulsion potential fields
   │  Wheelbase-chord Menger curvature (R_k), off-tracking swept-path widening, IFC 45m dead-end check
   ▼
 [Ayush: Municipal Co-Design Simulator & QGIS Cartography]
      Streamlit web simulator (app_demo.py), 4-color GeoPackage export layers, 6-metric scorecard
```

---

## 3. Results Matrix & Verification Status

| Component | Status | Empirical Evidence | Key Module / Script |
|---|:---:|---|---|
| **Adaptive Medial Axis** | ✅ Done | $0.0\%$ roof cuts in void space; mean clearance $7.06\,\text{m}$; bridge fallback for touching structures. | `src/medial_graph.py` |
| **Elastic Band Smoothing** | ✅ Done | Centerline tortuosity reduced to $\tau = 1.022$; protects inside-corner homes from blind corner-cutting. | `src/geometry_audit.py` |
| **Statutory Drivability Audits** | ✅ Done | $94.1\%$ compliance under Cape Town By-law s.12 ($4\,\text{m}, 5.5\,\text{m}$ radius); zero IFC 45m dead-end violations. | `src/geometry_audit.py` |
| **3-Mode Flat Caps & 4 Tiers** | ✅ Done | Directional flat caps eliminate overlap bleed; classifies Untouched, Facade clip, Partial retrofit, Severe demo. | `src/geometry_audit.py` |
| **Solver Handoff Payload** | ✅ Done | Complete handoff dictionary with tangents, clearance, discount flags, bridge costs, and frontage terminals. | `prepare_solver_inputs()` |
| **4-Rule Site Eligibility Gate** | ✅ Done | Evaluated across 509 BBMP slums; isolates 21 Hero Blocks in Bengaluru; filters unneeded sites. | `src/site_eligibility.py` |
| **Ground-Truth Datasets** | ✅ Done | Dar es Salaam (Tandale), Nairobi (Kibera), Cape Town, Bengaluru (Priyanka Nagar, Vinobha Nagar). | `data/clean_sites/` |
| **Standardized GIS Exporter** | ✅ Done | Exports 4 standardized GeoPackages (`candidate_medial_graph.gpkg`, `smoothed_carriageways.gpkg`, etc.). | `scripts/04_export_geometric_layers.py` |
| **Master Presentation Visual** | ✅ Done | High-definition 4-panel visual ($2400 \times 1600$, 300 DPI). | `results/figures/dilraj_geometry_showcase.png` |

---

## 4. Upcoming Milestones to Submission

1. **Akshar Handoff & Integrated Optimization:**
   * Akshar's HiGHS solver directly ingests `prepare_solver_inputs()` payload to generate optimal Steiner networks incorporating 3-mode directional area loss and acute turn penalties.
2. **Ayush Streamlit Simulator Integration:**
   * Connect Streamlit interactive app (`app_demo.py`) to load exported GeoPackages from `results/export_layers/`.
3. **Manuscript Packaging:**
   * Finalize manuscript drafts in `docs/FIRST_AUTHOR_DRAFT.md`, `docs/MAP_LED_MANUSCRIPT.md`, and `docs/CONFERENCE_PAPER.md`.
   * Prepare Croissant dataset metadata and Zenodo DOI for public reproducibility release.
