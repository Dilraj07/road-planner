# What Does a Street Cost? Displacement-Aware Reblocking for Informal Settlements

When every home in an informal settlement is given municipal street access, how many structures end up inside the new roads, and how much of that can smarter routing avoid for how much extra road length?

**Research Project · Experiential Learning Semester 5 (ELSEM5)**  
*RV College of Engineering (RVCE), Bengaluru, India*  
*Department of Computer Science & Engineering (Artificial Intelligence & Machine Learning)*

---

## Recent Breakthroughs & Technical Upgrades

1. **Adaptive Void-Space Medial-Axis Skeleton (`src/medial_graph.py`):**
   * Replaced flawed **Centroid Voronoi** (which caused $64.3\%$ of candidate centerlines to slice directly through building roofs) with an exterior boundary-sampled medial-axis skeleton.
   * Achieves **$0.0\%$ roof cuts in void space** with a mean gap clearance of $7.06\,\text{m}$ and automatic `demolition_bridge` fallback for touching roofs.
2. **Collision-Aware Elastic Band (EB) Smoothing (`src/geometry_audit.py`):**
   * Replaced blind corner-cutting (which pulled centerlines into corner dwellings) with a physics-based elastic band optimizer that actively bends *away* from dwelling facades.
   * Reduces centerline tortuosity to $\tau = 1.022$ while eliminating blind-smoothing building penetrations.
3. **Statutory Vehicle Kinematics & Drivability Audits (`src/geometry_audit.py`):**
   * Parameterized by dynamic `VehicleProfile` (e.g., Mini Fire Tender under Cape Town By-law s.12: $4.0\,\text{m}$ width, $5.5\,\text{m}$ turning radius; Indian NBC 2016 Part 4: $6.0\,\text{m}$ width, $9.0\,\text{m}$ radius).
   * Implements **3 m Wheelbase-Chord Menger Curvature** ($R_k$), **AASHTO / IRC Off-Tracking Swept-Path Widening** ($\Delta w = \frac{L^2}{2 R_k}$), and **IFC 503.2.5 $45\,\text{m}$ Dead-End Turnaround Audits**.
4. **4-Tier Architectural Damage Classification:**
   * Moves beyond crude binary building hits to realistic municipal damage tiers:
     * Tier 1: Untouched (`none`, $0\%$ overlap)
     * Tier 2: Facade / Porch Clip (`facade_clip`, $<20\%$ overlap)
     * Tier 3: Partial Retrofit (`partial_retrofit`, $20\%-50\%$ overlap)
     * Tier 4: Severe Demolition (`severe_demolition`, $\ge 50\%$ overlap or remaining area $<12\,\text{m}^2$)
5. **4-Rule Physical Feasibility Site Eligibility Gate (`src/site_eligibility.py`):**
   * Filters out formal/accessible or synthetic blocks via 4 empirical rules: paved lane exclusion, genuine landlocked deficit ($N \ge 20, k_{\max} \ge 3$), anti-blob footprint area, and orientation Shannon entropy ($H_\theta \ge 1.2$).
6. **Standardized Municipal GIS Export Layers (`scripts/04_export_geometric_layers.py`):**
   * Exports 4 standardized GeoPackages (`candidate_medial_graph.gpkg`, `smoothed_carriageways.gpkg`, `swept_path_road_poly.gpkg`, `buildings_severity_4color.gpkg`) and `drivability_scorecard.json` for Streamlit co-design and QGIS cartography.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run unit and drivability test suites
python3 -m pytest -v tests/test_drivability.py tests/test_physical_feasibility.py

# 3. Export standardized GIS layers for a synthetic geometry fixture
python3 scripts/04_export_geometric_layers.py --site dar_tandale --vehicle mini_fire_tender

# 4. Generate the master 4-panel drivability showcase visual
python3 tools/reporting/05_generate_dilraj_showcase.py
```

---

### Run the mapped-street planner

```bash
python scripts/03_hierarchical_eval.py --graph medial --sample 3 --threads 1
```

The hierarchical runner uses mapped drive streets by default. New tie-ins are
included in route length and checked for footprint and civic conflicts. A
`PARTIAL` result has a solved subset or misses the measured access target.
Parcel frontage is a screening metric. Practical access still depends on
verified entrances, street eligibility, and a constructible final corridor.

Mapped runs write to `results/hierarchical/mapped/`. Use `--street-roots boundary`
to run the historical perimeter assumption in its own output directory.
The committed 64-building Tandale GIS overlay is a synthetic candidate-geometry
demonstration. The mapped planner requires a real source snapshot for that site.
New fixtures generated with `scripts/01_fetch_clean_sites.py --mock` go under
`data/mock_sites/`.

To screen a plan against local evidence, supply georeferenced files for any of
the following layers:

| Option | Contents |
| --- | --- |
| `--allowed-area` | Polygons covering permitted road works, including permitted street tie-ins. |
| `--protected-barriers` | Protected lines or polygons such as drains, walls, or utility easements. Use a polygon when the feature requires a setback. |
| `--entrance-approaches` | Surveyed or otherwise verified walking LineStrings, digitized from a building door toward a usable route. The door must match one footprint within 0.25 m. |

The solver screens the full proposed right-of-way at each tier's width.
Mapped plans can return a partial network when hard exclusions cut off some
frontage targets. The output counts those targets and identifies the affected
parcels that still lack frontage. The single-tier baseline keeps its full
target set for comparison.
Use `--pedestrian-only` with mapped streets to compare a walking network that
adds no vehicle corridors. It targets walking frontage and reports the vehicle
spine as skipped. The walking network still needs an admissible path to a
mapped street.
Use `--max-severe 0` to test a layout with zero severe footprint impacts, or
set a higher integer cap. The solver prioritizes serving targets within the
cap, then minimizes route costs. In a two-tier plan the walking stage counts the
union with the selected vehicle spine against the same cap. The cap covers
the nominal rights-of-way. A widened vehicle swept path needs a separate check.
Entrance approaches are scored separately from parcel frontage. Missing or
ambiguous approaches receive no access credit and are reported as unknown.
Add `--entrance-targets` to use the mapped approaches as walking targets.
The planner connects only at actual intersections with candidate routes or
mapped streets. It reports how many doors connect, lack evidence, or remain
blocked or unserved. Evaluation CSVs include each approach's outcome and its
zero-based feature position in the input layer. The vehicle tier keeps its parcel-layer target, and
parcel frontage and 30-metre service reach are still scored separately.
The planar corridor screen leaves grade,
permissions beyond the supplied envelope, and vehicle movements to field review.

When the geometric scorecard refines a vehicle corridor, it holds mapped street
and walking-path junctions in place. It keeps the original alignment if refinement
adds pavement over a building footprint or violates supplied site constraints.
The scorecard reports the number of reverted corridors and screens the final
swept footprint, which can exceed the solver's nominal right-of-way at bends.

Mapped evaluations screen vehicle alignments by default. The check covers
drawn bends, turns at junctions and mapped street tie-ins, dead-end distance
to a street or loop, and swept impacts. A rejected vehicle spine triggers a
new walking-only solve from mapped streets. Use `--no-require-vehicle-check`
for exploratory comparisons. The planar screen supports field review.

Mapped solves start with a deterministic set of routes. Evaluation CSVs report
the number of admitted targets, targets covered, the coverage upper bound,
and whether the solver returned the start after reaching its time limit.

Use `--graph hybrid` to combine the gap-based graph with modeled parcel boundaries.
Where the gaps run out, those boundaries give the solver additional costed alignments.
Every proposed corridor still goes through the same footprint, site and vehicle checks.
For the Sri Ram Nagar pilot, use `--hybrid` and choose a separate `--out` directory.
Use `--walking-shortcut-budget 20` to let a mapped run spend up to 20 additional metres on walking connections.
The search compares trips between the same served access points, follows actual street geometry, and keeps the original footprint overlap and severe-impact limits. Candidate connections shorter than 0.5 m are excluded. The scorecard reports trips before and after the search.

### Sri Ram Nagar planning pilot

```powershell
python tools/reporting/03_run_sri_ram_nagar_pilot.py --vehicle-profile mini_fire_tender
```

The pilot uses the frozen Bengaluru street snapshot identified in the [matched comparison](results/audit/bengaluru_screening_ablation/README.md).
It writes `options.png`, `scorecard.json` and `field_review_points.geojson` to `reports/sri_ram_nagar_pilot/`.
The three panels show existing access, a walking upgrade and the outcome of vehicle screening. The scorecard reports modeled frontage and building entrance outcomes. Missing entrance evidence counts as unknown. The GeoJSON marks proposed street contacts, source street lines crossing mapped footprints, and locations flagged by the vehicle screen.

Supply `--entrance-approaches`, `--allowed-area` and `--protected-barriers` to rerun with local evidence.
Use `--exclude-footprint-crossings --out reports/sri_ram_nagar_pilot_street_check` for a sensitivity run that cuts street lines at mapped footprints and drops the fragments disconnected from streets outside the study boundary.
The `--vehicle-profile` option in both the pilot and `scripts/03_hierarchical_eval.py` selects the screening envelope and maneuver parameters independently of the nominal `--width`. The named profiles are assumptions for desktop comparison. Confirm the service vehicle, grades, usable clearances and street movements on site before advancing a design.

Run `python tools/reporting/05_sri_ram_nagar_fieldwork.py` to turn the pilot's review points into an editable QGIS GeoPackage. The [field guide](docs/SRI_RAM_NAGAR_FIELDWORK.md) explains the survey layers, which locations to visit first, and how to validate and rerun the pilot with accepted observations.

### Planning comparison maps

| Case | Maps |
| --- | --- |
| Barpak, Nepal | [Rural access test](results/figures/barpak_rural_planner_comparison.png) shows existing roads, candidate alignments, and selected walking corridors. |
| CapeTown1, South Africa | [Shared-graph comparison](results/figures/capetown1_matched_planner_comparison.png) shows the reproduced Zheng et al. rollout, our displacement-aware plans, and the gap-based planner on the same benchmark block. |
| Sri Ram Nagar, Bengaluru | [Pilot](results/figures/sri_ram_nagar_pilot.png), [compact-vehicle profile](results/figures/sri_ram_nagar_compact_vehicle.png), and [street geometry sensitivity](results/figures/sri_ram_nagar_street_geometry_sensitivity.png). |
| Sri Ram Nagar, Bengaluru | [Gap-only control](results/figures/sri_ram_nagar_gap_control.png), [hybrid candidates](results/figures/sri_ram_nagar_hybrid.png), and [walking shortcuts](results/figures/sri_ram_nagar_walking_shortcuts.png). |

These maps show modeled access and planar screening. Barpak and Bengaluru street inputs are from OpenStreetMap contributors. CapeTown1 uses the [Zheng et al. benchmark](https://github.com/tsinghua-fib-lab/road-planning-for-slums).

## Repository Layout

| Path | Purpose & Key Components |
|---|---|
| `src/medial_graph.py` | Adaptive void-space medial axis skeleton, same-building Voronoi filter, demolition bridge fallback, frontage terminal groups, and solver payload generator. |
| `src/geometry_audit.py` | Vehicle kinematics, 3-mode flat-cap buffers, 4-tier damage classification, Elastic Band smoothing, swept-path off-tracking, Menger curvature, and IFC dead-end audit. |
| `src/site_eligibility.py` | 4-rule physical feasibility gate, CONSORT eligibility funnel, and Shannon orientation entropy. |
| `src/exact_steiner.py` | HiGHS MILP Group Steiner solver with bidirected commodity flow constraints. |
| `src/data_loader.py` | Multi-city spatial data loader (Bengaluru, Dar es Salaam, Nairobi, Cape Town, Freetown) with CRS management. |
| `scripts/04_export_geometric_layers.py` | Standardized 4-color GeoPackage (.gpkg) and JSON scorecard exporter for UI & GIS. |
| `scripts/02_compare_geometry_v1_v2.py` | Statistical & visual benchmark comparator (Centroid Voronoi vs. Medial Axis). |
| `scripts/01_run_eligibility_gate.py` | Evaluates settlement blocks against the 4-rule feasibility gate. |
| `tools/reporting/05_generate_dilraj_showcase.py` | Generates 300 DPI 4-panel master presentation visual (`results/figures/dilraj_geometry_showcase.png`). |
| `results/export_layers/dar_tandale/` | GeoPackages and a candidate-geometry scorecard from the synthetic Tandale fixture. |
| `tests/` | Solver, geometry, access and evaluation regression tests. |
| `docs/audits/DILRAJ_GEOMETRY_DRIVABILITY_REPORT.md` | Formal engineering specification, empirical benchmarks, and oral defense script. |

### 5-Step Pipeline Map (`01_` to `05_`)

Runnable files under `scripts/` and `tools/reporting/` carry `01_` through `05_` prefixes matching the 5 project stages; core library modules in `src/` keep stable import names:

| Step | Core Library (`src/`) | Scripts (`scripts/`) | Reporting & Fieldwork (`tools/reporting/`) |
|---|---|---|---|
| **01 · Ingestion & Eligibility** | `data_loader.py`, `site_eligibility.py` | `01_fetch_clean_sites.py`, `01_run_eligibility_gate.py`, `01_slum_audit.py`, `01_compare_imagery_check.py` | `01_screen_kibera_sites.py` |
| **02 · Void-Space Gap Graph** | `reblock_core.py`, `medial_graph.py`, `corridor_graph.py` | `02_compare_geometry_v1_v2.py` | `02_reproduce_spatial_audit.py` |
| **03 · Exact MILP Optimization** | `exact_steiner.py`, `hierarchical_plan.py`, `network_shortcuts.py` | `03_hierarchical_eval.py`, `03_r1_windows.py`, `03_r2_exact_fronts.py`, `03_r3_slums.py`, `03_r3_freetown.py`, `03_run_ablation_r2.py`, `03_run_area.py`, `03_run_demo.py`, `03_diagnose_lockout.py` | `03_compare_capetown1_networks.py`, `03_compare_mapped_layouts.py`, `03_kibera_figure_cases.py`, `03_rural_figure_cases.py`, `03_replay_mshini_wam.py`, `03_run_sri_ram_nagar_pilot.py` |
| **04 · Drivability Audit & Metrics** | `geometry_audit.py`, `entrance_access.py`, `metrics.py` | `04_export_geometric_layers.py`, `04_analyze_freetown.py`, `04_analyze_r2.py`, `04_analyze_r3.py`, `04_r1_merge.py`, `04_dar_tables.py`, `04_unserved_summary.py` | `04_check_mshini_observed_route.py`, `04_reproduce_network_audit.py`, `04_explainability_analysis.py` |
| **05 · Demo, QGIS & Deliverables** | `app_demo.py` (Streamlit UI) | — | `05_sri_ram_nagar_fieldwork.py`, `05_build_rvce_ppt.py`, `05_generate_ppt_figures.py`, `05_generate_dilraj_showcase.py`, `05_generate_compact_slum_showcase.py`, `05_generate_mentor_visuals.py`, `05_generate_phase2_deck.py`, `05_generate_real_satellite_visuals.py`, `05_generate_showcase_master_visuals.py`, `05_make_progress_report.py`, `05_make_r3_preview.py` |

See [data and evidence](docs/DATA.md), the [roadmap](docs/ROADMAP.md), and the
[publication plan](docs/PUBLICATION_PLAN.md). `results/` keeps benchmark tables,
GIS exports and selected reference figures. The scripts in `tools/reporting/`
regenerate showcase figures with the relevant local data. Use `reports/` for
local review output and `results/hierarchical/<run>/logs/` for console logs.

---

## Team Subsystems & Handoff Interfaces

```
 [Arya: Data & Site Eligibility]
   │  Metric UTM buildings.gpkg, existing_alleys.gpkg, block boundary
   ▼
 [Dilraj: Adaptive Medial-Axis Geometry & Drivability]
   │  Graph G (clearance w_gap, tangents, bridges), 3-mode overlaps, frontage groups
   ▼
 [Akshar: HiGHS Exact Group Steiner Solver]
   │  Selected corridor subgraph T* (optimal street layout)
   ▼
 [Dilraj: Elastic Band Smoothing & Vehicle Drivability Audit]
   │  Swept-path carriageway, smoothed polylines, 4-tier building impacts, scorecard
   ▼
 [Ayush: Municipal Co-Design Simulator & QGIS Cartography]
```

---

## Citations & Statutory Standards

* **Indian NBC 2016 Part 4:** Fire and Life Safety ($6.0\,\text{m}$ width, $9.0\,\text{m}$ turning radius).
* **City of Cape Town By-law s.12:** Community Fire Safety ($4.0\,\text{m}$ width, $5.5\,\text{m}$ turning radius).
* **International Fire Code (IFC 503.2.5):** Dead-End Turnaround Limits ($45.7\,\text{m} / 150\,\text{ft}$).
* **Academic References:** Zheng et al. (*ACM SIGKDD 2023*), Brelsford et al. (*Science Advances 2018*), Soman et al. (*IJGI 2020*), Bettencourt & Marchio (*Nature 2025*).
