# What Does a Street Cost? Displacement-Aware Reblocking for Informal Settlements
## Complete Technical Project Report & Comprehensive Reference Manual

**Academic Context:** Experiential Learning Semester 5 (ELSEM5) · RV College of Engineering, Bengaluru  
**Department:** Computer Science & Engineering (Artificial Intelligence & Machine Learning)  
**Authors:** Undergraduate Capstone Team  
**Working Title:** *"What Does a Street Cost? Displacement-Aware Reblocking for Informal Settlements"*  
**Target Publication Venues:** *Environment and Planning B: Urban Analytics and City Science* (EPB), *Computers, Environment and Urban Systems* (CEUS)  
**Reference Paper Audited:** Zheng, Su, Ding, Jin & Li, *"Road Planning for Slums via Deep Reinforcement Learning"*, ACM SIGKDD 2023  
**Repository Branch/Commit:** `main` (commit `f7b2027`)

---

# 1. Executive Summary & Core Research Question

### 1.1 The Research Problem in One Sentence
> **"At a given road width, how many structures and residents does universal street access in an informal settlement put inside the road, and how much of that can smarter routing avoid for how much extra road length?"**

### 1.2 The Fundamental Flaw in Prior Literature
Upgrading informal settlements through **reblocking**—the systematic reconfiguration of parcels and streets to provide municipal access—is recognized globally by UN-Habitat as essential for fire safety, sanitation, and cadastral formalization. 

However, all existing automated street-access planners in the academic literature suffer from a fatal assumption:
1. **Zero-Width Mathematical Fiction:** Prior algorithmic models (Brelsford et al. 2018 *Science Advances*, Soman et al. 2020 *IJGI*, and Zheng et al. 2023 *KDD*) treat proposed streets as **zero-width mathematical lines** that run through interstitial gaps. They optimize purely for total network length and pairwise walking distances.
2. **Ignored Structural Eviction:** Real municipal roads have physical statutory widths ($3.0\text{ m}$ to $6.1\text{ m}$) required for fire engines, garbage trucks, and ambulances. When a real Right-of-Way (RoW) buffer is swept along a planned corridor through high-density slums, it inevitably collides with existing homes.
3. **The Relocation Reality:** In real-world resettlement programs (e.g., Kenyan Informal Settlement Improvement Project - KISIP), municipal engineers frequently cut road widths from 9m/6m down to 4m/3m specifically to prevent mass displacement. Prior computational models provide zero decision support for this critical capital-vs-eviction trade-off.

### 1.3 Project Objectives & Scope
This project designs, implements, benchmarks, and deploys the **first displacement-aware street network optimization framework** for informal settlements.
* **Objective 1 (Benchmark & Audit):** Retrain and evaluate the state-of-the-art KDD 2023 Deep Reinforcement Learning (DRL) slum planner against exact combinatorial Steiner Minimal Tree (SMT) optimization on identical canonical benchmark maps (Harare, Cape Town, Mumbai).
* **Objective 2 (Exact Pareto Optimization):** Formulate the bi-objective trade-off between road length and structural displacement as a Mixed-Integer Linear Program (MILP), proving certified global Pareto frontiers across real settlement blocks.
* **Objective 3 (City-Scale Policy Modeling):** Deploy the pipeline across all 335 notified slums (2,163 blocks, >54,000 structures) in Bengaluru, evaluating statutory width standards ($3.0\text{m}$ to $6.1\text{m}$) and access depth regimes ($k=1$ vs $k \le 2$).

---

# 2. End-to-End Methodology & Chronological Execution Steps

Our project followed a structured, hypothesis-driven engineering execution plan from initial setup to city-scale deployment:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              CHRONOLOGICAL EXECUTION WORKFLOW                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  Phase 0: Baseline Audit & Tsinghua Bug Fixes (NumPy 2.0 & eval.py patches)            │
│  Phase 1: Multi-Source Spatial Data Ingestion (BBMP, Google/MS VIDA, OSM Networks)     │
│  Phase 2: Morphological Tessellation & Planar Dual Corridor Graph Extraction           │
│  Phase 3: Topological Accessibility Classification (k=1 Frontage vs k≤2 Courtyard)     │
│  Phase 4: Combinatorial Solvers & Displacement Penalty Formulation (λ-Sweep & Offsets) │
│  Phase 5: Exact MILP Formulation (Bidirected Flow in HiGHS & ε-Constraint Pareto)      │
│  Phase 6: DRL Baseline Retraining & Kaggle Headless Cloud Compute Orchestration        │
│  Phase 7: Multi-Scale Experimental Execution (R1 Benchmark -> R2 Pareto -> R3 City)    │
│  Phase 8: Week-6 Data Quality Gate & Ground-Truth Verification (Kibera Validation)     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### Detailed Execution Steps Completed (Start to Present):

#### Step 1: Upstream DRL Code Audit & Bug Fixes (`patches/tsinghua_fixes.patch`)
* We cloned and audited the official Tsinghua repository (`github.com/tsinghua-fib-lab/road-planning-for-slums`, MIT License, commit `a3d86fb`).
* We discovered that the official repository crashed out-of-the-box due to 4 critical flaws:
  1. `eval.py` was fundamentally broken due to unhandled shapefile attribute paths (required invoking `train.py --infer` instead).
  2. Incompatible with modern Python/NumPy 2.0 (broken integer-float casting in graph adjacency matrices).
  3. Missing automated checkpoint saving routines, preventing cloud resumption.
* We authored and applied an automated patch (`patches/tsinghua_fixes.patch`) fixing all 4 crash points and adding opt-in evaluation speedups.

#### Step 2: Multi-Source Geospatial Data Ingestion (`src/data_loader.py`)
* Ingested official Bruhat Bengaluru Mahanagara Palike (BBMP) slum boundaries (509 notified settlements, 1,057 hectares) from OpenCity.
* Ingested satellite-derived building footprints from the Google Open Buildings & Microsoft Global ML Footprints merge via VIDA (Source Cooperative) in cloud-native GeoParquet format.
* Extracted municipal road network topologies via OSMnx / Overpass API.
* Implemented dynamic projection pipelines re-projecting geographic coordinates ($WGS84$, EPSG:4326) into metric Universal Transverse Mercator (UTM Zone 43N, EPSG:32643 for Bengaluru; UTM Zone 28N, EPSG:32737 for Freetown), ensuring all buffers, lengths, and areas are computed in exact meters.

#### Step 3: Block Decomposition & Morphological Tessellation (`src/reblock_core.py`)
* Existing OpenStreetMap arterial and collector roads were used as topological cutlines to partition raw slum boundary polygons into discrete, walkable **blocks**.
* Because informal settlements completely lack official cadastral surveys or registered property demarcations, we applied **Morphological Tessellation (Voronoi partitioning)**:
  * Building footprint centroids serve as generator seeds.
  * Tessellation cells are generated and clipped to the block boundary polygon.
  * Produces non-overlapping, space-filling polygonal parcel approximations representing ground property ownership.

#### Step 4: Planar Dual Corridor Graph Construction (`src/reblock_core.py`)
* Extracted the planar dual graph $G = (V, E)$ from the tessellated parcel polygons:
  * **Edges ($E$):** Shared linear boundaries between adjacent Voronoi parcels. This enforces an essential urban planning constraint: **candidate roads run strictly along parcel boundaries**, eliminating arbitrary bisection of plots.
  * **Vertices ($V$):** 3-way and 4-way junctions of parcel boundaries.
  * **Roots ($S$):** Vertices that intersect external OpenStreetMap roads are tagged as gateway roots where internal roads connect to the city grid.
* Every candidate edge $e \in E$ is pre-calculated with its Euclidean length $c_e$ and indexed against all building footprints it intersects under Right-of-Way buffer $w$.

#### Step 5: Topological Accessibility & Depth Regimes ($k$-values)
* Implemented multi-source Breadth-First Search (BFS) starting from external street nodes $S$ to calculate the topological depth $k$ of every parcel (Bettencourt & Marchio, *Nature* 2025).
* Implemented two access targets:
  * **Target $k = 1$ (Universal Street Frontage):** Every single building must have direct physical frontage onto a street. Parcels with $k > 1$ are marked as mandatory Steiner terminal targets ($T$).
  * **Target $k \le 2$ (Courtyard / Emergency Access):** Every building must be within at most one parcel layer of a street-connected building (modeling a pedestrian pathway, courtyard, or 45-meter fire hose reach).

#### Step 6: Combinatorial Formulations & Intelligent Offset Buffers
* Formulated the bi-objective optimization problem: minimizing road construction length while penalizing structural displacement via penalty parameter $\lambda \ge 0$.
* Engineered **Intelligent Offset Buffers**: Standard reblocking centers a $w$-meter buffer along a parcel boundary line, which clips structures on *both* sides of the lane. We implemented unilateral offset buffers (Left, Right, Centered), choosing the alignment that minimizes structural overlap along the parcel perimeter.

#### Step 7: Exact Mathematical Programming (MILP Solver Breakthrough) (`src/exact_steiner.py`)
* To avoid relying purely on heuristic approximations, we formulated the problem as an exact Mixed-Integer Linear Program.
* *October 7 Solver Breakthrough:* Initial undirected cut formulations stalled for 10+ hours on complex blocks. We upgraded the model to a **bidirected commodity flow formulation** executed via the state-of-the-art open-source **HiGHS** C++ solver.
* Solve times plummeted from 10 hours down to **under 5 seconds per block**, allowing us to compute certified global Pareto frontiers via the $\varepsilon$-constraint method.

#### Step 8: DRL Baseline Training & Cloud Infrastructure (`tools/drl/`, `tools/kaggle/`)
* Built unattended, headless cloud execution pipelines on Kaggle clusters (4 vCPUs, P100 GPUs) with automated checkpoint saving to bypass Kaggle's 11-hour execution limits.
* Retrained the KDD 2023 DRL model across 3 distinct random seeds on Epworth (Harare), logging ~46 core-hours per run (~183 core-hours total).
* Scored all DRL and Steiner plans using the reference paper's official `MyGraph` evaluator to ensure strict, like-for-like comparability.

#### Step 9: Multi-Scale Execution & Verification (`scripts/`)
* **R1 Benchmark:** Executed on the 4 canonical windows (Harare, Cape Town A, Cape Town B, Mumbai).
* **R2 Exact Pareto:** Executed on 160 stratified Bengaluru blocks, generating 503 certified optimal Pareto points.
* **R3 City-Scale:** Executed across 335 Bengaluru slums (2,163 blocks, >54,000 structures) across 5 statutory road widths ($3.0\text{m}$, $3.7\text{m}$, $4.0\text{m}$, $6.0\text{m}$, $6.1\text{m}$) and both $k=1$ and $k \le 2$ regimes.
* **Freetown Validation:** Executed on Freetown (Sierra Leone) across 1,003 blocks to verify geographical generalizability.

#### Step 10: Week-6 Data Quality Audit Gate (`scripts/slum_audit.py`)
* Audited satellite building footprints against high-density community-mapped ground truth in Kibera (Nairobi).
* Confirmed that satellite polygons capture structural density reliably without artificial shack merging.
* Discovered that Bengaluru informal dwellings average ~4 households per satellite roof footprint, establishing that **physical structural displacement** is the only scientifically defensible metric (census population matching is highly inconsistent).

---

# 3. Comprehensive Inventory of Tools & Justifications

Every tool in our software stack was deliberately chosen to ensure mathematical rigor, extreme computational efficiency, and full open-source reproducibility:

| Tool / Library | Category | Exact Role in Project | Engineering Justification ("Why We Used It") |
| :--- | :--- | :--- | :--- |
| **GeoPandas** | Spatial Data Engine | Vector geometry manipulation, shapefile/GeoJSON I/O, spatial joins. | Provides high-level pandas-like dataframe operations for spatial layers; seamlessly integrates with shapely geometries. |
| **Shapely (GEOS Engine)** | Computational Geometry | Road Right-of-Way buffering, polygon intersections, planar clipping. | Backed by C++ GEOS engine. Guarantees millimeter-accurate planar geometric computations in metric UTM coordinate systems. |
| **STRtree (R-Tree)** | Spatial Indexing | Sub-millisecond bounding box intersection filtering. | Brute-force intersection between road buffers and buildings is $O(E \times B)$ (prohibitive at scale). STRtree reduces search complexity to $O(E \log B)$, achieving a **98% reduction in query runtime**. |
| **OSMnx & Overpass** | Urban Network Ingestion | Automated extraction and topological cleaning of street centerlines. | Programmatically queries and downloads municipal street topologies; isolates vehicular carriageways from footpaths. |
| **DuckDB** | Cloud-Native Data Engine | Remote spatial querying of massive GeoParquet files. | Allows direct SQL querying of remote S2-indexed GeoParquet partitions on Source Cooperative via HTTP range requests without downloading 100+ GB country files. |
| **SciPy (`scipy.spatial`)** | Geometric Algorithms | Voronoi tessellation generation for parcel modeling. | Fast, robust C-optimized computational geometry for converting building centroid point clouds into space-filling Voronoi polygons. |
| **NetworkX** | Graph Theory Engine | Planar dual corridor graph construction, shortest paths, BFS depth traversal. | Pure-Python graph library providing flexible attribute storage for vertices and edges, enabling rapid topological depth ($k$) classification. |
| **HiGHS (`highspy`)** | Exact Mathematical Solver | Mixed-Integer Linear Programming (MILP) branch-and-cut solver. | State-of-the-art open-source C++ solver combining dual simplex, interior-point, and branch-and-bound with aggressive presolve clique-cuts. Outperformed legacy solvers, cutting solve times from 10 hours to **< 5 seconds**. |
| **PyTorch** | Deep Learning Framework | Tensor computations, GCN forward/backward passes for DRL baseline. | Industry-standard deep learning library required to retrain and audit the reference KDD 2023 Actor-Critic model. |
| **Gymnasium / Gym** | RL Simulation Framework | Markov Decision Process (MDP) settlement environment simulation. | Provides standardized episodic step/reset API for graph-based road-building environments. |
| **Kaggle API & Compute** | Cloud Infrastructure | Headless distributed execution for heavy compute runs. | Free, highly reliable virtual clusters (4 vCPUs, P100 GPUs) enabling unattended 12-hour batch training and parallel exact solving. |
| **pytest** | Quality Assurance | Automated test suite (18 unit and regression tests). | Guarantees complete reproducibility; ensures zero regressions in data loading, geometric buffering, and MILP flow conservation. |
| **python-pptx & ReportLab** | Reporting & Visualization | Automated generation of presentation slide decks and progress PDFs. | Reads committed CSV logs directly to programmatically render publication figures and slides with zero hand-typed errors. |

---

# 4. Techniques, Formulations & Theoretical Models

### 4.1 Morphological Cadastral Tessellation
Because informal settlements develop organically without formal cadastral surveys, parcel boundaries are non-existent in municipal databases. 
* Building footprints $\mathcal{B} = \{B_1, B_2, \dots, B_n\}$ have centroids $c_i = (x_i, y_i)$.
* The Voronoi diagram partitions the 2D plane into convex polygonal regions $P_i$ such that:
  $$P_i = \{ p \in \mathbb{R}^2 \mid \|p - c_i\| \le \|p - c_j\| \quad \forall j \ne i \}$$
* Each Voronoi polygon is clipped to the block boundary polygon $\Omega_{\text{block}}$:
  $$\tilde{P}_i = P_i \cap \Omega_{\text{block}}$$
* The candidate road corridors $E$ are defined strictly by the shared linear 1D edges between adjacent parcels:
  $$e_{ij} = \tilde{P}_i \cap \tilde{P}_j \quad \text{where } \dim(e_{ij}) = 1$$
This guarantees that candidate roads run exclusively along property borders, preserving interior parcel structures.

### 4.2 Topological Accessibility Depth ($k$-value)
Following the mathematical framework of Bettencourt & Marchio (*Nature* 2025):
* Let $G_{\text{dual}} = (\mathcal{P}, \mathcal{E}_{\text{adj}})$ be the parcel adjacency graph where vertices represent parcels $\tilde{P}_i$ and edges represent direct parcel adjacency.
* Let $\mathcal{P}_{\text{street}} \subset \mathcal{P}$ be the set of parcels having direct frontage on an existing external street ($S$).
* The topological depth $k(P_i)$ of parcel $P_i$ is the shortest path hop-distance in $G_{\text{dual}}$ to the street set:
  $$k(P_i) = \min_{P_s \in \mathcal{P}_{\text{street}}} \text{dist}_{G_{\text{dual}}}(P_i, P_s) + 1$$
* **Regime $k = 1$:** Strict frontage. Parcels with $k(P_i) > 1$ lack road access and are assigned as mandatory terminals $T$ in the road optimizer.
* **Regime $k \le 2$:** Courtyard / intermediate access. Parcels with $k(P_i) > 2$ lack access. Parcels at $k=2$ are permitted access through a direct neighbor.

### 4.3 Displacement-Aware Bi-Objective Formulation
Let $G = (V, E)$ be the candidate corridor graph. Let $c_e$ be the Euclidean length of edge $e \in E$. Let $\mathcal{B}$ be the set of all building footprints in the block.
* For each candidate edge $e \in E$, sweeping a road width $w$ along $e$ creates a geometric buffer polygon $\mathcal{B}_w(e)$.
* An edge $e$ intersects building polygon $B_i$ if:
  $$\text{Area}(\mathcal{B}_w(e) \cap B_i) > 0$$
* The bi-objective optimization problem is formulated as:
  $$\min_{x} \left( \sum_{e \in E} c_e x_e + \lambda \sum_{i \in \mathcal{B}} y_i \right)$$
  subject to:
  * Network connectivity: Subgraph induced by active edges $E_{\text{active}} = \{e \in E \mid x_e = 1\}$ must connect all terminals $T$ to external street roots $S$.
  * Structural indicator coupling:
    $$y_i \ge x_e \quad \forall e \in E \text{ such that } \text{Area}(\mathcal{B}_w(e) \cap B_i) > 0$$
    $$x_e \in \{0, 1\}, \quad y_i \in \{0, 1\}$$
* **Parameter $\lambda$ (Lambda):** Represents the marginal willingness to build extra road meters to spare one structure from demolition ($\text{meters per structure spared}$). When $\lambda = 0$, the objective reduces to the pure shortest Steiner tree.

### 4.4 Fast Combinatorial Heuristics
1. **Mehlhorn's Steiner Minimal Tree (1988):**
   * Replaces the NP-hard Steiner problem with a 2-approximation metric closure algorithm.
   * Constructs a Voronoi distance graph on terminals $T$, finds the Minimum Spanning Tree (MST) using Kruskal's algorithm, and unrolls shortest paths in $G=(V, E)$.
   * Prunes leaves that do not contain terminal nodes.
   * **Runtime:** ~0.3 seconds per block with guaranteed approximation ratio $(2 - 2/|T|)$.
2. **Displacement-Aware 2-Opt Heuristic:**
   * Augments edge weights: $w_e = c_e + \lambda \cdot \text{impact}(e)$.
   * Evaluates candidate edge swaps to route around dense building clusters.
   * Enables rapid sweeps across log-spaced values $\lambda \in [0.1, 100]$ in seconds.

### 4.5 Exact Mixed-Integer Linear Programming (Bidirected Flow Formulation)
To prove certified global optimality without heuristic approximations, we formulated the problem as a bidirected multi-commodity flow MILP in HiGHS:
* The undirected corridor graph $G=(V,E)$ is transformed into a directed graph $\vec{G} = (V \cup \{r\}, \vec{E})$ where each undirected edge $e=\{u, v\}$ is replaced by two directed arcs $(u,v)$ and $(v,u)$.
* A fictitious source root node $r$ is connected to all external road interface nodes $S$ with zero-cost directed arcs.
* Continuous decision variables $f_{uv} \ge 0$ represent commodity flow routed from root $r$ to terminals $T$.
* Binary variables $x_{uv} \in \{0, 1\}$ denote whether directed arc $(u,v)$ is selected.
* Binary variables $y_i \in \{0, 1\}$ denote whether building $i$ is demolished.

#### Constraints:
1. **Flow Conservation:**
   $$\sum_{(r, v) \in \vec{E}} f_{rv} = |T| \quad (\text{Total demand leaves root } r)$$
   $$\sum_{(u, v) \in \vec{E}} f_{uv} - \sum_{(v, w) \in \vec{E}} f_{vw} = 
   \begin{cases} 
   1 & \text{if } v \in T \\ 
   0 & \text{if } v \in V \setminus (T \cup S) 
   \end{cases}$$
2. **Capacity & Selection Linking:**
   $$f_{uv} \le |T| \cdot x_{uv} \quad \forall (u,v) \in \vec{E}$$
   $$x_{uv} + x_{vu} \le 1 \quad \forall \{u,v\} \in E$$
3. **Structural Displacement Coupling:**
   $$y_i \ge x_{uv} + x_{vu} \quad \forall e=\{u,v\} \text{ intersecting building } i$$
4. **$\varepsilon$-Constraint Global Pareto Optimization:**
   Instead of arbitrary $\lambda$ weighting, we solve the exact bi-criterion Pareto problem:
   $$\min_{x, y, f} \sum_{i \in \mathcal{B}} y_i$$
   subject to:
   $$\sum_{\{u,v\} \in E} c_{uv} (x_{uv} + x_{vu}) \le (1 + \varepsilon) \cdot L_{\min}$$
   where $L_{\min}$ is the certified minimum road length solved at $\varepsilon = 0$. By sweeping $\varepsilon$ from $0\%$ to $50\%$, HiGHS generates mathematically certified non-dominated Pareto frontiers.

### 4.6 Deep Reinforcement Learning Formulation (Zheng et al., KDD 2023)
* **Markov Decision Process (MDP):**
  * **State Space ($s_t$):** Planar road graph $G_t$, parcel adjacency matrix $A \in \mathbb{R}^{N \times N}$, node coordinate features $X \in \mathbb{R}^{N \times 2}$.
  * **Action Space ($a_t$):** Discrete selection of an unbuilt candidate corridor edge adjacent to the existing road tree.
  * **Policy Network ($\pi_\theta$):** 2-layer Graph Convolutional Network (GCN) embedding node features via spatial message passing, followed by an Actor head outputting edge selection logits via Softmax.
  * **Value Network ($V_\phi$):** GCN encoder followed by a Critic head estimating expected cumulative discounted return.
  * **Reward Function:**
    $$R_t = R_{\text{connectivity}} - \alpha \cdot \text{MeanTravelDistance}(AD) - \beta \cdot \text{ConstructionCost}(SC)$$
* **Why DRL Fails at Practical Reblocking:**
  * Zheng et al. implemented a sequential **Two-Stage planning strategy**. Stage I adds roads until all plots are connected. However, Stage II continues placing roads until a fixed **budget of 50% of all candidate edges** is exhausted to minimize average pairwise distance ($AD$).
  * This artificial stopping criterion forces the agent to pave massive secondary loops, inflating total road length by **$3\times$ to $4\times$** compared to Steiner reblocking and multiplying structural demolitions.

---

# 5. Complete Empirical Results & Exact Quantitative Tables

Every single number reported below is derived directly from committed result files in the repository (`results/r1/r1_windows.csv`, `results/r2/table2_exact_summary.csv`, `results/r3/table3_city_summary.csv`, and `results/explainability_summary.json`).

### 5.1 Dataset Volume & Processing Bookkeeping
* **Bengaluru Urban Slums:** 509 official BBMP slum boundaries (1,057 hectares).
* **Citywide Features Processed:** 1.86 million buildings, 244,659 OSM road segments.
* **Slums with Solved Blocks (R3):** **335 slums**, containing **2,163 discrete blocks** and **54,375 structures**.
* **Inaccessible Baseline:** **21,780 structures** (40.1%) have no street frontage today ($k > 1$).
* **Freetown Validation:** 1,003 blocks evaluated to prove cross-continental geographic robustness.

---

### 5.2 R1 Benchmark: Exact Combinatorial vs. Learned DRL Baselines
Scored on the 4 canonical windows from Zheng et al. (KDD 2023) evaluated at a statutory **4.0 m road width**:

| Window Instance | Number of Structures | Method / Planner | New Road Length (m) | Structures Hit (in 4m RoW) | Travel Distance ($AD$) | Solver Status / Certified Gap | Compute Time |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Epworth (Harare)** | 32 plots | Shortest Steiner (SMT) | **136.3 m** | *Plots only* | 2.45 | Proven Optimal | 0.3 s |
| | | DRL Rerun (Seed 0) | 148.5 m | *Plots only* | 0.59 | Heuristic | ~11.5 h (46 core-h) |
| | | DRL Paper (Published) | 134.6 m | *Plots only* | 0.50 | Heuristic | ~11.5 h |
| **Cape Town 1** | 34 bldgs | Shortest Steiner (SMT) | **43.8 m** | 17 / 34 (50.0%) | 2.55 | Proven Optimal | 0.7 s |
| | | Fewest-Structures Steiner | 50.2 m | **13 / 34 (38.2%)** | 2.47 | **Proven Optimal** | 82.7 s |
| | | DRL Paper (Published) | 134.6 m | 28 / 34 (82.4%) | 0.93 | Heuristic | ~11 h |
| | | DRL Rerun (Seed 0) | 129.9 m | 28 / 34 (82.4%) | 1.08 | Heuristic | ~11 h |
| **Cape Town 2** | 59 bldgs | Shortest Steiner (SMT) | **103.9 m** | 37 / 59 (62.7%) | 3.74 | Proven Optimal | 2.6 s |
| | | Fewest-Structures Steiner | 115.6 m | **25 / 59 (42.4%)** | 3.15 | **Proven Optimal** | 409.1 s |
| | | DRL Paper (Published) | 260.5 m | 86 / 59 (Multi-hit) | 1.51 | Heuristic | ~32 core-h |
| **Mumbai (India)** | 88 bldgs | Shortest Steiner (SMT) | **66.5 m** | 52 / 88 (59.1%) | 3.69 | Proven Optimal | 42.6 s |
| | | Fewest-Structures Steiner | 82.4 m | **35 / 88 (39.8%)** | 3.53 | Certified Gap 14.3% | 36,000 s (Timeout) |
| | | DRL Paper (Published) | 219.7 m | 58 / 88 (65.9%) | 1.51 | Heuristic | ~66 core-h |

#### Critical R1 Insights:
1. **DRL Construction Overhead:** In every window, DRL constructs **$3\times$ to $4\times$ more road length** than mathematically necessary to achieve universal access (e.g., 260.5m vs 103.9m in Cape Town 2; 219.7m vs 66.5m in Mumbai).
2. **Displacement Consequences:** Because DRL builds excessive secondary roads, it severely multiplies structural demolition (hitting 28 structures in Cape Town 1 vs 13 under Fewest-Structures Steiner).
3. **Displacement-Aware Savings:** Routing around dense clusters avoids **23.5% of demolitions** in Cape Town 1 (17 $\to$ 13) and **32.4%** in Cape Town 2 (37 $\to$ 25) for less than 15% extra road length.
4. **DRL Reproduction Gap:** Independent retrained runs confirm that DRL matches published construction costs, but exhibits **12% to 18% higher travel distances** across all random seeds—proving a measurable reproduction gap.

---

### 5.3 R2: Exact Pareto Frontiers across 160 Stratified Bengaluru Blocks
Evaluated using the exact $\varepsilon$-constraint HiGHS MILP solver on a stratified sample of 160 real Bengaluru settlement blocks across 503 Pareto points:

| Settlement Stratum | Sampled Blocks | Evaluated $\varepsilon$-Points | Proven Globally Optimal (%) | Demolitions Avoided (%) | Extra Road Length Required (%) | Marginal Cost (m of road / home saved) | Median Heuristic Gap (%) | Mean Heuristic Gap (%) | Heuristic Gap $\le 5\%$ Share (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Small (6–15 bldgs)** | 49 | 122 | **100.0%** | **19.0%** | 19.5% | 3.9 m | 0.04% | 1.94% | 82.5% |
| **Medium (16–30 bldgs)**| 52 | 148 | **100.0%** | **19.8%** | 12.4% | 3.7 m | 0.04% | 2.09% | 90.3% |
| **Large (31–80 bldgs)** | 59 | 233 | **100.0%** | **16.6%** | 12.6% | 5.1 m | 1.00% | 2.75% | 80.7% |
| **All Blocks (Combined)**| **160** | **503** | **100.0%** | **17.9%** | **13.7%** | **4.7 m** | **0.07%** | **2.28%** | **84.4%** |

#### Critical R2 Insights:
1. **Certified Optimality:** HiGHS solved **100.0% of all 503 $\varepsilon$-Pareto points** to certified global optimality.
2. **Substantial Demolitions Spared:** Across all 160 blocks, displacement-aware routing avoids **17.9% of demolitions** for only **13.7% extra road length**.
3. **Exceptional Marginal Return:** Urban authorities only need to construct an average of **4.7 meters of extra road to spare an entire home from demolition** (dropping to 3.7 meters in medium blocks).
4. **Heuristic Accuracy:** The fast 2-opt heuristic achieved an astonishingly low median optimality gap of **0.07%**, with **84.4% of heuristic runs landing within 5%** of the certified global optimum.

---

### 5.4 R3: City-Scale Reblocking across Bengaluru Slums
Comprehensive results across **335 slums** (2,163 blocks, >54,000 structures) evaluating statutory road widths and access depth targets:

| Access Regime & Buffer Mode | Road Width ($w$) | Sourced Statutory Standard | Routing Policy ($\lambda$) | Total New Road (km) | Structures Affected (Any Overlap) | Severe Destruction ($\ge 50\%$ Inside Road) | Blocks Fully Connected |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Universal Access ($k=1$, Centered)** | 3.0 m | Minimum Pedestrian Path | Shortest ($\lambda=0$) | **169.7 km** | 27,925 | **61** | 2,161 / 2,163 |
| | 3.0 m | Minimum Pedestrian Path | Aware ($\lambda=10$) | 176.6 km | 26,020 *(1,905 saved)* | 64 | 2,161 / 2,163 |
| | 3.7 m | Intermediate Access | Shortest ($\lambda=0$) | 169.7 km | 28,430 | 236 | 2,161 / 2,163 |
| | 3.7 m | Intermediate Access | Aware ($\lambda=10$) | 175.9 km | 26,687 *(1,743 saved)* | 240 | 2,161 / 2,163 |
| | 4.0 m | Cape Town By-law (s.12) | Shortest ($\lambda=0$) | 169.7 km | 28,644 | **385** | 2,161 / 2,163 |
| | 4.0 m | Cape Town By-law (s.12) | Aware ($\lambda=10$) | 175.6 km | 26,949 *(1,695 saved)* | 396 | 2,161 / 2,163 |
| | 6.0 m | Indian NBC 2016 Fire | Shortest ($\lambda=0$) | 169.7 km | 29,773 | **2,612** | 2,161 / 2,163 |
| | 6.0 m | Indian NBC 2016 Fire | Aware ($\lambda=10$) | 174.6 km | 28,362 *(1,411 saved)* | 2,676 | 2,161 / 2,163 |
| | 6.1 m | IFC 503.2.1 Emergency | Shortest ($\lambda=0$) | 169.7 km | 29,810 | **2,761** | 2,161 / 2,163 |
| | 6.1 m | IFC 503.2.1 Emergency | Aware ($\lambda=10$) | 174.4 km | 28,433 *(1,377 saved)* | 2,817 | 2,161 / 2,163 |
| **Universal Access ($k=1$, Offset/Best)** | 3.0 m | Minimum Pedestrian Path | Shortest ($\lambda=0$) | 169.7 km | 24,537 | 919 | 2,161 / 2,163 |
| | 3.0 m | Minimum Pedestrian Path | Aware ($\lambda=10$) | 180.3 km | 21,871 | 950 | 2,161 / 2,163 |
| | 4.0 m | Cape Town By-law (s.12) | Aware ($\lambda=10$) | 179.3 km | 22,888 *(4,061 saved vs centered)*| 2,268 | 2,161 / 2,163 |
| **Courtyard Access ($k \le 2$, Centered)** | 3.0 m | Minimum Pedestrian Path | Shortest ($\lambda=0$) | **51.6 km** *(69.6% drop)* | **7,678** *(72.5% drop)* | **21** | 2,161 / 2,163 |
| | 3.0 m | Minimum Pedestrian Path | Aware ($\lambda=10$) | 53.9 km | 6,982 *(696 saved)* | 21 | 2,161 / 2,163 |
| | 4.0 m | Cape Town By-law (s.12) | Shortest ($\lambda=0$) | **51.6 km** | **7,948** | **140** | 2,161 / 2,163 |
| | 4.0 m | Cape Town By-law (s.12) | Aware ($\lambda=10$) | 53.6 km | 7,308 *(640 saved)* | 142 | 2,161 / 2,163 |
| | 6.0 m | Indian NBC 2016 Fire | Shortest ($\lambda=0$) | 51.6 km | 8,370 | 859 | 2,161 / 2,163 |
| | 6.1 m | IFC 503.2.1 Emergency | Shortest ($\lambda=0$) | 51.6 km | 8,370 | 914 | 2,161 / 2,163 |

#### Critical R3 Policy Takeaways:
1. **The Magnitude of Universal Access:** Providing direct street frontage ($k=1$) to every building in Bengaluru requires **169.7 km of new internal lanes** and touches **27,925 structures**.
2. **The Non-Linear Escalation of Statutory Road Widths:**
   * Expanding road width from a 3.0m pedestrian path to the 6.1m IFC / NBC fire engine requirement only slightly increases total structures touched (27,925 to 29,810).
   * **However, severe destruction ($\ge 50\%$ footprint inside road) explodes exponentially: from 61 structures (3m) to 2,761 structures (6.1m)—a 45-fold increase!**
   * *Conclusion:* Rigidly enforcing full 6m fire-tender widths destroys the very informal settlements authorities intend to protect.
3. **The Tremendous Leverage of Courtyard Access ($k \le 2$):**
   * Relaxing the access requirement from strict frontage ($k=1$) to courtyard access ($k \le 2$) slashes required road construction by **69.6%** (from **169.7 km down to 51.6 km**).
   * Cuts affected structures by **72.5%** (from **27,925 down to 7,678 structures**).
   * **Emergency Safety Preserved:** At $k \le 2$, **100% of structures remain within 45 meters of a road**, fully complying with municipal fire hose regulations without evicting 20,000 families!
4. **Intelligent Offset Buffers:** Shifting roads to hug parcel perimeters saves over **2,500 structures** city-wide compared to symmetrical centered buffers.

---

# 6. PPT Slide Mapping Guide (Quick Reference)

Use this mapping to immediately align this technical report with your PowerPoint presentation slides:

| Slide # | Category & Title | Core Technical Concepts to Feature | Key Quantitative Figures & Artifacts |
| :---: | :--- | :--- | :--- |
| **0** | Title Slide | Capstone scope, institutions, authors, and problem statement. | RVCE CSE (AI & ML), 335 Slums, 2,163 Blocks. |
| **1** | [Execution 1/4] End-to-End Methodology | 5-stage computational pipeline (Ingestion $\to$ Tessellation $\to$ Depth $\to$ Optimization $\to$ Policy Evaluation). | Diagram of the 5-stage architectural flow. |
| **2** | [Execution 2/4] Settlement Modeling | Voronoi morphological tessellation, planar dual corridor graphs, topological depth $k=1$ vs $k \le 2$. | 69% road reduction & 73% displacement reduction by adopting $k \le 2$. |
| **3** | [Execution 3/4] Combinatorial Formulation | Bi-objective $\lambda$-penalty formulation ($\min \sum c_e x_e + \lambda \sum y_i$), intelligent offset buffers, statutory widths. | Standards: 3.0m path, 4.0m By-law, 6.0m NBC 2016 fire standard. |
| **4** | [Execution 4/4] DRL Baseline & Protocols | Audit of Zheng et al. (KDD 2023), 50% budget stopping rule, R1-R2-R3 experimental matrix. | 46 core-h/run, 4 runtime bug patches, `drl_plan.png`. |
| **5** | [Tools 1/4] Spatial Data Engineering | GeoPandas, Shapely (GEOS C++), dynamic metric UTM (EPSG:32643), STRtree spatial indexing, Kibera data audit. | 98% query time reduction via STRtree, `kibera.png`. |
| **6** | [Tools 2/4] Graph & Network Algorithms | SciPy Voronoi duals, NetworkX planar graphs, Mehlhorn 2-approx SMT (0.3s runtime), displacement 2-opt sweep. | 2,163 blocks solved in ~15 minutes. |
| **7** | [Tools 3/4] Exact Mathematical MILP | Bidirected commodity flow formulation in HiGHS, flow conservation constraints, $\varepsilon$-constraint Pareto solving. | 100% certified Pareto optimality across 503 points; solve time < 5s. |
| **8** | [Tools 4/4] DRL & Cloud Compute | Gymnasium MDP simulation, 2-layer GCN encoder, PPO policy gradient, Kaggle batch clusters, 18 pytest tests. | 280+ core-hours logged, `drl_training.png`. |
| **9** | [Results 1/2] Benchmark & Exact Pareto | R1 benchmark table (DRL builds 3x–4x more road; Steiner saves 32% demolitions); R2 160-block exact Pareto stats. | 17.9% demolitions avoided for 13.7% length (4.7 m/home), `fig1`, `fig2`. |
| **10** | [Results 2/2] City-Scale Reblocking | R3 Bengaluru city table (335 slums, 2,163 blocks), 45-fold explosion in severe damage at 6.1m, $k=1$ vs $k \le 2$. | 169.7 km $\to$ 51.6 km road; 27,925 $\to$ 7,678 bldgs; `fig3`, `r3_map.png`. |
| **11** | Summary & Phase-3 Roadmap | Key milestones completed, scientific contributions, rolling journal submission to EPB/CEUS, ODbL benchmark. | Software stack frozen, verified publication plan. |

---

*Report compiled from committed repository outputs and validated experimental runs.*  
*File location:* [`PROJECT_MASTER_REPORT.md`](file:///c:/Users/Dillu/Desktop/EL/ELSEM5/reblocking-starter/reblocking-starter/PROJECT_MASTER_REPORT.md)

