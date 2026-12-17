# Connecting Proposed Roads and Walking Paths to Mapped Streets in Informal Settlements

## Abstract

An access plan can appear to serve an entire settlement when the planner treats its boundary as a street. We compare boundary-rooted reblocking with a workflow that uses mapped street connections, distinguishes vehicle corridors from walking paths, and screens vehicle maneuvers. Matched panels for Sri Ram Nagar and JCW Nagar in Bengaluru show the existing network and the proposed rights-of-way. The boundary-rooted baseline proposes vehicle corridors in both cases. With mapped streets and vehicle screening enabled, the workflow rejects both proposed spines on geometric grounds and returns partial walking-only layouts, with two and fifteen frontage targets unserved, respectively. The maps show how these planning assumptions change the location and mode of proposed routes and expose residual access gaps for site review.

**Keywords** Informal settlements, reblocking, street connectivity, pedestrian access, spatial decision support

## 1. Introduction

Reblocking changes how people reach their homes and how public services can enter a neighborhood. In dense settlements, the location of a new corridor matters as much as its length. A line that meets the study boundary can still stop short of a street, and widening a pedestrian connection to carry vehicles can increase footprint overlap. The planning question is where a new route can tie into the existing network, which mode it can serve, and which access gaps remain.

Brelsford et al. (2019) formulate access improvement as a network design problem. Zheng et al. (2023) use a learned planner to generate road layouts on parcel graphs. This study examines a complementary question through mapped case comparisons. How does a plan change when street contacts must come from mapped geometry and proposed vehicle corridors undergo geometric screening?

## 2. Data and comparison design

The study uses two Bengaluru demonstration areas, Sri Ram Nagar and JCW Nagar. The inputs are VIDA-derived footprint polygons, study boundaries, and cached OpenStreetMap drive-network geometry in UTM zone 43N (EPSG:32643). Each area's inputs are held fixed across its paired comparison. The areas were selected because frozen vector layers were available.

For each area, both workflows use the same wall-sampled medial candidate graph, nominal widths, optimization weights, per-solve time limit and frontage target rule. The boundary-rooted baseline uses the study perimeter as the street reference. The mapped workflow uses eligible street geometries as potential connections and screens the proposed vehicle alignment. The paired comparison evaluates those changes together. An intermediate configuration with mapped roots and vehicle screening disabled can isolate the contribution of the maneuver screen.

## 3. Planning method

The planner builds a graph of potential corridors from Voronoi ridges sampled around building boundaries. The mapped mode searches for contacts with the existing street network. Short new connectors, where present, enter the route geometry and cost. The optimization first selects a 4 m vehicle spine and then adds 1.5 m walking paths. Costs include selected corridor length, footprint overlap and turns. Footprint overlap measures plan-view intersection with mapped structures. It does not measure household displacement.

The vehicle screen considers bends, junctions, dead ends and swept-footprint impacts under the chosen vehicle parameters. If the proposed spine fails the screen, the workflow can return a mapped walking-only proposal. Unserved targets remain visible in the reported outcomes. Entrances were unavailable in these case inputs, so access is assessed through modelled parcel frontage. Solver status and any optimality gap apply to the graph and model for each stage.

## 4. Layout comparison

![Paired plan maps for Sri Ram Nagar and JCW Nagar](../results/figures/mapped_layout_comparison.png)

**Figure 1.** Existing conditions, boundary-rooted proposals and mapped-street proposals on the same extent for each site. Colored polygons show proposed rights-of-way at their nominal widths. The map shows model outputs on frozen vector inputs. Street geometry is from OpenStreetMap contributors. Footprints are from the VIDA-derived case inputs.

In **Sri Ram Nagar**, the boundary-rooted layout proposes two groups of vehicle corridors near the middle of the study area. The screened layout replaces those corridors with walking links around several sides of the central footprint clusters. The proposed mapped spine failed bend, junction and dead-end checks. The walking-only plan leaves two of the 45 footprint frontage targets unserved.

In **JCW Nagar**, the baseline places several short vehicle corridors within a narrow strip bounded by streets. Under mapped street connections and vehicle screening, the resulting walking paths extend along more of the strip. The proposed mapped spine failed bend and junction checks. The walking-only solve retained an incumbent at the 20-second limit, with a 4.7% objective gap and 15 of 126 footprint frontage targets unserved.

Neither case produced a screened vehicle spine under the tested setup. The outputs identify which vehicle proposals the workflow rejected and show the walking links it could still propose. Some mapped streets cross footprint polygons in the inputs. These locations require review of layer alignment and street continuity before the proposed tie-ins can support a feasibility claim.

![Close-ups of proposed street contacts and access gaps](../results/figures/mapped_layout_comparison_street_contacts.png)

**Figure 2.** Proposed walking links at a mapped street in each area. Markers identify selected centerline vertices within 0.01 m of a mapped street in the frozen vectors. Marker color distinguishes contacts inside and outside a mapped footprint. Magenta building outlines identify modelled frontage targets left unserved. Each close-up prioritizes a contact outside a footprint on the longest available route component. The contacts remain candidates for site verification.

The geometry check reconstructed connected components from the exported centerlines without relying on the solver's street-root labels. It found a mapped street contact for all eight walking components in Sri Ram Nagar and all eighteen in JCW Nagar. None of the marked contact points lay inside the supplied building polygons. This check establishes agreement between the proposed centerlines and the input vectors at the selected locations. A point outside a footprint can still have an obstructed or too-narrow approach, and the check does not establish whether the mapped street is passable on the ground.

### Keeping proposed corridors clear of mapped buildings

We reran the mapped workflow with all footprint polygons as hard obstacles. Both walking proposals then had zero footprint overlap. All five walking components in Sri Ram Nagar and all fifteen in JCW Nagar still reached a mapped street in the centerline check. The number of unserved frontage targets increased from 2 to 11 of 45 and from 15 to 55 of 126, respectively. Both proposed vehicle spines failed the vehicle screen in this run as well. The comparison shows where protecting every footprint limits the routes the planner can propose. The study does not establish whether an alternative vehicle alignment exists outside the candidate graph.

![Effect of excluding routes that touch mapped building footprints](../results/figures/footprint_protected_layouts.png)

**Figure 3.** Layouts when the mapped workflow excludes corridors whose full nominal right-of-way intersects a mapped footprint. The baseline retains the original boundary-rooted configuration.

## 5. Discussion and limitations

The drive-network layer describes mapped streets. At-grade access, legal passage, surface condition, width and loading at the street connections require independent checks. Building polygons and modelled parcel frontage do not locate doors. The vehicle screen is a planar geometric diagnostic with selected vehicle parameters. Road grades, levels, drainage, services, land tenure and consultation remain necessary parts of engineering and community review. The two available cases illustrate planning decisions and failure modes. A broader evaluation would select cases independently of the final layout and review potential street connections and entrance routes with local evidence.

## Reproducibility

The figure generator records the source commit, hashes of the three input layers, stage outcomes and vehicle-screen output. The results can be regenerated from the matching local snapshots using the project environment.

| Input used in the run | Source and provenance |
| --- | --- |
| `vida_candidates_imagery_check.geojson` | VIDA-derived footprint export. The upstream [VIDA Google–Microsoft dataset](https://source.coop/vida/google-microsoft-open-buildings/README.md) lists ODbL 1.0. The exact snapshot and extraction date of this local export remain unverified. |
| `slum_candidates_imagery_check.geojson` | Local study outlines associated with the [BBMP Bengaluru slum boundary collection](https://data.opencity.in/dataset/bengaluru-urban-slums), listed as public domain by the catalog. The exact local export date and any outline edits remain unverified. |
| `streets_drive_63aae7a1508f.parquet` | Cached drive network from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. The local file identifies the exact geometry used through its hash. The source snapshot date remains unverified. |

```powershell
.venv/Scripts/python.exe tools/reporting/03_compare_mapped_layouts.py --footprints data/raw/bengaluru/vida_candidates_imagery_check.geojson --boundaries data/raw/bengaluru/slum_candidates_imagery_check.geojson --streets data/cache/streets_drive_63aae7a1508f.parquet --out results/figures/mapped_layout_comparison
```

## References

Brelsford, C., Martin, T., & Bettencourt, L. M. A. (2019). Optimal reblocking as a practical tool for neighborhood development. *Environment and Planning B: Urban Analytics and City Science*. https://doi.org/10.1177/2399808317712715

Zheng, Y., Su, H., Ding, J., Jin, D., & Li, Y. (2023). Road planning for slums via deep reinforcement learning. *Proceedings of the 29th ACM SIGKDD Conference on Knowledge Discovery and Data Mining*. https://doi.org/10.1145/3580305.3599901
