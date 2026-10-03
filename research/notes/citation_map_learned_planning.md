# Citation and follow-up map: learned road/street planning for informal settlements, slums and urban villages (2023 to Sept 2026)

Scope note: research run on 2026-09-30. Direct API access from the sandbox shell (curl) to OpenAlex, Semantic Scholar, Crossref, arXiv, OpenCitations, DBLP and the GitHub API was blocked by the session egress policy (HTTP 403 on CONNECT), so all bibliographic data came through the WebFetch/WebSearch tools. Semantic Scholar returned HTTP 429 on all four attempts. OpenAlex's `cites:` list filter returned 429 on all five attempts, but single-work lookups worked. OpenCitations (COCI v2) worked and is the main citation source used below. arXiv search and the arXiv export API are disallowed by robots.txt for the fetch tool. Europe PMC returned 429 when I tried to read the RSOS 2025 abstract, and the proxy asked for no retry. Every negative finding below is therefore bounded by these coverage limits, which are listed under Gaps.

## Q1. Which works cite Zheng, Su, Ding, Jin, Li, KDD 2023 (DOI 10.1145/3580305.3599901), and which of them plan roads or streets?

### Takeaway
OpenAlex counts 16 citing works and OpenCitations lists 13, all of which were resolved. Only one plans road-network layouts: Yun et al., WSDM 2026, a guided discrete-diffusion optimiser for urban traffic network layout from KAIST. It appears to target general or formal urban road design, and nothing found ties it to slums. None of the 13 plans streets for slums, informal settlements or urban villages, and none uses Steiner-tree or reblocking baselines, a displacement objective or road width.

### Cited Findings
- The OpenAlex work ID for the KDD 2023 paper is W4378776022, with cited_by_count = 16 — [OpenAlex](https://api.openalex.org/works/doi:10.1145/3580305.3599901)
- OpenCitations COCI lists 13 citing DOIs (the full list follows) — [OpenCitations](https://api.opencitations.net/index/v2/citations/doi:10.1145/3580305.3599901)
- Each of the 13 citers, with its resolved title:
  1. 10.1038/s43588-025-00846-1 is "Urban planning in the era of large language models", Nature Computational Science, Sept 2025. It is a perspective by Zheng, Xu, Lin, Santi, Ratti, Wang and Li (FIB lab with MIT Senseable City). **Not a new planning method.** — [Nature](https://www.nature.com/articles/s43588-025-00846-1); [FIB list](https://fi.ee.tsinghua.edu.cn/publications/)
  2. 10.1145/3773966.3777950 is "Urban Traffic Network Layout Optimization with Guided Discrete Diffusion Models" by Taeyoung Yun, Inhyuck Song, Woocheol Shin, Yujin Shin, Sungpil Woo, Sunhwan Lim and Jinkyoo Park (KAIST, Hanbat National University, ETRI). It appeared in Proceedings of WSDM 2026, published 16 Feb 2026, and OpenAlex holds no abstract for it. **Road-network layout planning, generative (diffusion).** — [OpenAlex](https://api.openalex.org/works/doi:10.1145/3773966.3777950); [ACM DL](https://dl.acm.org/doi/10.1145/3773966.3777950)
     - The author's homepage describes it as "urban road network design optimization" and links code at github.com/dbsxodud-11/traffic_layout. The page does not state its datasets or baselines. — [Taeyoung Yun homepage](https://dbsxodud-11.github.io/)
  3. 10.1109/access.2025.3646273 is "UrbanBlocks 3-D: A Genetic Algorithm-Based Semantic Zoning Framework for Smart Cities" by Nandi, Gowda, Yash and Babu, IEEE Access vol. 13, 2025. It allocates residential, commercial and green land-use zones with a GA and plans no roads. — [OpenAlex](https://api.openalex.org/works/doi:10.1109/access.2025.3646273)
  4. 10.1108/ecam-07-2025-1103 is "Dynamic construction site layout optimization using deep reinforcement learning with PPO" (ECAM, 2025). Not urban roads. — [ResearchGate](https://www.researchgate.net/publication/396104097_Dynamic_construction_site_layout_optimization_using_deep_reinforcement_learning_with_PPO)
  5. 10.1016/j.jag.2025.104454 is "AIAM: Adaptive interactive attention model for solving p-Median problem via deep reinforcement learning" (Int. J. Applied Earth Observation and Geoinformation, 2025). Facility location, not roads. — [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S1569843225001013)
  6. 10.1145/3690624.3709236 is "A Universal Model for Human Mobility Prediction" (KDD 2025). Not planning. — [ACM DL](https://dl.acm.org/doi/10.1145/3690624.3709236)
  7. 10.1145/3696410.3714516 is "Noise Matters: Diffusion Model-based Urban Mobility Generation with Collaborative Noise Priors" (WWW 2025). Not planning. — [ACM DL](https://dl.acm.org/doi/10.1145/3696410.3714516)
  8. 10.1145/3695986 is "A Survey of Machine Learning for Urban Decision Making: Applications in Planning, Transportation, and Healthcare" (ACM, 2024). A survey. — [ACM DL](https://dl.acm.org/doi/full/10.1145/3695986)
  9. 10.1145/3678717.3691254 is "Large-scale Urban Facility Location Selection with Knowledge-informed Reinforcement Learning" (SIGSPATIAL 2024, FIB lab). Facility location, not roads. — [ACM DL](https://dl.acm.org/doi/10.1145/3678717.3691254)
  10. 10.3390/app14072822 is the Special Issue editorial "Artificial Intelligence in Complex Networks" (Applied Sciences, 2024). An editorial. — [MDPI](https://www.mdpi.com/2076-3417/14/7/2822)
  11. 10.1016/j.inffus.2024.102606 is "Deep learning for cross-domain data fusion in urban computing: Taxonomy, advances, and outlook" (Information Fusion, vol. 113, 2025). A survey. — [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S1566253524003841)
  12. 10.1145/3589335.3651536 is "MetroGNN: Metro Network Expansion with Reinforcement Learning" (WWW 2024 companion, FIB lab). Metro network planning, not streets. — [ACM DL](https://dl.acm.org/doi/10.1145/3589335.3651536)
  13. 10.3390/land13111834 is "Application and Prospect of Artificial Intelligence Technology in Low-Carbon Cities—From the Perspective of Urban Planning Content and Process" (Land, 2024). A review. — [MDPI](https://www.mdpi.com/2073-445X/13/11/1834)
- AgentSUMO (arXiv 2511.06804, Nov 2025) turned up in a slum-road search, but it covers LLM-agent traffic simulation scenario generation for Seoul (Gangnam) and Manhattan. It does not mention slums, Steiner trees, reblocking, displacement or road width. — [arXiv](https://arxiv.org/abs/2511.06804)

### Inferences
- Across the 13 resolved citers, the only one that designs road networks is the WSDM 2026 diffusion paper. Its title ("Urban Traffic Network Layout") and the author's description ("urban road network design optimization") point to a traffic-oriented road network design problem rather than street access for informal blocks. That is inferred from the title and homepage only, because no abstract was retrievable.
- The KDD 2023 paper is cited mostly as a generic "RL for urban planning" example (surveys, facility location, metro expansion, zoning). The slum-road problem itself has attracted no direct follow-up in the citation graph.

### Gaps
- OpenAlex (16) and OpenCitations (13) differ by 3, so there are 3 unidentified citers. They are probably arXiv preprints or works whose reference lists were not deposited to Crossref. I could not list them: the OpenAlex `filter=cites:W4378776022` request returned 429 five times, and Semantic Scholar `/paper/arXiv:2305.13060/citations` (plus the DOI: and fields=citations.* variants) returned 429 four times.
- The WSDM 2026 paper's abstract, datasets and baselines could not be read (ACM DL returned 403 and OpenAlex has no abstract). **The team should read it directly** (ACM DL, or github.com/dbsxodud-11/traffic_layout) to confirm it does not use slum blocks or a Steiner baseline.
- Google Scholar "cited by", which usually adds theses and non-Crossref venues, was not reachable.

## Q2. Has the Tsinghua FIB lab or anyone else published a follow-up on slum, informal-settlement or urban-village road planning (RL, LLM agent, GNN, generative or diffusion) through Sept 2026?

### Takeaway
No follow-up was found. The FIB lab publication list and Yu Zheng's homepage show no second slum or informal-settlement road-planning paper. The lab's later urban-planning output is a sibling formal-community RL planner (Nature Computational Science 2023), an LLM land-use planner (arXiv 2402.17161) and an LLM urban-planning perspective (NCS 2025). Its urban-village work is detection only (UV-SAM, AAAI 2024; IJCAI 2024). Other 2024 to 2026 informal-settlement ML papers found are all detection or measurement.

### Cited Findings
- On the FIB lab publication list, the 2023 to 2026 urban-planning entries are:
  - "Spatial Planning of Urban Communities via Deep Reinforcement Learning" (Nature Computational Science, 2023)
  - "Urban planning in the era of large language models" (NCS, 2025)
  - "Road Planning for Slums via Deep Reinforcement Learning" (KDD 2023)
  - two urban-village detection papers: "UV-SAM: Adapting Segment Anything Model for Urban Village Identification" (AAAI 2024) and "Long-term Detection and Monitoring of Chinese Urban Village Using Satellite Imagery" (IJCAI 2024)
  - "From Pixels to Progress: Generating Road Network from Satellite Imagery for Socioeconomic Insights in Impoverished Areas" (IJCAI 2024), which extracts existing roads from imagery and does not plan new ones

  No slum road-planning follow-up is listed. — [FIB lab publications](https://fi.ee.tsinghua.edu.cn/publications/)
- Yu Zheng's homepage (davymorgan.github.io redirects to yz.y3z.ai) lists recent work on VLM/LLM probing (CVPR 2026), ContextEvolve (2026), abductive AI (Nature Reviews Physics 2025), network resilience with symbolized RL (2025) and adaptive reward modeling (ICML 2025). The only urban-planning item is the NCS 2023 community planning paper. — [Yu Zheng homepage](https://yz.y3z.ai/)
- The sibling FIB work "Spatial planning of urban communities via deep reinforcement learning" (NCS 2023; code tsinghua-fib-lab/DRL-urban-planning) handles land-use and road layout for formal urban communities, not slums. — [Nature](https://www.nature.com/articles/s43588-023-00503-5); [GitHub](https://github.com/tsinghua-fib-lab/DRL-urban-planning)
- The FIB-lab LLM planner "Large Language Model for Participatory Urban Planning" (arXiv 2402.17161) generates **land-use** plans with planner and resident LLM agents for two regions in Beijing. It includes no road-network planning and no informal settlements, and it reports outperforming human experts on service accessibility and ecology metrics. — [arXiv](https://arxiv.org/abs/2402.17161)
- 2024 to 2026 ML papers on informal settlements that surfaced in searches are detection or measurement, not planning:
  - "Unveiling the internal structures of informal settlements through AI-driven automated segmentation of LiDAR data" (npj Urban Sustainability, 2025) — [Nature](https://www.nature.com/articles/s42949-025-00295-9)
  - "Building and Road Recognition in Dense Urban Informal Settlements: A Dataset and Benchmark" (arXiv 2605.29856, 2026; title only seen) — [arXiv](https://arxiv.org/html/2605.29856)
- Dovey, van Oostrum, Pafka, Chatterjee and Shafique, "Morphogenesis of street networks in informal settlements" (URBAN DESIGN International, 2026), is descriptive "morphogenic mapping" of 15 global cases. It has no optimisation, RL, Steiner trees or displacement models. — [Springer](https://link.springer.com/article/10.1057/s41289-026-00344-4)
- Generative road-network models for formal cities exist. They are relevant as possible baselines but not as slum planners:
  - "Generating Urban Road Networks with Conditional Diffusion Models" (IJGI, 2024; title only seen) — [MDPI](https://doi.org/10.3390/ijgi13060203)
  - TR2RM (Int. J. Digital Earth, 2024; title only seen) — [T&F](https://www.tandfonline.com/doi/full/10.1080/17538947.2024.2344596)
  - DeepStreet (2020, before the window) — [arXiv](https://arxiv.org/abs/2010.04365)
- MIT LCAU "Drawing Participation: Collectively Re-Blocking a Million Neighborhoods" (de Monchaux, Sandoval Olascoaga, Bettencourt, 2022) planned collaborative tools to evaluate "algorithmically generated cadastral and reblocking proposals". The project page names no specific algorithm and lists no publications. — [MIT LCAU](https://lcau.mit.edu/node/19)

### Inferences
- The slum road-planning line at FIB appears dormant. The first author's research has moved to LLM interpretability and symbolic RL, and the lab's urban-planning efforts moved to LLM land-use planning. That leaves the learned-planner-for-slums niche open, though still framed around the single KDD 2023 benchmark.
- An LLM-agent or diffusion planner for slum roads would itself be novel as of Sept 2026, based on these searches. The team's A to D contributions are complementary to such a planner rather than blocked by one.

### Gaps
- Hongyuan Su's (second author's) personal publication page was not found or checked.
- The FIB lab page may lag new preprints, and arXiv listing search was blocked by robots.txt. A manual arXiv search for "slum" + "road", "informal settlement" + "street" and "urban village" + "road planning" in cs.AI, cs.LG and physics.soc-ph for 2025 to 2026 is recommended.
- The MIT "Drawing Participation" project's outputs after 2022 are unknown.

## Q3. Is any learned planner compared against Steiner-tree or optimal reblocking?

### Takeaway
No. No learned (RL, LLM, GNN, generative or diffusion) street planner benchmarked against Steiner-tree reblocking or prclz/Open Reblock was found. The only learned slum planner (KDD 2023) uses MST and Brelsford's HS-MC heuristic but no Steiner tree, as the team already verified. No citing work adds a Steiner baseline.

### Cited Findings
- None of the 13 OpenCitations citers of KDD 2023 is a slum or informal-settlement street planner (see Q1), so none benchmarks against Steiner reblocking. — [OpenCitations](https://api.opencitations.net/index/v2/citations/doi:10.1145/3580305.3599901)
- Searches for "Steiner tree street network informal settlement optimization" returned only general Steiner-tree literature (road network design lower bounds, electrification prize-collecting Steiner trees). None of it covers informal-settlement street access or learned planners. — [ResearchGate: Solving Steiner trees](https://www.researchgate.net/publication/347209386_Solving_Steiner_trees_Recent_advances_challenges_and_perspectives); [Computing Lower Bounds for Steiner Trees in Road Network Design](https://www.aporc.org/LNOR/8/ISORA2008F22.pdf)
- The Steiner or reblocking tooling in the Mansueto ecosystem is software, not a benchmark paper:
  - prclz-proto — [GitHub prclz-proto](https://github.com/mansueto-institute/prclz-proto)
  - the Open Reblock QGIS plugin by Cooper Nederhood — [GitHub OpenReblock-qgis-plugin](https://github.com/CooperNederhood/OpenReblock-qgis-plugin)
  - the Open Reblock site — [openreblock.org](https://openreblock.org/)

### Inferences
- A head-to-head of DRL vs Steiner reblocking on identical real blocks (candidate A) has not been published, as far as these sources show. The strongest residual risk is the unread WSDM 2026 diffusion paper's baseline list. Because it is a formal-city traffic layout paper, it is unlikely to use slum blocks or Steiner reblocking.

### Gaps
- Baselines of the WSDM 2026 paper are unverified.
- The 3 unresolved OpenAlex citers are unverified.

## Q4. Who cites prclz, Brelsford "Optimal reblocking" (EPB 2019) and Brelsford "Toward cities without slums" (Sci. Adv. 2018) with planning contributions (not only measurement)?

### Takeaway
Among the 2023+ citers found, only two are planning-type, and neither is a learned slum street planner. Aras et al. (EPB 2024) run graph augmentation for pedestrian retrofits in suburban Seattle. The RSOS 2025 "Improved scaling laws for infrastructure: planning increased access to water and sanitation networks in LMICs" is the closest to candidate C, but its abstract could not be read. A third, the Mokolo/Yaoundé J. Decision Systems 2024 paper, may be planning-type but its abstract was also unreadable. Bettencourt and Marchio (Nature 2025) was confirmed as diagnostic only. No paper citing prclz was found.

### Cited Findings
- "Optimal reblocking as a practical tool for neighborhood development" has OpenAlex ID W2626929197 and cited_by_count 25. OpenAlex's summary frames it as enabling improved access "with minimal disruption and cost". — [OpenAlex](https://api.openalex.org/works/doi:10.1177/2399808317712715)
- OpenCitations lists 15 citers of "Optimal reblocking". Those from 2023 on:
  - 10.1177/23998083231190974
  - 10.1111/jiec.13466
  - 10.1080/12460125.2024.2345953
  - 10.1038/s41586-025-09465-2

  The KDD 2023 paper does **not** appear in this OpenCitations list. — [OpenCitations](https://api.opencitations.net/index/v2/citations/doi:10.1177/2399808317712715)
- Aras, Ouellette and Jain, "Quantifying the pedestrian access potential of suburban street network retrofits" (EPB, online 2023, issue 2024), adds pedestrian paths to suburban planar street graphs along property lines and scores blocks by access disruption, with suburban Seattle as the case. It does not address demolition, displacement or road width. — [SAGE](https://journals.sagepub.com/doi/abs/10.1177/23998083231190974)
- "Building a resources-modulable approach as appropriate strategy to reduce and rehabilitate spontaneous housing area (SHA)… Mokolo in Yaoundé" (J. Decision Systems vol. 33 sup1, 2024) cites Optimal reblocking. Its abstract could not be read (T&F returned 403), so its method is unknown. — [T&F](https://www.tandfonline.com/doi/abs/10.1080/12460125.2024.2345953)
- Bettencourt and Marchio, "Infrastructure deficits and informal settlements in sub-Saharan Africa" (Nature, Sept 2025):
  - It does not estimate the street length or cost needed for universal access.
  - It does not apply Steiner or other optimisation; it only references Brelsford et al.
  - It does not count displaced structures.
  - Its closest statement is that block complexity "is a quantitative objective function that signals whether expanding the access infrastructure is necessary in each block and, if so, when sufficient new accesses have been provided".

  This confirms the team's premise. — [Nature](https://www.nature.com/articles/s41586-025-09465-2)
- OpenCitations lists 64 citers of "Toward cities without slums", 20 of them from 2023 on. The KDD 2023 paper does not appear in this list either. — [OpenCitations](https://api.opencitations.net/index/v2/citations/doi:10.1126/sciadv.aar4644)
- 2023+ Sci. Adv. citers resolved in this session:
  - "Improved scaling laws for infrastructure: planning increased access to water and sanitation networks in low- and middle-income countries" (R. Soc. Open Sci., July 2025). **Planning-type, water and sanitation networks.** The abstract could not be read: the RSOS site returned 403 and Europe PMC returned 429. — [RSOS](https://royalsocietypublishing.org/doi/10.1098/rsos.250294)
  - "Tree shortages in informal settlements across African cities" (Nature Cities, 2025). Measurement. — [Nature](https://www.nature.com/articles/s44284-025-00284-0)
  - "Graph and Community Detection Analysis of Pipeline Network Configuration and Urban Morphology in Kisumu and Kigali" (J. Water Resources Planning and Management, 2025). Network analysis, not street planning. — [ASCE](https://ascelibrary.org/doi/10.1061/JWRMD5.WRENG-6998)
  - "A Workflow of Deep Models With Concept Learning and Domain-Specific Attention for Change Detection in Vector Building Footprints" (Transactions in GIS, 2025). Detection. — [Wiley](https://onlinelibrary.wiley.com/doi/10.1111/tgis.70172)
  - "Similarity and economy of scale in urban transportation networks and optimal transport-based infrastructures" (Nature Communications, 2024). A theoretical optimal-transport network model for formal cities. — [Nature](https://www.nature.com/articles/s41467-024-52313-6)
  - Inostroza, "Disentangling the Formal-Informal Dichotomy… Buenos Aires" (SSRN, 2025). Measurement. — [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5382892)
  - "From past to future: understanding urban development in flood-prone coastal Rome" (J. Urban Design, 2024). Descriptive. — [T&F](https://www.tandfonline.com/doi/full/10.1080/13574809.2024.2383230)
  - arXiv 2507.00100 (2025) studies the relationship between urban form and transport energy use with a parametric model. Analysis, not planning. — [arXiv](https://arxiv.org/abs/2507.00100)
- prclz has no DOI. Searches for "prclz" / "Open Reblock" + informal settlements 2024/2025 returned only the tools themselves and unrelated upgrading-policy papers:
  - "A model for human settlement development and management in the Free State Province" (Frontiers in Sustainable Cities, 2025), a policy framework that mentions neither prclz nor reblocking — [Frontiers](https://public-pages-files-2025.frontiersin.org/journals/sustainable-cities/articles/10.3389/frsc.2025.1484194/text)
  - a 2024 Kenitra (Morocco) resettlement housing study — [DOAJ](https://doaj.org/article/e12644a4260a472681f55e3b09a0bb80)

### Inferences
- The KDD 2023 paper appears in neither Brelsford citation list in OpenCitations, even though it uses Brelsford's data. This suggests OpenCitations coverage of reference lists is incomplete, so both Brelsford citation lists here may miss some citers.
- The RSOS 2025 paper is the single most important unread item for candidate C. Its title says it plans "increased access to water and sanitation networks" in LMICs via scaling laws, and it cites the topology/reblocking paper. It may estimate network length for universal service access at scale, which would be adjacent to C for pipes rather than streets. The team should read it before claiming C.

### Gaps
- The following 2023+ Sci. Adv. citers were not resolved in this session: 10.1111/jiec.13466 (also cites Optimal reblocking), 10.4102/jamba.v18i1.2017, 10.1016/j.horiz.2025.100164, 10.1111/risa.70175, 10.1016/j.geosus.2023.11.004, 10.1016/j.jobe.2024.110827, 10.1038/s41598-024-68536-y, 10.1051/sbuild/2024004, 10.1057/s41599-024-02917-6, 10.3390/su16072923 and 10.1177/09562478251360158. Their journals (J. Industrial Ecology, Jàmbá, Risk Analysis, Geography and Sustainability, J. Building Engineering, Sci. Rep., Sustainable Buildings, HSSC, Sustainability, Environment and Urbanization) suggest mostly measurement or policy, but that is unverified.
- The 44 Sci. Adv. citers from before 2023 were not examined (out of the window).
- The abstracts of RSOS 2025 and Mokolo 2024 could not be read. Europe PMC returned HTTP 429 and the proxy asked for no retry.

## Q5. Verdicts on candidates A to D, a table of relevant works, and the exact searches run

### Takeaway
None of A to D has been done as specified.
- **A: not found.**
- **B: partially precedented only as a concept.** Brelsford's "minimal disruption" framing and prclz's clearance-weighted edge cost exist, but no explicit displaced-structures or people objective and no tradeoff front were found.
- **C: not found for streets.** Bettencourt and Marchio 2025 is diagnostic only. The RSOS 2025 water and sanitation scaling-law paper is an adjacent risk and still needs reading.
- **D: not found.**

### Cited Findings

**Verdicts**
- **A, head-to-head of a learned planner vs Steiner reblocking on the same real, automatically prepared blocks: NOT FOUND.** No citer of KDD 2023 is a slum street planner (Q1), and no learned planner compared with Steiner or prclz was found (Q3). — [OpenCitations](https://api.opencitations.net/index/v2/citations/doi:10.1145/3580305.3599901); [FIB list](https://fi.ee.tsinghua.edu.cn/publications/)
- **B, an explicit displacement objective with a tradeoff front: PARTIALLY PRECEDENTED (concept only).**
  - Brelsford et al. frame optimal reblocking as improving access "with minimal disruption and cost". — [OpenAlex](https://api.openalex.org/works/doi:10.1177/2399808317712715)
  - prclz uses a clearance-weighted edge cost (from the team's context).
  - Nature 2025 has no displacement analysis. — [Nature](https://www.nature.com/articles/s41586-025-09465-2)
  - Aras et al. 2024 does not address demolition or displacement. — [SAGE](https://journals.sagepub.com/doi/abs/10.1177/23998083231190974)
  - No paper found counts structures or people inside a road-width buffer as an objective, or reports a Pareto front for a learned or classical informal-settlement planner.
- **C, a large-scale estimate of the cost (length plus affected structures) of universal street access across many real blocks: NOT FOUND for streets.**
  - The Nature 2025 study of 9.8 million blocks is explicitly diagnostic and gives no length or cost estimates. — [Nature](https://www.nature.com/articles/s41586-025-09465-2)
  - The adjacent risk is the RSOS 2025 "Improved scaling laws for infrastructure: planning increased access to water and sanitation networks in LMICs", whose content was not verified. — [RSOS](https://royalsocietypublishing.org/doi/10.1098/rsos.250294)
- **D, width-aware access (roads wide enough for emergency vehicles): NOT FOUND.** The search "emergency vehicle access informal settlement road width optimization fire truck slum" returned only formal-city fire-access codes and street-design guides (NACTO, San Diego County, CivicWell), with no informal-settlement planning papers. — [NACTO](https://nacto.org/wp-content/uploads/Best-Practices-Emergency-Access-in-Healthy-Streets.pdf); [CivicWell](https://civicwell.org/civic-resources/emergency-response-and-narrow-streets/)

**Table of relevant works (2023 to Sept 2026)**

Legend: "Plan" means it proposes new streets or roads; "Meas" means detection or measurement only. For A to D, Y means it covers the candidate, P means partial, and a dash means no.

| Work | Year | Venue | Type | Method | Data scale | Baselines | A | B | C | D |
|---|---|---|---|---|---|---|---|---|---|---|
| Zheng et al., Road Planning for Slums via DRL ([arXiv](https://arxiv.org/abs/2305.13060)) | 2023 | KDD | Plan (slum) | DRL (GNN policy) | 4 block windows, 54 to 117 nodes (team-verified) | Random, Greedy, MST, GA, HS-MC, DRL-MLP, GAN, VAE (team-verified) | – (no Steiner) | – | – | – |
| Zheng et al., Spatial planning of urban communities via DRL ([Nature](https://www.nature.com/articles/s43588-023-00503-5)) | 2023 | Nature Comput. Sci. | Plan (formal communities: land use + roads) | DRL | Formal communities (not verified here) | not verified | – | – | – | – |
| Zhou et al. (FIB), LLM for Participatory Urban Planning ([arXiv](https://arxiv.org/abs/2402.17161)) | 2024 | arXiv | Plan (land use only) | Multi-agent LLM | 2 Beijing regions | Human experts | – | – | – | – |
| MetroGNN ([ACM](https://dl.acm.org/doi/10.1145/3589335.3651536)) | 2024 | WWW companion | Plan (metro) | GNN + RL | not verified | not verified | – | – | – | – |
| Aras, Ouellette, Jain, suburban street retrofits ([SAGE](https://journals.sagepub.com/doi/abs/10.1177/23998083231190974)) | 2023/24 | EPB | Plan (formal suburbs, pedestrian links) | Planar-graph augmentation, block scoring | Suburban Seattle | not stated | – | – | P (classical access-retrofit estimate, formal suburbs, no demolition) | – |
| Mokolo/Yaoundé SHA rehabilitation ([T&F](https://www.tandfonline.com/doi/abs/10.1080/12460125.2024.2345953)) | 2024 | J. Decision Systems | Unclear (cites Optimal reblocking) | unverified | 1 settlement | unverified | ? | ? | – | ? |
| UrbanBlocks 3-D ([OpenAlex](https://api.openalex.org/works/doi:10.1109/access.2025.3646273)) | 2025 | IEEE Access | Plan (zoning) | GA + XAI | 150 runs; 15 planner evaluators | not stated | – | – | – | – |
| Urban planning in the era of LLMs ([Nature](https://www.nature.com/articles/s43588-025-00846-1)) | 2025 | Nature Comput. Sci. | Perspective | – | – | – | – | – | – | – |
| Improved scaling laws for infrastructure ([RSOS](https://royalsocietypublishing.org/doi/10.1098/rsos.250294)) | 2025 | R. Soc. Open Sci. | Plan (water/sanitation) | Scaling laws (content unverified) | LMICs (unverified) | unverified | – | ? | P? (pipes, not streets; must read) | – |
| Bettencourt & Marchio, Infrastructure deficits… SSA ([Nature](https://www.nature.com/articles/s41586-025-09465-2)) | 2025 | Nature | Meas | Block complexity (k) | 9.8 M blocks (team-verified) | – | – | – | – (diagnostic only) | – |
| Yun et al., Urban Traffic Network Layout Optim. w/ Guided Discrete Diffusion ([OpenAlex](https://api.openalex.org/works/doi:10.1145/3773966.3777950)) | 2026 | WSDM | Plan (urban road network design) | Guided discrete diffusion | unverified | unverified | ? (unlikely) | – | – | – |
| Dovey et al., Morphogenesis of informal street networks ([Springer](https://link.springer.com/article/10.1057/s41289-026-00344-4)) | 2026 | Urban Design Int. | Descriptive | Morphogenic mapping | 15 cases | – | – | – | – | – |
| AgentSUMO ([arXiv](https://arxiv.org/abs/2511.06804)) | 2025 | arXiv | Simulation | LLM agents + SUMO | Seoul, Manhattan | – | – | – | – | – |
| LiDAR segmentation of informal settlements ([Nature](https://www.nature.com/articles/s42949-025-00295-9)) | 2025 | npj Urban Sustain. | Meas | DL segmentation | not verified | – | – | – | – | – |
| Building and Road Recognition in Dense Informal Settlements ([arXiv](https://arxiv.org/html/2605.29856)) | 2026 | arXiv | Meas (dataset) | Detection benchmark | not verified | not verified | – | – | – | – |
| Kisumu/Kigali pipeline graph analysis ([ASCE](https://ascelibrary.org/doi/10.1061/JWRMD5.WRENG-6998)) | 2025 | J. Water Res. Plan. Manage. | Meas | Graph and community detection | 2 cities | – | – | – | – | – |
| Tree shortages in informal settlements ([Nature](https://www.nature.com/articles/s44284-025-00284-0)) | 2025 | Nature Cities | Meas | Remote sensing | African cities | – | – | – | – | – |

**Exact search queries run (for auditing the negative findings)**

Web searches:
- "Road Planning for Slums via Deep Reinforcement Learning" follow-up
- reblocking informal settlements reinforcement learning
- slum road planning large language model agent
- Steiner tree street network informal settlement optimization
- urban village road network generation deep learning
- street access planning slum deep learning 2025
- Hongyuan Su Yu Zheng urban planning reinforcement learning 2025 arXiv
- informal settlement upgrading road layout generative AI optimization 2025
- Million Neighborhoods reblocking cost estimate street length universal access
- arXiv slum road network planning graph neural network 2024
- "reblocking" algorithm informal settlements 2024 OR 2025 OR 2026 street access optimization
- emergency vehicle access informal settlement road width optimization fire truck slum
- prclz parcels reblocking OpenStreetMap building footprints Steiner
- urban village chengzhongcun road network renewal reinforcement learning planning
- informal settlement street opening demolition minimize displaced households optimization algorithm
- large language model agents slum upgrading planning informal settlements 2025 arXiv
- "prclz" OR "Open Reblock" informal settlements paper 2024 2025
- "Toward cities without slums" topology reblocking cited new street layout algorithm 2025
- "guided discrete diffusion" road network layout optimization urban traffic 2025 arXiv
- "Urban Traffic Network Layout Optimization with Guided Discrete Diffusion Models"
- "Urban Traffic Network Layout Optimization" discrete diffusion authors abstract
- "Traffic Network Layout Optimization" "Discrete Diffusion" 2025 SIGSPATIAL OR KDD OR "urban" Chen OR Wang OR Li
- Taeyoung Yun Jinkyoo Park discrete diffusion traffic network layout arXiv
- IEEE Access 2025 deep reinforcement learning road network planning "Road Planning for Slums"
- "Improved scaling laws for infrastructure" water sanitation networks abstract
- royal society open science 2025 scaling laws water sanitation networks informal settlements Bettencourt block access
- DOI lookups: "10.1038/s43588-025-00846-1", "10.1145/3773966.3777950", "10.1145/3690624.3709236", "10.1145/3696410.3714516", "10.1145/3695986", "10.1145/3678717.3691254", "10.1016/j.jag.2025.104454", "10.1109/ACCESS.2025.3646273", IEEE Access 2025 "3646273", "10.1108/ECAM-07-2025-1103", "10.3390/app14072822", "10.1016/j.inffus.2024.102606", "10.3390/land13111834", "10.1177/23998083231190974", "10.1111/tgis.70172", "10.1080/12460125.2024.2345953", "10.1098/rsos.250294", "10.1038/s44284-025-00284-0", "10.1080/13574809.2024.2383230", "10.1061/JWRMD5.WRENG-6998", "10.1038/s41467-024-52313-6", "ssrn.5382892"

API calls:
- OpenAlex `works/doi:10.1145/3580305.3599901`: OK (W4378776022, 16 citers)
- OpenAlex `works?filter=cites:W4378776022` (5 variants): HTTP 429
- OpenAlex `works/doi:10.1177/2399808317712715`: OK (W2626929197, 25 citers)
- OpenAlex `works/doi:10.1145/3773966.3777950`: OK
- OpenAlex `works/doi:10.1109/access.2025.3646273`: OK
- Semantic Scholar `paper/arXiv:2305.13060/citations` (with abstract, without abstract), `paper/DOI:10.1145/3580305.3599901/citations` and `paper/ARXIV:2305.13060?fields=citations.*`: all HTTP 429
- OpenCitations v2 `citations/doi:` for 10.1145/3580305.3599901 (13), 10.1177/2399808317712715 (15) and 10.1126/sciadv.aar4644 (64): OK
- Crossref batched `filter=doi:`: URL too long, then 429
- arXiv `/search` and `export.arxiv.org/api/query`: disallowed by robots.txt
- Europe PMC search for the RSOS DOI: 429
- The sandbox shell could not reach OpenAlex, Semantic Scholar, Crossref, doi.org, arXiv, OpenCitations, DBLP, Semantic Scholar web, scholar.archive.org or the GitHub API (egress policy 403)

Pages fetched:
- FIB lab publications page
- Yu Zheng homepage
- MIT LCAU Drawing Participation
- arXiv abstracts 2511.06804, 2507.00100, 2501.16656, 2511.00500, 2604.00670 and 2402.17161 (the non-slum ones are noted in the sections above)

### Inferences
- The team's four contributions look novel as of 30 Sept 2026 within the reachable literature. A and D are the cleanest claims. B should be framed as "the first explicit, counted displacement objective and tradeoff front", acknowledging that Brelsford's optimal reblocking already aims for "minimal disruption" and that prclz penalises low-clearance edges. C should be framed as "the first street-access cost estimate at scale", acknowledging Bettencourt and Marchio 2025 as the diagnostic predecessor and checking RSOS 2025 for overlap on the pipe network.
- The comparison most likely to be demanded by reviewers is Steiner vs DRL on the KDD 2023 blocks themselves, since that directly patches the missing baseline in the original paper.

### Gaps
- Before claiming novelty, read three items in full:
  - the RSOS 2025 scaling-laws paper (C risk)
  - the WSDM 2026 diffusion paper (A risk, baselines and datasets)
  - the Mokolo/Yaoundé JDS 2024 paper (possible B or D risk)
- Rerun the OpenAlex `cites:W4378776022` and Semantic Scholar citation queries from an unthrottled machine to identify the 3 missing citers.
- Google Scholar "cited by" for KDD 2023, EPB 2019 and Sci. Adv. 2018 could not be checked. It often includes theses, which could hold unpublished Steiner-vs-RL comparisons.
