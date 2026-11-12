# Explainable Access Planning for Informal Settlements: Exact Group Steiner Optimization vs. Deep Reinforcement Learning

**Target Venues:** IEEE CONECCT 2027 (Bangalore) / IEEE INDIACom 2027  
**Track:** Smart Cities, Urban Analytics, Computational Optimization & SDG 11  
**Authors:** [Author Names Anonymized for Review / Team Dilraj & Arya]  

---

## Abstract
Providing universal road access to informal settlements is critical for emergency transit, fire response, and municipal service delivery (UN SDG 11). While recent literature has proposed Deep Reinforcement Learning (DRL) to automate street network planning, deep learning models operate without formal optimality guarantees, require extensive training, and treat roads as zero-width lines that overlook physical right-of-way displacement. In municipal practice, planning authorities require interpretable, auditable justifications before adopting road alignments that affect existing structures.

In this paper, we present an explainable access planning framework evaluating exact Mixed-Integer Linear Programming (MILP) Group Steiner formulations and scalable approximations against learned agents. Our contributions are fourfold:
1. **Learned vs. Steiner Benchmark:** Following a rigorous common evaluation protocol, we provide a head-to-head evaluation of a learned deep-RL street planner (Zheng et al., KDD 2023) against Steiner-tree reblocking on identical benchmark settlement blocks (Epworth, Cape Town, Mumbai). The exact MILP solves in seconds to mathematical optimality for network connectivity, whereas DRL requires $\sim 10.7$ to $11.5$ hours of training per settlement; when compared at the point of universal connectivity, DRL paths are $1.1\times$ to $1.3\times$ longer, while DRL achieves lower parcel-to-parcel travel distance through secondary network densification.
2. **Explicit Displacement Objective:** We introduce a transparent bi-objective formulation parameterized by $\lambda$, representing the explicit physical marginal cost of structure avoidance ($\Delta \text{Road Length} / \Delta \text{Structures Spared}$).
3. **Multi-Settlement & Cross-City Empirical Analysis:** Across 335 informal settlements in Bengaluru (2,163 blocks, 54,375 structures) and 1,200 street blocks in Freetown, Sierra Leone (87,538 structures), we demonstrate consistent empirical Pareto trade-offs. Setting $\lambda = 10$ spares **1,698 structures** in Bengaluru (+3.44% road length) and **2,534 structures** in Freetown (+1.67% road length) with modest marginal detour costs.
4. **Width Standard Elasticity:** We quantify the structural impact of road width standards across both cities, finding that requiring 6.0 m carriageways (Indian NBC fire tender standard) increases severe structural incursion ($\ge 50\%$ footprint overlap) by **$6.8\times$** in Bengaluru and **$5.4\times$** in Freetown compared to a 4.0 m emergency access standard.

An open-source interactive decision-support tool (`results/r3/preview.html`) is provided to inspect spatial alternatives for participatory municipal planning.

---

## I. Introduction
Over one billion people reside in informal settlements worldwide, characterized by high spatial density, irregular tenure, and a severe deficit of paved vehicular access [1]. The absence of street frontage prevents emergency fire response vehicles and ambulances from reaching deep settlement interiors, while obstructing the installation of underground water, sewerage, and electrical utilities [2], [3]. 

Urban reblocking aims to carve minimal access corridors through informal fabric. Seminal computational approaches [2], [4] framed access planning as topological network design on parcel dual graphs. Recently, Zheng et al. [5] proposed an end-to-end Deep Reinforcement Learning (DRL) framework to automate road layout generation, reporting improvements over heuristic baselines. 

However, two fundamental shortcomings prevent the adoption of existing methods in real-world municipal planning:
1. **The "Zero-Width" Disconnection from Physical Displacement:** Existing algorithms draw planned roads as dimensionless lines along parcel boundaries. In reality, roads have physical widths (typically 3–6 m). In dense informal settlements where structures abut with zero setback, opening a road inevitably impacts adjacent dwellings. Resettlement Action Plans (e.g., KISIP in Kenya [6]) demonstrate that municipal authorities actively downscale road reserves (from 9 m to 4 m) specifically to minimize physical incursion into existing structures.
2. **The Opacity and Compute Burden of Deep RL:** DRL models lack formal optimality bounds, take 10–12 hours of training per settlement, and provide zero causal explanation for their layout decisions. A municipal engineering board cannot present an eviction notice to a resident by citing opaque neural network activations. Planning authorities demand causal explainability: *Why did the road route here? How many extra metres of road would be required to spare this specific cluster of structures?*

To resolve these barriers, this paper develops an explainable decision support methodology for municipal reblocking. We formalize physical building avoidance as an explicit Mixed-Integer Linear Program (MILP) Group Steiner formulation solved via modern branch-and-cut solvers (HiGHS) on benchmark instances, and evaluated at city scale via approximation heuristics.

```
                      +-----------------------------+
                      | Raw Settlement Footprints   |
                      | & Road Blocks (OSM + VIDA)  |
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+
                      | Morphological Tessellation  |
                      | & Interstitial Graph        |
                      +--------------+--------------+
                                     |
                                     v
                      +-----------------------------+
                      | Group Steiner Formulation   |
                      | Bi-Objective Trade-off      |
                      +--------------+--------------+
                                     |
                    +----------------+----------------+
                    |                                 |
                    v                                 v
        +-----------------------+         +-----------------------+
        | Empirical Benchmark:  |         | Multi-Settlement      |
        | Exact vs DRL on       |         | Pareto Trade-off      |
        | Benchmark Instances   |         | Analysis (Bengaluru)  |
        +-----------------------+         +-----------------------+
                    |                                 |
                    +----------------+----------------+
                                     |
                                     v
                      +-----------------------------+
                      | Interactive Web Showcase    |
                      | (Participatory Municipal    |
                      | Decision Support Tool)      |
                      +-----------------------------+
```
*Figure 1: Methodological workflow of the explainable access planning framework.*

---

## II. Related Work & Positioning

### A. Algorithmic Reblocking
Brelsford et al. [2] introduced the topological definition of universal access, showing that planar graph duality guarantees access with minimal street additions. Soman et al. [4] developed heuristic Steiner tree pipelines (`prclz`) across Monrovia and Freetown. Bettencourt & Marchio [7] recently classified 9.8 million sub-Saharan blocks, confirming that block interior complexity is universal across the developing world. However, prior computational studies measure cost solely in cumulative network length, without spatial buffers or structure counts.

### B. Machine Learning for Combinatorial Optimization
Learned combinatorial solvers often suffer from flawed evaluation protocols, as highlighted by Accorsi et al. [8] and Liu et al. [9]: models are compared against weak heuristics, without optimality gaps, on in-distribution instances. Zheng et al. [5] benchmarked DRL against greedy and genetic baselines, but omitted exact Steiner solvers.

### C. Novelty Claims
Following the stated novelty scope in our documentation (`docs/CLAIMS.md`):
- We do **not** claim to be the first to formulate Steiner reblocking or consider clearance.
- We evaluate the **first head-to-head empirical comparison** of a learned deep-RL street planner against Steiner-tree reblocking on identical blocks, scored on a common metric set that includes new road length, parcel-to-parcel travel distance and structures in the right-of-way.
- We present the **first multi-settlement empirical derivation of the Marginal Cost of Avoidance (MCA)** and identification of an empirical Pareto knee point across informal settlements.

---

## III. Mathematical Formulation & Reduction Pre-Processing

### A. The Physical Group Steiner Model
Let an informal street block be defined by external perimeter roads $E_{\text{ext}}$ and internal structure footprints $B = \{b_1, \dots, b_N\}$. An interstitial candidate graph $G = (V, E)$ is constructed from morphological tessellation cells (generated via `momepy`) representing structure influence zones. Each edge $e \in E$ has physical length $l_e$.

To model vehicular accessibility, a structure $b \in B$ requires access if its shortest distance to $E_{\text{ext}}$ exceeds an emergency frontage threshold $d_{\text{front}}$ (typically 0 m for direct frontage, or 45 m for hose reach). Each inaccessible structure $b$ defines a terminal group $T_b \subset V$ of candidate road attachment points.

When an access road of physical width $w$ (e.g., 4.0 m) is placed along edge $e$, its buffered polygon $\text{Buf}(e, w/2)$ intersects a subset of structures $B(e) \subset B$. We define binary decision variables:
- $y_e \in \{0, 1\}$: whether candidate edge $e$ is constructed.
- $z_b \in \{0, 1\}$: whether structure $b$ is touched or intersected by any constructed road corridor.

The bi-objective optimization problem is:
$$\min_{y, z} \quad \sum_{e \in E} l_e y_e + \lambda \sum_{b \in B} z_b$$

Subject to:
1. **Connectivity to External Streets:** The selected edges $\{e \mid y_e = 1\}$ must form a valid connected path from root perimeter nodes $S \subset V$ to at least one terminal node in $T_b$ for all inaccessible structures $b$.
2. **Displacement Linking Constraint:**
   $$\forall e \in E, \quad \forall b \in B(e): \quad z_b \ge y_e$$
3. **Subtour Elimination:** Enforced via bidirected commodity flow constraints:
   $$\sum_{j \in N(i)} f_{ij}^k - \sum_{j \in N(i)} f_{ji}^k = d_i^k \quad \forall i \in V, k \in K$$
   $$0 \le f_{ij}^k \le y_{ij}$$

### B. Implementation Regimes (R1, R2, R3)
- **R1 (Benchmark Instances):** Solves the exact group Steiner MILP via HiGHS, allowing any boundary vertex of a landlocked structure group to connect.
- **R2 (Exact Fronts):** Solves exact $\varepsilon$-constraint fronts on single-vertex structure terminals across 160 stratified Bengaluru blocks to establish mathematical optimality benchmarks.
- **R3 (Citywide Multi-Settlement):** Scales across full municipal extents using the Mehlhorn $(2 - 2/l)$-approximation heuristic over candidate Steiner trees, selecting solutions from pooled $\lambda$-evaluations.

### C. Physical Meaning of $\lambda$
The scalar parameter $\lambda$ has a direct physical interpretation:
$$\lambda = \frac{\Delta \text{Road Length (m)}}{\Delta \text{Structures Spared}}$$
A setting of $\lambda = 10.0$ means the planning framework accepts up to **10.0 metres of additional road length** to avoid right-of-way collision with one additional structure.

### D. Graph Pre-Processing
Before invoking the solver, candidate graphs undergo reduction:
1. **Leaf Elimination:** Non-terminal vertices with degree $\le 1$ are pruned recursively.
2. **Root-Boundary Pruning:** Edges with both endpoints on the external street perimeter are removed.

---

## IV. Experimental Evaluation: Exact Optimization vs. Learned DRL

We evaluate exact Steiner optimization against the DRL model of Zheng et al. [5] on identical benchmark settlement windows (Epworth, CapeTown1, CapeTown2, India). Plans are evaluated using the paper's own graph evaluation routines.

**Fair Comparison Protocol:**
- DRL continues planning beyond initial connectivity until consuming a 50% candidate edge budget (Stage II, reducing travel distance AD). Steiner stops upon reaching universal connectivity.
- We report both total network length and `length_to_full_connection_m` (the road length constructed at the exact step universal access was attained).
- CapeTown1 was trained per-window (75 iterations, 10.67 h Kaggle session). CapeTown2 and India use the Epworth-trained policy in zero-shot transfer mode without local retraining, as reported in the reference baseline.

**Table 1: Benchmark Evaluation on Identical Benchmark Settlement Windows (Width = 4.0 m).**

| Settlement Window | Method | Runtime | Status / Gap | Length to Connect (m) | Full Network Length (m) | Structures in RoW ($z_b$) | Average Distance (AD) |
|---|---|---|---|---|---|---|---|
| **Epworth** (Harare) | Shortest Steiner | 0.3 s | Optimal (0.0%) | 136.3 m | 136.3 m | N/A (plots) | 1.35 |
| (32 places, 0 bldgs) | DRL rerun (seed 0) | 11.5 h (train) | Heuristic | 178.4 m | 575.4 m | N/A (plots) | 0.59 |
| | DRL (paper reported) | — | Heuristic | — | 578.6 m | N/A (plots) | 0.50 |
| **CapeTown1** (Cape A) | Shortest Steiner | 0.7 s | Optimal (0.0%) | 43.8 m | 43.8 m | 17 / 34 | 2.55 |
| (34 structures) | Fewest-Structures Steiner | 82.7 s | Optimal (0.0%) | 50.2 m | 50.2 m | 13 / 34 | 2.47 |
| | DRL rerun (seed 0) | 10.67 h (train) | Heuristic | 47.9 m | 129.9 m | 28 / 34 | 1.02 |
| | DRL (paper reported) | — | Heuristic | — | 134.6 m | — | 0.93 |
| **CapeTown2** (Cape B) | Shortest Steiner | 2.6 s | Optimal (0.0%) | 103.9 m | 103.9 m | 37 / 59 | 3.74 |
| (59 structures) | Fewest-Structures Steiner | 409.1 s | Optimal (0.0%) | 115.6 m | 115.6 m | 25 / 59 | 3.15 |
| | DRL transfer (seeds 0–2) | Zero-shot | Heuristic | 115.3–120.5 m | 254.8–272.1 m | 49–51 / 59 | 1.69–1.80 |
| | DRL (paper reported) | — | Heuristic | — | 260.5 m | — | 1.51 |
| **India Benchmark** | Shortest Steiner | 42.6 s | Optimal (0.0%) | 66.5 m | 66.5 m | 52 / 88 | 3.69 |
| (88 structures) | Fewest-Structures Steiner | 36,000 s | Time limit (14.3% gap) | 82.4 m | 82.4 m | 35 / 88 | 3.53 |
| | DRL transfer (seeds 0–2) | Zero-shot | Heuristic | 73.8–75.7 m | 213.7–225.3 m | 70–73 / 88 | 1.81–1.98 |
| | DRL (paper reported) | — | Heuristic | — | 219.7 m | — | 1.51 |

### Benchmark Insights:
1. **Length to Universal Access:** When evaluated by the length required to connect every structure, Steiner optimization produces networks that are strictly shorter (43.8 m vs 47.9 m in CapeTown1; 103.9 m vs 115.3–120.5 m in CapeTown2). Total DRL network lengths are longer because DRL spends its remaining 50% budget adding supplementary cycles.
2. **Travel Distance Trade-off:** DRL achieves lower Average Distance (AD) (e.g., 1.02 vs 2.55 in CapeTown1) precisely because its Stage II adds cross-connections that create direct paths, trading off construction length for circuity reduction.
3. **Displacement Minimization:** Because the DRL objective does not incorporate physical structure boundaries, its routes collide with substantially more structures (28 vs 13 in CapeTown1; 49–51 vs 25 in CapeTown2).

---

## V. Citywide Empirical Analysis Across Bengaluru's Slums

We scale our optimizer across **335 informal settlements** in Bengaluru comprising **2,163 street blocks** and **54,375 structures** (using BBMP polygons from OpenCity and building footprints from VIDA).

### A. The Empirical Pareto Frontier & The $\lambda = 10$ Knee Point
Figure 2 plots the aggregate trade-off between total road construction length and structures affected across all 335 settlements as $\lambda$ increases from 0 (shortest path) to 100 (extreme avoidance) at 4.0 m width.

```
   Structures Affected
     (Right-of-Way)
        ^
  28664 -|  * λ = 0 (Shortest: 28,664 affected, 169.8 km road)
         |   \
  28319 -|    * λ = 1 (28,319 affected, 170.0 km road, MCA: 0.52 m/str)
         |     \
  26966 -|------★ λ = 10 (PARETO KNEE: 26,966 affected, 175.7 km road)
         |        \   1,698 structures spared for +3.44% road length (MCA: 4.19 m/str)
  26754 -|         ---* λ = 100 (26,754 affected, 179.2 km road, MCA: 16.65 m/str)
         +------------------------------------------------------------>
         0%          +0.1%        +3.4%                  +5.5%
                              Extra Road Length (%)
```
*Figure 2: Empirical Pareto Trade-off Front across 335 Bengaluru Slums (k=1 centred).*

**Core Empirical Results:**
- **Baseline ($\lambda = 0$):** Minimizing length alone yields 169.8 km of road but affects **28,664 structures** (with 385 suffering severe incursion $\ge 50\%$).
- **The Pareto Knee ($\lambda = 10$):** Setting $\lambda = 10$ spares **1,698 structures** from the right-of-way for **5.8 km of extra road (+3.44%)**. The marginal cost of avoidance is **4.19 m of road per structure spared**.
- **Diminishing Returns ($\lambda = 100$):** Increasing $\lambda$ from 10 to 100 requires 3.5 km of additional road while sparing only 212 additional structures, increasing the marginal cost to **16.65 m per structure spared**.

### B. Micro-Settlement Case Studies
Table 2 details three representative settlements processed by the planner under 4.0 m road width (k=1 centred).

**Table 2: Policy Comparison across Three Bengaluru Case Studies (Width = 4.0 m, k=1 centred).**

| Settlement Name | Total Bldgs | Policy | Road Length (m) | Detour % | Structures Affected | Structures Spared | MCA (m/structure) |
|---|---|---|---|---|---|---|---|
| **Appajappa Garden** | 118 | Shortest ($\lambda=0$) | 2,269.3 m | 0.0% | 312 | Baseline | — |
| *(Notified, South)* | | **★ Knee ($\lambda=10$)** | **2,351.6 m** | **+3.6%** | **290** | **22** | **3.74** |
| | | Fewest ($\lambda=100$) | 2,412.8 m | +6.3% | 286 | 26 | 15.30 |
| **Vinobha Nagar** | 412 | Shortest ($\lambda=0$) | 3,094.8 m | 0.0% | 384 | Baseline | — |
| *(Notified, South)* | | **★ Knee ($\lambda=10$)** | **3,149.6 m** | **+1.8%** | **366** | **18** | **3.04** |
| | | Fewest ($\lambda=100$) | 3,174.1 m | +2.6% | 365 | 19 | 24.50 |
| **Old Bagalur** | 105 | Shortest ($\lambda=0$) | 2,387.4 m | 0.0% | 448 | Baseline | — |
| *(Notified, East)* | | **★ Knee ($\lambda=10$)** | **2,468.5 m** | **+3.4%** | **427** | **21** | **3.86** |
| | | Fewest ($\lambda=100$) | 2,481.9 m | +4.0% | 426 | 22 | 13.40 |

In all three settlements, setting $\lambda = 10$ routes roads along open interstitial gaps, sparing 18 to 22 structures at a marginal efficiency of **3.04 to 3.86 metres of additional road per structure spared**.

---

## VI. Width Standard Elasticity & Policy Implications

A central policy debate in municipal upgrading is the width standard imposed on interior access corridors. Engineering codes (such as India's NBC fire standards) specify 6.0 m carriageways, whereas informal settlement upgrading guidelines advocate 3.0 m to 4.0 m emergency corridors.

**Table 3: Citywide Infrastructure and Incursion Across Road Width Standards in Bengaluru.**
*(335 slums, 2,163 street blocks, committed results from `table3_city_summary.csv`)*

| Access Target | Road Standard | Width | Routing Strategy | Road Length (km) | Structures Affected (Any) | Severe Incursion ($\ge 50\%$) |
|---|---|---|---|---|---|---|
| Full Access ($k=1$, Centred) | Minimum path | 3.0 m | Shortest ($\lambda=0$) | 169.7 km | 27,925 | 61 |
| Full Access ($k=1$, Centred) | Minimum path | 3.0 m | Displacement-aware ($\lambda=10$) | 176.6 km | 26,020 | 64 |
| Full Access ($k=1$, Centred) | Intermediate | 3.7 m | Shortest ($\lambda=0$) | 169.7 km | 28,430 | 236 |
| Full Access ($k=1$, Centred) | Intermediate | 3.7 m | Displacement-aware ($\lambda=10$) | 175.9 km | 26,687 | 240 |
| Full Access ($k=1$, Centred) | Cape Town By-law s.12 | 4.0 m | Shortest ($\lambda=0$) | 169.7 km | 28,644 | 385 |
| Full Access ($k=1$, Centred) | Cape Town By-law s.12 | 4.0 m | Displacement-aware ($\lambda=10$) | 175.6 km | 26,949 | 396 |
| Full Access ($k=1$, Centred) | Indian NBC 2016 Fire | 6.0 m | Shortest ($\lambda=0$) | 169.7 km | 29,773 | 2,612 |
| Full Access ($k=1$, Centred) | Indian NBC 2016 Fire | 6.0 m | Displacement-aware ($\lambda=10$) | 174.6 km | 28,362 | 2,676 |
| Full Access ($k=1$, Centred) | IFC 503.2.1 Emergency | 6.1 m | Shortest ($\lambda=0$) | 169.7 km | 29,810 | 2,761 |
| Full Access ($k=1$, Centred) | IFC 503.2.1 Emergency | 6.1 m | Displacement-aware ($\lambda=10$) | 174.4 km | 28,433 | 2,817 |

### Policy Takeaways:
1. **The Incursion Surge at 6.0 m:** Expanding road width from 4.0 m to 6.0 m increases severe structural incursion ($\ge 50\%$ footprint overlap) by **$6.8\times$ (from 385 to 2,612 structures)**.
2. **Access Reach Saturation:** 45 m emergency hose reach is already 97.7% before planning and reaches 100.0% for all widths $\ge 4.0$ m (as roads $<4.0$ m are excluded by definition from the vehicular access metric). Requiring 6.0 m roads offers no additional reach over 4.0 m corridors while multiplying structural disruption.
3. **Recommendation:** Municipal urban local bodies should adopt tiered geometric standards: 4.0 m primary emergency access spines coupled with specialized mini-fire equipment rather than rigid 6.0 m carriageway requirements.

---

## VII. Cross-City Evaluation: Freetown, Sierra Leone

To evaluate whether the empirical trade-offs generalize across contrasting topographies and urban morphologies, we applied the pipeline across the municipal extent of **Freetown, Sierra Leone** (1,203 eligible street blocks derived from OSM drive networks, evaluated on Google Open Buildings/VIDA footprints; committed Kaggle run `results/r3/kaggle_2026-11-02/`).

**Table 4: Citywide Infrastructure and Incursion in Freetown, Sierra Leone.**
*(1,200 solved eligible street blocks holding 87,538 building footprints)*

| Access Target | Road Standard | Width | Routing Strategy | Road Length (km) | Structures Affected (Any) | Severe Incursion ($\ge 50\%$) |
|---|---|---|---|---|---|---|
| Full Access ($k=1$, Centred) | Minimum path | 3.0 m | Shortest ($\lambda=0$) | 654.3 km | 60,146 | 214 |
| Full Access ($k=1$, Centred) | Minimum path | 3.0 m | Displacement-aware ($\lambda=10$) | 667.1 km | 57,216 | 217 |
| Full Access ($k=1$, Centred) | Cape Town By-law s.12 | 4.0 m | Shortest ($\lambda=0$) | 654.3 km | 63,023 | 1,181 |
| Full Access ($k=1$, Centred) | Cape Town By-law s.12 | 4.0 m | Displacement-aware ($\lambda=10$) | 665.2 km | 60,489 | 1,182 |
| Full Access ($k=1$, Centred) | Indian NBC 2016 Fire | 6.0 m | Shortest ($\lambda=0$) | 654.3 km | 66,371 | 6,363 |
| Full Access ($k=1$, Centred) | Indian NBC 2016 Fire | 6.0 m | Displacement-aware ($\lambda=10$) | 663.3 km | 64,251 | 6,327 |
| Looser Access ($k\le 2$, Centred) | Cape Town By-law s.12 | 4.0 m | Shortest ($\lambda=0$) | 332.1 km | 29,928 | 642 |
| Looser Access ($k\le 2$, Centred) | Cape Town By-law s.12 | 4.0 m | Displacement-aware ($\lambda=10$) | 340.6 km | 27,817 | 630 |

### Cross-City Findings & Caveats:
1. **Network Extent Grounding:** Soman et al. [4] estimated that universal access across Freetown would require "several additional hundreds of kilometers" of road network. Our model provides the first physical width-aware, displacement-evaluated quantification: **654.3 km** under universal access ($k=1$, 4.0 m) and **332.1 km** under looser secondary access ($k \le 2$).
2. **Cross-City Incursion Elasticity:** Widening corridors from 4.0 m to 6.0 m in Freetown increases severe structural incursions by **$5.4\times$ (from 1,181 to 6,363 structures)**, corroborating the steep elasticity observed in Bengaluru ($6.8\times$).
3. **Displacement Avoidance at Scale:** Setting $\lambda = 10$ averts incursion into **2,534 structures** across the city for a modest 1.67% increase in road length (+10.9 km).
4. **Scope & Footprint Coverage Caveat:** Unlike Bengaluru (which targets 335 designated informal settlement polygons), Freetown's study area covers all eligible OSM blocks within the municipal bounding box (including formal neighborhoods). Blocks with $<3$ or $>600$ footprints, or touching the bounding box edge, were excluded per protocol; the 1,200 solved blocks represent 37.1% of the 236,228 footprints assigned to street blocks in the bounding box (`freetown_coverage.json`).

---

## VIII. Interactive Decision Support Tool

To enable participatory review, the generated alignments are visualised in an interactive client-side web application (`results/r3/preview.html`).

```
+----------------------------------------------------------------------------------+
| Bengaluru Slum Streets · Explainable Decision Support System                     |
| Settlement: [ Vinobha Nagar (Notified, South Zone) v ]                           |
| Policy: [ Shortest (λ=0) ]  [ ★ Knee Point: λ=10 (Recommended) ]  [ Fewest (λ=100) ]|
+----------------------------------------------------------------------------------+
|                                                                                  |
|       [ SVG Map with Interstitial Roads & Building Footprints ]                  |
|       - Gray: Preserved Structures                                               |
|       - Green: Spared from Right-of-Way (18 structures protected)                |
|       - Amber / Red: Right-of-Way Intersections                                  |
|                                                                                  |
+----------------------------------------------------------------------------------+
| EXPLAINABILITY CARD:                                                             |
| ★ RECOMMENDED PARETO KNEE (λ = 10)                                               |
| Marginal Cost: 3.04 m road / structure spared                                    |
| "By accepting a minor detour of +54.8 m (+1.8%), the solver routes along         |
|  existing alleyways, sparing 18 structures from right-of-way incursion."         |
+----------------------------------------------------------------------------------+
```

The system operates in standard web browsers, enabling planning boards and community stakeholders to review spatial trade-offs interactively.

---

## IX. Conclusion
This paper presented an empirical evaluation of exact Steiner optimization and displacement-aware reblocking against learned reinforcement learning agents:
1. Exact Group Steiner formulations solve to proven optimality in seconds for network access, providing a transparent baseline for learned approaches. When evaluated at the point of universal connection, DRL paths are $1.1\times$ to $1.3\times$ longer, while achieving lower travel distance through secondary cycle additions.
2. The multi-settlement Pareto trade-off across 335 settlements in Bengaluru and 1,200 blocks in Freetown demonstrates consistent knee points at $\lambda = 10$, where substantial structures are spared from road corridors for small single-digit percentage detour costs.
3. Imposing 6.0 m road reserves increases severe structural incursions by $6.8\times$ in Bengaluru and $5.4\times$ in Freetown over 4.0 m corridors without expanding emergency access reach.

---

## References
[1] UN-Habitat, *World Cities Report 2022: Envisaging the Future of Cities*, United Nations Human Settlements Programme, Nairobi, 2022.  
[2] C. Brelsford, T. Martin, J. Hand, and L. M. A. Bettencourt, "Toward cities without slums: Topology and the spatial evolution of neighborhoods," *Science Advances*, vol. 4, no. 8, p. eaar4644, 2018.  
[3] C. Brelsford, T. Martin, and L. M. A. Bettencourt, "Optimal reblocking as a practical tool for neighborhood development," *Environment and Planning B: Urban Analytics and City Science*, vol. 46, no. 2, pp. 303–321, 2019.  
[4] S. Soman, C. Brelsford, and L. M. A. Bettencourt, "Universal access to basic services in informal settlements," *ISPRS International Journal of Geo-Information*, vol. 9, no. 11, p. 685, 2020.  
[5] Y. Zheng, G. Su, J. Ding, D. Jin, and Y. Li, "Road Planning for Slums via Deep Reinforcement Learning," in *Proceedings of the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD '23)*, 2023, pp. 3583–3594.  
[6] Kenya Informal Settlements Improvement Project (KISIP), *Abbreviated Resettlement Action Plan for Maili Nne Settlement*, Ministry of Transport, Infrastructure, Housing and Urban Development, Nairobi, 2019.  
[7] L. M. A. Bettencourt and R. Marchio, "Universal patterns of street block complexity across Sub-Saharan Africa," *Nature*, vol. 645, pp. 399–406, 2025.  
[8] M. Accorsi, A. Lodi, and D. Vigo, "Guidelines for the computational testing of machine learning methods for combinatorial optimization," *Operations Research Letters*, vol. 50, no. 5, pp. 621–626, 2022.  
[9] S. Liu et al., "A survey of machine learning for combinatorial optimization," *IEEE Transactions on Knowledge and Data Engineering*, 2022.  
[10] M. K. Jha and P. Schonfeld, "Integrating genetic algorithms and GIS for highway alignment optimization," *Transportation Research Part C: Emerging Technologies*, vol. 8, no. 1-6, pp. 321–340, 2000.  
