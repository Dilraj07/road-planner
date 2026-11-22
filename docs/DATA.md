# Data Stack & Benchmark Portfolio

**Updated 22 Nov 2026** (Incorporating Curated Ground-Truth Datasets & 4-Rule Feasibility Filtering).

---

## 1. 3-Tier Real-World Benchmark Portfolio

Per `docs/audits/real_world_feasibility_clean_datasets_gap_first_reblocking_guide.md`, the pipeline uses a 3-tier benchmark portfolio combining community-digitized ground truth with strictly filtered municipal blocks:

| Tier | Location & Source | Real-World Suitability | Target Neighborhoods | Metric UTM CRS |
|---|---|---|---|---|
| **Tier 1 (Gold Ground Truth)** | **Dar es Salaam — Ramani Huria (Tanzania)** | Over 300,000 community-mapped dwellings, drainage channels, clinics, and interior footpaths with genuine high-density landlocked fabric. | **Tandale**, **Kigogo**, **Msimbazi Valley** | `EPSG:32737` (UTM 37S) |
| **Tier 1 (Gold Ground Truth)** | **Nairobi — Map Kibera & Mathare (Kenya)** | Human-digitized shacks, exact pedestrian alleyways, and civic amenity tags (`amenity`, `school`, `water_point`). | **Kisumu Ndogo**, **Kianda**, **Soweto East**, **Mathare 4A** | `EPSG:32737` (UTM 37S) |
| **Tier 2 (Active Reblocking)** | **Cape Town Informal Settlements (South Africa)** | City of Cape Town open GIS portal with verified dwelling footprints and fire-risk overlays; directly grounds KDD CapeTown 1 & 2. | **Imizamo Yethu**, **Monwabisi Park**, **Khayelitsha (Enkanini)** | `EPSG:32734` (UTM 34S) |
| **Tier 2 (High-$k$ Blocks)** | **Million Neighborhoods (`prclz`) Blocks** | Pre-computed block complexity ($k$-depth) across sub-Saharan Africa. Isolates the top 5% most landlocked blocks ($k \ge 5$). | **Freetown (`EPSG:32628`)**, **Monrovia (`EPSG:32629`)**, **Lusaka (`EPSG:32735`)** | City UTM |
| **Tier 3 (Filtered Slums)** | **Bengaluru 4-Rule Filtered Hero Blocks** | Screened through Arya's 4-rule physical feasibility gate (paved lane filter, depth, anti-blob area, and orientation entropy). | **Priyanka Nagar**, **Vinobha Nagar**, **Appajappa Garden** | `EPSG:32643` (UTM 43N) |

---

## 2. Spatial Data Sources & Licensing

| Layer | Source | License | Usage | Status |
|---|---|---|---|---|
| Ground Truth Sites | Humanitarian OpenStreetMap / Ramani Huria / MapKibera | ODbL 1.0 | Real-world benchmark evaluation (`data/clean_sites/`) | Verified |
| Benchmark Windows | Tsinghua repo (`pretreatment/data/*.shp`) | Research use | R1 benchmark baseline (Epworth, CapeTown1/2, India) — cite, do not re-host | Verified |
| Footprints (Primary) | VIDA Google + Microsoft Open Buildings | ODbL 1.0 | Settlement structure polygons | Verified |
| Streets & Blocks | OpenStreetMap via `osmnx` | ODbL 1.0 | External perimeter street boundaries | Verified |
| Bengaluru Slums | BBMP via OpenCity (`bengaluru-urban-slums`) | Public Domain | Administrative slum boundaries for eligibility filtering | Verified |
| African Blocks + $k$ | Million Neighborhoods Project (`prclz`) | Treat as ODbL | Sub-Saharan high-complexity street blocks | Verified |

---

## 3. Verified Coordinate Reference Systems (CRS)

* **Freetown, Sierra Leone:** **`EPSG:32628` (WGS 84 / UTM Zone 28N)**.  
  *(Note: Corrected from erroneous `EPSG:32737` in earlier documentation; verified in `src/data_loader.py` and `tests/test_crs_integrity.py`).*
* **Dar es Salaam, Tanzania:** **`EPSG:32737` (WGS 84 / UTM Zone 37S)**.
* **Nairobi, Kenya:** **`EPSG:32737` (WGS 84 / UTM Zone 37S)**.
* **Cape Town, South Africa:** **`EPSG:32734` (WGS 84 / UTM Zone 34S)**.
* **Bengaluru, India:** **`EPSG:32643` (WGS 84 / UTM Zone 43N)**.
* **Epworth, Zimbabwe:** **`EPSG:32736` (WGS 84 / UTM Zone 36S)**.

---

## 4. Physical Feasibility Filtering (The 4-Rule Gate)

Raw administrative polygons often contain already-paved neighborhoods or merged satellite masks. All blocks must pass the 4-rule gate (`src/site_eligibility.py`):
1. **Rule 1 (Paved Access Exclusion):** Excludes blocks with $>80\,\text{m/ha}$ internal paved lanes or $>70\%$ buildings within $15\,\text{m}$ of existing vehicular roads.
2. **Rule 2 (Genuine Landlocked Deficit):** Requires $N \ge 20$ buildings, $k_{\max} \ge 3$, and $\ge 30\%$ buildings at $k > 1$.
3. **Rule 3 (Footprint Anti-Blob Filter):** Median building area $\le 120\,\text{m}^2$; giant merged polygons ($>300\,\text{m}^2$) must account for $\le 15\%$ of total count.
4. **Rule 4 (Informal Morphology & Entropy):** Building coverage density $\rho \ge 0.20$ and orientation Shannon entropy $H_\theta \ge 1.2$.
