# Prior art on displacement-aware, demolition-aware and width-aware road/street network design (for informal-settlement street access planning)

Scope note: research run 30 Sep 2026 with web search plus direct inspection of the prclz source code. Several primary pages were blocked (robots.txt or HTTP 429 rate limits); these are listed under Gaps. Web search is not a substitute for a systematic Scopus/Web of Science/CNKI search, so every "not found" below means "not found with the queries listed", not "does not exist".

## Q1. Transportation engineering: highway/road alignment optimisation with right-of-way, relocation or demolition costs

### Takeaway
Highway alignment optimisation (HAO), mainly the Jha, Schonfeld, Jong, Kim and Kang line of work at the University of Maryland from about 2000 to 2012, already does the core geometric step the team needs. It buffers an alignment by its right-of-way width, intersects the buffer with digitised parcels and structures, and charges land-taken plus structure/damage cost. But it (a) gives a monetised cost, not a count of structures or people; (b) optimises one alignment between fixed endpoints, or a few alternatives, not a network that must give every plot access; and (c) was built and tested in suburban/rural US settings, not dense informal settlements.

### Cited Findings
- Jha & Schonfeld (2000), TRR 1719, abstract: "Several costs of alignments, such as right-of-way, earthwork, and environment costs, are sensitive to geography. A geographic information system (GIS) may be exploited to compute such costs … Provided is a comprehensive formulation for right-of-way cost computation. A GIS-based algorithm is developed to compute the right-of-way cost, which is integrated with an HDOM based on genetic algorithms." It is a single alignment between two points. — [Jha & Schonfeld 2000, TRR 1719, "GIS-Based Analysis of Right-of-Way Cost for Highway Optimization"](https://journals.sagepub.com/doi/10.3141/1719-32)
- A companion paper in the same TRR volume integrates the GA with GIS for alignments. — [Jha & Schonfeld 2000, TRR 1719-31](https://journals.sagepub.com/doi/10.3141/1719-31)
- Maryland SHA Brookeville Bypass report (Schonfeld, Kang, Jha, 2005): "The right-of-way cost is calculated from the cost of the land area taken by the alignment and damage to the properties, based upon a digitized map." Land values came from MD Property View (0 to 14 $/sq ft). Structure values of $36,100 to $1,162,200 enter as separate items. About 650 geographic entities were digitised. Environmentally sensitive areas get penalty costs. The alignment uses a 40 ft width (11 ft lanes, 9 ft shoulders). It is a single alignment between fixed endpoints. — [Schonfeld, Kang & Jha 2005, MD SHA report MD-05-SP408B4A](https://www.roads.maryland.gov/OPR_Research/MD-05-SP408B4A-3D-Highway-Alignment-for-Brookeville-Bypass.pdf)
- Kang, Jha & Schonfeld (2012), TR Part C, "Applicability of highway alignment optimization models": an "intelligent optimization tool that assists planners and designers in finding preferable highway alignments, connecting specified endpoints or zones". Right-of-way cost is a distinct component of the total cost, and about 10,000 alternative alignments were evaluated per test case. — [Kang, Jha & Schonfeld 2012, TR-C](https://www.sciencedirect.com/science/article/abs/pii/S0968090X11001422)
- Kang, Yang, Schonfeld & Jha (2010), TRR 2197, "Bilevel Highway Route Optimization": the model "finds highway alternatives that best improve the existing roadway system while optimizing the alternatives' alignments". "Various highway agency and user-related costs (such as earthwork, right-of-way, and travel time costs) are included in the model's objective function". This adds network effects through traffic assignment, but still optimises a new highway added to an existing network, not a whole access network. — [Kang et al. 2010, TRR 2197](https://journals.sagepub.com/doi/10.3141/2197-13)
- Jha & Schonfeld (2004), "A highway alignment optimization model using geographic information systems", TR Part A. Existence is confirmed; the abstract could not be fetched (HTTP 429). — [ScienceDirect listing](https://www.sciencedirect.com/science/article/abs/pii/S0965856404000345)
- Jiang, Ma, Broyd, Chen, Luo & Du (2022), Automation in Construction 144: "Building demolition caused by urban road widening projects … should be planned at the design stage. Based on as-is BIM, this paper proposes a method to estimate the building demolition caused by urban road widening." It uses clash detection between building models and the widened road model. It estimates demolition quantity and cost for a given widening; it does not optimise alignment. — [Jiang et al. 2022](https://www.sciencedirect.com/science/article/pii/S092658052200471X)
- A 2025 systematic review of road route alignment optimisation (Agrawal et al., Artificial Intelligence Review 58(12)) lists traffic, economic, engineering, environmental and social criteria. It mainly addresses single-alignment corridor selection and does not specifically discuss informal settlements or resettlement impacts. — [Agrawal et al. 2025](https://link.springer.com/article/10.1007/s10462-025-11396-3)

### Inferences
- The operation "buffer by road width, intersect with building footprints, aggregate" is established prior art in HAO. The team should present B's buffer-intersection as borrowed from HAO right-of-way costing, not as a new technique.
- HAO differs from the team's problem in three ways the team can defensibly state: (1) the objective unit is money, not a count of structures or residents; (2) the decision variable is one alignment (or a few candidate highways), not a Steiner-like network that must give every plot access; (3) the setting is low-density US land with cadastral parcels, not dense informal settlements without cadastre.
- Jiang et al. (2022) is a useful citation for "demolition counting via footprint/road clash" in dense (Chinese) urban fabric. It is estimation only, not planning.

### Gaps
- The full text of Jha & Schonfeld (2000, 2004) could not be read, so I could not confirm whether a partial hit on a structure is modelled as a full taking. The Brookeville report does not state it explicitly.
- Jong & Schonfeld (2003, TR Part B, 3D alignment GA) was not retrieved. Its content (location-dependent right-of-way costs) is inferred only from how later papers cite it.
- The Springer chapter "Introduction" (doi 10.1007/978-3-031-80561-5_1, apparently a 2025 HAO book) could not be read (HTTP 429).
- Wang et al. (2017), "Multiobjective Environmentally Sustainable Road Network Design Using Pareto Optimization" (CACAIE, [link](https://onlinelibrary.wiley.com/doi/abs/10.1111/mice.12305)), surfaced in search but was not read. It is a network-level Pareto road design paper, but I did not verify whether it includes any land-take or displacement objective.

## Q2. Urban renewal and upgrading: methods that minimise demolition or relocation when opening roads in dense settlements, and count-based metrics

### Takeaway
In practice, counting affected structures and people is standard. World Bank/KISIP resettlement action plans count project-affected persons (PAPs) and structures from a 100% census. Practitioners also trade road width against displacement by hand: Maili Nne used a 4 m minimum where access roads were encroached; the Mukuru Special Planning Area (SPA) proposed narrower roads; Imizamo Yethu cut six planned roads to three when residents refused relocation. In the computational slum-road literature (Zheng et al. 2023; Brelsford et al.; prclz), roads are routed along parcel/polygon boundaries with length-based cost. None counts structures or people inside a road of physical width. No optimisation or GIS method was found, for urban villages, favelas, Indian slums, KISIP or Cape Town, that minimises the number of households relocated when laying out a street-access network.

### Cited Findings
**Computational slum-road planning (the team's baselines)**
- Zheng, Su et al., "Road Planning for Slums via Deep Reinforcement Learning" (KDD 2023). The three objectives are "Connecting all polygons in P to the road system", "Minimizing the travel distance between any pair of polygons" and "Minimizing the overall construction cost", where construction cost is the length of the path. The constraint is that "new roads are not allowed to pass through the middle of places". The paper does not model road width, demolition or population displacement. — [Zheng et al. 2023 PDF](https://fi.ee.tsinghua.edu.cn/public/publications/62acfbbc-6439-11ee-84fe-0242ac120002.pdf); [DOI 10.1145/3580305.3599901](https://doi.org/10.1145/3580305.3599901); [code](https://github.com/tsinghua-fib-lab/road-planning-for-slums)
- Brelsford & Bettencourt, SFI Working Paper 15-10-037 (2015), the working-paper version of "Optimal reblocking as a practical tool for neighborhood development". It minimises "the total length of new accesses, subject to the constraint that the block is made universally accessible". The goal is an access network that "makes each structure in the settlement accessible to services with minimal disruption and cost". The algorithm builds "the shortest path along existing parcel boundaries that connects at least one Sk–level parcel to existing roads". Width appears only as context: existing paths as narrow as 30 cm in Mumbai are "too narrow for construction of water pipes, sanitation services, or access by emergency services like police, health or fire protection." — [Brelsford & Bettencourt 2015, SFI WP](https://sfi-edu.s3.amazonaws.com/sfi-edu/production/uploads/sfi-com/dev/uploads/filer/c9/44/c944428d-1e69-4a2d-8921-f48869aca312/15-10-037.pdf). The final version appeared in Environment and Planning B ([OSTI record](https://www.osti.gov/pages/biblio/1394373-optimal-reblocking-practical-tool-neighborhood-development); not readable, robots.txt blocked).
- Open Reblock (Santa Fe Institute / University of California) describes its tool as one that "uses an algorithm to suggest reblocking solutions that provide access to all structures within the block in a minimally disruptive way". The site gives no width or relocation modelling. — [openreblock.org](https://openreblock.org/)
- prclz source code (Mansueto Institute, last commit 42f5bc4, 9 Aug 2021), inspected directly:
  - `set_edge_width` docstring: "For each Edge, sets a 'width' attribute, which is the minimum distance from that Edge to a set of Polygons … Functionally, this captures the possible width of the road segment built along the edge." The code is `e['width'] = min(distances)`.
  - With `simplify`, width is set to the minimum over a continuous path, "more reflective of real life where road width is constant between intersections".
  - Default cost function: `(e['eucl_dist']/e['width']) * (not e['edge_type']=='highway')`, so existing roads cost 0.
  - The CLI flag `--use_width` ("use width for reblocking estimate") defaults to False.
  - The Steiner approximation is an MST over the shortest-path metric closure of terminals (`H.spanning_tree(weights='weight')`).
  - For output polygons, each chosen edge is offset by its own clearance: `path.parallel_offset(w, 'left'/'right')`.
  - Source: [prclz repository](https://github.com/mansueto-institute/prclz), file `prclz/reblock/_reblock_graph.py` (lines ~1069–1135 and ~845–860) and `prclz/cli.py` line 95.

**Practice: counts of affected structures/people and manual width-versus-displacement trade-offs**
- KISIP Abbreviated Resettlement Action Plan (ARAP), Maili Nne, Uasin Gishu (disclosure copy dated May 2019; census May 2018; cut-off date "10th May, 2018"):
  - 54 PAPs in total: 47 structure-losing PAPs (29 male, 18 female, 1 institution) and 6 tenant PAPs.
  - 27 structures: 19 main houses, 6 fixed business sheds, 1 store, 1 bathroom.
  - Road standards: "9 to 12m for the main settlement access road" and "minimum road width of 4m where the access roads are encroached".
  - "Adoptive planning" "aligned the plan to the existing local demarcation of plot boundaries, structures alignment and main access and internal access roads alignment".
  - Identification was by "100% field assessment".
  - Source: [World Bank ARAP Maili Nne](https://documents1.worldbank.org/curated/en/301271621229165469/pdf/Abbreviated-Resettlement-Action-Plan-for-Maili-Nne-Informal-Settlement-in-Uasin-Gishu-County.pdf)
  - Correction to the brief: the document is the May 2019 disclosure ARAP based on a May 2018 census, not "a 2018 resettlement plan". It sets 9–12 m for the main access road and 4 m minimum where access roads are encroached. It does not say that 9–12 m roads were uniformly cut to 4 m.
- Other KISIP RAPs follow the same PAP/structure-count template, for example Kisumu Ndogo (Mombasa), Swahili (Kisumu), Kihatha (Nyeri) and an updated Kilifi RAP. — [Kisumu Ndogo RAP](https://documents1.worldbank.org/curated/en/132301568291014307/pdf/Resettlement-Action-Plan-for-Kisumu-Ndogo-Informal-Settlement-Mombasa-County.pdf); [Swahili ARAP](https://documents1.worldbank.org/curated/en/515431568287832287/pdf/Abbreviated-Resettlement-Action-Plan-for-Swahili-Informal-Settlement-Kisumu-County.pdf); [Kihatha ARAP](https://www.housingandurban.go.ke/wp-content/uploads/2019/05/Kihatha-Informal-Settlement-Nyeri-RAP-Final.pdf) (these were listed in search, not read in full)
- Mukuru SPA, Nairobi (IIED): the plan limits "the amount of land covered by roads (proposing new, narrower roads and introducing some streets solely for non-motorised transport)". — [IIED, "Planning for reality in one of Nairobi's largest 'slums'"](https://www.iied.org/planning-for-reality-one-nairobis-largest-slums); see also [Horn 2021, Environment & Urbanization](https://journals.sagepub.com/doi/full/10.1177/09562478211011088)
- City of Cape Town, Proactive Re-Blocking of Informal Settlements policy (Policy 13282, approved 30 Oct 2013):
  - Definition: "a community-led process of reconfiguring the current layout of informal settlements by grouping shacks into clusters".
  - Objectives include "Emergency and services vehicular access and egress roads" (s.2.1.3) and to "Reduce the risk of fires developing and spreading quickly over large areas" (s.2.2.1).
  - It sets no numerical lane widths or structure spacings. It mentions "de-densification" (s.7.10.1) without limits.
  - Source: [CoCT policy PDF](https://resource.capetown.gov.za/documentcentre/Documents/Bylaws%20and%20policies/Proactive%20Re-Blocking%20of%20Informal%20Settlements%20-%20(Policy%20number%2013282)%20approved%20on%2030%20October%202013.pdf)
- Sintu & Pharoah (2026), Jàmbá 18(1): Cape Town reblocking interventions "involved demolishing and rebuilding structures using fire-resistant materials". Mshini Wam (2012) reconfigured "clusters of between 8 and 10 shacks", and Sondela allocated "18 m2 for each household". Settlements later "re-densify" because "allocated housing spaces were too small". — [Sintu & Pharoah 2026](https://jamba.org.za/index.php/jamba/article/view/2017/3838)
- Imizamo Yethu after the 2017 fire:
  - The City planned "several large-scale re-blocked areas which will be surrounded by fire-breaks, pedestrian walkways, and peripheral water, sanitation and electricity services" ([GroundUp, 17 Mar 2017](https://groundup.org.za/article/mixed-reaction-citys-plans-imizamo-yethu/)).
  - By Nov 2020 the original plan of six roads had been reduced to three "due to residents refusing temporary relocation"; 95–100 residents had been slated for temporary relocation ([Daily Maverick, 5 Nov 2020](https://www.dailymaverick.co.za/article/2020-11-05-upgrade-for-hout-bays-imizamo-yethu-after-2017-blaze-almost-complete/)).
  - Violence accompanied the City's reblocking attempt in July 2017 ([Daily Maverick/GroundUp, 21 Jul 2017](https://www.dailymaverick.co.za/article/2017-07-21-groundup-violence-erupts-in-hout-bay-as-city-attempts-to-reblock/)).
- Brazil, favela upgrading technical parameters (Pequeno, Furlani & Loureiro, FUPAM/LABHAB/FAUUSP, Dec 1999):
  - Hierarchy: "circulação principal (9 a 11m), circulação secundária (5 a 6m), circulação de pedestre (3m), calçadas (1m)" (p.27). In English: primary circulation 9–11 m, secondary 5–6 m, pedestrian 3 m, sidewalks 1 m.
  - Removals are described as "Remanejamento de moradias visando desobstrução de vias e a implantação de rede de esgoto e drenagem" (p.25), i.e. relocating dwellings to clear roads and install sewer and drainage.
  - No explicit rule for minimising removals. In the Fortaleza case, 352 of 835 families were relocated, mainly because of slope risk.
  - Source: [LABHAB Parâmetros Técnicos](https://www.labhab.fau.usp.br/wp-content/uploads/2018/01/paramtecnicos_urbafavelas.pdf)

### Inferences
- Counts of affected structures and PAPs are already used as planning metrics in informal-settlement road opening (KISIP RAPs). The team cannot claim to invent the metric. What it can claim is that it makes the metric an optimisation objective at network scale, evaluated automatically for every candidate layout, instead of a census run after the layout is fixed.
- Practice shows the width-versus-displacement trade-off is real and decided by hand, case by case: Maili Nne's 4 m minimum where encroached, Mukuru's narrower roads, Imizamo Yethu's six roads cut to three. This is strong motivation for a Pareto front.
- The computational baselines avoid demolition by construction: roads sit on parcel or polygon boundaries with zero width. So when a physical road of width w runs along a boundary where buildings are closer than w, the displacement those baselines would really cause is invisible to them. prclz's clearance-weighted cost is the closest proxy. It is a soft penalty on narrow corridors (cost grows as 1/clearance) and does not count structures, people or a width threshold, and it is off by default.
- Cape Town reblocking relocates within the site (shacks dismantled and rebuilt in clusters) rather than evicting. A displacement objective should therefore separate "structures affected (must be moved or rebuilt)" from "households relocated off-site". The brief's phrase "repositions shacks rather than demolishing them" should be softened: Sintu & Pharoah report demolition and rebuilding in place.

### Gaps
- Mukuru SPA quantitative road-width and displacement figures (Corburn et al. 2022 report, [PDF](https://jasoncorburn.squarespace.com/s/Corburn-et-al-2022-Mukuru-SPA_Report_23_03_2022.pdf)) could not be read (HTTP 429). I believe the SPA compared road-reserve scenarios by structures affected, but this is unverified.
- China urban villages: English and Chinese searches (see search log) found no algorithm minimising demolition when opening roads in urban villages. CNKI was not accessible, so Chinese-language planning theses may exist.
- India (Slum Rehabilitation Authority, in-situ upgrading): no optimisation or GIS method minimising households displaced by road opening was found. The results were land-suitability (AHP/GIS) and AutoCAD/GIS rehabilitation planning papers (e.g. [Pune AHP/GIS](https://link.springer.com/article/10.1007/s12524-023-01731-y); [Visakhapatnam](https://www.walshmedicalmedia.com/open-access/slum-rehabilitation-planning-and-analysis-using-autocad-and-gis-ingreater-visakhapatnam-municipal-corporation-andhra-pradesh-2469-4134-1000220.pdf)). These were not read in full.
- Brelsford et al. (2018, Science Advances, "Toward cities without slums") and the final Environment and Planning B paper were not read directly.

## Q3. Network design with node or penalty costs (node-weighted, prize-collecting and multi-objective Steiner/network design with obstacle or building penalties)

### Takeaway
Node-weighted and prize-collecting Steiner tree (PCST) formulations, and multi-objective network design, are mature in theory. The only informal-settlement applications found are (i) the edge-weighted Steiner/MST reblocking of Brelsford et al. and prclz, with prclz's optional length/clearance weight, and (ii) water-main routing in informal settlements with a minimum-distance-to-building filter (Mosbach et al. 2022). No work was found that uses node weights or penalties equal to structures or population displaced, for informal-settlement street access.

### Cited Findings
- Node-weighted PCST is a studied problem with applications, e.g. a University of Waterloo thesis, "Node-Weighted Prize Collecting Steiner Tree and Applications". — [UWSpace](https://uwspace.uwaterloo.ca/items/e9478ff8-dea3-4c84-9f90-f4435699f077)
- Approximation algorithms for (budgeted) node-weighted Steiner problems. — [Liaghat et al., arXiv 1304.7530](https://arxiv.org/abs/1304.7530)
- PCST: a 1.79-approximation (2024). — [arXiv 2405.03792](https://arxiv.org/html/2405.03792v1)
- An exact algorithmic framework for PCST. — [TU Wien, MPB PCSTP](https://ac.tuwien.ac.at/files/pub/MPB_PCSTP.pdf)
- Early link between Steiner minimal trees and urban service networks (Socio-Economic Planning Sciences, 1982). — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/0038012182900179)
- prclz reblocking = terminal Steiner approximation via MST on the shortest-path metric closure, with edge weight `eucl_dist/width` (clearance) and zero weight on existing roads (Q2). — [prclz](https://github.com/mansueto-institute/prclz)
- Mosbach, Krämer, Fiedler, Sonnenburg & Urban (2022), Water 14(18):2805, "Combined Districting and Main Line Routing … in Informal Settlements":
  - It builds Voronoi regions from "two-dimensional building geometry".
  - "Routes that do not meet a predefined minimum distance to a building and/or barrier are discarded".
  - Minimum widths "of the protective and working strips result from the respective regulations", with "informal settlements areas, often more pragmatic solutions with significantly smaller minimum widths".
  - It does not address demolition.
  - Source: [Mosbach et al. 2022](https://www.mdpi.com/2073-4441/14/18/2805)
- Multi-objective road network design with Pareto optimisation exists in CACAIE (Wang et al. 2017, environmental objectives), but the paper was not read. — [Wang et al. 2017](https://onlinelibrary.wiley.com/doi/abs/10.1111/mice.12305)

### Inferences
- Objective B can be framed as one of: a Steiner/PCST instance with node weights (building nodes carrying population) for every building touched by an edge's w-buffer; an edge weight equal to the structures/people intersected by the edge's w-buffer; or a constraint-epsilon multi-objective Steiner problem. All three are standard formulations, so the novelty is the application and the displacement weight definition, not the combinatorial model.
- Mosbach et al. (2022) is the nearest precedent for a hard width/clearance constraint on network routing inside informal settlements, for pipes not roads. It should be cited for D.

### Gaps
- There is no confirmed search of the VLSI "obstacle-avoiding rectilinear Steiner tree" literature (soft/hard obstacles), which is a formal analog of building-avoiding street trees. The team may want to cite it as a formal analog.
- The Zenodo record "Mixed Integer Linear Programming for Optimal Road Network Design" ([zenodo 19185130](https://zenodo.org/records/19185130)) surfaced but could not be read (HTTP 429). Its relevance is unknown.

## Q4. Emergency and fire vehicle access in informal settlements: standards, measurements, fires, and planning to a width standard

### Takeaway
There are authoritative clear-width standards:
- Cape Town fire lanes: at least 4 m wide and 4 m clear height; required where premises are set back more than 45 m from a public road.
- IFC 2018 and NFPA 1-derived codes: at least 20 ft (6.1 m) unobstructed width, 13 ft 6 in (4.1 m) vertical clearance, access within 150 ft (about 45 m).
- Bangladesh Fire Service practice: 3.7 m minimum for pumping appliances.
- UNHCR camp standard: a 30 m firebreak every 300 m and at least 2 m between structures.

Studies measure emergency-vehicle inaccessibility: in Old Dhaka about 65% of streets are too narrow, and the Imizamo Yethu fire analysis cites narrow access. Cape Town's reblocking policy names emergency-vehicle access as an objective. But no computational work was found that plans an informal-settlement street network to meet a width standard or maximises emergency-vehicle reach.

### Cited Findings
- City of Cape Town Community Fire Safety By-law, s.12 "Access for Emergency Vehicles":
  - s.12(1)(d): "Fire lanes must be at least four metres in width" and "the area from ground level to a clearance height of four metres above the fire lane must remain unobstructed".
  - s.12(1)(c): fire lanes are required for "all premises which are set back more than 45 metres from a public road or exceed nine metres in height and are set back over 15 metres from a public road".
  - s.12(1)(e): "A cul-de-sac that is more than 90 metres in length, must be provided with a minimum turning circle".
  - s.12(1)(a): access roads must support "the mass of the heaviest emergency vehicle".
  - Source: [SAFLII, CoCT Community Fire Safety By-law as amended](https://www.saflii.org/za/legis/bylaws/coctcfsbaa504/); [CoCT PDF (2002 gazette)](https://resource.capetown.gov.za/documentcentre/Documents/Bylaws%20and%20policies/Community%20Fire%20Safety%20By-law.pdf)
- International Fire Code 2018:
  - s.503.2.1: "Fire apparatus access roads shall have an unobstructed width of not less than 20 feet, exclusive of shoulders … and an unobstructed vertical clearance of not less than 13 feet 6 inches."
  - s.503.1.1: the road "shall extend to within 150 feet of all portions of the facility".
  - Appendix D103.4: turnarounds for dead ends over 150 ft (120 ft hammerhead, 60 ft "Y", 96 ft diameter cul-de-sac).
  - Source: [City of Mobile IFC 2018 summary](https://www.cityofmobile.gov/fire/docs/access-road-requirements-new.pdf)
- The Massachusetts Comprehensive Fire Safety Code (527 CMR 1.00, which adopts NFPA 1) requires "unobstructed width of not less than 20 feet", vertical clearance "not less than 13 feet 6 inches", 25 ft inside and 45 ft outside turning radius. — [Code Red Consultants](https://coderedconsultants.com/insights/fire-department-access-part-1-roadway-dimensions/). The NFPA blog on "Fire Apparatus Access Roads" could not be fetched: [NFPA blog](https://www.nfpa.org/news-blogs-and-articles/blogs/2021/01/08/fire-apparatus-access-roads).
- India, NBC 2016 Part 4, Cl. 4.7 (secondary source, paraphrased, not verified against the code text):
  - Access road "6.0 m minimum width", with "5.0 m for low-rise residential".
  - Headroom "4.5 m minimum".
  - Turning radius "9.0 m minimum" inside and "13.5 m" outside.
  - "25-tonne" axle load.
  - Source: [Infralens summary](https://infralens.in/knowledge/nbc-2016-fire-engine-access). Other secondary sources commonly quote 5 m headroom; this conflicts and is unverified.
- UNHCR camp site planning: "30 m of a firebreak every 300 m", and a "Minimum of 2 m between structures – ideally 2 times the height of the structure". — [UNHCR Emergency Handbook, Site planning for camps](https://emergency.unhcr.org/emergency-assistance/shelter-camp-and-settlement/camps/site-planning-camps)
- Islam, Hossain, Chowdhury & Halim (2017), "Accessibility of emergency rescue vehicle in the road network of Old Dhaka", International Interdisciplinary Journal of Scientific Research 3(1):
  - Bangladesh Fire Service and Civil Defence (BFSCD) primary appliances are "near about 12 meter long and 2.5 meter in width", requiring 3.7 m minimum access width.
  - Roads with average width under 10 ft cannot take them, and about 65% of streets in the study area are inadequate.
  - Method: ArcGIS network analysis from four fire stations.
  - Source: [Academia.edu](https://www.academia.edu/95547387/Accessibility_of_emergency_rescue_vehicle_in_the_road_network_of_Old_Dhaka_Bangladesh). This is a low-tier journal; use it as supporting, not authoritative, evidence.
- Kahanji, Walls & Cicione (2019), IJDRR 39:101146, Imizamo Yethu fire of 11 March 2017:
  - 2,194 dwellings destroyed, more than 9,700 people displaced, 4 deaths, about 0.57 km².
  - Over 170 firefighters, more than 13.5 h.
  - Firefighting was hampered by "inaccessible or narrow driveways" and "absence of sufficient water supply".
  - Source: [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S2212420918307623). Early media reported "at least 650 structures" on the day ([EWN](https://ewn.co.za/2017/03/11/at-least-650-structures-destroyed-in-imizamo-yethu-fire)); use the peer-reviewed 2,194.
- IFRC/Prepare Center, Cape Town policy review (Aug 2016): "Pathways between homes are narrow and often blocked, and responders are often unable to access homes in time". There is "difficulty of access for the large fire trucks preferred by the Fire Service … due to narrow roads, lack of roads, and deep sandy or wet terrain". Reblocking means "reallocation of residences to clear space for emergency vehicle and other access". — [Fire Sensors for Safer Urban Communities: Cape Town Policy Review](https://preparecenter.org/wp-content/sites/default/files/fire_disaster_risk_in_informal_settlements_cape_town_policy_review_august2016.pdf)
- Imizamo Yethu residents, March 2026: "the fire trucks could not get in. There were firefighters arriving on foot", and "roads are blocked or not wide enough for the trucks". The ward councillor cited a new ring road at the top of the settlement. — [IOL Cape Argus, 13 Mar 2026](https://iol.co.za/capeargus/news/2026-03-13-imizamo-yethu-residents-raise-alarm-over-emergency-access-for-fire-services/)
- Cape Town reblocking policy objective: "Emergency and services vehicular access and egress roads" (s.2.1.3). Reblocking aims to "improve access for emergency personnel and vehicles and provide pathways for evacuations". — [CoCT policy 13282](https://resource.capetown.gov.za/documentcentre/Documents/Bylaws%20and%20policies/Proactive%20Re-Blocking%20of%20Informal%20Settlements%20-%20(Policy%20number%2013282)%20approved%20on%2030%20October%202013.pdf); [Sintu & Pharoah 2026](https://jamba.org.za/index.php/jamba/article/view/2017/3838)
- Planning to a width standard in practice:
  - Maili Nne ARAP sets "minimum road width of 4m where the access roads are encroached" ([World Bank ARAP](https://documents1.worldbank.org/curated/en/301271621229165469/pdf/Abbreviated-Resettlement-Action-Plan-for-Maili-Nne-Informal-Settlement-in-Uasin-Gishu-County.pdf)).
  - Favela parameters give secondary circulation 5–6 m and pedestrian 3 m ([LABHAB](https://www.labhab.fau.usp.br/wp-content/uploads/2018/01/paramtecnicos_urbafavelas.pdf)).

### Inferences
- A defensible default for D in the South African context is 4 m clear width and 4 m clear height (CoCT by-law s.12). Sensitivity runs could use 3.7 m (the minimum for Bangladesh fire pumping appliances) and 6.1 m (IFC/NFPA-derived).
- Both the CoCT by-law (45 m set-back) and the IFC (150 ft ≈ 45.7 m) give about 45 m as a defensible "reach" threshold. D could therefore be measured as the share of structures (or residents) within 45 m hose-lay or path distance of a road segment with clear width ≥ w_min connected to the external network. Turning-circle rules (CoCT: cul-de-sac over 90 m) could be a secondary check.
- The problem is well documented empirically (Imizamo Yethu, Old Dhaka, the Cape Town policy review) and in policy (the CoCT reblocking objective). A planning algorithm that enforces the width is what appears missing.

### Gaps
- NFPA 1 and NFPA 1141 primary text was not accessed. NFPA 1141's current status (believed to have been consolidated into NFPA 1140 in 2022) is unverified; cite IFC 503.2.1 or NFPA 1 via an adopting code rather than NFPA 1141.
- NBC India 2016 fire-tender access clauses were not verified from the code text; secondary sources conflict on headroom (4.5 m vs 5 m).
- South African national standards (SANS 10400-T fire protection; SANS 10090 community protection against fire) and the CSIR "Red Book" (Guidelines for Human Settlement Planning and Design) road-reserve minimums were not searched. These would strengthen the South African width standard.
- No peer-reviewed study was found that measures fire-truck access across many informal settlements using mapped road widths (e.g. from OpenStreetMap or imagery). The Old Dhaka study is the closest, and it covers an old city core, not a slum specifically.

## Q5. Verdict on novelty for (B) displacement objective and (D) width-aware access, recommended wording and must-cite works

### Takeaway
**B (explicit displacement objective with a Pareto front against access and length): partially done.**
- Already done: the buffer-intersection costing (HAO right-of-way cost: Jha & Schonfeld 2000; Schonfeld, Kang & Jha 2005; Kang et al. 2012).
- Already done: counting affected structures and PAPs (KISIP RAPs such as Maili Nne; practice).
- Already done: manual width-versus-displacement trade-offs (Maili Nne, Mukuru SPA, Imizamo Yethu).
- Not found: a network-level, universal-access street planner for informal settlements that optimises a count of structures or residents inside each road's width-w buffer and reports the Pareto front against access and road length.

**D (width-aware access for emergency vehicles): partially done.**
- Already done: standards (CoCT by-law, IFC/NFPA, UNHCR).
- Already done: accessibility measurement (Old Dhaka) and failure documentation (Imizamo Yethu).
- Already done: a soft clearance weighting in prclz (length/clearance, off by default).
- Already done: a hard minimum-distance-to-buildings filter for water mains in informal settlements (Mosbach et al. 2022).
- Not found: an informal-settlement street-network optimiser that enforces a minimum clear width for emergency vehicles, or optimises emergency-vehicle reach, and reports what that width costs in displacement.

The strongest defensible novelty is the joint treatment: making physical road width the variable that links access (D) to displacement (B).

### Cited Findings
- Baselines are topological and length-costed: Zheng et al. 2023 (cost = path length; roads may not pass "through the middle of places") [PDF](https://fi.ee.tsinghua.edu.cn/public/publications/62acfbbc-6439-11ee-84fe-0242ac120002.pdf). Brelsford & Bettencourt 2015 ("minimizing the total length of new accesses") [SFI WP](https://sfi-edu.s3.amazonaws.com/sfi-edu/production/uploads/sfi-com/dev/uploads/filer/c9/44/c944428d-1e69-4a2d-8921-f48869aca312/15-10-037.pdf). prclz (optional `eucl_dist/width` with width = minimum distance to building polygons; `--use_width` default False) [repo](https://github.com/mansueto-institute/prclz).
- Width-buffer right-of-way costing in HAO: [Jha & Schonfeld 2000](https://journals.sagepub.com/doi/10.3141/1719-32); [Schonfeld, Kang & Jha 2005](https://www.roads.maryland.gov/OPR_Research/MD-05-SP408B4A-3D-Highway-Alignment-for-Brookeville-Bypass.pdf); [Kang, Jha & Schonfeld 2012](https://www.sciencedirect.com/science/article/abs/pii/S0968090X11001422); [Kang et al. 2010 bilevel](https://journals.sagepub.com/doi/10.3141/2197-13).
- Footprint/road-clash demolition estimation: [Jiang et al. 2022](https://www.sciencedirect.com/science/article/pii/S092658052200471X).
- Count-based affected-structure metrics in informal-settlement road opening: [KISIP Maili Nne ARAP](https://documents1.worldbank.org/curated/en/301271621229165469/pdf/Abbreviated-Resettlement-Action-Plan-for-Maili-Nne-Informal-Settlement-in-Uasin-Gishu-County.pdf) (54 PAPs, 27 structures; 4 m minimum where encroached).
- Practice trade-offs: [IIED on Mukuru SPA](https://www.iied.org/planning-for-reality-one-nairobis-largest-slums) (narrower roads); [Daily Maverick 2020](https://www.dailymaverick.co.za/article/2020-11-05-upgrade-for-hout-bays-imizamo-yethu-after-2017-blaze-almost-complete/) (six roads reduced to three when residents refused relocation).
- Width standards: [CoCT fire by-law s.12](https://www.saflii.org/za/legis/bylaws/coctcfsbaa504/) (4 m); [IFC 503.2.1](https://www.cityofmobile.gov/fire/docs/access-road-requirements-new.pdf) (20 ft); [UNHCR](https://emergency.unhcr.org/emergency-assistance/shelter-camp-and-settlement/camps/site-planning-camps).
- Evidence of access failure: [Kahanji et al. 2019](https://www.sciencedirect.com/science/article/abs/pii/S2212420918307623); [Islam et al. 2017](https://www.academia.edu/95547387/Accessibility_of_emergency_rescue_vehicle_in_the_road_network_of_Old_Dhaka_Bangladesh); [IFRC/Prepare Center 2016](https://preparecenter.org/wp-content/sites/default/files/fire_disaster_risk_in_informal_settlements_cape_town_policy_review_august2016.pdf).
- Width-constrained routing in informal settlements (pipes): [Mosbach et al. 2022](https://www.mdpi.com/2073-4441/14/18/2805).

### Inferences
**Recommended novelty wording (B):**
"Existing street-access planners for informal settlements (Brelsford et al.; prclz; Zheng et al. 2023) route zero-width roads along parcel boundaries and minimise length. Highway alignment optimisation costs the right-of-way inside a road's width buffer, but for single alignments and in monetary terms (Jha & Schonfeld 2000; Kang et al. 2012), and resettlement practice counts affected structures only after a layout is fixed (e.g. KISIP Maili Nne ARAP, 2019). To our knowledge, we are the first to make the number of structures and residents inside each planned road's width buffer an explicit objective in network-level universal-access planning for informal settlements, and to report the resulting trade-off front against plot accessibility and road length."

**Recommended novelty wording (D):**
"prclz can down-weight narrow corridors (cost ∝ length/clearance), and minimum-clearance routing has been used for water mains in informal settlements (Mosbach et al. 2022). We instead impose an emergency-vehicle clear-width requirement (4 m, City of Cape Town Community Fire Safety By-law s.12; sensitivity to 3.7 m and 6.1 m) on the planned network. We measure access as the share of structures within 45 m of an emergency-passable road, and quantify the displacement cost of each width standard."

**Phrases to avoid:**
- "first to consider displacement/demolition". Wrong: HAO right-of-way costing, Jiang et al. 2022 and RAP practice all consider it.
- "first width-aware". Wrong: prclz clearance weighting and Mosbach et al. 2022 are width-aware.
- "first to consider emergency access". Wrong: the Cape Town reblocking policy, IFRC and Brelsford all motivate reblocking with it.
- "reblocking does not demolish". Wrong: Sintu & Pharoah 2026 report demolish-and-rebuild in place.

**Must-cite related work:**
- Zheng et al. 2023 (KDD)
- Brelsford et al. (Environment and Planning B, "Optimal reblocking"; Science Advances 2018)
- prclz (Mansueto)
- Jha & Schonfeld 2000 (TRR 1719)
- Kang, Jha & Schonfeld 2012 (TR-C)
- Kang et al. 2010 (TRR 2197)
- Jiang et al. 2022 (Automation in Construction)
- KISIP Maili Nne ARAP 2019
- CoCT Re-Blocking Policy 2013 and Community Fire Safety By-law s.12
- Kahanji, Walls & Cicione 2019
- Mosbach et al. 2022
- IFC 503 / NFPA 1
- UNHCR site-planning standards
- Optionally: node-weighted/prize-collecting Steiner references and the HAO systematic review (Agrawal et al. 2025)

**Methodological caution:**
- The "affected" count depends on how the width buffer is placed relative to the boundary (centred versus offset) and on footprint quality (imagery-derived footprints in slums often merge adjacent shacks).
- Report sensitivity of the Pareto front to w and to footprint source. Distinguish structures clipped (partial encroachment, which is repairable) from structures fully displaced, following the RAP practice of main houses versus sheds versus tenants.

### Gaps
- All "not found" verdicts rest on web search, not a systematic database search. Before submission, the team should run the same queries in Scopus/Web of Science and Google Scholar, and ideally CNKI for urban villages.

### Search log (exact queries run; negative-finding queries marked NEG)
1. `Jong Schonfeld highway alignment optimization right-of-way cost genetic algorithm`
2. `Zheng road planning for slums deep reinforcement learning KDD 2023`
3. `informal settlement road layout optimization minimize demolition households` (NEG for optimisation methods)
4. `fire engine access informal settlement road width Cape Town`
5. `Brelsford "optimal reblocking" practical tool neighborhood development Environment and Planning B`
6. `prclz reblock Mansueto github steiner tree building clearance cost` (then a direct clone of the prclz repo and grep of `prclz/reblock/_reblock_graph.py`)
7. `KISIP Maili Nne resettlement action plan road opening project affected persons structures`
8. `urban village road network planning minimize building demolition optimization algorithm` (NEG)
9. `Kang Schonfeld bilevel highway route optimization network traffic assignment right-of-way`
10. `Jong Schonfeld 2003 evolutionary model three-dimensional highway alignments location-dependent costs`
11. `Mukuru special planning area road width reduced displacement structures affected`
12. `Imizamo Yethu 2017 fire spread analysis Kahanji Walls Cicione dwellings destroyed`
13. `NFPA 1 fire department access road unobstructed width 20 ft 13 ft 6 in`
14. `National Building Code India 2016 Part 4 fire tender access road width 6 m`
15. `"Imizamo Yethu" fire March 2017 structures destroyed people displaced fire trucks access`
16. `NBC 2016 "fire tender" "6 m" "clear head room" "5 m" "turning radius" "9 m" approach building`
17. `Imizamo Yethu super-blocking roads after 2017 fire emergency access City of Cape Town`
18. `emergency vehicle accessibility informal settlement road width network analysis fire truck ambulance` (NEG for informal-settlement-specific network studies)
19. `Steiner tree street network informal settlement access plots minimal disruption` (NEG beyond Brelsford/prclz)
20. `urban village renewal road network optimization demolition cost buildings China GIS genetic algorithm` (NEG)
21. `slum upgrading road widening households displaced GIS analysis India in-situ` (NEG)
22. `slum road planning displacement demolition reinforcement learning 2024 2025 arXiv` (NEG: only Zheng et al. 2023 returned)
23. `"reblocking" algorithm informal settlement buildings demolished road width tradeoff` (NEG beyond Brelsford/Open Reblock)
24. `prize-collecting OR node-weighted Steiner tree road network design building penalty urban` (NEG for applications; theory only)
25. `fire service vehicle accessibility narrow roads GIS road width Dhaka slum`
26. `urbanização de favelas abertura de vias minimizar remoções otimização` (NEG for optimisation)
27. `城中村 道路 规划 拆迁量 最小 路网 优化 算法` (NEG: returned policy news and textbook MST exercises)
28. `route alignment optimization number of households displaced resettlement multi-objective GIS` (NEG for a count-based objective; returned MCDA/AHP corridor studies)
29. `"Accessibility of emergency rescue vehicle in the road network of Old Dhaka"`
30. `informal settlement upgrading layout optimization emergency vehicle minimum road width algorithm` (NEG for roads; found Mosbach et al. 2022 for water mains)
31. `UNHCR emergency handbook firebreak 30 metres every 300 metres site planning`
32. `City of Cape Town informal settlements re-blocking policy 2013 reconfiguring shacks`
33. `multi-objective street network informal settlement demolition accessibility Pareto optimization` (NEG)
34. `Jha Schonfeld right-of-way cost land parcels structures fraction taken damage GIS alignment`

Pages that could not be read: the Springer HAO book chapter (doi 10.1007/978-3-031-80561-5_1, HTTP 429); Zenodo 19185130 (HTTP 429); the Corburn et al. Mukuru SPA report (429); the OSTI Brelsford final paper (robots.txt); the NFPA blog (robots.txt/DNS); the ResearchGate Jha & Schonfeld 2004 page (429); the GitHub web tree view (robots.txt; the code was read via git clone instead).
