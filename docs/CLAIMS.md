# Novelty claims — exact wording

Status as of 30 Sep 2026. Re-verify in weeks 1–2 (see "Still unverified"). Do not paraphrase these
into stronger forms.

## A. Learned vs Steiner benchmark — verdict: not found
> Zheng et al. (2023) evaluate their deep-RL slum road planner against random, greedy,
> minimum-spanning-tree, genetic-algorithm and HS-MC baselines, but not against a Steiner-tree solution,
> the formal statement of optimal reblocking (Brelsford et al. 2018; Soman et al. 2020). To our knowledge,
> this is the first head-to-head evaluation of a learned street planner for informal settlements against
> Steiner-tree reblocking on identical blocks, scored on a common metric set that includes new road length,
> parcel-to-parcel travel distance and the structures inside a w-metre right-of-way.

Expected pushback: "HS-MC already stands in for reblocking." Answer: Steiner has a stated (2 − 2/l)
bound, proven optima on a sample, and is scored on displacement metrics no baseline measures.

## B. Displacement objective — verdict: components exist, combination not found
> Existing street-access planners for informal settlements (Brelsford et al. 2018, 2019; prclz;
> Zheng et al. 2023) route zero-width roads along parcel boundaries and minimise length (and, in Zheng et
> al., travel distance). Highway alignment optimisation costs the right-of-way inside a road's width buffer,
> but for single alignments and in monetary terms (Jha and Schonfeld 2000; Kang, Jha and Schonfeld 2012),
> and resettlement practice counts affected structures only after a layout is fixed (e.g. KISIP Maili Nne
> ARAP, 2019). To our knowledge, we are the first to make the number of structures and residents inside
> each planned road's width buffer an explicit objective in network-level universal-access planning for
> informal settlements, and to report the resulting trade-off front against road length and accessibility.

## C. Multi-city footprint of access — verdict: length part done (2 cities); structure counts not found
> Soman et al. (2020) computed minimal new-access networks for Freetown and Monrovia and reported their
> extent as "several additional hundreds of kilometers"; Bettencourt and Marchio (2025) mapped block
> complexity for 9.8 million sub-Saharan blocks without costing its resolution. We report, per city and per
> block, the new access length together with the number of structures and modelled residents inside the
> right-of-way at 3, 4 and 6 m. To our knowledge, counts of structures inside the right-of-way of a
> universal-access network, and their sensitivity to width, have not been published at any scale.

## D. Emergency-vehicle width — verdict: partly anticipated
> prclz can down-weight narrow corridors (cost proportional to length divided by clearance), and
> minimum-clearance routing has been used for water mains in informal settlements (Mosbach et al. 2022).
> We instead impose an emergency-vehicle clear-width requirement on the planned network (4 m, City of Cape
> Town Community Fire Safety By-law s.12; sensitivity from 3 m to 6.1 m), measure access as the share of
> structures within 45 m of an emergency-passable road, and quantify the displacement cost of each width
> standard.

## Forbidden phrases (contradicted by evidence)
- "first to consider displacement or demolition"
- "first width-aware planner"
- "first to consider emergency access"
- "reblocking does not demolish"
- "first city-scale estimate of reblocking length"
- "first reblocking of real settlements"
- "first automated footprint-to-road-plan pipeline" (prclz exists)

## Must-cite
All: Zheng et al. 2023; Brelsford et al. 2018 (Sci. Adv.) and 2019 (EPB 46(2):303–321); prclz; Open Reblock (openreblock.org, SFI/UC 2015);
Soman et al. 2020 (IJGI 9(11):685); Bettencourt & Marchio 2025 (Nature 645:399–406).
A: Yun et al. WSDM 2026; networkx Mehlhorn/Kou; PACE 2018 / SCIP-Jack if exact optima reported.
B: Jha & Schonfeld 2000; Kang, Jha & Schonfeld 2012; Kang et al. 2010; Jiang et al. 2022;
Maili Nne ARAP 2019; Horn 2021 (Mukuru); Aras et al. 2024.
C: Assad et al. 2025 (framing); Abiko (relocation 8.5–28%); Mchome 2017 (Dar es Salaam 5–6 m roads).
D: Cape Town by-law s.12 and 2013 Re-Blocking Policy; IFC 503.2.1; Mosbach et al. 2022;
Kahanji, Walls & Cicione 2019; UNHCR site planning.
Full links: `research/Reblocking project novelty and feasibility.md`.

## Still unverified — close in weeks 1–2 (log results here)
- [~] OpenAlex citers of Zheng et al.: all 16 now resolved (4 Oct 2026); none plans slum streets or uses Steiner/displacement.
      Open: Guo & vanden Broucke 2026 (CCIS, "Intelligent Road Design: Exploring Autonomous Agent Approaches for
      Infrastructure Planning") has no public abstract — read via library. Google Scholar "cited by" not checked.
- [ ] Scopus / Web of Science / CNKI search not run (use RVCE library).
- [~] Yun et al. WSDM 2026: abstract verified — diffusion-based traffic-network layout for congestion/emergency routing in
      formal cities; no slums, Steiner or displacement in abstract. Experiments/baselines still paywalled (RVCE ACM access).
- [ ] Full texts of Brelsford 2018 and 2019; Nature 2025 supplementary; Soman Figs 8b/9b (per-city km).
- [x] Scientific Data 2025 MSDCW (doi 10.1038/s41597-025-04704-7): OSM (May 2022) street-block polygons at 5 levels, one
      `index` field only — no buildings, access, complexity or planning. No overlap. CC BY 4.0; optional block-source sensitivity.
- [x] Wang & Szeto 2017 (CACAIE 32(11):964–987): bi-level capacity expansion minimising travel time, emissions and noise
      (Pareto, chemical-reaction optimisation). No structures/displacement, formal networks. Fits B's network-design sentence.
- [~] Indian NBC 2016 Part 4: secondary sources give 6.0 m clear (5.0 m low-rise residential <= 15 m), Cl. 4.7.1.1;
      9 m turning circle. Primary BIS text still to be read before citing (supports the 6 m width in R3).

### Search log
| Date | Who | Query / source | Result |
|---|---|---|---|
| 2026-10-04 | Claude | WebSearch "Urban Traffic Network Layout Optimization with Guided Discrete Diffusion Models"; ACM DL abstract; github dbsxodud-11/traffic_layout | Yun et al. WSDM 2026: formal-city traffic layout. Not A/B/C/D (abstract level). |
| 2026-10-04 | Claude | PMC11923264 (MSDCW, Sci. Data 2025) | OSM street blocks only; no overlap. |
| 2026-10-04 | Claude | Wiley doi 10.1111/mice.12305 | Wang & Szeto 2017: emissions/noise network design; not B. |
| 2026-10-04 | Claude | OpenAlex `cites:W4378776022` (16 works) | No citer plans slum streets with Steiner/displacement; Guo & vanden Broucke 2026 abstract unavailable. |
| 2026-10-04 | Claude | arXiv 2512.02190 (Hafner et al., road access deprivation SSA) | Measures existing access; plans nothing, no right-of-way counts. Not A–D. |
| 2026-10-04 | Claude | openreblock.org | SFI/UC 2015 tool of Brelsford's reblocking; "minimally disruptive" = shortest path, no width or structure counts. Not B; added to must-cite. |
| 2026-10-04 | Claude | WebSearch reblocking/Steiner + displacement/right-of-way/width (2025–26) | Nothing counts structures in a planned access network's right-of-way. A–D stand. |
| 2026-10-04 | Claude | infralens.in NBC 2016 fire engine access (secondary) | 6.0 m / 5.0 m low-rise, Cl. 4.7.1.1 — confirm in BIS text. |
| 2026-10-07 | Claude | OpenAlex `cites:W4378776022` | Still 16 citers (no new work since 4 Oct). A stands. |
| 2026-10-07 | Claude | OpenAlex citers of Brelsford 2017 (W2626929197) + 2018 (W2888799501) since 2025-06 (23 works) | None plans streets or counts structures. Jàmbá 18(1) 2026 (doi 10.4102/jamba.v18i1.2017): qualitative study of two re-blocked settlements, fire risk, re-densification; no algorithm, widths or counts. Cite for D. São Paulo slum street morphology (Cities 2026): analysis only. |
| 2026-10-07 | Claude | OpenAlex citers of Soman 2020 (W3089232044, W3124571810) since 2025-06 (7 works) | None plans new access networks. C stands. |
| 2026-10-07 | Claude | arXiv 2609.09578 (CityPlanner, Beihang, 9 Sep 2026), full HTML | LLM sandbox agent; road construction on OSM tiles in China; baselines GRASP/SA/ALNS, PPO variants, LLM agents; no slums, no Steiner/MST/exact baseline, no displacement or width. Not A–D; related work for A. |
| 2026-10-07 | Claude | WebSearch reblocking / slum road layout + displacement / Steiner + footprints (2025–26); arXiv 2505.17572 (USTBench), 2601.21212 | Nothing plans a universal-access network and counts structures in its right-of-way. A–D stand. |
| 2026-10-07 | Claude | WebSearch benchmark datasets of street-access planning instances in informal settlements | None found (DenseUIS is road/building extraction imagery; SteinLib-style sets are not settlements). Logged as proposed claim E. |
| 2026-10-07 | Claude | arXiv 2508.12872 (Okyere, Lu & Brunn 2025: open building datasets in 5 cities) | Accra and Caracas "may be under-represented"; no Indian city. Cite for the footprint-quality caveat in C. |
| 2026-10-11 | Claude | Accorsi, Lodi & Vigo 2022 (ORL; arXiv 2109.13983); Joshi et al. 2021; Geisler et al. ICLR 2022; Liu et al. 2022 | ML-vs-OR evaluation guidelines and generalisation critiques (TSP/VRP). None compares a slum road planner with Steiner reblocking. Cite as R1's evaluation protocol; A stands. |
| 2026-10-11 | Claude | Leitner, Ljubić & Sinnl (INFORMS JOC, bi-objective prize-collecting Steiner tree); TU Wien bi-objective Steiner with delays | Exact ε-constraint fronts exist for bi-objective Steiner variants: method prior art for R2, not claimable. B (displacement objective in universal-access planning) stands. |
| 2026-10-11 | Claude | KISIP RAP disclosures (Jiwe Leupe, Makaburini, Kiaruhiu; housingandurban.go.ke) | Practice evidence: layouts fixed first, affected structure owners counted after (99 at Jiwe Leupe), wayleaves cut 9/6 m → 4/3 m ("adoptive planning standards"). Supports B's and D's framing; no network optimisation or width-cost curve. Not a threat. |
| 2026-10-11 | Claude | WebSearch Open Buildings accuracy in informal/Indian areas; arXiv 2609.28154 | No India slum precision/recall found; under-representation of informal areas reported elsewhere. Motivates the imagery check (C caveat). |

## Proposed claim, not yet approved — do not use until the team signs off
### E. Public benchmark — verdict (7 Oct 2026): not found
> We release an open (ODbL) benchmark of street-access planning instances from Bengaluru's notified slums:
> street blocks, building footprints, the structures without street frontage at k = 1 and k ≤ 2, and reference
> plans with proven optima where the exact solver finishes, together with an evaluator for new road length,
> structures inside a w-metre right-of-way and 45 m emergency reach. To our knowledge, no public benchmark of
> street-access planning instances from informal settlements exists; the windows of Zheng et al. (2023) are
> distributed without a data licence.

Needs before use: release actually published (Zenodo DOI), and one more search in Scopus via the RVCE library.
Must-cite additions (7 Oct): Jàmbá 2026 re-blocking study (D); Okyere et al. 2025 (C, data quality);
CityPlanner 2026 (A, learned planners); FRAME-PRO (Oluoch 2025) for the ethics statement.
