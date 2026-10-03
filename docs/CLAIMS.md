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
All: Zheng et al. 2023; Brelsford et al. 2018 (Sci. Adv.) and 2019 (EPB 46(2):303–321); prclz;
Soman et al. 2020 (IJGI 9(11):685); Bettencourt & Marchio 2025 (Nature 645:399–406).
A: Yun et al. WSDM 2026; networkx Mehlhorn/Kou; PACE 2018 / SCIP-Jack if exact optima reported.
B: Jha & Schonfeld 2000; Kang, Jha & Schonfeld 2012; Kang et al. 2010; Jiang et al. 2022;
Maili Nne ARAP 2019; Horn 2021 (Mukuru); Aras et al. 2024.
C: Assad et al. 2025 (framing); Abiko (relocation 8.5–28%); Mchome 2017 (Dar es Salaam 5–6 m roads).
D: Cape Town by-law s.12 and 2013 Re-Blocking Policy; IFC 503.2.1; Mosbach et al. 2022;
Kahanji, Walls & Cicione 2019; UNHCR site planning.
Full links: `research/Reblocking project novelty and feasibility.md`.

## Still unverified — close in weeks 1–2 (log results here)
- [ ] 3 of 16 OpenAlex-counted citers of Zheng et al. unidentified; Google Scholar "cited by" not checked.
- [ ] Scopus / Web of Science / CNKI search not run (use RVCE library).
- [ ] Yun et al. WSDM 2026 experiments section (download PDF; check baselines).
- [ ] Full texts of Brelsford 2018 and 2019; Nature 2025 supplementary; Soman Figs 8b/9b (per-city km).
- [ ] Scientific Data 2025 street-blocks dataset for 985 cities (doi 10.1038/s41597-025-04704-7): overlap + data source.
- [ ] Wang et al. 2017 multi-objective road network design (CACAIE).
- [ ] Indian NBC 2016 fire-tender access width — read the code text before citing.

### Search log
| Date | Who | Query / source | Result |
|---|---|---|---|
| | | | |
