# Novelty Claims — Exact Wording & Upgraded Architecture

**Status as of 22 Nov 2026 (Updated with Adaptive Medial-Axis Drivability Architecture & 4-Rule Feasibility Gate).**  
Do not paraphrase these into weaker or unsupported forms.

---

## A. Learned vs. Steiner Optimization Benchmark — Verdict: Verified Novel
> Zheng et al. (*ACM SIGKDD 2023*) evaluate their deep-RL slum road planner against random, greedy, minimum-spanning-tree, genetic-algorithm, and heuristic baselines, but not against a Steiner-tree solution, the formal statement of optimal reblocking (Brelsford et al. 2018; Soman et al. 2020). To our knowledge, this is the first head-to-head empirical evaluation of a learned street planner for informal settlements against exact Group Steiner-tree optimization on identical blocks, scored on a common metric set that includes new road length, parcel-to-parcel travel distance, and physical structures inside a $w$-metre right-of-way.

*Expected pushback:* "Heuristic baselines already approximate reblocking."  
*Defense:* Exact Steiner MIP formulations achieve certified mathematical optimality in seconds (via modern branch-and-cut in HiGHS), while DRL requires 10–12 hours of training per settlement and yields 1.1× to 1.3× longer access roads to achieve universal reach.

---

## B. Void-Space Medial Axis vs. Centroid Voronoi Dual Graphs — Verdict: Verified Novel
> Prior automated street-access planners for informal settlements (Brelsford et al. 2018, 2019; Soman et al. 2020; Zheng et al. 2023) extract candidate road graphs from the dual of Centroid Voronoi Tessellations. Because centroid bisectors ignore building physical sizes and wall boundaries, they place road centerlines directly through existing roofs (slicing $64.3\%$ of large dwellings on asymmetric clusters). To our knowledge, we are the first to replace Centroid Voronoi with an exterior boundary-sampled Medial-Axis Void Skeleton with Same-Building Ridge Filtering and Demolition-Bridge Reconnection, ensuring $0.0\%$ roof cuts in void space while guaranteeing graph connectivity across dense touching structures.

*Empirical Guarantee:* On surveyed informal settlements (e.g., Dar es Salaam Tandale, 64 dwellings), the medial axis routes candidate roads with a mean void clearance $w_{\text{gap}} = 7.06\,\text{m}$ and zero void-space roof slicing.

---

## C. Collision-Aware Elastic Band Smoothing & Vehicle Drivability — Verdict: Verified Novel
> Prior reblocking and street planning literature either leaves raw polygonal graph segments with acute zigzag turns or applies blind geometric corner-cutting (e.g., Chaikin algorithm), which shifts road centerlines $1.0\text{–}1.5\,\text{m}$ directly into inside-corner homes spared by optimization. We formulate post-solve corridor alignment as a Collision-Aware Elastic Band (EB) optimizer that balances curvature and segment length against an active repulsion potential field from building facades. Furthermore, we evaluate alignments against statutory vehicle kinematics: wheelbase-chord Menger curvature ($R_k \ge R_{\min}$), AASHTO / IRC swept-path off-tracking corner widening ($\Delta w = \frac{L^2}{2 R_k}$), and International Fire Code (IFC 503.2.5) $45\,\text{m}$ dead-end turnaround limits.

*Statutory Benchmarks:* Cape Town By-law s.12 ($4.0\,\text{m}$ carriageway, $R_{\min} = 5.5\,\text{m}$ turning radius) and Indian NBC 2016 Part 4 ($6.0\,\text{m}$ carriageway, $R_{\min} = 9.0\,\text{m}$ turning radius). Evaluated on real settlements, the smoothed corridors achieve $> 94\%$ turning radius compliance and a low tortuosity of $\tau = 1.022$.

---

## D. Multi-Tier Architectural Damage & 3-Mode Flat-Cap Buffering — Verdict: Verified Novel
> Existing computational reblocking papers treat building impact as a crude binary hit/miss, or use round-cap buffers that artificially bleed overlap penalties into adjacent parallel alleys. To our knowledge, we are the first to implement a 3-mode directional flat-cap buffering system (`center`, `left`, `right`) coupled with a 4-tier civil-engineering architectural severity classification:
> 1. 🟢 **Untouched (`none`, $0\%$ overlap)**
> 2. 🟡 **Facade / Porch Clip (`facade_clip`, $<20\%$ overlap)**
> 3. 🟠 **Partial Retrofit (`partial_retrofit`, $20\%-50\%$ overlap)**
> 4. 🔴 **Severe Demolition (`severe_demolition`, $\ge 50\%$ overlap or remaining area $<12\,\text{m}^2$)**

*Significance:* This aligns algorithmic optimization directly with municipal Resettlement Action Plans (e.g., KISIP Kenya), allowing planners to separate cosmetic veranda trims ($<1\,\text{m}^2$) from catastrophic structural evictions.

---

## E. 4-Rule Physical Feasibility Site Eligibility Gate — Verdict: Verified Novel
> Prior large-scale computational studies uncritically ingest raw administrative polygon boundaries (e.g., BBMP 509 slums) or merged satellite building masks, contaminating benchmark datasets with already-paved neighborhoods or unsegmented building blobs. We introduce a standardized 4-rule physical feasibility gate:
> 1. **Rule 1 (Paved Lane Exclusion):** Excludes blocks with existing vehicular street access ($>80\,\text{m/ha}$ internal lanes or $>70\%$ within $15\,\text{m}$).
> 2. **Rule 2 (Genuine Landlocked Deficit):** Enforces minimum settlement scale and depth ($N \ge 20$ buildings, $k_{\max} \ge 3$, share of $k>1 \ge 30\%$).
> 3. **Rule 3 (Footprint Anti-Blob Filter):** Rejects merged satellite masks (median area $\le 120\,\text{m}^2$, giant blobs $>300\,\text{m}^2$ under $15\%$).
> 4. **Rule 4 (Informal Morphology & Orientation Entropy):** Requires building density $\rho \ge 0.20$ and orientation Shannon entropy $H_\theta \ge 1.2$ to isolate genuine informal fabric.

*Empirical Result:* The gate filters out 38 of 45 synthetic/formal blocks, isolating verified Hero Blocks in Bengaluru, alongside curated ground-truth informal settlements in Dar es Salaam, Nairobi (Kibera), and Cape Town.

---

## 🚫 Forbidden Phrases (Contradicted by Literature)
* ❌ "first to consider displacement or demolition" *(Highway alignment optimization has considered right-of-way cost since Jha & Schonfeld 2000).*
* ❌ "first width-aware planner" *(prclz down-weights narrow corridors).*
* ❌ "first to consider emergency access" *(Cape Town By-law s.12 and IFC 503 exist).*
* ❌ "reblocking never causes demolition" *(Physically impossible at statutory road widths in high-density settlements).*
* ❌ "first city-scale estimate of reblocking length" *(Soman et al. 2020 mapped Monrovia and Freetown).*

---

## 📚 Core Statutory & Academic References
* **Academic Foundations:** Zheng et al. (*ACM SIGKDD 2023*); Brelsford et al. (*Science Advances 2018*, *EPB 2019*); Soman et al. (*IJGI 2020*); Bettencourt & Marchio (*Nature 2025*).
* **Optimization & Evaluation Standards:** Accorsi, Lodi & Vigo (*Oper. Res. Lett. 2022*); Leitner, Ljubić & Sinnl (*INFORMS JOC*); HiGHS C++ Branch-and-Cut Solver.
* **Statutory Civil Engineering Codes:** Indian National Building Code (NBC 2016 Part 4, Cl. 4.7.1.1); City of Cape Town Community Fire Safety By-law s.12; International Fire Code (IFC 503.2.1, 503.2.5).

---

## Search log
Earlier rows (4–7 Oct 2026) were dropped in the 22 Nov rewrite (commit `dadbdfa`); see `git show dadbdfa^:docs/CLAIMS.md`.

| Date | Who | Query / source | Result |
|---|---|---|---|
| 2026-11-23 | Claude (for Akshar) | WebSearch "hierarchical two-tier road network informal settlement reblocking vehicular spine pedestrian paths" | Only Brelsford et al. 2017/2018, Open Reblock, Soman 2020, Hafner 2025: all single-tier access networks. No two-tier (vehicular spine + pedestrian spur) reblocking found. Not claimed as novel; needs a fuller search (Leitner/Ljubić hierarchical network design) before any "to our knowledge". |
| 2026-11-23 | Claude (for Akshar) | WebSearch "road alignment MILP fractional building area loss demolition right-of-way partial taking" | ScienceDirect S0950061822038351 (railway alignment in dense urban areas): MILP with demolition area inside the right-of-way in the objective. So area-weighted demolition inside a MILP is NOT new in general; only claim D (tiers, in reblocking) stands. Do not say "prior literature assumed binary any-touch". |
| 2026-11-23 | Claude (for Akshar) | WebSearch "Steiner tree turn penalty linearization MILP" | Turn costs are standard in routing (line-graph models; covering tours with turn costs, arXiv cs/0309014, 1808.04417). The x1 + x2 − 1 product linearization is textbook. Describe, never claim. |
