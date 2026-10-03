# Physical cost of universal street access at scale (new road length, structures and people affected): is contribution C already done?

Scope note: research done on 2026-09-30. Several primary full texts could not be read directly and are marked in Gaps: the Science Advances site (403), OSTI (blocked by robots.txt), PMC (CAPTCHA), the Europe PMC API (rate-limited, HTTP 429, not retried), ResearchGate (429), the Nature supplementary PDF on static-content.springer.com (blocked by robots.txt), Harvard Dataverse (blocked by robots.txt) and the SAGE full text (paywall). The Mansueto GitHub repositories were cloned and read directly.

## 1. What Brelsford et al. (2018, 2019) actually computed

### Takeaway
Both papers set out the method: topological block complexity k, then a minimum-new-length (Steiner-type) access network built along parcel boundaries. They illustrate it on individual blocks and a few settlements: Epworth (Harare), Khayelitsha (Cape Town) and Mumbai, with formal comparison cases in New York, Prague and Las Vegas. Neither paper reports new street length totalled across many settlements. Neither gives a monetary cost or a count of displaced structures or people. "Cost" in these papers means the length of new streets.

### Cited Findings
- 2019 Environment and Planning B paper (46(2):303–321, DOI 10.1177/2399808317712715), abstract, verbatim: "Topological indices capturing levels of access to structures within a city block can then be used to define a constrained optimization problem, whose solution generates an access network that makes each structure in the settlement accessible to services with minimal disruption and cost. We discuss the general applicability of these techniques to several informal settlements in developing cities and demonstrate various technical aspects of our solutions. Finally, we discuss how these techniques could be used on a large scale to speed up human development processes in cities throughout the world..." — [IDEAS/RePEc abstract](https://ideas.repec.org/a/sae/envirb/v46y2019i2p303-321.html); [SAGE landing page](https://journals.sagepub.com/doi/10.1177/2399808317712715)
- 2018 Science Advances paper, abstract as given on the ORNL page: "These methods are presently taking effect in neighborhoods in Cape Town (South Africa) and Mumbai (India), demonstrating their practical feasibility." The same summary says the authors show "street networks can be expanded in existing slums to provide universal access with minimal disruption." — [ORNL publication page](https://www.ornl.gov/publication/toward-cities-without-slums-topology-and-spatial-evolution-neighborhoods)
- 2018 paper, places analysed: informal settlements in Epworth (Harare, Zimbabwe), Khayelitsha (Cape Town, South Africa) and Mumbai (India), with formal neighbourhoods in New York City, Prague and Las Vegas. Data came from "historical cadastral records, modern tax assessor maps, community-generated structural-level maps, and digitized and georeferenced satellite imagery and aerial photography." — [academia.edu copy of Sci. Adv. 2018](https://www.academia.edu/60352183/Toward_cities_without_slums_Topology_and_the_spatial_evolution_of_neighborhoods)
- 2018 paper, only reblocking numbers retrieved (all for a single example block):
  - Fig. 3 caption: "Growing efficient street networks in underserviced city blocks. (A) The topologically optimal solution for the Epworth block of Fig. 1D, with additional street segments shown in blue … average parcel-to-parcel travel distance, Ī, from 214 to 145 m."
  - Text: "four bisecting paths (red, orange, yellow, and green) were added … by introducing 81 m of new roads."
  - The Epworth example block has kmax = 3 and the Khayelitsha block has kmax = 9.
  — [academia.edu copy](https://www.academia.edu/60352183/Toward_cities_without_slums_Topology_and_the_spatial_evolution_of_neighborhoods)
- 2018 paper, how cost is defined: "The constraint of minimizing L(U) while guaranteeing universal connectivity also implements minimal disruption and construction costs." New street length therefore stands in for cost. — [academia.edu copy](https://www.academia.edu/60352183/Toward_cities_without_slums_Topology_and_the_spatial_evolution_of_neighborhoods)
- AMS Feature Column (Dec 2018) on the papers:
  - Examples are drawn from Cape Town and Mumbai.
  - Cost is "the length of new streets added."
  - The authors use "a statistical process to create a collection of reblocking solutions", with a probability weighting that "favors the choice of a shorter path" and an empirical parameter "n=8".
  - The column gives no total lengths and does not address displacement.
  — [AMS Feature Column](https://www.ams.org/publicoutreach/feature-column/fc-2018-12)
- UChicago news story: the model "is already being applied in neighborhoods in Cape Town, South Africa", with "plans for Mumbai and Nairobi". It gives no numbers on cost, length or displacement. — [UChicago News](https://news.uchicago.edu/story/scientists-develop-tools-bring-infrastructure-slums)

### Inferences
- Brelsford et al. define the optimisation, prove it can be done, and show it on single blocks and neighbourhoods. The phrase "minimal disruption" rests on the idea that new paths run along parcel boundaries between structures. As far as the retrieved text shows, they never convert a road width into a count of demolished structures.
- The "81 m" and "214 → 145 m" figures come from one example block. They are not statistics and should not be used as benchmarks.

### Gaps
- The 2019 EPB full text could not be read (the OSTI accepted manuscript is blocked by robots.txt and SAGE is paywalled). I could not confirm whether it reports per-settlement new-length totals, a comparison with community-designed plans (e.g., Epworth), or any width or demolition discussion.
- The 2018 full text (Science and PMC) was also blocked. Figs. 4–6 captions and any aggregate numbers are unverified.

## 2. Bettencourt & Marchio, Nature 645 (2025), and the 2023 preprint: any reblocking, new street length, cost or displacement?

### Takeaway
No. The Nature paper and its arXiv preprint (2307.16328) map k for about 9.8 million blocks and count the people in high-k blocks. They mention reblocking only as background and a citation. They compute no new street length, investment cost, displacement, or "X km needed" figure. The released block data contains existing within-block street lengths and distance to the nearest street, not proposed new streets.

### Cited Findings
- Scale: "9.8 million blocks, containing >415 million buildings in 50 nations and 2,190 urban areas". Streets come from OpenStreetMap; population from LandScan and WorldPop. — [Nature article](https://www.nature.com/articles/s41586-025-09465-2)
- Headline counts: 1.152 billion people characterised. "about 0.55 billion live in blocks with strong street access deficits (k > 5), of which 74% is rural"; "0.65 billion for k > 4 (72% rural) and 0.47 billion for k > 6 (77% rural)". — [Nature article](https://www.nature.com/articles/s41586-025-09465-2); [Nature PDF](https://www.nature.com/articles/s41586-025-09465-2.pdf)
- Reblocking, new streets, km, investment, cost and displacement are not computed. Reading the Nature HTML: the paper "does not compute reblocking scenarios, new street length requirements, road network extension, investment costs, displacement numbers, or buildings affected". It cites "Optimal reblocking as a practical tool for neighborhood development". It states block complexity "signals whether expanding the access infrastructure is necessary". — [Nature article](https://www.nature.com/articles/s41586-025-09465-2)
- The Discussion frames the deficit as one that "must eventually be resolved through the expansion of institutions and infrastructure, which requires precise and careful spatial localization." — [Nature article](https://www.nature.com/articles/s41586-025-09465-2)
- Article licence: "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License". — [Nature PDF](https://www.nature.com/articles/s41586-025-09465-2.pdf)
- arXiv preprint, "Street access, Informality and Development: A block level analysis across all of sub-Saharan Africa":
  - v1 only, submitted 30 July 2023, "20 pages, 4 Figures (plus 6 supplementary)".
  - The abstract has no mention of reblocking, cost or investment.
  - The only reblocking sentence: "Dead-end streets are common in informal settlements (Figure 1D, E) as an incipient means to create accesses to internal buildings at minimal cost 17,31, a process known as reblocking 31."
  - No quantitative estimate of street length, km, cost or displacement needed to reduce k.
  — [arXiv abs](https://arxiv.org/abs/2307.16328); [arXiv PDF](https://arxiv.org/pdf/2307.16328)
- Preprint data and code statements: "The database is available online at www.millionneighborhoods.africa/download." "Code for the analysis in this paper is available at https://github.com/mansueto-institute/kblock-analysis." "Code for generating the underlying database is available at https://github.com/mansueto-institute/kblock." — [arXiv PDF](https://arxiv.org/pdf/2307.16328)
- The production k code (kblock `batch_4_compute_k.py`) records three per-block values: `on_network_street_length`, `off_network_street_length` and `nearest_external_street`.
  - The two length values measure existing street lines inside the block that are or are not connected to the exterior.
  - `nearest_external_street` is the distance from building centroids to the nearest street when no street touches the block.
  - `batch_5_combine_data.py` labels blocks with `nearest_external_street_meters >= 200` as "off_network".
  - Neither script contains any Steiner or reblocking code (grep of the repo).
  — [kblock repo](https://github.com/mansueto-institute/kblock) (files `kblock/batch_4_compute_k.py`, `kblock/batch_5_combine_data.py`)
- The analysis code (kblock-analysis: complexity, DHS, street-validation, graph-viz and SDI scripts) contains no reblocking, Steiner or cost computation (grep of the repo). — [kblock-analysis repo](https://github.com/mansueto-institute/kblock-analysis)

### Inferences
- The "X km to give everyone access" number the team is looking for does not exist in the Nature paper, its preprint or its public code. The paper motivates such a calculation but leaves it undone.
- `nearest_external_street_meters` and the on/off-network street lengths could serve as a crude lower bound on connector length for "off_network" blocks. They are not a reblocking estimate.

### Gaps
- The Nature Supplementary Information PDF (static-content.springer.com) is blocked by robots.txt and was not read. The WebFetch summaries of the Nature HTML and PDF did not reproduce the full Data/Code availability text. The preprint statements above are the best proxy. The Nature Methods may add the Harvard Dataverse and Zenodo DOIs (both confirmed in the GitHub READMEs; see Q5).
- The Nature PDF summary said reblocking was "not mentioned", while the HTML summary said the EPB reblocking paper is cited. Most likely it appears only in the reference list. Either way, nothing is computed.

## 3. Mansueto Institute / Million Neighborhoods reblocking-at-scale outputs (maps, GitHub, reports)

### Takeaway
Mansueto built reblocking tooling and ran it in at least some places. prclz includes a Steiner reblocking module, and an older map pipeline produced a Kenya reblocking tileset (c. 2020). Soman et al. (2020) reblocked Freetown and Monrovia and reported only that it involved "several additional hundreds of kilometers of accesses in total". No downloadable reblocking layer, per-city new-length table, cost estimate or structures-affected count was found on the current map, in the data or in the repos.

### Cited Findings
- prclz README: the library's capabilities include "determining optimal-cost, universal-access incremental road networks for a given locale". It was "used to analyze data for the Million Neighborhoods Map". — [prclz repo](https://github.com/mansueto-institute/prclz)
- prclz state: last commit 2021-08-09; GPL-3.0; `setup.py` version 0.9.0. The kblock-analysis README calls it the "codebase from previous iteration of block complexity research (see kblock for more recent version)". — [prclz repo](https://github.com/mansueto-institute/prclz); [kblock-analysis README](https://github.com/mansueto-institute/kblock-analysis)
- prclz reblocking algorithm (`prclz/reblock/_reblock_graph.py`, `_reblock.py`):
  - Steiner approximation: a metric closure over terminal building nodes, then a minimum spanning tree, then expansion back to paths (the classic 2-approximation).
  - Default edge weight is Euclidean length.
  - Optional `use_width` sets weight to distance/width. Width is "the minimum distance from that Edge to a set of Polygons [buildings]… Functionally, this captures the possible width of the road segment built along the edge", simplified to the minimum along continuous segments.
  - Optional "thru streets" post-processing.
  - Buildings whose parcel already touches the block boundary are dropped as already accessible.
  - Example outputs (`steiner_lines_*.csv`, `terminal_points_*.csv`, `reblock_summary_*.csv`) exist only for Djibouti and Sierra Leone GADM units.
  - No output counts buildings intersected by a buffered road.
  — [prclz repo](https://github.com/mansueto-institute/prclz)
- The old map (prclz-analysis, titled "million-neighborhoods-website"; last commit 2020-10-04; GPL-3):
  - `mapbox/api/reblock_tileset_api_upload.sh` converts `/project2/bettencourt/mnp/prclz/data/KEN_opt_path.geojson` into a Mapbox tileset "reblock_file_<date>".
  - The recipe (`zoom_reblock_recipe.json`) sets minzoom 15, which points to a Kenya reblocking line layer on the old millionneighborhoods.org map.
  - No aggregate statistics are included.
  — [prclz-analysis repo](https://github.com/mansueto-institute/prclz-analysis)
- Soman, Beukes, Nederhood, Marchio & Bettencourt (2020), "Worldwide Detection of Informal Settlements via Topological Analysis of Crowdsourced Digital Maps", ISPRS IJGI 9(11):685, CC BY:
  - Scale: "120 Low and Middle Income Countries", "1 terabyte of OpenStreetMap (OSM) crowdsourced data", "72,896 administrative units", "4,343,602 street blocks".
  - Reblocking method: "we could search for the minimal cost street network that made k ≤ 2, by activating the minimal set of parcel boundaries that connected initially inaccessible parcels to the existing street network."
  - Freetown/Monrovia results: "The majority of street blocks lacking accesses in both cities were relatively simple, characterized by k ≤ 5–6 and by a few hundred buildings each." "Most of the additional access construction—at least following our minimal intervention suggestions—was required in these relatively low complexity street blocks." "The number of blocks in these circumstances in each city were numerous and involved the construction of several additional hundreds of kilometers of accesses in total."
  - Figs. 8 and 9 (Freetown; Monrovia) include a "distribution of proposed road construction".
  - The paper gives no road width, no displaced-building count and no cost per building.
  — [MDPI IJGI](https://www.mdpi.com/2220-9964/9/11/685); [MDPI full text](https://www.mdpi.com/2220-9964/9/11/685/htm)
- OpenReblock QGIS plugin: Mansueto Institute, maintainer cnederhood, v0.1, 9 June 2020, experimental. The plugin repo README says the algorithm chooses parcel boundaries that "(1) provide direct street access to every building and (2) do so with the least amount of new roads". It also notes: "The reblocking algorithm is computationally intensive, and was originally run on a university compute cluster". — [QGIS plugin page](https://plugins.qgis.org/plugins/open_reblock/); [OpenReblock-qgis-plugin repo](https://github.com/CooperNederhood/OpenReblock-qgis-plugin)
- OpenReblock R Shiny tool (nmarchio/osm-planning-tool, GPL-3, ©2019): reblocking is "a process of provide street access to all structures in a slum in a minimally-disruptive way". The README says the "initial version of OpenReblock only maps a few areas, extracts vector data, and runs a prototype version of the reblocking algorithm". — [osm-planning-tool repo](https://github.com/nmarchio/osm-planning-tool)
- MIT LCAU project "Drawing Participation: Collectively Re-Blocking a Million Neighborhoods" (2022; de Monchaux, Sandoval Olascoaga, Bettencourt) aims to build participatory design tools and reports no quantitative reblocking outputs. — [MIT LCAU](https://lcau.mit.edu/node/19)
- The current millionneighborhoods.africa About and Download pages mention no reblocking, new-street or cost layer. — [About](https://www.millionneighborhoods.africa/about); [Download](https://www.millionneighborhoods.africa/download)

### Inferences
- The closest prior art to C is Soman et al. (2020). It ran city-scale Steiner reblocking in two cities (Freetown, Monrovia), on OSM buildings, to a k ≤ 2 target. It reported road length only, and only in figures plus a qualitative total. It did not count structures within a road-width buffer or test different widths.
- prclz already computes a per-edge "width", meaning the clearance from a candidate edge to the nearest building. Buffering the Steiner lines at w/2 and counting intersected footprints therefore extends the existing code in a straightforward way. It has not been published as a result.
- The Kenya tileset shows that reblocking lines were produced at national scale for at least one country, but no summary numbers were released. This should be acknowledged as unpublished prior computation.

### Gaps
- Figs. 8 and 9 of Soman et al. (2020) could not be read numerically. The exact km for Freetown and Monrovia are not in the retrieved text.
- It is unknown whether the old millionneighborhoods.org map exposed the Kenya reblocking layer publicly, or whether any statistics from it were published. No source found.

## 4. Other at-scale cost estimates of slum street access or upgrading (UN-Habitat, World Bank, Cities Alliance, SDI, academic), and any that count displaced structures

### Takeaway
Global cost estimates exist only for slum upgrading in aggregate, priced per person, with no road breakdown and no displacement count. Road-specific evidence exists at project or city level: Brazilian cost shares and relocation percentages, Dar es Salaam road-width standards, Kenyan RAP counts for single settlements. No study was found that counts structures inside a proposed access-road buffer across many settlements or cities.

### Cited Findings
- UN Millennium Project Task Force 8, summarised by Garau, Sclar & Carolini ("A Home in the City"):
  - Upgrading existing slums for 100 million people at an "Average cost per person: US$670", total "US$67 billion" over 16 years (about "US$18 billion a year").
  - Earlier figures: the Secretary-General's 2000 report gave "US$50 billion for upgrading the housing of 100 million slum dwellers"; UN-Habitat gave "US$74 billion".
  - No separate road or access cost.
  — [Global Urban Development Magazine](https://www.globalurban.org/GUDMag06Vol2Iss1/Garau,%20Sclar,%20&%20Carolini.htm)
- Abiko et al., "Basic Costs of Slum Upgrading in Brazil":
  - Cost per family (June 2003 prices): Guarapiranga "16,716.59", Favela-Bairro "16,195.64", Ribeira Azul "10,884.53".
  - Road/paving share of infrastructure costs: 21.07%, 25.07% and 55.52% respectively.
  - Relocation: "In medium-sized slums (100-300 families) less than 8.5% need relocating. In large slums (over 300 families) more than 8.5% and as much as 28% may need relocating" (citing COBRAPE 2000).
  — [Global Urban Development Magazine](https://www.globalurban.org/GUDMag07Vol3Iss1/Abiko.htm)
- Nesticò, Russo, Maselli & Vietri (2025), Frontiers in Sustainable Cities, Kibera cost model:
  - "€ 2,408 per capita" (minimum level) and "€ 2,564 per capita" (barely satisfactory).
  - Totals of "€602,110,315" and "€641,017,127" for 2.38 km².
  - One settlement only; no displaced-structure count.
  — [Frontiers](https://www.frontiersin.org/journals/sustainable-cities/articles/10.3389/frsc.2025.1544486/full)
- World Bank, Vietnam Urban Upgrading Project: "About 500 km of tertiary drains and 580 km of tertiary roads have been constructed or upgraded" in "200 low-income neighborhoods", benefiting "over 2.5 million poor urban residents". This gives an empirical road-km-per-neighbourhood scale but no displacement count. — [World Bank document](https://documents1.worldbank.org/curated/en/099050124115429431/pdf/P15650416371ef051a82c1d759a874c3df.pdf)
- World Bank, Urban Services for the Poor No. 85 (2004), "Community Driven Development in Urban Upgrading": lists "access roads and footpaths" as components but gives no per-household costs and no relocation percentages. — [World Bank document](https://documents1.worldbank.org/curated/en/245161468779979383/pdf/299260CDDno10850UrbanUpgrading.pdf)
- Mchome (2017), Dar es Salaam upgrading road-width standards:
  - Access roads: Hanna Nassif 6.0 m; Ubungo Darajani 5.0–6.0 m; CIUP 10.0–12.0 m.
  - Pedestrian footpaths: 1.5–4.0 m.
  - Proposed residential access roads: "6.0-12.0m RoW with 4.0-5.0m carriageway"; footpaths "4.5-6.0m RoW with 2.5-3.0m carriageway".
  - Standards are "associated with massive demolition of houses", but no counts are given.
  — [IJBSS 2017](https://ijbss.thebrpi.org/journals/Vol_8_No_5_May_2017/13.pdf); [IJHSS 2017](https://ijhss.thebrpi.org/journals/Vol_7_No_6_June_2017/9.pdf)
- Mukuru Special Planning Area, Nairobi (Horn 2021, Environment & Urbanization 33(2):519–538):
  - "approximately 300,000 residents", "100,561 households".
  - County road-width standards "if applied in dense settlements like Mukuru, would lead to destruction of houses and displacement". "more flexible planning standards were introduced, and it was decided to follow principles of minimal displacement".
  - No quantified displacement.
  — [White Rose eprint](https://eprints.whiterose.ac.uk/id/eprint/173623/1/09562478211011088.pdf)
- Kenya Informal Settlements Improvement Project (KISIP), Gitero RAP (Nyeri): "9-meter and 6-meter roads"; 10 affected structures (7 fully, 3 partially); 9 PAPs. This shows the kind of per-settlement displacement count that RAPs report, but for a single small settlement. — [World Bank RAP text](https://documents1.worldbank.org/curated/en/848591558947494811/txt/Resettlement-Action-Plan-for-Gitero-Informal-Settlement-Nyeri-County.txt); other KISIP RAPs: [Kilifi](https://www.kisip.go.ke/sites/default/files/2024-01/FINAL%20RAP%20Report%20For%20Kilifi.pdf), [Matopeni Kayole](https://kisip.go.ke/sites/default/files/2025-05/CPR%20%20Matopeni%20Kayole%20Settlement%20Nairobi%20County.pdf)
- Context: in 2024 "about 1.16 billion urban residents – almost one in four – lived in slums or informal settlements". — [UN SDG Report 2026, Goal 11](https://unstats.un.org/sdgs/report/2026/Goal-11/)
- Other hits checked that are not at-scale access-cost studies:
  - Liu et al. (2025) npj Urban Sustainability: LiDAR segmentation of one favela (Vidigal). — [MIT Senseable PDF](https://senseable.mit.edu/papers/pdf/20251210_Liu-etal_UnveilingInternal_npjUrbanSustainability.pdf)
  - Cape Town reblocking policy and projects (SDI/CORC). These are case-level. — [Smart Cities Dive](https://www.smartcitiesdive.com/ex/sustainablecitiescollective/city-cape-town-adopts-reblocking-policy/204026/); [Jàmbá article](https://jamba.org.za/index.php/jamba/article/view/2017/3838)

### Inferences
- Right-of-way widths in real upgrading programmes span roughly 1.5–4 m footpaths up to 5–12 m access roads (Dar es Salaam). The team's 3, 4 and 6 m choices sit at the footpath-to-narrow-access-road end, which is defensible. A 6 m access-road case matches Hanna Nassif and KISIP's 6 m roads.
- Abiko's relocation shares (under 8.5% up to 28% of families in large Brazilian favelas) are the only multi-project relocation percentages found. They include all upgrading works, not only roads, but offer an external sanity check for a "% of structures inside the road buffer" result.

### Gaps
- No UN-Habitat, World Bank or Cities Alliance document was found that estimates, at national or continental scale, the km of access roads or the number of structures that must be removed for universal access.
- SDI Know Your City: not searched in depth (not reachable and outside the tool budget). No evidence found of an SDI access-road displacement dataset.
- The currency of the Abiko per-family figures was not stated in the fetched summary (likely R$). Treat these as unverified in currency terms.

## 5. What data is released (block k, geometries, reblocking outputs), in what format and licence

### Takeaway
Block-level k, population and street metrics with block geometries are openly released as GeoParquet: about 8 GB in total, or per country, under ODbL 1.0, with a Harvard Dataverse DOI. The code is GPL-3 (kblock, prclz) or MIT (kblock-analysis). No reblocking output is released. The building footprints behind the Nature analysis are Ecopia/Maxar (DigitizeAfrica) and are not open, so the team must use open footprints. Their k values will differ from Million Neighborhoods at the block level.

### Cited Findings
- Download options: "A single Parquet file (~8GB) covering all countries" or country-level files. The download page says 49 sub-Saharan countries; the paper says "50 nations".
  - Sources: "OpenStreetMap accessed via the Geofabrik download server, DigitizeAfrica building footprints from Maxar Technologies Inc and Ecopia.AI, coastline data from the Daylight Map Distribution", administrative boundaries and gridded population.
  - Licence: "Open Database License. http://opendatacommons.org/licenses/odbl/1.0/".
  - Citation: "Bettencourt, Luís M.A.; Marchio, Nicholas. (2023). Million Neighborhoods Africa Database. Harvard Dataverse."
  - No reblocking or cost layers.
  — [millionneighborhoods.africa/download](https://www.millionneighborhoods.africa/download)
- kblock README:
  - Data also on Harvard Dataverse, doi:10.7910/DVN/DQY54U; DOI-minted code at Zenodo 12636819; GPL-3.0.
  - Ecopia Landbase Africa "requires gaining access to DigitizeAfrica and manually downloading files".
  - A minimal reproducible example uses OSM buildings for Djibouti.
  — [kblock repo](https://github.com/mansueto-institute/kblock)
- kblock-analysis (MIT licence; Zenodo 15702173; last commit 2025-06-19):
  - Downloads `africa_data.parquet` and `africa_geodata.parquet` from `dsbprylw7ncuq.cloudfront.net/AF/`.
  - Block columns include `k_complexity`, `building_count`, `parcel_count`, `on_network_street_length_meters`, `off_network_street_length_meters`, `nearest_external_street_meters`, and LandScan and WorldPop population.
  - Ships sample blocks for Lusaka and Lagos (`blocks_lusaka.parquet`, `blocks_lagos.parquet`) plus `buildings_lusaka.geojson` and `streets_lusaka.geojson`.
  - Ships `streets_validation.csv`, which compares OSM street km to CIA, IRF and Ecopia road km per country. Example rows: Ethiopia OSM total 327,370 km vs Ecopia ML roads 594,625 km; Chad 156,724 vs 591,989.
  - The SDI and DHS validation data are restricted.
  — [kblock-analysis repo](https://github.com/mansueto-institute/kblock-analysis)
- prclz example data includes reblock outputs (Steiner lines, terminal points, summary CSVs) for one Djibouti and one Sierra Leone GADM unit only. GPL-3.0. — [prclz repo](https://github.com/mansueto-institute/prclz)
- The Soman et al. (2020) article is CC BY and says results are "publicly available online at MillionNeighborhoods.org" with "geolocated block-level complexity files available for free public download". It does not say reblocking lines are downloadable. — [MDPI IJGI](https://www.mdpi.com/2220-9964/9/11/685)

### Inferences
- For comparison, the team can join their blocks to the ODbL block layer, or aggregate to the same GHSL or Africapolis urban units, and compare k distributions and building counts. Because the footprint sources differ (open footprints vs Ecopia), comparisons should be made at urban-area level rather than block by block.
- ODbL share-alike applies to any derived database the team publishes from the Million Neighborhoods data. The licence of whichever open building-footprint source the team uses was not researched here and should be checked separately.
- The GPL-3 on prclz means a modified prclz released publicly must also be GPL-3.

### Gaps
- The Harvard Dataverse page (blocked by robots.txt) was not read: file list, version and whether the Dataverse licence matches ODbL are unverified.
- The data dictionary (Google Sheet) was not read.

## 6. Verdict on contribution C, searches run, and most defensible framing

### Takeaway
C is partially done, and the displacement part is open.
- Already done: the reblocking method (Brelsford 2018/2019); open code (prclz); city-scale Steiner reblocking for road length in two cities (Freetown, Monrovia; Soman et al. 2020), reported only as "several additional hundreds of kilometers"; an unpublished Kenya reblocking tileset (c. 2020).
- Not found anywhere: (a) published per-city or multi-city tables of new access length; (b) counts of structures or people inside a road-width buffer of the optimal network; (c) sensitivity to right-of-way width (3/4/6 m); (d) any of this on open building footprints across many cities after the 2025 Nature k-map.

### Cited Findings
- The Nature 2025 paper and its preprint do not compute reblocking, new street length, cost or displacement. — [Nature article](https://www.nature.com/articles/s41586-025-09465-2); [arXiv PDF](https://arxiv.org/pdf/2307.16328)
- Soman et al. (2020): reblocking to k ≤ 2 in Freetown and Monrovia "involved the construction of several additional hundreds of kilometers of accesses in total". No width or displacement analysis. — [MDPI full text](https://www.mdpi.com/2220-9964/9/11/685/htm)
- The Brelsford papers: the method, single-block examples (e.g., "81 m of new roads"), and "cost" defined as new length with claimed "minimal disruption". No displacement counts. — [academia.edu copy](https://www.academia.edu/60352183/Toward_cities_without_slums_Topology_and_the_spatial_evolution_of_neighborhoods); [IDEAS/RePEc](https://ideas.repec.org/a/sae/envirb/v46y2019i2p303-321.html)
- prclz computes a per-edge building clearance ("width") but outputs no affected-building count. Reblocking was described as "computationally intensive" and "originally run on a university compute cluster". — [prclz repo](https://github.com/mansueto-institute/prclz); [OpenReblock-qgis-plugin](https://github.com/CooperNederhood/OpenReblock-qgis-plugin)
- Real-world widths and displacement context: Dar es Salaam 5–6 m access roads and 1.5–4 m footpaths ([Mchome 2017](https://ijbss.thebrpi.org/journals/Vol_8_No_5_May_2017/13.pdf)); Brazil relocation "less than 8.5%" to "as much as 28%" ([Abiko](https://www.globalurban.org/GUDMag07Vol3Iss1/Abiko.htm)); Mukuru "principles of minimal displacement" with no figure ([Horn 2021](https://eprints.whiterose.ac.uk/id/eprint/173623/1/09562478211011088.pdf)).

#### Searches run (for negative findings)
WebSearch queries, in order:
1. `Brelsford "Toward cities without slums" topology reblocking new street length`
2. `"Optimal reblocking as a practical tool for neighborhood development"`
3. `Brelsford Martin Hand Bettencourt 2018 reblocking "Harare" "Cape Town" "Mumbai" street access Science Advances new street length minimal`
4. `"Street access, informality and development" block level analysis sub-Saharan Africa Bettencourt Marchio`
5. `"reblocking" Brelsford Bettencourt "street length" informal settlement "per building" OR "per structure" optimal access network results`. This surfaced Soman et al. 2020.
6. `"Toward cities without slums" reblocking "Epworth" OR "Khayelitsha" OR "Kibera" new streets solution neighborhoods analysed SDI`
7. `reblocking at scale cost estimate new roads informal settlements Africa Mansueto 2025 OR 2026`. Nothing new beyond Nature.
8. `informal settlement road network planning building footprints structures affected demolition estimate road width buffer`. No at-scale study.
9. `Mukuru Special Planning Area road network households displaced structures affected estimate`
10. `optimization street layout informal settlement minimize demolition displaced houses algorithm access roads`. Only Brelsford-line works.
11. `UN Millennium Project Task Force slum upgrading cost estimate per slum dweller billion "A Home in the City"`
12. `Mukuru SPA roads "households" relocated OR "structures" affected road reserve percentage plan Nairobi 2020`
13. `arXiv reblocking informal settlements street network generation universal access building footprints 2024 2025`. No new at-scale reblocking papers.
14. `World Bank slum upgrading cost per household access roads footpaths drainage typical cost range upgrading urban communities`
15. `"universal access" streets informal settlements "new streets" kilometers estimate Africa cities block complexity reblocking cost`. Only Mansueto works.
16. `Bettencourt 2026 reblocking OR "street access" informal settlements new paper Mansueto`. No 2026 reblocking or cost paper found.
17. `SDI Cape Town reblocking shacks reconfigured number "re-blocking" Informal Settlement Network CORC households Mtshini Wam`. Case-level only.
18. `millionneighborhoods.org reblocking layer map "reblock" Freetown Monrovia proposed streets download`
19. `informal settlement access road opening number of buildings within road reserve building footprints GIS estimate demolitions Dar es Salaam OR Lagos OR Kampala OR Accra`. No footprint-buffer displacement study.
20. `Brelsford Martin Bettencourt "reblocking" arXiv OR "Santa Fe Institute working paper" Epworth community plan comparison new path length`. No open preprint of the 2019 paper found.
21. `KISIP resettlement action plan informal settlement roads "structures" affected project affected persons km road Kenya`
22. `UN-Habitat 30 percent land allocated to streets informal settlements street connectivity SDG 11.7.1 slum`

GitHub repos cloned and grepped for "reblock", "steiner", "cost" and street-length fields: mansueto-institute/prclz, kblock, kblock-analysis and prclz-analysis; CooperNederhood/OpenReblock-qgis-plugin; nmarchio/osm-planning-tool (README).

### Inferences
- Most defensible framing: "A multi-city estimate of the physical footprint of universal street access in informal settlements: the new access length and the number of structures (and modelled residents) falling inside the right-of-way, and how both scale with right-of-way width (3, 4, 6 m), computed with open building footprints and OSM streets across N cities." The novelty claim should be scoped as follows:
  - (i) the structures-affected and width-sensitivity results are, to the team's knowledge after these searches, not previously published at any scale;
  - (ii) new-length estimates extend Soman et al. (2020), which covered Freetown and Monrovia with only a qualitative total, to N cities, with published per-city tables;
  - (iii) it is a cost layer complementary to Bettencourt & Marchio (2025), which maps k but explicitly does not cost it.
- Avoid claiming to be the "first estimate of reblocking street length at city scale" (Soman et al. 2020 did that for two cities). Avoid "first reblocking of real settlements" (Brelsford et al.). Credit the unpublished Kenya tileset as prior computation where relevant.
- Useful comparison points:
  - Soman et al. order of magnitude: hundreds of km per city (Freetown/Monrovia), to a k ≤ 2 target. The team should report the same k ≤ 2 target (as well as k = 1) for comparability.
  - The Brelsford Epworth example block.
  - Abiko's 8.5–28% relocation shares.
  - Dar es Salaam and KISIP 6 m access-road standards.
  - Per-city k and population distributions from the ODbL Million Neighborhoods layer.
  - The UN Millennium Project US$670 per person upgrading cost, if a monetary layer is added. Label it as all-components, not roads only.
- Methodological caveats the team should state:
  - prclz routes along Voronoi parcel boundaries, so zero-width lines displace nothing by construction; the displacement estimate comes entirely from the buffer width.
  - prclz already exposes per-edge clearance, so using `use_width` weighting (distance/width) will likely yield networks with fewer structures affected than the pure-length Steiner tree. Reporting both is a natural contribution.
  - The Steiner solution is a 2-approximation.
  - Buildings whose parcel touches the block edge are treated as accessible.
  - OSM street completeness varies by country (see `streets_validation.csv`).
  - Mansueto ran reblocking on a cluster, so free-compute feasibility argues for sampling blocks or cities, or restricting to high-k blocks.

### Gaps
- It cannot be fully excluded that the unread 2019 EPB full text or the Nature Supplementary Information contains a per-settlement structures-affected figure. The retrieved abstracts, summaries and code show no sign of it.
- Grey literature was not exhaustively searched: SDI Know Your City profiles, UN-Habitat PSUP country reports, Cities Alliance project documents. A settlement-level displaced-structures dataset might exist there, but no at-scale estimate surfaced in these searches.
