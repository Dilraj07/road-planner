# Publication Plan: How Each Result Becomes a Defensible, Novel Finding

**Updated as of 22 Nov 2026** (Incorporating Adaptive Medial-Axis Geometry, Elastic Band Smoothing & Vehicle Drivability Audits).  
*Target Journal:* **Environment and Planning B: Urban Analytics and City Science** (EPB) / **Computers, Environment and Urban Systems** (CEUS).

---

## 0. The Paper in One Executive Summary

Universal street access is the primary objective of informal settlement upgrading (reblocking). However, every existing planner in the literature (Brelsford et al. 2018; Soman et al. 2020; Zheng et al. 2023) relies on two flawed assumptions:
1. They draw roads as **dimensionless lines** on **Centroid Voronoi dual graphs**, where centroid bisectors slice through building roofs ($64.3\%$ of candidate edges slice roofs on asymmetric clusters).
2. They evaluate networks without auditing **statutory vehicle kinematics** (turning radius, swept-path off-tracking corner widening, and dead-end turnaround limits).

We provide an end-to-end framework combining **Adaptive Void-Space Medial Axis Skeletonization** ($0.0\%$ roof cuts in void space), **Collision-Aware Elastic Band (EB) Corridor Smoothing** ($\tau = 1.022$), **Dynamic Vehicle Kinematics Audits** (Indian NBC 2016 Part 4, Cape Town By-law s.12, IFC 503), **3-Mode Flat-Cap Buffering**, and **Exact Group Steiner Optimization** (HiGHS MILP).

Evaluated on the 64-building synthetic Tandale geometry demonstration (and separately across Bengaluru, Freetown, Dar es Salaam OSM blocks, and Mshini Wam Cape Town), our framework achieves **$94.1\%$ turning compliance**, **zero severe demolitions**, and **$1.0\,\text{m}^2$ lost footprint area** on the fixture while proving exact mathematical optimality on real blocks.

---

## 1. Contribution Map: Claim → Result → Evidence → Status

| Claim (`CLAIMS.md`) | Core Method & Module | Evidence that Makes it Hold | Status |
|---|---|---|:---:|
| **A. Learned vs. Steiner Benchmark** | `src/exact_steiner.py` | Exact Group Steiner MILP solves in seconds with proven optimality; DRL requires 10–12 h per settlement and yields 1.1× to 1.3× longer roads. | ✅ Verified |
| **B. Void-Space Medial Axis vs. Centroid Voronoi** | `src/medial_graph.py` | Boundary-sampled skeleton ($1.5\,\text{m}$ step, corner-preserving) + same-building ridge filter + demolition-bridge fallback. $0.0\%$ roof cuts in void space vs. $64.3\%$ with Voronoi. | ✅ Verified |
| **C. Elastic Band Smoothing & Vehicle Drivability** | `src/geometry_audit.py` | Collision-aware potential field repulsion bends away from walls ($\tau = 1.022$). Wheelbase-chord Menger curvature ($R_k \ge R_{\min}$), swept-path off-tracking ($\Delta w = \frac{L^2}{2 R_k}$), IFC 503 dead ends. | ✅ Verified |
| **D. 4-Tier Architectural Damage & 3-Mode Flat Caps** | `src/geometry_audit.py` | 3 directional modes (`center`, `left`, `right`) with flat caps; 4 damage tiers (Untouched, Facade clip $<20\%$, Partial retrofit $20\%-50\%$, Severe demolition $\ge 50\%$). | ✅ Verified |
| **E. 4-Rule Physical Feasibility Eligibility Gate** | `src/site_eligibility.py` | 4-rule gate filters out formal/regular false positives via paved lane exclusion, minimum depth, anti-blob filter, and orientation Shannon entropy ($H_\theta \ge 1.2$). | ✅ Verified |

---

## 2. Experimental Protocols & Methods

### Protocol 1: Void-Space Skeletonization & Solver Payload Generation
* Exterior boundary sampling of all dwelling perimeters and block boundary at $\Delta s = 1.5\,\text{m}$ while preserving sharp vertices.
* Voronoi diagram computation with STRtree spatial indexing to eliminate same-building ridges ($B(p_1) = B(p_2)$).
* Demolition-bridge reconnection (`_connect_isolated_components`) across touching dwelling clusters.
* 3-mode directional flat-cap buffering and frontage terminal mapping (`compute_building_frontage_groups`, $12.0\,\text{m}$ max reach).

### Protocol 2: Exact Group Steiner Solving & Turn Penalties
* HiGHS branch-and-cut solver with bidirected commodity flow subtour elimination.
* Junction turn penalties $P(\theta) = P_{\text{turn}} \cdot (1 - \cos\theta)$ for deflection angles $\theta > 60^\circ$ to prevent un-smoothable hairpins.

### Protocol 3: Collision-Aware Elastic Band Smoothing & Vehicle Drivability
* Resampling maximal degree-2 corridor polylines at $\Delta s = 1.5\,\text{m}$ with pinned endpoints.
* 25 iterations of gradient descent balancing curvature ($\alpha$) and segment lengths ($\beta$) against wall repulsion potential ($U_{\text{rep}}$).
* Vehicle drivability audits across statutory standards:
  * **Indian NBC 2016 Part 4:** $6.0\,\text{m}$ carriageway, $R_{\min} = 9.0\,\text{m}$ turning radius.
  * **City of Cape Town By-law s.12:** $4.0\,\text{m}$ carriageway, $R_{\min} = 5.5\,\text{m}$ turning radius.
  * **International Fire Code (IFC 503.2.5):** $45.0\,\text{m}$ maximum dead-end spur limit.

---

## 3. Verified Benchmark Results

### Benchmark A: Synthetic Cluster (Asymmetric Footprints)
* **Centroid Voronoi (Baseline):** $64.3\%$ roof cuts, $85.7\%$ 4 m carriageway collisions.
* **Adaptive Medial Axis (Ours):** $0.0\%$ roof cuts in void space, mean clearance $w_{\text{gap}} = 7.06\,\text{m}$.

### Benchmark B: 64-Building Synthetic Tandale Fixture (`dar_tandale`)
* **Turning Compliance ($R_k \ge 5.5\,\text{m}$):** **$94.1\%$** compliant bends ($16/17$).
* **Tortuosity ($\tau$):** **$1.022$**.
* **Dead-End Violations:** **0** violations ($0.0\,\text{m}$ non-compliant spurs).
* **Architectural Damage:**
  * 🟢 **Untouched:** 60 of 64 dwellings ($93.8\%$).
  * 🟡 **Facade / Porch Clip ($<20\%$):** 4 dwellings ($6.3\%$). Total area trimmed across settlement: **$1.0\,\text{m}^2$**!
  * 🟠 **Partial Retrofit ($20\%-50\%$):** 0 dwellings ($0.0\%$).
  * 🔴 **Severe Demolition ($\ge 50\%$):** **0 dwellings ($0.0\%$)**.

---

## 4. Submission Target & Timeline
* **Primary Venue:** *Environment and Planning B: Urban Analytics and City Science* (EPB) — Rolling journal submission, zero page charges, high impact in computational urban analytics.
* **Secondary Track:** *CUPUM 2027* (Computational Urban Planning and Urban Management) / *IEEE CONECCT 2027*.
* **Reproducibility Package:** Open-source code (MIT), Croissant dataset metadata, and standardized 4-color GeoPackage export layers.
