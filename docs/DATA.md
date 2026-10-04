# Data stack

| Layer | Source | Licence | Use | Status |
|---|---|---|---|---|
| Benchmark windows | Tsinghua repo `pretreatment/data/*.shp`, `data/*.mg` | none stated for data | R1 — cite, **do not re-host** | verified |
| Full layouts | github.com/brelsford/topology `Data/` (Epworth_Before 5,918 plots; Phule_Nagar_v6 1,178; CapeTown 536; CapeTownSouth 431) | blank; Epworth credited to SDI | R1/R2 — **do not re-host**; ask SDI | verified |
| Footprints (primary) | VIDA Google+Microsoft merge, source.coop/vida/google-microsoft-open-buildings (GeoParquet, per country/S2 cell) | ODbL 1.0 | R3 | verified |
| Footprints (alt) | Google Open Buildings v3 (CC BY 4.0 or ODbL); Microsoft GlobalMLBuildingFootprints (CDLA-Permissive-2.0; 2024 India update) | as listed | footprint-source sensitivity | verified |
| Streets / blocks | OpenStreetMap via osmnx; Overture transportation | ODbL | block boundaries | verified |
| Bengaluru slums | data.opencity.in/dataset/bengaluru-urban-slums (BBMP polygons, KSDB 2011 CSV) | "Other (Public Domain)" label | select R3 blocks | listing verified, contents unchecked |
| Avoid in releases | Integrated Design Bengaluru slum map (CC BY-NC 2.0) | non-commercial | internal only | — |
| African blocks + k | millionneighborhoods.africa/download (~8 GB Parquet, per-country files); Harvard Dataverse doi:10.7910/DVN/DQY54U | treat as ODbL | Freetown comparison | verified |
| Population | WorldPop 100 m (CC BY 4.0); GHS-POP R2023A 100 m | open w/ attribution | residents in right-of-way (allocate by footprint area) | verified |

## Recovered coordinate systems of the Tsinghua/Brelsford windows (no .prj shipped)
- Epworth: WGS84 UTM 36S (EPSG:32736) → −17.877, 31.167. Confirmed by upstream .prj.
- CapeTown1/2: Transverse Mercator, central meridian 19°E, Hartebeesthoek94 (plain TM, negative coords) → −34.023, 18.654.
- india: Web Mercator (EPSG:3857) → 19.049, 72.934 (Mankhurd–Govandi). Inferred; probably Brelsford's Phule Nagar.
- The `.mg` graphs are rebased to local units (0–3.5); use the shapefiles for geolocation.

## Known data risks
- ML footprints merge contiguous shack roofs; Microsoft reports recall 70–86% by region → week-6 audit.
- BBMP slum boundaries are 2011; buildings are 2023–24.
- Upstream Brelsford data predates July 2015; Open Buildings imagery is years later (temporal confound).
- No public GIS dataset of human "after" reblocking plans exists. Do not design anything that needs one.

## VIDA layout (verified 4 Oct 2026)
`https://data.source.coop/vida/google-microsoft-open-buildings/geoparquet/by_country_s2/country_iso={ISO}/{S2_ID}.parquet`
(signed 64-bit S2 ids; India = 198 files). Columns: `bf_source` (`google`/`microsoft`), `confidence`,
`area_in_meters`, `geometry` (EPSG:4326), `bbox` struct → DuckDB reads only matching row groups. Listing needs a
User-Agent header (default Python UA gets 403). Test bbox in Koramangala (77.615–77.622 E, 12.935–12.942 N):
2,030 footprints (1,951 Google, 22 Microsoft after cleaning), 106 OSM drive blocks.

## Pulling data on Kaggle
- Turn on Internet in notebook settings. Working disk ~20 GB; 12 h sessions.
- Query VIDA GeoParquet with DuckDB using a bounding box; never download whole countries.
- Read Million Neighborhoods per country. Cache intermediates as a private Kaggle dataset.
- Always reproject to a metric UTM CRS before tessellating or buffering (Bengaluru: EPSG:32643).

## Bengaluru slum footprint audit (4 Oct 2026; `scripts/slum_audit.py` → `results/r3/bengaluru_slum_audit.csv`)
- BBMP polygons (OpenCity): 509 slums, 1,057 ha. VIDA footprints inside: 84,050 (99% Google), median 82/ha, median 49 m².
- KSDB 2011 households join by name is weak: 157 duplicated names; 15 unique matches, 13 with plausible density.
  On those, footprints per household: median 0.24 (IQR 0.16–0.73) — about 4 households per footprint.
- OSM buildings in Bengaluru slums are far from complete (e.g. Rajgopal Nagar 79 OSM vs 1,184 VIDA) → not a referee.
- Kibera core (36.782–36.795 E, 1.308–1.316 S; 128 ha, community-mapped OSM): VIDA 8,163 vs OSM 5,285 (1.54×),
  median 55 vs 65 m²; some compounds blobbed in VIDA, no systematic undercount.
- Gate implication: count criterion (sources within 2×) passes where a referee exists; footprint ≠ household. Needs the
  imagery check on 3 slums before week 6; report households (KSDB allocated over footprints) alongside structures.
