# Datasets and Ground Truth for Street-Access Planning in Informal Settlements (as of 30 Sep 2026)

Status labels used throughout: **VERIFIED-AVAILABLE** (primary page or file inspected this session), **REPORTED-BUT-UNVERIFIED** (listed or described by a source, but the file or licence text was not opened), **NOT FOUND** (searched, no public source located).

Method note: the Brelsford, Tsinghua and prclz GitHub repos were cloned and their files inspected directly. The research proxy blocked direct downloads from storage.googleapis.com, data.opencity.in, osti.gov and ebi.ac.uk, so file sizes for Open Buildings per-cell CSVs and the OpenCity GeoJSON/KML contents could not be measured here.

## Q1. Google Open Buildings v3 polygons and Open Buildings 2.5D Temporal: coverage, licence, access, size, fields

### Takeaway
Open Buildings v3 is **VERIFIED-AVAILABLE**. It covers India and most of Africa, and you may use it under **either CC BY 4.0 or ODbL v1.0**. It is distributed as per-S2-level-4-cell gzipped CSVs (178 GB of polygons in total), as an Earth Engine asset, and as community GeoParquet mirrors on Source Cooperative. The 2.5D Temporal product is a Sentinel-2-derived raster (2016–2023, annual, 4 m effective resolution) that is in practice only available through Earth Engine, under the same dual licence.

### Cited Findings
- v3 coverage is Africa, South Asia, South-East Asia, Latin America and the Caribbean, about 58M km². The countries listed include **India**, Bangladesh, Sri Lanka, Nepal, Kenya, Tanzania, Nigeria, Ghana, Ethiopia, **South Africa** and 50+ other African countries — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)
- Licence: users choose **CC BY 4.0** (for those "who don't use ODbL licensing") **or ODbL v1.0** (for compatibility with OpenStreetMap) — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)
- Size and scale: 1.8 billion building detections; the polygons total **178 GB** and the points 48 GB; spatially sharded by **S2 level-4 cells** at `gs://open-buildings-data/v3/polygons_s2_level_4_gzip`; per-cell manual download is available from an interactive map; there is also an Earth Engine asset and 20 country datasets on HDX — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)
- CSV fields: latitude, longitude, `area_in_meters`, `confidence` (0.65–1.0), `geometry` (WKT), `full_plus_code`. Per-S2-cell confidence thresholds are pre-computed for 80%, 85% and 90% precision — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)
- Freshness: v3 inference was completed in **May 2023**, and the imagery can be several years old in some places — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)
- Community mirror: Chris Holmes' Source Cooperative repo provides v3 as GeoParquet partitioned by country and by S2 (split by quadkey when files exceed about 2 GB), plus a 121.61 GB PMTiles file; S3 URI `s3://us-west-2.opendata.source.coop/google-research-open-buildings/`; same CC BY 4.0 or ODbL dual licence; there is a DuckDB tutorial gist — [Source Cooperative: cholmes/google-open-buildings](https://source.coop/cholmes/google-open-buildings)
- **2.5D Temporal (Earth Engine ID `GOOGLE/Research/open-buildings-temporal/v1`)**: annual for **2016–2023**, **4 m effective resolution** (rasters provided at 0.5 m), bands `building_presence` (0–1), `building_height` (0–100 m), `building_fractional_count`. Coverage is Africa, South Asia, SE Asia and LAC. Dual licence **CC BY 4.0 or ODbL v1.0**. It is built from Copernicus Sentinel-2 and cited as Sirko et al. 2023 — [Earth Engine catalog](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1)
- The Open Buildings landing page links to the Temporal dataset but gives no separate download beyond Earth Engine — [Google Open Buildings](https://sites.research.google/gr/open-buildings/)

### Inferences
- For a Bengaluru-sized pull in Kaggle, the most practical route is a GeoParquet mirror (Source Cooperative) queried with DuckDB or GeoPandas using a bbox filter. That avoids downloading a whole S2 level-4 cell CSV, which covers roughly a sub-national region.
- Choose **CC BY 4.0** for Open Buildings if you want to publish derived outputs without ODbL share-alike obligations. Note, however, that combining it with OSM streets (ODbL) makes the combined database ODbL anyway.
- At 4 m effective resolution, the 2.5D Temporal product cannot separate individual shacks in dense informal settlements. It suits settlement-growth and densification context (2016→2023), not footprint-level planning.

### Gaps
- Exact per-cell CSV size for the S2 cell containing Bengaluru, and the building count for Bengaluru: bucket listing was blocked by the proxy. Not measured.
- Earth Engine terms for noncommercial or academic use (free tier, Cloud project registration) were not verified this session.

## Q2. Alternatives: Microsoft Global ML Building Footprints, Overture buildings, VIDA combined — licences and suitability

### Takeaway
All three are **VERIFIED-AVAILABLE**. Microsoft's footprints are now licensed under **CDLA Permissive 2.0** (not ODbL, as older documentation and Overture's attribution page still say). Overture buildings are **ODbL**. The VIDA Google+Microsoft merge is **ODbL**, with GeoParquet per country and S2 sub-partitions: the most convenient single source for India and Africa.

### Cited Findings
- Microsoft: about **1.4B** buildings from Bing Maps imagery (Maxar, Airbus, IGN France) captured **2014–2024**, "freely available for download and use under **CDLA Permissive 2.0**". The repo LICENSE file reads "Data in this repository has been licensed by Microsoft under CLDA [sic] Permissive 2.0" — [Microsoft README/LICENSE](https://github.com/microsoft/GlobalMLBuildingFootprints)
- Microsoft update log: **2026-08-13** global refresh (30,340 tiles, 225 regions); hosting moved to `https://bfppub.blob.core.windows.net/$web/2026-08-13/dataset-links.csv`. The 2024-03-26 update added **128M footprint edits, 110M of them in India** (Maxar/Vexcel imagery 2019–2023), and the 2023-10-02 update added 24M in India. Confidence scores have been included since Dec 2023, and heights are -1 where unavailable — [Microsoft README](https://github.com/microsoft/GlobalMLBuildingFootprints)
- Microsoft format: files are partitioned by L9 quadkey per country and saved as `.csv.gz`, but the content is line-delimited GeoJSON. Reported quality: precision 92–97%, recall 70–86% by region, false-positive rate 0.1–2.2% — [Microsoft README](https://github.com/microsoft/GlobalMLBuildingFootprints)
- Overture: the **Buildings, Transportation, Divisions and Base themes are ODbL**; Places is CDLA Permissive 2.0 / Apache 2.0. Buildings sources: OSM, Microsoft (listed by Overture as ODbL), Google Open Buildings (CC BY 4.0), Esri Community Maps and others. Attribution: "© OpenStreetMap contributors, Overture Maps Foundation". The page was last updated 15 May 2026 — [Overture attribution](https://docs.overturemaps.org/attribution/)
- VIDA "Google-Microsoft Open Buildings": about **2.58B** footprints, each labelled with its source; **ODbL v1.0**; **60** countries, **India included**; formats GeoParquet 1.1.0 and FlatGeobuf (per country, whole or S2-partitioned with at most 20M footprints per partition) plus PMTiles; 39.8 TB in total; v2.0 dated 4 Sep 2024, last updated 21 Aug 2025; base URL `https://data.source.coop/vida/google-microsoft-open-buildings/` — [Source Cooperative: VIDA](https://source.coop/vida/google-microsoft-open-buildings)
- Conflict: Overture's attribution page lists Microsoft footprints as ODbL — [Overture](https://docs.overturemaps.org/attribution/) — whereas Microsoft's own current repo says CDLA Permissive 2.0 — [Microsoft](https://github.com/microsoft/GlobalMLBuildingFootprints)

### Inferences
- The conflict most likely reflects a licence change by Microsoft after Overture and VIDA ingested earlier ODbL releases. If you pull directly from Microsoft today, CDLA Permissive 2.0 applies. If you use the VIDA or Overture copies, treat them as ODbL.
- For dense Indian informal settlements, Microsoft's 2024 India update uses newer imagery (2019–2023) than Google v3 (inference completed May 2023). Both models tend to merge adjacent roofs in contiguous shack fabric. The team should compare Google, Microsoft and OSM on 2–3 known Bengaluru slum polygons before choosing one. VIDA makes this easy because the source label is a column.
- For Africa, Million Neighborhoods chose Ecopia/Maxar footprints (see Q3). That suggests its authors judged open ML footprints insufficient for block-level parcelization at the time, but this is not stated directly.

### Gaps
- There is no published head-to-head accuracy study for Indian slums specifically in the sources reviewed. Leads not opened: GOBS (Geospatial Open Building Stack, India) [gobs.aeee.in](https://gobs.aeee.in/about); GlobalBuildingAtlas [arXiv 2506.04106](https://arxiv.org/html/2506.04106v1).
- Overture release cadence and bbox-download tooling (the `overturemaps` Python CLI) were not verified this session.

## Q3. Million Neighborhoods: block-level data (blocks, k-complexity, population) for Africa and South Asia or India

### Takeaway
The Africa data is **VERIFIED-AVAILABLE**: a continent-wide ~8 GB Parquet file plus per-country files, containing block geometry, k-complexity (block complexity), building counts and area, and population. The licence is inconsistent between sources (ODbL on the download page, CC0 on the UChicago repository record). A **South Asia or India block layer was NOT FOUND** as a download (the global millionneighborhoods.org download page timed out). The team would have to generate Bengaluru blocks and k-complexity itself with **prclz (GPL-3.0)**.

### Cited Findings
- Download page: continent-wide **Parquet, about 8 GB**, at `https://dsbprylw7ncuq.cloudfront.net/AF/africa_geodata.parquet`, plus per-country downloads for 49 countries. Sources: buildings from **DigitizeAfrica (Maxar/Ecopia.AI)**, streets from **OSM via Geofabrik**, population from **LandScan 2020 (1 km)** and **WorldPop 2020 constrained (100 m)**, plus GADM 4.1, GHSL UCDB 2015 and Africapolis 2020. Licence stated: **"Open Database License" (ODbL 1.0)**. Citation: Bettencourt & Marchio (2023), Harvard Dataverse [doi:10.7910/DVN/DQY54U](https://doi.org/10.7910/DVN/DQY54U) — [Million Neighborhoods Africa download](https://www.millionneighborhoods.africa/download)
- UChicago Knowledge record "Million Neighborhoods Africa Database", Version 2 (20 Dec 2023), DOI 10.6082/22vkc-9js83. Licence: **CC0 1.0**. Variables: block complexity, population (LandScan 2020, WorldPop 2020), density, block area, building count, total building area, geometry. Formats: gpkg/parquet — [UChicago Knowledge](https://knowledge.uchicago.edu/record/16184?ln=en)
- Conflict: [download page says ODbL](https://www.millionneighborhoods.africa/download) vs [repository record says CC0](https://knowledge.uchicago.edu/record/16184?ln=en).
- Nature paper (Bettencourt & Marchio, published 3 Sep 2025, vol. 645): **sub-Saharan Africa only**, covering 50 nations, 2,190 urban areas, **9.8M blocks**, >415M buildings and 1.152B people. South Asia/India data is not mentioned as released — [Nature](https://www.nature.com/articles/s41586-025-09465-2)
- prclz, the library behind Million Neighborhoods, generates street blocks from OSM, parcelizes building footprints within blocks and computes block-level k-complexity. Licence: **GNU GPL v3** (verified in the cloned LICENSE file) — [mansueto-institute/prclz](https://github.com/mansueto-institute/prclz)

### Inferences
- Since the MN data incorporates OSM (ODbL), treating the Africa file as **ODbL** is the safe reading. The CC0 label on the repository record likely does not override OSM's share-alike terms.
- The 8 GB continent Parquet file fits Kaggle's working disk, but reading it whole into memory in Kaggle is risky. Use the per-country files or column/row-group filtered Parquet reads (pyarrow/DuckDB).
- For Bengaluru, running prclz (or a lighter reimplementation) on OSM plus Open Buildings/VIDA would produce a city-level block k-complexity layer that does not appear to exist publicly. That is a candidate "unique asset" for the team. GPL-3.0 only matters if they redistribute modified prclz code.

### Gaps
- Whether millionneighborhoods.org (the global, earlier OSM-based version) still offers South Asia/India downloads: the page timed out and could not be verified.
- Lead, not opened: a Scientific Data (2025) dataset of multi-level street-block divisions for 985 cities worldwide, which may include Bengaluru — [Nature Sci Data s41597-025-04704-7](https://www.nature.com/articles/s41597-025-04704-7)

## Q4. Ground truth of human-made plans: Brelsford data, Cape Town reblocking, Epworth, KISIP, Mumbai SRA

### Takeaway
**No public GIS "after" layout or human reblocking plan was found** for any of the target sites. The Brelsford Data folder contains only **existing-condition ("before") layouts**; there is no Epworth "after" file, and every per-dataset licence field is **blank**. Cape Town, Epworth, KISIP and SRA reblocking or upgrading plans exist in reports, blogs and figures, but not as downloadable vector data (NOT FOUND).

### Cited Findings
- Brelsford `Data/readme.md` (verified by cloning; the repo has a single commit, "Add CapeTownSouth dataset", dated 2015-07-31, and **no LICENSE file**) — [brelsford/topology](https://github.com/brelsford/topology):
  - "Epworth_demo is a single block subset of the epworth_before dataset. The epworth_before dataset was created by Slum/Shack Dwellers International. **License:** [blank]"
  - "The capetown dataset was digitized by Jonah Nonomaque, Santa Fe Institute, in July 2014 from aerial photography taken by the city of Capetown in March 2009" (source: "Khayelitsha Aerial Photography", City of Cape Town). **License:** blank.
  - "The Phule Nagar dataset was digitized by Eliza Harrison in May 2015 from the map created by community residents in collaboration with Bombay Municipal Railway Authorities in 1996." **License:** blank.
  - The header says: "Please refer to specific dataset info for data usage guidelines."
- Brelsford file inspection (directly parsed .dbf/.shp) — [brelsford/topology](https://github.com/brelsford/topology):
  - `Epworth_Before.shp`: **5,918 plot polygons** (1.08 MB) in UTM 36S, extent about 3.2 × 2.6 km. Attributes: `USE` (e.g., R1), `NUMBER` (plot ID, e.g., G156), `FRONTAGE` (N/NE/NW…), `CONDITION` (VG/G/F), `F_AREA`, `NEAR_DIST`, centroids. Internal metadata title "Plots_CalculateAreas".
  - `Epworth_demo.shp`: 33 plots.
  - `CapeTown.shp`: 536 polygons, metadata title "simple_bldg4" (building footprints), Transverse Mercator on the Hartebeesthoek94 datum.
  - `CapeTownSouth.shp`: 431 polygons, **no .prj file**.
  - `Phule_Nagar_v6.shp`: **1,178 polygons**, metadata title "Huts_final", **no .prj file**. Its coordinates (x≈8,118,800, y≈2,160,500) are consistent with Web Mercator at about 72.93°E, 19.06°N (eastern Mumbai). That CRS is my inference from the coordinates.
  - The other files are NYC tax lots (55), Prague 1842 cadastre (24) and Las Vegas assessor parcels.
  - **No file named or describing an "after", planned or reblocked layout exists.**
- Tsinghua repo `pretreatment/data/` contains `Epworth.shp`, `CapeTown1.shp`, `CapeTown2.shp` and `india.shp`. The repo is **MIT-licensed as software** ("The software in this repo is freely available under MIT license"). No separate data licence is stated — [tsinghua-fib-lab/road-planning-for-slums](https://github.com/tsinghua-fib-lab/road-planning-for-slums); paper: [arXiv 2305.13060](https://arxiv.org/html/2305.13060)
- The Open Reblock Epworth page shows existing streets and paths and highlights "parcels with no direct access to streets". Credit: "© 2015 Santa Fe Institute & the Regents of the University of California", with data collected by "neighborhood residents in collaboration with the Zimbabwe Homeless People's Federation and Dialogue on Shelter". **No download and no plan comparison** appear — [Open Reblock Epworth](https://openreblock.org/epworth.html)
- AMS Feature Column on the Brelsford method: techniques "are being applied to reblock neighborhoods in Mumbai and Cape Town through a process led by local communities and governments". **There is no comparison with an actual community plan**; the Cape Town and Mumbai blocks are illustrative only — [AMS Feature Column 2018-12](https://www.ams.org/publicoutreach/feature-column/fc-2018-12)
- Epworth upgrading process: Chitekwe-Biti et al. (2012), "Developing an informal settlement upgrading protocol in Zimbabwe – the Epworth story", *Environment & Urbanization* — [SAGE](https://journals.sagepub.com/doi/full/10.1177/0956247812437138). The African Cities Database indexes an "Epworth Ward 7 in situ informal settlement upgrading" record — [African Cities Database](https://african-cities-database.org/urc-record-index/Epworth-Ward-7-in-situ-upgrading/). Neither was confirmed to include downloadable layouts.
- Cape Town reblocking documentation exists as narrative and reports: the SDI blog on the launch of Flamingo Crescent upgrading (2015) — [SDI](https://sdinet.org/2015/02/launch-of-upgrading-at-flamingo-crescent-with-cape-town-mayor-patricia-de-lille/); the WPI Cape Town Project Centre Flamingo Crescent annual report (2013) — [WPI PDF](https://bpb-us-w2.wpmucdn.com/wp.wpi.edu/dist/f/266/files/2013/11/CTPC-Flamingo-Annual-Report-20132.pdf); and WPI pages on reblocking in Mtshini Wam (2012) — [WPI](https://wp.wpi.edu/capetown/projects/p2012/mtshini-wam/mtshini-wam/what-is-reblocking/). These were identified by search only (REPORTED-BUT-UNVERIFIED); any before/after layouts are likely only figures inside the PDFs.
- SDI Know Your City portal: "community-collected slum data from over 7,000 slums in more than 16 countries" and 224 cities. The page states **no downloadable boundaries or layouts, no licence and no API**; contact is info@sdinet.org — [SDI data portal](https://sdinet.org/explore-our-data/)
- KISIP (Kenya): the World Bank ICR and KISIP II framework documents exist — [World Bank ICR](https://documents1.worldbank.org/curated/en/687061598631750150/pdf/Kenya-Informal-Settlements-Improvement-Project.pdf); [KISIP 2](https://www.kisip.go.ke/kisip-2). **No public GIS layout plans were found.**
- Mumbai SRA: the only public geodata found is the 2015 slum-cluster KML (see Q5). **No rehabilitation layout plans in GIS were found.**

### Inferences
- **Status: human "after" plan ground truth is NOT FOUND in reusable GIS form.** The only human-made spatial product in the Brelsford set is Phule Nagar, whose huts were digitized from a 1996 **community-drawn map**. That is a human survey of existing conditions, not a plan.
- **Legal status of the Brelsford/Tsinghua windows is unclear.** The licence fields are blank, there is no repo LICENSE, and Epworth is credited to SDI. The MIT licence in the Tsinghua repo covers software, not SDI's data. Safe practice is to use them for academic, non-redistributive work with citations to Brelsford et al. and SDI, and not to re-upload them as a Kaggle public dataset without permission. Emailing SDI or Brelsford for written permission is the only way to be "certain".
- A realistic ground-truth strategy is to (a) digitize before/after figures from published Cape Town and Epworth reports as a small evaluation set, citing them under fair academic use, or (b) use proxy ground truth such as Epworth's `FRONTAGE` and `NEAR_DIST` attributes, or the existing street network in formal neighbourhoods, as the "human-planned" reference.

### Gaps
- Full text of Brelsford et al. 2018, *Science Advances* ([doi:10.1126/sciadv.aar4644](https://www.science.org/doi/10.1126/sciadv.aar4644)), and Brelsford et al. 2017, "Optimal reblocking as a practical tool for neighborhood development" ([OSTI](https://www.osti.gov/pages/biblio/1394373-optimal-reblocking-practical-tool-neighborhood-development)): both full texts were blocked (403/robots/captcha). I could not confirm whether either paper shows a figure comparing the algorithm with an actual SDI plan. Only the AMS secondary summary was read (no comparison).
- Whether the Epworth_Before extent is Ward 4 or Ward 7 is unresolved: the task brief says Ward 4, while the African Cities Database record found is for Ward 7.
- The iKhayalami and CORC project archives were not searched in depth, and no GIS release was found.

## Q5. Indian and Bengaluru-specific slum data (KSDB, BBMP, Mumbai, Pune)

### Takeaway
Bengaluru has two usable open sources on **OpenCity (data.opencity.in)**. The first is KSDB slum lists plus **BBMP slum polygon and point GeoJSON**, labelled "Other (Public Domain)". The second is a 2011 slum polygon KML from Integrated Design under **CC BY-NC 2.0**. Mumbai has an SRA 2015 slum-cluster KML, also labelled "Other (Public Domain)". Pune's Shelter Associates data appears **view-only**. The dataset listings are VERIFIED; the file contents (polygon counts) are unverified because the proxy blocked downloads.

### Cited Findings
- **"Bengaluru Urban Slums"** (OpenCity): source Government of Karnataka / [KSDB](https://ksdb.karnataka.gov.in/). Resources: List of Slums in Bengaluru Urban 2011 (PDF), Bengaluru Rural 2011 (PDF), **Bengaluru List of Slums with Amenities 2011 (CSV)**, **BBMP Bengaluru Slums Map (GeoJSON, polygons)**, **BBMP Slums Locations (GeoJSON, points)**. Licence: **"Other (Public Domain)"**. Created 25 May 2023, updated **11 Aug 2026** — [OpenCity: bengaluru-urban-slums](https://data.opencity.in/dataset/bengaluru-urban-slums)
- **"Bengaluru Slums Map"** (OpenCity): from Integrated Design, linked to the paper "Identifying a Slums' Degree of Deprivation from VHR Images Using Convolutional Neural Networks". Resource: Bengaluru Slums Map 2011 (**KML**). Described as "approximate locations rather than exact boundaries". Licence: **CC BY-NC 2.0**. Updated 27 Nov 2025 — [OpenCity: bengaluru-slums-map](https://data.opencity.in/dataset/bengaluru-slums-map)
- **"Mumbai – Slum Cluster Map"** (OpenCity): source **SRA** (sra.gov.in). Resource: Slum Clusters Map 2015 (**KML**). Licence: **"Other (Public Domain)"**. Updated 25 Nov 2025 — [OpenCity: mumbai-slum-cluster-map](https://data.opencity.in/dataset/mumbai-slum-cluster-map)
- **Shelter Associates (Pune, PCMC, Sangli-Miraj-Kupwad, Kolhapur, Thane, Navi Mumbai, Panvel and others)**: publishes slum settlement pattern, infrastructure and household maps "validated by the Municipalities" on an interactive portal (app.shelter-associates.org) "for public viewership". **No download formats or licence are stated** — [Shelter Associates spatial data](https://shelter-associates.org/spatial-data-2/)
- Other leads found by search (not opened): a GitHub repo of MCGM spatial datasets — [sanjanakrishnan/mumbai_spatial_data](https://github.com/sanjanakrishnan/mumbai_spatial_data); a blog on obtaining Mumbai slum GIS data — [e-flaneur](https://shriv.github.io/e-flaneur/posts/mumbai-slums/index.html); the 2011 P.K. Das & Associates Mumbai slum map (figure only) — [ResearchGate](https://www.researchgate.net/figure/The-2011-PK-Das-Associates-Slum-Map-of-Mumbai_fig1_361566643); an India open geodata catalogue — [india-geodata](https://yashveeeeeeer.github.io/india-geodata/); a DataMeet thread on BBMP ward boundaries — [DataMeet](https://groups.google.com/g/datameet/c/a-VpOAzWoJA); and the SLUM-i informal-settlement mapping benchmark (arXiv 2602.04525, 2026) — [arXiv](https://arxiv.org/html/2602.04525)

### Inferences
- The **BBMP slum polygons plus the KSDB 2011 amenities CSV** are the strongest local asset. They give government-recognised settlement boundaries and attributes for Bengaluru, which the Brelsford/Tsinghua benchmark lacks entirely. They can be joined with VIDA/Open Buildings footprints and OSM streets to create a Bengaluru reblocking benchmark.
- "Other (Public Domain)" is OpenCity's label. It is not a formal licence text from BBMP or KSDB, so the team should cite OpenCity and BBMP/KSDB and keep a snapshot. The CC BY-NC 2.0 Integrated Design layer is fine for non-commercial student research but cannot be merged into ODbL outputs and relicensed commercially.
- The 2011 vintage means boundaries may not match 2023–2024 building footprints. Expect edge mismatches, and possibly slums that have been rehabilitated or demolished since.

### Gaps
- Polygon counts, CRS and file sizes of the BBMP GeoJSON, Integrated Design KML and SRA KML were not measured because downloads were blocked.
- KSDB's own site was not checked for newer (post-2011) notified slum lists or GIS.
- No Pune slum atlas download or licence was found.

## Q6. Population layers (WorldPop, GHSL) for weighting affected structures

### Takeaway
Both are **VERIFIED-AVAILABLE** at about 100 m. **WorldPop** (2000–2021, CC BY 4.0) and **GHS-POP R2023A** (1975–2030 in 5-year steps, 100 m, free reuse with acknowledgement) are both in the Earth Engine catalog. At 100 m, either should be distributed to buildings (dasymetric allocation by footprint area) to weight individual structures.

### Cited Findings
- WorldPop Global Project (`WorldPop/GP/100m/pop`): **2000–2021**, about **92.77 m** pixels, Random Forest dasymetric method. Licence: "WorldPop datasets are licensed under the **Creative Commons Attribution 4.0** International License" — [Earth Engine catalog: WorldPop](https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop)
- GHS-POP R2023A (`JRC/GHSL/P2023A/GHS_POP`): **1975–2030**, estimates every 5 years to 2020 plus projections for 2025 and 2030, **100 m**, units are inhabitants per cell. Terms: "produced by the European Commission Joint Research Centre as open and free data. Reuse is authorised, provided the source is acknowledged" — [Earth Engine catalog: GHSL](https://developers.google.com/earth-engine/datasets/catalog/JRC_GHSL_P2023A_GHS_POP); product page [GHSL GHS-POP 2023](https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php)
- Million Neighborhoods Africa uses LandScan 2020 (1 km) and WorldPop 2020 constrained (100 m) for block population — [MN Africa download](https://www.millionneighborhoods.africa/download)

### Inferences
- For Bengaluru slums, 100 m cells are coarse: one slum may span only a few cells. The recommended approach is to allocate cell population to buildings by footprint area (or by area × height from Open Buildings 2.5D). An alternative is the KSDB 2011 slum-level household counts if the CSV includes them.
- A newer WorldPop Global2 (2015–2030) release may exist, but it was not confirmed this session.

### Gaps
- The newer WorldPop Global2 release and its licence were not verified.
- The LandScan licence was not checked (it is not open for redistribution historically, but that was not verified here).

## Q7. Practical loading in a free Kaggle notebook

### Takeaway
Kaggle gives **20 GB of auto-saved working disk**, **12-hour** CPU/GPU sessions and **internet access that must be enabled in settings**. City-scale pulls are feasible if the team streams bbox-filtered GeoParquet (VIDA or the cholmes Open Buildings mirror) and OSM for one city, rather than downloading country or S2-cell files. There is a Kaggle "Open Buildings" dataset, but its version and contents are unverified.

### Cited Findings
- Kaggle limits (secondary source): "up to **30 hours per week**" of GPU; "**12 hours** of execution time for CPU and GPU sessions" (9 h for TPU); "**20 gigabytes of auto-saved disk space**"; internet access "must be manually enabled in notebook settings" — [Ultralytics Kaggle guide](https://docs.ultralytics.com/integrations/kaggle). Kaggle's own docs page ([kaggle.com/docs/notebooks](https://www.kaggle.com/docs/notebooks)) did not render for extraction.
- A Kaggle discussion titled "not able to download stuff over 20GB even though the max is 57GB" suggests a larger temporary disk alongside the 20 GB output limit (title only; REPORTED-BUT-UNVERIFIED) — [Kaggle discussion](https://www.kaggle.com/discussions/general/574099)
- Kaggle mirror: an "Open Buildings" dataset by paultimothymooney exists — [Kaggle](https://www.kaggle.com/datasets/paultimothymooney/open-buildings). Its version, coverage and licence could not be read (REPORTED-BUT-UNVERIFIED).
- Cloud-native sources suitable for bbox streaming: VIDA per-country GeoParquet with S2 partitions of at most 20M footprints — [VIDA](https://source.coop/vida/google-microsoft-open-buildings); the Open Buildings v3 GeoParquet mirror with a DuckDB gist — [cholmes](https://source.coop/cholmes/google-open-buildings); the Microsoft `dataset-links.csv` index of per-quadkey files — [Microsoft](https://github.com/microsoft/GlobalMLBuildingFootprints); the Million Neighborhoods Africa ~8 GB Parquet on CloudFront — [MN Africa](https://www.millionneighborhoods.africa/download)

### Inferences
- Recommended Kaggle recipe (not executed here):
  1. `pip install duckdb geopandas osmnx`.
  2. With DuckDB's httpfs and spatial extensions, read only the India S2 partition(s) covering Bengaluru from the VIDA GeoParquet and filter by bbox. Output should be in the tens to low hundreds of MB.
  3. Pull OSM streets for the BBMP boundary via osmnx/Overpass, or a Geofabrik southern-zone extract.
  4. Load the BBMP slum GeoJSON from OpenCity.
  5. Save outputs as GeoParquet to `/kaggle/working`, and publish them as a private Kaggle dataset for reuse across sessions.
- Brelsford/Tsinghua windows are tiny (all Brelsford shapefiles together are under 4 MB) and can be loaded directly from a git clone inside the notebook, without re-hosting them.
- Earth Engine from Kaggle (for 2.5D Temporal, WorldPop, GHSL) needs a Google Cloud project and authentication. Otherwise, download GHSL/WorldPop GeoTIFF tiles directly.

### Gaps
- Kaggle phone verification for internet access and the exact temporary-disk quota were not confirmed from Kaggle's own documentation.
- Actual download size for the Bengaluru bbox from VIDA/Open Buildings was not measured.

## Summary inventory and recommended data stack

### Takeaway
Recommended stack for a Bengaluru-focused team:
- **Buildings:** VIDA Google+Microsoft (ODbL), or Open Buildings v3 (CC BY 4.0) plus Microsoft (CDLA-P 2.0).
- **Streets:** OSM or Overture transportation (ODbL).
- **Settlement boundaries:** BBMP slum polygons and the KSDB 2011 list (OpenCity, "Public Domain" label), with Integrated Design 2011 KML (CC BY-NC 2.0) as a secondary source.
- **Population:** WorldPop 100 m (CC BY 4.0) or GHS-POP 100 m (reuse with acknowledgement).
- **Blocks and k-complexity:** compute with prclz (GPL-3.0). No India MN layer was found.
- **Benchmark:** Brelsford/Tsinghua windows (before-only, licence unstated).
- **Human-plan ground truth:** NOT FOUND in GIS form. It must be digitized from reports or obtained from SDI, CORC or authors.

### Cited Findings
| Item | Status | Access | Size | Licence | Coverage |
|---|---|---|---|---|---|
| Google Open Buildings v3 polygons | VERIFIED-AVAILABLE | GCS S2-L4 CSV.gz; Earth Engine; HDX; Source Coop GeoParquet | 178 GB polygons (global); PMTiles 121.61 GB | CC BY 4.0 **or** ODbL 1.0 | Africa, S & SE Asia (incl. India), LAC — [Google](https://sites.research.google/gr/open-buildings/), [cholmes](https://source.coop/cholmes/google-open-buildings) |
| Open Buildings 2.5D Temporal v1 | VERIFIED-AVAILABLE | Earth Engine | raster, 4 m effective | CC BY 4.0 or ODbL 1.0 | 2016–2023; Africa, S & SE Asia, LAC — [EE](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1) |
| Microsoft Global ML Building Footprints | VERIFIED-AVAILABLE | dataset-links.csv → per-quadkey .csv.gz (GeoJSONL) | ~1.4B buildings | **CDLA Permissive 2.0** | Global incl. India (110M India edits in 2024) — [Microsoft](https://github.com/microsoft/GlobalMLBuildingFootprints) |
| Overture buildings / transportation | VERIFIED-AVAILABLE (licence) | GeoParquet cloud | not measured | ODbL | Global — [Overture](https://docs.overturemaps.org/attribution/) |
| VIDA Google+Microsoft | VERIFIED-AVAILABLE | Source Coop GeoParquet/FGB/PMTiles, per country + S2 | 39.8 TB total, ~2.58B bldgs | ODbL 1.0 | 60 countries incl. India — [VIDA](https://source.coop/vida/google-microsoft-open-buildings) |
| Million Neighborhoods Africa | VERIFIED-AVAILABLE | CloudFront Parquet; per-country; Dataverse; UChicago Knowledge | ~8 GB continent | ODbL (download page) vs CC0 (repository) | Sub-Saharan Africa, 9.8M blocks — [MN](https://www.millionneighborhoods.africa/download), [UChicago](https://knowledge.uchicago.edu/record/16184?ln=en) |
| Million Neighborhoods South Asia/India | NOT FOUND | — | — | — | — |
| prclz | VERIFIED-AVAILABLE | GitHub | code | GPL-3.0 | tool — [prclz](https://github.com/mansueto-institute/prclz) |
| Brelsford topology Data | VERIFIED-AVAILABLE | GitHub | <4 MB total; Epworth 5,918 plots; Phule Nagar 1,178; Cape Town 536 + 431 | **blank / none stated** | Epworth, Khayelitsha, Mumbai + 3 formal cities — [Brelsford](https://github.com/brelsford/topology) |
| Tsinghua windows | VERIFIED-AVAILABLE | GitHub `pretreatment/data` | small | MIT (software); data licence unstated | 4 windows — [Tsinghua](https://github.com/tsinghua-fib-lab/road-planning-for-slums) |
| Human reblocking "after" plans (Epworth, Cape Town, KISIP, SRA) | NOT FOUND (as GIS) | reports and figures only | — | — | — see Q4 sources |
| BBMP slum polygons + KSDB 2011 lists | VERIFIED (listing) | OpenCity GeoJSON/CSV/PDF | not measured | "Other (Public Domain)" | Bengaluru — [OpenCity](https://data.opencity.in/dataset/bengaluru-urban-slums) |
| Integrated Design Bengaluru slums 2011 | VERIFIED (listing) | OpenCity KML | not measured | CC BY-NC 2.0 | Bengaluru — [OpenCity](https://data.opencity.in/dataset/bengaluru-slums-map) |
| SRA Mumbai slum clusters 2015 | VERIFIED (listing) | OpenCity KML | not measured | "Other (Public Domain)" | Mumbai — [OpenCity](https://data.opencity.in/dataset/mumbai-slum-cluster-map) |
| Shelter Associates (Pune etc.) | REPORTED; view-only | web app | — | not stated | Pune, PCMC, others — [Shelter Associates](https://shelter-associates.org/spatial-data-2/) |
| SDI Know Your City | REPORTED; no download found | portal | — | not stated | 7,000+ slums, 16+ countries — [SDI](https://sdinet.org/explore-our-data/) |
| WorldPop 100 m | VERIFIED-AVAILABLE | EE / GeoTIFF | raster | CC BY 4.0 | 2000–2021 global — [EE](https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop) |
| GHS-POP R2023A 100 m | VERIFIED-AVAILABLE | EE / JRC tiles | raster | free reuse with acknowledgement | 1975–2030 global — [EE](https://developers.google.com/earth-engine/datasets/catalog/JRC_GHSL_P2023A_GHS_POP) |
| Kaggle "Open Buildings" mirror | REPORTED-BUT-UNVERIFIED | Kaggle dataset | unknown | unknown | unknown — [Kaggle](https://www.kaggle.com/datasets/paultimothymooney/open-buildings) |

### Inferences
- **Novelty angle:** a Bengaluru benchmark built from BBMP slum polygons, VIDA footprints and OSM streets, with prclz-style k-complexity, appears not to exist publicly. It would be the team's distinctive data contribution beyond the four Brelsford/Tsinghua windows.
- **Licence hygiene:** once OSM or Overture streets are included, publish derived databases as ODbL with attribution to OSM, Google/Microsoft/VIDA, BBMP/KSDB via OpenCity, and WorldPop/JRC. Keep the CC BY-NC Integrated Design layer, and the licence-unstated Brelsford/SDI data, out of any public redistribution.

### Gaps
- There is no confirmed source of human-drawn reblocking plans in vector form. The strongest next steps are direct requests to SDI/CORC (Cape Town), Dialogue on Shelter (Epworth) and the Brelsford/Bettencourt group, plus digitizing figures from the Flamingo Crescent and Mtshini Wam reports.
