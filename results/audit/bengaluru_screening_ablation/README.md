# Bengaluru street-connection and screening comparison

This exploratory comparison uses frozen vectors for Sri Ram Nagar and JCW Nagar. Each site is run with the same medial candidate graph, nominal widths, footprint exclusions, frontage rule, solver budget and thread count. The configurations are:

1. **Boundary roots** use the study perimeter as a connection reference.
2. **Mapped streets, vehicle screening off** use mapped streets and the mapped workflow's frontage and route checks.
3. **Mapped streets, vehicle screening on** also apply the vehicle checks, including walking-only fallback when appropriate.

The first comparison changes the connection model and the associated mapped-mode rules. The second comparison holds those rules fixed and changes the vehicle screening setting. The JSON records solver status and measured results separately for each configuration.

| Site | Configuration | Vehicle length (m) | Walking length (m) | Unserved frontage | Outcome |
| --- | --- | ---: | ---: | ---: | --- |
| Sri Ram Nagar | Boundary roots | — | — | — | Infeasible |
| Sri Ram Nagar | Mapped, screen off | 77.7 | 105.3 | 10 | Partial |
| Sri Ram Nagar | Mapped, screen on | 0 | 161.3 | 11 | Partial, walking only |
| JCW Nagar | Boundary roots | — | — | — | Infeasible |
| JCW Nagar | Mapped, screen off | 128.5 | 130.7 | 55 | Partial |
| JCW Nagar | Mapped, screen on | 0 | 225.4 | 55 | Partial, walking only |

All nonempty mapped proposals had zero measured footprint overlap and every proposed component had a mapped street contact under the check below. An infeasible configuration produced no route to assess. These outcomes address the tested candidate graph and the specified footprint exclusions.

The geometry check reconstructs components from the exported centerlines. A component has a mapped contact if a centerline vertex is within 0.01 m of a mapped street. This is a geometric check on the input snapshot. It does not establish actual street access, usable width, legal passage, or driveway and building entrance locations.

## Reproduce

Use the planner revision, package versions and input SHA-256 values in `comparison.json`. The input filenames below refer to local snapshots. This directory does not contain the source vector datasets.

```powershell
python tools/reporting/compare_mapped_layouts.py `
  --footprints data/raw/bengaluru/vida_candidates_imagery_check.geojson `
  --boundaries data/raw/bengaluru/slum_candidates_imagery_check.geojson `
  --streets data/cache/streets_drive_63aae7a1508f.parquet `
  --screening-ablation --preserve-footprints --no-pdf `
  --out results/audit/bengaluru_screening_ablation/comparison
```

- Street geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- Footprints are from a local export attributed to the [VIDA Google–Microsoft dataset](https://source.coop/vida/google-microsoft-open-buildings/README.md).
- Study outlines are associated with the [OpenCity Bengaluru slum boundary collection](https://data.opencity.in/dataset/bengaluru-urban-slums).

The exact upstream acquisition dates for these local snapshots are unverified. The hashes identify the files actually used.
