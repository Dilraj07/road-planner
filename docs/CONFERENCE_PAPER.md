# Explainable Access Planning for Informal Settlements: Adaptive Medial-Axis Geometry, Drivability Audits & Exact Group Steiner Optimization

**Target Venues:** IEEE CONECCT 2027 (Bangalore) / IEEE INDIACom 2027  
**Track:** Smart Cities, Urban Analytics, Computational Optimization & SDG 11  
**Authors:** [Author Names Anonymized for Review / Capstone Research Group, RVCE]  

---

## Abstract
Providing universal road access to informal settlements is critical for emergency transit, fire response, and municipal service delivery (UN SDG 11). While recent literature has proposed Deep Reinforcement Learning (DRL) and Centroid Voronoi dual graphs to automate street layout planning, existing methods suffer from three fatal flaws: (i) Centroid Voronoi midpoints ignore building physical footprints, causing **$64.3\%$** of candidate centerlines to slice directly through building roofs; (ii) blind corner smoothing shifts roads into corner homes that optimization sought to protect; and (iii) roads are evaluated as static dimensionless lines without auditing statutory vehicle kinematics, turning radii, or dead-end turnaround limits.

In this paper, we present an end-to-end explainable access planning and adaptive drivability framework combining exact Mixed-Integer Linear Programming (MILP) with void-space computational geometry. Our contributions are fivefold:
1. **Adaptive Void-Space Medial Axis Skeleton:** We replace Centroid Voronoi with boundary-sampled Voronoi skeletonization strictly in open void spaces, with same-building ridge filtering and automatic demolition-bridge reconnection. This achieves **$0.0\%$ roof cuts in void space** and a mean gap clearance $w_{\text{gap}} = 7.06\,\text{m}$.
2. **Collision-Aware Elastic Band (EB) Smoothing:** We replace blind corner-cutting with a physics-based elastic band optimizer that actively balances curve curvature against building facade repulsion fields, reducing centerline tortuosity to $\tau = 1.022$ with zero blind-smoothing building penetrations.
3. **Statutory Vehicle Kinematics & Drivability Audits:** Parameterized by dynamic `VehicleProfile` specifications (Indian NBC 2016 Part 4: $6.0\,\text{m}$ width, $9.0\,\text{m}$ radius; Cape Town By-law s.12: $4.0\,\text{m}$ width, $5.5\,\text{m}$ radius), we audit wheelbase-chord Menger curvature ($R_k$), AASHTO/IRC swept-path off-tracking corner widening ($\Delta w = \frac{L^2}{2 R_k}$), and International Fire Code (IFC 503.2.5) $45\,\text{m}$ dead-end turnaround limits.
4. **4-Tier Architectural Damage & 3-Mode Flat-Cap Buffering:** Moving beyond binary hit/miss, we formulate directional flat-cap offsets (`center`, `left`, `right`) and classify building incursions into four actionable municipal tiers: Untouched ($0\%$), Facade clip ($<20\%$), Partial retrofit ($20\%-50\%$), and Severe demolition ($\ge 50\%$ or remaining area $<12\,\text{m}^2$).
5. **Multi-City Empirical Benchmarks & Exact Optimization:** Evaluated against DRL across published windows and tested on Bengaluru, Freetown, Dar es Salaam, and a 64-building synthetic Tandale geometry demonstration, our framework achieves **$94.1\%$ turning compliance**, **zero severe demolitions**, and **$1.0\,\text{m}^2$ lost footprint area** on the synthetic fixture while solving benchmark windows in seconds to certified mathematical optimality.

---

## I. Introduction
Over 1.16 billion people reside in informal settlements worldwide, characterized by severe spatial density, irregular tenure, and an acute deficit of paved vehicular access [1]. The absence of street frontage prevents fire tenders and ambulances from reaching settlement interiors, while obstructing the installation of underground water, sewerage, and electrical utilities [2], [3].

Urban reblocking aims to carve minimal access corridors through informal fabric. Seminal computational approaches [2], [4] framed access planning as topological network design on parcel dual graphs. Recently, Zheng et al. [5] proposed Deep Reinforcement Learning (DRL) to automate road layout generation. However, three fundamental physical barriers prevent the adoption of existing methods in real-world municipal planning:

```
                      +---------------------------------------+
                      | Raw Settlement Footprints & Boundary  |
                      | (4-Rule Physical Feasibility Gate)    |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      | Boundary-Sampled Void-Space Skeleton  |
                      | (Medial Axis + Demolition Bridges)    |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      | 3-Mode Directional Flat-Cap Buffers   |
                      | & Frontage Terminal Mapping           |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      | HiGHS Exact Group Steiner Solver      |
                      | Bi-Objective MCA Optimization         |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      | Collision-Aware Elastic Band Smoothing|
                      | & Vehicle Kinematics Audits           |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      | Municipal Co-Design Simulator         |
                      | 4-Color GeoPackages & Scorecard       |
                      +---------------------------------------+
```
*Figure 1: End-to-end system architecture of the adaptive reblocking and drivability framework.*

1. **The Centroid Voronoi Flaw:** Prior algorithmic models connect building centroids via Delaunay triangulation. When a large $120\,\text{m}^2$ structure abuts a small $15\,\text{m}^2$ shack, the Voronoi bisector sits equidistant between centroids, placing the road centerline directly through the roof of the large structure ($64.3\%$ roof cuts on asymmetric clusters).
2. **Blind Corner Cutting:** Applying geometric smoothing (such as Chaikin) pulls $90^\circ$ turns inward by $25\%$, cutting centerlines straight into corner dwellings that the optimization solver paid extra road length to spare.
3. **Statutory Vehicle Kinematics Neglect:** Fire tenders and sanitation trucks require physical turning circles ($R_{\min} = 5.5\text{–}9.0\,\text{m}$) under Indian NBC 2016 Part 4 [10] and the Cape Town Community Fire Safety By-law [11], and sweep wider around bends due to rear-axle off-tracking. Furthermore, fire codes (IFC 503.2.5 [12]) forbid dead-end spurs exceeding $45.7\,\text{m}$ without approved turnarounds, and resettlement action plans document displacement costs at structure level [6]. Prior models optimize dimensionless lines and ignore vehicle maneuverability entirely.

To resolve these barriers, this paper presents an integrated computational framework that couples void-space medial axis geometry, collision-aware elastic band optimization, exact branch-and-cut Group Steiner solving (HiGHS), and civil-engineering drivability audits.

---

## II. Related Work & Novelty Scope

### A. Algorithmic Reblocking & Topological Networks
Brelsford et al. [2] formalized reblocking as topological network design on parcel dual graphs. Soman et al. [4] scaled heuristic Steiner pipelines (`prclz`) across Monrovia and Freetown. Bettencourt & Marchio [7] analyzed 9.8 million sub-Saharan blocks, confirming that block interior access deficits are universal. However, prior computational studies measure cost solely in cumulative network length, without physical road widths, vehicle kinematics, or architectural damage tiers.

### B. Machine Learning for Combinatorial Optimization
Learned combinatorial solvers often suffer from flawed evaluation protocols, as highlighted by Accorsi et al. [8] and Liu et al. [9]: models are compared against weak heuristics, without optimality gaps, on in-distribution instances. Zheng et al. [5] benchmarked DRL against greedy and genetic baselines, but omitted exact Steiner solvers and physical right-of-way collisions.

### C. Contributions & Comparative Scope
Following our verified claims scope:
* **Exact vs. Learned Benchmark:** Head-to-head empirical evaluation of a learned deep-RL street planner against exact Group Steiner-tree optimization on identical blocks with physical right-of-way displacement.
* **Void-Space Medial Axis Skeleton:** Replaces Centroid Voronoi dual graphs with an exterior boundary-sampled Void-Space Medial Axis Skeleton, eliminating void-space roof cutting while guaranteeing connectivity via demolition-bridge reconnection.
* **Collision-Aware Smoothing & Kinematics Audits:** Integrates Elastic Band corridor smoothing with statutory vehicle drivability auditing (Menger curvature, off-tracking widening, IFC dead-end limits [10]–[12]).
* **Directional Buffers & Architectural Damage Tiers:** Replaces binary hit/miss overlaps with 3-mode directional flat-cap buffering and 4-tier architectural damage classification.
* **Physical Feasibility Site Eligibility Gate:** Standardizes settlement screening via a 4-rule physical feasibility gate to exclude already-serviced, shallow, or merged-footprint polygons.

---

## III. Mathematical Formulation & Void-Space Geometry

### A. Adaptive Boundary-Sampled Medial-Axis Skeleton
Let an informal block be defined by perimeter boundary $\mathcal{P}_{\text{block}}$ and interior building footprints $\mathcal{B} = \{B_1, \dots, B_N\}$. Rather than generating seeds from centroids, we sample points $S$ along building perimeters and the block boundary:
1. **Perimeter Sampling:** Points are sampled at uniform step $\Delta s = 1.5\,\text{m}$ while explicitly preserving all polygon corner vertices.
2. **Voronoi Ridge Extraction:** We compute the planar Voronoi diagram $\text{Vor}(S)$. Candidate edges $e = (u, v)$ are extracted strictly from Voronoi ridges lying within the unbuilt void space:
   $$\mathcal{V}_{\text{void}} = \mathcal{P}_{\text{block}} \setminus \bigcup_{i=1}^N B_i$$
3. **Same-Building Ridge Elimination:** To eliminate spurious "Voronoi hair", any ridge generated by sample points belonging to the same building footprint ($B(p_1) = B(p_2)$) is discarded.
4. **Demolition-Bridge Reconnection:** When dense touching structures partition $\mathcal{V}_{\text{void}}$ into disconnected islands, minimum-distance bridge edges $e_{\text{bridge}}$ are dynamically inserted between component boundaries and tagged as `edge_type = demolition_bridge`, ensuring 100% reachability.

### B. 3-Mode Directional Flat-Cap Buffering
To prevent round-cap buffers from bleeding overlap penalties into parallel alleys, candidate edges are buffered with flat end-caps under three directional alignments:
$$\text{Buf}_{\text{flat}}(e, w, \text{mode}), \quad \text{mode} \in \{\text{center}, \text{left}, \text{right}\}$$
For each mode and edge $e$, overlap area with building $B_i$ is mapped into four civil-engineering severity tiers:
$$\text{Tier}(B_i, e) = \begin{cases}
\text{none} & \text{if } \text{Area}(B_i \cap \text{Buf}(e)) = 0 \\
\text{facade\_clip} & \text{if } 0 < \frac{\text{Area}(B_i \cap \text{Buf}(e))}{\text{Area}(B_i)} < 0.20 \\
\text{partial\_retrofit} & \text{if } 0.20 \le \frac{\text{Area}(B_i \cap \text{Buf}(e))}{\text{Area}(B_i)} < 0.50 \\
\text{severe\_demolition} & \text{if } \frac{\text{Area}(B_i \cap \text{Buf}(e))}{\text{Area}(B_i)} \ge 0.50 \text{ or Remaining Area} < 12\,\text{m}^2
\end{cases}$$

### C. Exact Group Steiner Optimization
Given candidate graph $G = (V, E)$ with edge lengths $l_e$, the existing street contracted into a single root $r$, and for each landlocked dwelling $B_i$ a terminal group $T_i \subset V$ (the vertices at which a road gives its parcel frontage), the solver chooses edges $y_e \in \{0, 1\}$ so that every group is connected to $r$. All variants below are mixed-integer linear programs solved by branch-and-cut in HiGHS [13].

1. **Connectivity (bidirected multi-commodity flow).** Each edge $e = \{u, v\}$ gets two arc variables with $a_{uv} + a_{vu} \le y_e$; commodity $g$ carries one unit from $r$ to any vertex of $T_g$, with $f^g_{uv} \le a_{uv}$. Its LP relaxation matches the directed-cut bound. The undirected variant ($f^g_{uv} + f^g_{vu} \le y_e$) still had 14–16 % optimality gaps after 10 h on the two hardest benchmark windows; the bidirected form proves both optimal within 15 minutes on a laptop.

2. **Displacement as structures in the right-of-way (Version 1).**
$$\min \sum_{e \in E} l_e y_e + \lambda \sum_i h_i, \qquad h_i \ge y_e \;\; \text{for every edge } e \text{ whose } w\text{-metre right-of-way touches } B_i.$$
The benchmark of Section IV.C uses the shortest network ($\lambda = 0$). The citywide front of Section V comes from a $\lambda$ sweep with a fast Steiner heuristic; on a stratified sample of 160 Bengaluru blocks it was checked against exact optima traced with the $\varepsilon$-constraint method used for bi-objective Steiner problems by Leitner, Ljubić and Sinnl [14]: all 503 front points were proven optimal, and the median heuristic gap is 0.07 %.

3. **Displacement as floor area lost (Version 2)**, used by the two-tier planner:
$$\min \sum_{e \in E} \eta_e l_e y_e + \lambda_{\text{area}} \sum_i A_i z_i + \lambda_{\text{demo}} \sum_i d_i + \beta_{\text{turn}} \sum_{(e_1, e_2)} p_{e_1 e_2} t_{e_1 e_2}$$
   * **Exact floor-area loss.** Each building is cut into the faces ("atoms") $a$ of the arrangement of the right-of-ways that overlap it, with area share $s_a$; $u_a \ge y_e$ for every edge whose right-of-way covers $a$, and $z_i \ge \sum_a s_a u_a$. Thus $z_i$ is exactly the share of $B_i$ inside the union of the chosen right-of-ways; a per-edge maximum would undercount it and a per-edge sum would overcount it.
   * **Severe demolition.** $d_i \in \{0, 1\}$ with $d_i \ge (z_i - \tau_i)/M_i$, where $\tau_i = \max(0, \min(0.50, 1 - 12/A_i))$ and $M_i = \max(1, \sum_e \alpha_{i,e}) - \tau_i$: at least 50 % of the footprint lost or less than $12\,\text{m}^2$ left, the top tier of Section III.B.
   * **Turn penalty.** For two edges meeting at a vertex with deflection angle $\theta$, $p_{e_1 e_2} = \max(0, (\theta - 45^\circ)/45^\circ)$ and $t_{e_1 e_2} \ge y_{e_1} + y_{e_2} - 1$, $0 \le t_{e_1 e_2} \le 1$. Since $z$, $u$ and $t$ are continuous, the only binaries are the edges $y$ and the severity flags $d$.
   * **Existing alleys and civic lockout.** $\eta_e = 0.5$ on mapped alleys and 1 otherwise; $y_e = 0$ for every edge whose right-of-way touches a locked civic anchor (schools, clinics, places of worship, community centres).
   * Defaults: $\lambda_{\text{area}} = 5$, $\lambda_{\text{demo}} = 50$, $\beta_{\text{turn}} = 8$.

4. **Two-tier plan.** Stage 1 builds a $4\,\text{m}$ vehicular spine until every parcel is at depth $k \le 2$ (Bettencourt & Marchio [7]). Stage 2 treats the spine as existing road and adds $1.5\,\text{m}$ pedestrian spurs until every parcel has at least $1\,\text{m}$ of its tessellation boundary on a right-of-way ($k = 1$).

### D. Collision-Aware Elastic Band (EB) Corridor Smoothing
For each maximal degree-2 corridor polyline extracted from optimal tree $T^*$, waypoints $\{p_1, \dots, p_M\}$ are resampled at $\Delta s = 1.5\,\text{m}$ with pinned endpoints. The optimizer iteratively updates interior points:
$$p_j^{(t+1)} = p_j^{(t)} - \eta \nabla_{p_j} \mathcal{E}(p)$$
$$\mathcal{E}(p) = \sum_{j=1}^{M-1} \left( \alpha \|p_{j+1} - 2p_j + p_{j-1}\|^2 + \beta \|p_{j+1} - p_j\|^2 \right) + \sum_{j=2}^{M-1} U_{\text{rep}}(p_j)$$
$$U_{\text{rep}}(p_j) = \begin{cases}
\frac{1}{2} \gamma \left( d(p_j, \mathcal{B}) - d_{\text{safe}} \right)^2 & \text{if } d(p_j, \mathcal{B}) < d_{\text{safe}} \\
0 & \text{otherwise}
\end{cases}$$
The repulsion potential $U_{\text{rep}}$ actively repels the centerline away from dwelling walls, preserving corner homes while straightening winding paths.

### E. Vehicle Kinematics & Statutory Audits
1. **3 m Wheelbase-Chord Menger Curvature ($R_k$):**
   $$R_k = \frac{\|p_{j-1} - p_j\| \|p_j - p_{j+1}\| \|p_{j+1} - p_{j-1}\|}{2 \|(p_j - p_{j-1}) \times (p_{j+1} - p_{j-1})\|}$$
   Turning compliance requires $R_k \ge R_{\min}$ (e.g., $5.5\,\text{m}$ for Mini Fire Tender; $9.0\,\text{m}$ for Indian NBC).
2. **Swept-Path Off-Tracking Corner Widening:**
   $$\Delta w = \frac{L^2}{2 R_k}$$
   Where $L$ is the vehicle wheelbase ($3.0\,\text{m}$). At tight bends ($R_k < 12\,\text{m}$), the carriageway polygon is locally widened by $\frac{1}{2}\min(1.5\,\text{m}, \Delta w)$ to guarantee rear-axle clearance.
3. **IFC 503.2.5 Dead-End Turnaround Audit:** Degree-1 spurs exceeding $45.0\,\text{m}$ without turnaround space are flagged as safety violations.

---

## IV. Experimental Results & Benchmarks

### A. Synthetic Geometric Benchmark: Centroid Voronoi vs. Adaptive Medial Axis
We benchmarked Centroid Voronoi (V1) against our Adaptive Medial Axis (V2) on a constructed asymmetric cluster ($20 \times 30\,\text{m}$ [$600\,\text{m}^2$] building next to a $6 \times 6\,\text{m}$ [$36\,\text{m}^2$] shack and $12 \times 12\,\text{m}$ [$144\,\text{m}^2$] corner structure):
* **Centerline Roof Slicing:** Centroid Voronoi sliced roofs on **$64.3\%$** ($9/14$) of edges; Adaptive Medial Axis achieved **$0.0\%$** ($0/34$) roof cuts in void space.
* **$4\,\text{m}$ Carriageway Collisions:** Centroid Voronoi edges collided with roofs on **$85.7\%$** ($12/14$) of candidates at $4\,\text{m}$ width; Adaptive Medial Axis reduced open-space collisions to **$0.0\%$** with mean clearance $w_{\text{gap}} = 7.06\,\text{m}$.

### B. Geometry & GIS Export Demonstration: 64-Building Tandale Fixture
We evaluated the geometric smoothing and 4-color GIS export pipeline on the 64-building synthetic Tandale fixture (external perimeter roads and pedestrian alleys, matching the mock geometry generator; real OSM Tandale blocks are evaluated separately):
* **Vehicle Profile:** Mini Fire Tender (Cape Town By-law s.12: $4.0\,\text{m}$ carriageway, $5.5\,\text{m}$ turning radius, $45.0\,\text{m}$ IFC dead-end limit).
* **Turning Radius Compliance:** **$94.1\%$** compliant bends ($16/17$).
* **Tortuosity ($\tau$):** **$1.022$** (virtually straight alignments).
* **Dead-End Turnaround Violations:** **$0$** violations.
* **Architectural Damage:**
  * 🟢 **Untouched:** 60 of 64 dwellings ($93.8\%$).
  * 🟡 **Facade / Porch Clip ($<20\%$):** 4 dwellings ($6.3\%$). Total settlement floor area trimmed: **$1.0\,\text{m}^2$**.
  * 🟠 **Partial Retrofit ($20\%-50\%$):** 0 dwellings ($0.0\%$).
  * 🔴 **Severe Demolition ($\ge 50\%$):** **0 dwellings ($0.0\%$)**.

### C. Benchmark Comparison: Exact Group Steiner vs. Deep RL
On identical benchmark settlement windows (CapeTown1, CapeTown2, India), exact Group Steiner solved in seconds to mathematical optimality:
* **CapeTown1 (34 structures):** Shortest Steiner: $43.8\,\text{m}$ (17 structures in $4\,\text{m}$ RoW, solve time: $0.7\,\text{s}$); Min-Hit Steiner: $50.2\,\text{m}$ (13 structures, solve time: $82.7\,\text{s}$). DRL required $10.67\,\text{h}$ training, yielding $129.9\,\text{m}$ road length ($47.9\,\text{m}$ to first connection) and intersecting 28 structures.
* **CapeTown2 (59 structures):** Shortest Steiner: $103.9\,\text{m}$ (37 structures in $4\,\text{m}$ RoW, solve time: $2.6\,\text{s}$); Min-Hit Steiner: $115.6\,\text{m}$ (25 structures, solve time: $409.1\,\text{s}$). DRL transfer yielded $254.8\text{–}260.5\,\text{m}$ and intersected 49 structures (transfer).

---

## V. Citywide Analysis & Site Eligibility Filtering

Applying the **4-Rule Physical Feasibility Gate** screening workflow across 509 BBMP slum polygons in Bengaluru filtered out 418 blocks based on aggregate audit/R3 proxies, isolating an operational shortlist of **91 verified high-deficit candidate blocks** ($17.9\%$), including **21 hero blocks** ($k_{\max} \ge 4$, e.g., Someshwar Nagar, KS Garden, Vinobha Nagar). Because the citywide batch script uses aggregate proxy thresholds (`N < 25`, `median_area > 85 m²`, `built_ratio < 0.20` or `> 0.55` with `median_area > 70 m²`) rather than per-building measured orientation entropy (`H_theta < 1.2` in the Python gate module), these 91 blocks serve as an operational screening shortlist.

| Funnel Stage | Screening Criterion | Excluded | Share | Remaining |
| :--- | :--- | ---: | ---: | ---: |
| Evaluated BBMP Slums | Full Bengaluru inventory | — | — | 509 |
| Rule 1: Already Serviced | Not in deficient R3 cohort, `osm` lane proxy $> 80\,\text{m/ha}$, or zero inaccessible buildings | 44 | $8.6\%$ | 465 |
| Rule 2: Low Depth | $N < 25$, $k_{\max} < 3$, or `inaccessible_share` $< 0.30$ | 234 | $46.0\%$ | 231 |
| Rule 3: Merged Footprints | `median_area` $> 85\,\text{m}^2$ or `giant_blob_share` $> 0.15$ | 5 | $1.0\%$ | 226 |
| Rule 4: Vacant or Formal | `built_ratio` $< 0.20$ (or $> 0.55$ with `median_area` $> 70\,\text{m}^2$) | 135 | $26.5\%$ | **91** |
| **Hero Blocks** | Shortlisted & $k_{\max} \ge 4$ | — | $4.1\%$ | **21** |

Across the 335 solved Bengaluru slums (2,163 blocks):
* **Pareto Knee ($\lambda = 10$):** Spares **1,698 structures** from the right-of-way for merely $+3.44\%$ additional road length, achieving a marginal cost of avoidance of **$4.19\,\text{m}$ of road per structure spared**.
* **Width Standard Elasticity:** Requiring rigid $6.0\,\text{m}$ carriageways (Indian NBC fire tender standard) increases severe structural demolitions by **$6.8\times$** compared to $4.0\,\text{m}$ corridors, without increasing 45 m emergency hose reach (which reaches $100\%$ saturation at $4.0\,\text{m}$).

---

## VI. Limitations & Threats to Validity
* **Turning-Radius Edge Cases:** In the 64-building synthetic Tandale demonstration, 1 of 17 bends ($5.9\%$) remains below the $5.5\,\text{m}$ turning radius threshold after elastic-band smoothing, requiring either localized corner widening or speed/vehicle-class restriction.
* **Combinatorial Scaling on Large Blocks:** While blocks up to ~250 dwellings solve to proven optimality in seconds to minutes, dense high-depth blocks ($k_{\max} \ge 8$, $>400$ dwellings) can still hit solver time limits with nonzero optimality gaps.
* **Footprint & Entrance Data Quality:** Satellite-derived building polygons can merge adjacent structures (mitigated by Rule 3 in the eligibility gate), and unmapped building door locations limit entrance-level walkability verification to parcel-frontage proxies.

---

## VII. Conclusion
This paper resolves the long-standing physical and mathematical gaps in computational reblocking. By replacing Centroid Voronoi with an adaptive void-space medial axis, integrating collision-aware elastic band smoothing, auditing statutory vehicle kinematics, and classifying damage into four architectural tiers, we provide municipal planning boards with transparent, mathematically optimal, and physically drivable reblocking plans.

---

## References
[1] UN-Habitat, *World Cities Report 2026: Enhancing the Value of Urban Life (2024 Baseline)*, United Nations Human Settlements Programme, Nairobi, 2026 (reporting 1.16 billion informal settlement residents).  
[2] C. Brelsford, T. Martin, J. Hand, and L. M. A. Bettencourt, "Toward cities without slums: Topology and the spatial evolution of neighborhoods," *Science Advances*, vol. 4, no. 8, p. eaar4644, 2018.  
[3] C. Brelsford, T. Martin, and L. M. A. Bettencourt, "Optimal reblocking as a practical tool for neighborhood development," *Environment and Planning B: Urban Analytics and City Science*, vol. 46, no. 2, pp. 303–321, 2019.  
[4] S. Soman, A. Beukes, C. Nederhood, N. Marchio, and L. M. A. Bettencourt, "Worldwide Detection of Informal Settlements via Topological Analysis of Crowdsourced Digital Maps," *ISPRS International Journal of Geo-Information*, vol. 9, no. 11, p. 685, 2020. DOI: 10.3390/ijgi9110685.  
[5] Y. Zheng, H. Su, J. Ding, D. Jin, and Y. Li, "Road Planning for Slums via Deep Reinforcement Learning," in *Proceedings of the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining (KDD '23)*, 2023, pp. 5695–5706. DOI: 10.1145/3580305.3599901.  
[6] Kenya Informal Settlements Improvement Project (KISIP), *Abbreviated Resettlement Action Plan for Maili Nne Settlement*, Ministry of Transport, Infrastructure, Housing and Urban Development, Nairobi, 2019.  
[7] L. M. A. Bettencourt and N. Marchio, "Infrastructure deficits and informal settlements in sub-Saharan Africa," *Nature*, vol. 645, no. 8080, pp. 399–406, 2025. DOI: 10.1038/s41586-025-09465-2.  
[8] M. Accorsi, A. Lodi, and D. Vigo, "Guidelines for the computational testing of machine learning methods for combinatorial optimization," *Operations Research Letters*, vol. 50, no. 5, pp. 621–626, 2022.  
[9] S. Liu et al., "A survey of machine learning for combinatorial optimization," *IEEE Transactions on Knowledge and Data Engineering*, 2022.  
[10] Bureau of Indian Standards, *National Building Code of India 2016 (NBC 2016) Part 4: Fire and Life Safety*, New Delhi, 2016.  
[11] City of Cape Town, *Community Fire Safety By-law*, Provincial Gazette 5832, Section 12, Cape Town, 2002.  
[12] International Code Council, *International Fire Code 2021 (IFC 2021) Section 503: Fire Apparatus Access Roads*, 2021.  
[13] Q. Huangfu and J. A. J. Hall, "Parallelizing the dual revised simplex method," *Mathematical Programming Computation*, vol. 10, no. 1, pp. 119–142, 2018. DOI: 10.1007/s12532-017-0130-5.  
[14] M. Leitner, I. Ljubić, and M. Sinnl, "A computational study of exact approaches for the bi-objective prize-collecting Steiner tree problem," *INFORMS Journal on Computing*, vol. 27, no. 1, pp. 118–134, 2015. DOI: 10.1287/ijoc.2014.0614.  
