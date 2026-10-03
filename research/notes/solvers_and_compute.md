# Compute-feasible methods and free compute for street-access planning (reblocking) in informal settlements, as of 30 Sept 2026

Notes on evidence types:
- **[Verified-web]**: taken from a primary web source (URL given).
- **[Verified-local]**: measured or inspected by this researcher on 2026-09-30 in a sandbox VM with an Intel Xeon @ 2.10 GHz, 2 vCPU, 7 GB RAM, single-threaded runs. Stack: Python 3.12.11, networkx 3.7, igraph 1.0.0, momepy 1.0.0, geopandas 1.2.0, shapely 2.1.2, scipy 1.18.1 (HiGHS via `scipy.optimize.milp`) and libpysal 4.15.0. The prclz repo is at commit 42f5bc4. These are local measurements, so they carry no URL. The code was cloned from the cited repos. Kaggle's CPUs are reported as Xeon-class too, but that is unverified, so treat Kaggle speeds as the same within about 2x.
- **[Secondary]**: an aggregator or blog. **[Estimate]**: a calculation, shown in full.

## Q1. Does prclz still install and run with current Python, igraph, momepy, shapely 2 and geopandas 1.x? What happened to momepy.Tessellation?

### Takeaway
prclz installs (`pip install -e .`) and imports under Python 3.12 with current libraries, but its pipeline fails at runtime in at least four places: momepy 1.0 removed `momepy.Tessellation`; geopandas 1.x rejects `sjoin(op=...)`; Shapely 2 multi-part geometries cannot be iterated; and `.unary_union` is called on a shapely object. Its test suite is broken regardless of versions. prclz's Steiner step also uses an O(T²) Python loop of pairwise shortest paths, which dominates the runtime on large blocks. It is best treated as a reference design to port (its license is GPL-3), not as a dependency.

### Cited Findings
**Repo state [Verified-local, from a clone of https://github.com/mansueto-institute/prclz]**
- The last commit is `42f5bc45`, dated 2021-08-09 ("Merge pull request #19 from mansueto-institute/download_patch"). This matches the team's "last commit Aug 2021". The GitHub page shows 14 stars, 4 open issues and a GPL-3.0 license — [GitHub prclz](https://github.com/mansueto-institute/prclz).
- `setup.py` declares version "0.9.0" and `python_requires=">=3.6"`. Its `install_requires` is unpinned: `Click<8, rtree, shapely, geopandas, geos, momepy, python-igraph, networkx, scipy, pytess, matplotlib, psutil, urlpath, geopy`. Its classifier says "MIT License", which contradicts the GPL-3.0 LICENSE file — [prclz setup.py](https://github.com/mansueto-institute/prclz/blob/master/setup.py).
- `requirements.txt` pins 2021-era versions: `geopandas==0.8.2, momepy==0.4.1, networkx==2.5, numpy==1.20.1, pandas==1.2.2, Shapely==1.7.1, pyproj==3.0.0.post1, Fiona==1.8.18, Rtree==0.9.7`. It also contains an editable `git+git@github.com:...` SSH line — [prclz requirements.txt](https://github.com/mansueto-institute/prclz/blob/master/requirements.txt).
- prclz is **not on PyPI**: `pip download prclz` returns "No matching distribution" [Verified-local].

**Runtime test under current libraries [Verified-local, Python 3.12.11, using the repo's bundled Djibouti example: 3,855 buildings, 540 blocks]**
- `pip install -e ./prclz` succeeded. `import prclz` and `from prclz.reblock import _reblock` succeeded.
- `prclz._parcels.tessellate(...)` fails with `AttributeError: module 'momepy' has no attribute 'Tessellation'` under momepy 1.0.0. The failing call is in `prclz/_parcels.py` line 61: `momepy.Tessellation(bldgs_gdf, unique_id='uID', limit=block).tessellation`.
- `prclz.reblock._reblock.main(...)` (the end-to-end CLI path) fails with `TypeError: sjoin() got an unexpected keyword argument 'op'` under geopandas 1.2.0.
- `reblock()` called directly with the example's MultiLineString parcels fails with `TypeError: 'MultiLineString' object is not iterable` at `_reblock_graph.py:248`. When parcels are passed as a GeoSeries it fails instead with `TypeError: 'MultiPoint' object is not iterable` at `_reblock.py:120`.
- With a monkey-patch restoring Shapely-1 iteration and Multi* input, it then fails with `AttributeError: 'MultiPoint' object has no attribute 'unary_union'` at `_reblock.py:117`.
- With the iteration monkey-patch **and** GeoSeries input, `reblock()` ran successfully on real blocks. Timings are in the table under Q2.
- The bundled `tests/test_reblock.py` fails at import: `cannot import name 'planar_graph' from 'prclz.reblock'`. The module no longer exists.

**How prclz computes the Steiner tree [Verified-local code reading, `prclz/reblock/_reblock_graph.py`]**
- `metric_closure()` loops over `combinations(terminal_vertices, 2)`. For each pair it calls `self.get_shortest_paths(u, v, weights='weight', output='epath')`, which is one Dijkstra per terminal pair (O(T²) Dijkstras driven from Python).
- It then takes `H.spanning_tree(weights='weight')` on the complete terminal graph and unions the stored paths (lines 326–336 and 665–690). This is the classic MST-of-metric-closure 2-approximation, without Kou's final re-MST and pruning steps.
- Building centroids become terminals. Buildings on the block border are dropped because they "have access already". A dummy "outside" node forces a connection to the existing street (`_reblock.py`, steps [1]–[3]).
- The optional width cost is `cost_fn = lambda e: e['eucl_dist']/e['width']` ("use_width: if True, calculates weights as w = distance/width"). This matches the team's description of an optional edge length divided by clearance.

**momepy API change**
- PyPI upload dates [Verified-web, PyPI JSON]: momepy 0.9.0 was released 2024-11-22, 0.10.0 on 2025-04-18, 0.11.0 on 2025-12-23 and **1.0.0 on 2026-07-02**. momepy 1.0.0 declares `requires_python >=3.12` — [PyPI momepy](https://pypi.org/pypi/momepy/json).
- GitHub releases say v0.8.0 was a "major API redesign". Measurement classes were reimplemented as functions based on `libpysal.Graph`, and the legacy class-based API (e.g. `momepy.Tessellation`) was deprecated in favour of `morphological_tessellation()` and `enclosed_tessellation()`, with a migration guide — [momepy releases](https://github.com/pysal/momepy/releases). Caveat: the fetched release-page summary gave release dates that conflict with PyPI (e.g. it listed 1.0.0 as July 2024), so use the PyPI dates above. The exact 0.8.0 date is unverified.
- Tessellation user-guide pages exist for [momepy v0.10 morphological tessellation](http://docs.momepy.org/en/v0.10.0/user_guide/elements/tessellation.html) and [v0.8.1 enclosed tessellation](http://docs.momepy.org/en/v0.8.1/user_guide/elements/enclosed.html).
- [Verified-local] momepy **1.0.0** has no `Tessellation` attribute. Its tessellation functions are `morphological_tessellation`, `enclosed_tessellation`, `verify_tessellation` and `CheckTessellationInput`.
- [Verified-local] momepy **0.11.0** on **Python 3.11** (with geopandas 1.1.4 and shapely 2.1.2) still exposes the legacy `momepy.Tessellation`, and it ran successfully on a toy input.
- [Verified-local] momepy 1.0.0 cannot be installed on Python 3.11 ("requirements are unsatisfiable").

**Current versions of the relevant packages [Verified-web, PyPI JSON, checked 2026-09-30]**

| Package | Latest | Release date | Python |
|---|---|---|---|
| networkx | 3.7 | 2026-09-21 | >=3.12, !=3.14.1 |
| igraph / python-igraph | 1.0.0 | 2025-10-23 | >=3.9 |
| geopandas | 1.2.0 | 2026-09-28 | >=3.11 |
| shapely | 2.1.2 (2.2.0rc1 on 2026-09-21) | 2025-09-24 | >=3.10 |
| libpysal | 4.15.0 | 2026-07-03 | >=3.12 |
| highspy | 1.15.1 | 2026-07-02 | — |
| ortools | 9.15.6755 | 2026-01-14 | — |
| pyscipopt | 6.2.1 | 2026-05-16 | — |
| PuLP | 4.0.0 | 2026-09-25 | >=3.12 |

Sources: [PyPI networkx](https://pypi.org/pypi/networkx/json), [PyPI igraph](https://pypi.org/pypi/igraph/json), [PyPI geopandas](https://pypi.org/pypi/geopandas/json), [PyPI shapely](https://pypi.org/pypi/shapely/json), [PyPI highspy](https://pypi.org/pypi/highspy/json), [PyPI ortools](https://pypi.org/pypi/ortools/json), [PyPI pyscipopt](https://pypi.org/pypi/pyscipopt/json), [PyPI pulp](https://pypi.org/pypi/pulp/json), [PyPI libpysal](https://pypi.org/pypi/libpysal/json).

### Inferences
- Porting prclz takes about five small fixes:
  1. Replace `momepy.Tessellation(...).tessellation` with `momepy.morphological_tessellation(gdf, clip=block)`, or pin momepy<1.0 on Python 3.11.
  2. Replace `sjoin(op=...)` with `predicate=`.
  3. Iterate `.geoms` on Multi* geometries.
  4. Use `union_all()` / `shapely.union_all` instead of `.unary_union`.
  5. Rewrite `metric_closure` to use igraph's C-level `distances()` or networkx Mehlhorn.
- The team's hardest real dependency is the Python version. momepy 1.0, networkx 3.7, libpysal 4.15 and PuLP 4.0 all need Python ≥3.12. If Kaggle's image is on 3.11, pin momepy 0.11.0 (legacy API still present) and networkx 3.6.x.
- GPL-3: code copied from prclz makes the derived code GPL-3. Re-implementing the algorithm (which is textbook) avoids this. This is a licensing inference, not legal advice.

### Gaps
- The contents of prclz's 4 open GitHub issues were not reviewed.
- Kaggle's Python version as of Sept 2026 could not be verified (Kaggle pages were unreadable; see Q4).
- The exact momepy 0.8.0 release date is unverified.
- It was not checked whether `momepy.morphological_tessellation` output exactly matches the legacy `Tessellation` defaults (shrink/segment). Parcel geometry may differ slightly from the published prclz outputs.

## Q2. Steiner tree options and runtimes on graphs of about 100 to 5,000 nodes; is exact solving feasible at block scale?

### Takeaway
networkx's default `steiner_tree(method="mehlhorn")` handles block-scale graphs (about 200 to 11,000 nodes) in 5 to 270 ms per solve on one core, and is about 850 times faster than prclz's pairwise loop at 500 buildings. A naive exact ILP with free HiGHS proves optimality only for about 20 terminals within 2 minutes. The specialised exact solver SCIP-Jack has benchmark evidence for exact solutions at this scale (PACE 2018 Track B: 92/100 instances averaging 1,490 vertices and 606 terminals, within 30 min each), but it needs an academic licence obtained on request.

### Cited Findings
**Heuristic and approximation options**
- The networkx 3.7 docstring for `steiner_tree(G, terminal_nodes, weight='weight', method=None)` says:
  - `"kou"` has runtime O(|S||V|²).
  - `"mehlhorn"` has runtime O(|E| + |V| log |V|) and is the default (`default = 'mehlhorn'`).
  - "All available algorithms produce a tree whose weight is within a (2 − 2/l) factor of the weight of the optimal Steiner tree, where l is the minimum number of leaf nodes across all possible Steiner trees."
  - Source: [networkx steiner_tree docs](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.approximation.steinertree.steiner_tree.html), with the docstring read locally from networkx 3.7 [Verified-local].
- python-igraph 1.0.0 has **no** built-in Steiner tree method. No `Graph` attribute contains "steiner" [Verified-local]. prclz builds its own on top of igraph shortest paths and a spanning tree (see Q1).

**Synthetic block benchmark [Verified-local]**

Setup: N rectangular building footprints (3–7 m sides, randomly rotated) on a jittered 12 m pitch; `momepy.morphological_tessellation(clip=block)` (momepy 1.0.0); a parcel-boundary graph; the block boundary contracted into one "ROAD" terminal; and one terminal per building at the nearest vertex of its own cell. Single core. Times are in seconds.

| Buildings | \|V\| | \|E\| | \|T\| | Tessellation | Mehlhorn (cost) | Kou (cost) | igraph C metric-closure MST | prclz-style pairwise loop | Exact SCF-ILP, HiGHS, 120 s limit |
|---|---|---|---|---|---|---|---|---|---|
| 20 | 204 | 239 | 21 | 0.023 | 0.005 (163.4) | 0.009 (163.4) | 0.002 (163.4) | 0.007 | **10.4 s, optimal 155.2** |
| 50 | 532 | 606 | 51 | 0.038 | 0.008 (397.2) | 0.133 (397.2) | 0.005 | 0.082 | not solved: incumbent 392.3, gap 8.5% |
| 100 | 1,102 | 1,240 | 100 | 0.050 | 0.018 (814.1) | 0.291 (814.1) | 0.014 | 0.562 | not solved: incumbent 805.9, gap 14.0% |
| 200 | 2,235 | 2,486 | 200 | 0.125 | 0.055 (1,746) | 2.06 | 0.058 | 5.31 | — |
| 500 | 5,636 | 6,221 | 497 | 0.274 | **0.111** (4,469) | 24.7 | 0.314 | **93.6** | — |
| 1,000 | 11,288 | 12,408 | 997 | 0.584 | 0.270 (9,248) | >300 (timeout) | 1.64 | — | — |

- Tessellation yields about 11 graph vertices per building in the synthetic blocks.
- Mehlhorn, Kou and the igraph metric-closure MST returned **identical** tree lengths on every instance.
- Empirical scaling from 200 to 500 buildings is about n^0.8 for Mehlhorn, n^2.7 for Kou and n^3.1 for the prclz-style loop.
- At 20 buildings the heuristic was **5.3% above the proven optimum** (163.4 vs 155.2). At 50 and 100 buildings it was 1.2% and 1.0% above HiGHS's best incumbent, but the gaps were unproven.
- The exact model is a single-commodity-flow Steiner arborescence (binary arc variables, continuous flow, `f ≤ |K|·x`) solved by HiGHS through `scipy.optimize.milp`. This formulation is known to be weak. It is the "free ILP" baseline, not a state-of-the-art formulation.

**Actual prclz `reblock()` on real Djibouti example blocks [Verified-local]**

These runs used the Shapely-1 iteration shim described in Q1. Coordinates are lon/lat. The parcels are prclz's own example parcels. In the example data, 196 blocks contain buildings; the median is 7 buildings per block, p90 is 50.5, p99 is 176 and the maximum is 353.

| Buildings in block | Graph \|V\| | \|E\| | Terminals kept | End-to-end reblock time |
|---|---|---|---|---|
| 14 | 283 | 295 | 4 | 0.07 s |
| 26 | 655 | 681 | 10 | 0.19 s |
| 49 | 1,209 | 1,258 | 29 | 0.52 s |
| 85 | 2,274 | 2,366 | 48 | 2.22 s |
| 126 | 2,548 | 2,682 | 79 | 4.02 s |
| 353 | 13,428 | 13,898 | 176 | **92.5 s** |

- Real prclz parcel graphs carry about 20 to 38 nodes per building, which is 2 to 3.5 times denser than the synthetic momepy-1.0 graphs. Blocks with 3 and 7 buildings returned no graph because every building touched the block edge.

**Exact solvers and benchmark evidence**
- In the PACE 2018 Steiner tree challenge, each exact track allowed "30 minutes per instance" — [PACE 2018 report](https://pacechallenge.org/files/PACE18-report.pdf):
  - Track A (exact, few terminals): mean 1,480 vertices, 8,515 edges, 19.4 terminals (median 16).
  - Track B (exact, low treewidth): average 1,490 vertices, 2,847 edges, 606 terminals, treewidth 6–47 (median 19.5).
  - Track C (heuristic): average 27,000 vertices, 48,000 edges, 1,114 terminals.
  - The Track A winner, Iwata & Shigemura, solved "95 out of 100" with an improved Dreyfus-Wagner algorithm. The Track B winner, Koch & Rehfeldt with SCIP-Jack, solved "92 out of 100" using branch-and-cut.
  - Instances are on [GitHub](https://github.com/PACE-challenge/SteinerTree-PACE-2018-instances), and the report is also in [Dagstuhl LIPIcs](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.IPEC.2018.26).
- The SCIP-Jack PACE repo says it "finished 1st place in Track B, 2nd place in Track A, and 3th place in Track C". It builds with cmake against SCIP and SoPlex sources, and recommends the newer version from scipjack.zib.de — [SCIPJack-Steiner-tree-solver](https://github.com/dRehfeldt/SCIPJack-Steiner-tree-solver).
- The SCIP-Jack homepage says:
  - It is "currently the fastest solver for almost all of these fifteen problem classes".
  - It can "typically compute minimum Steiner trees even for large-scale graphs with several hundred thousand edges within minutes".
  - It is distributed under the ZIB Academic License for non-commercial academic use.
  - Version 2.2 (May 2026) added Python/NetworkX and C++ interfaces and is obtained on request from Daniel Rehfeldt.
  - It reads `.stp` and `.gr` inputs.
  - Source: [SCIP-Jack homepage](https://scipjack.zib.de/). This is a vendor claim; independent verification of v2.2 was not possible.
- Related papers (titles and links only; not read in full): [SCIP-Jack at DIMACS 11 workshop](https://dimacs11.zib.de/workshop/GamrathKochMaherRehfeldtShinano.pdf), [SCIP-Jack: a solver for STP and variants with parallelization extensions](https://eprints.lancs.ac.uk/id/eprint/127117/1/gamrath17.pdf) and [SCIP Optimization Suite 8.0](https://arxiv.org/pdf/2303.07101).

### Inferences
- Reblocking graphs are planar, have hundreds of terminals, and have moderate treewidth. They resemble PACE Track B more than Track A, where SCIP-Jack solved 92% within 30 min. Exact optima for a **sample** of blocks (e.g. 20–50 blocks of up to about 500 buildings) look plausible with SCIP-Jack, at perhaps minutes per block and under about 25 core-hours for the sample. This is an estimate that should be tested on 2–3 blocks first.
- A home-made ILP with HiGHS, CBC or CP-SAT is not a realistic exact route beyond about 20–30 terminals unless it uses a directed-cut formulation with separation and reductions, which is essentially re-implementing SCIP-Jack.
- For all bulk processing, use Mehlhorn (networkx), or igraph `distances()` with an MST. The measured approximation gap on small instances (at most about 5%) is well inside the worst-case (2 − 2/l) bound.
- Rewriting prclz's `metric_closure` to one C-level `g.distances(source=T, target=T)` call cut the 500-building Steiner step from 93.6 s to 0.31 s in the synthetic test.

### Gaps
- OR-Tools CP-SAT and PuLP/CBC were not benchmarked. The HiGHS runs used the weak single-commodity-flow model only, and stronger free formulations (multi-commodity flow, directed cut with lazy constraints) were not timed.
- GeoSteiner was not researched. It targets Euclidean and rectilinear Steiner trees in the plane rather than graph Steiner trees, so its relevance is limited. Its licence and runtimes are unverified here.
- SteinLib and DIMACS-11 result tables were not fetched directly.
- SCIP-Jack v2.2 was not installed or run, so its runtime on reblocking graphs is untested.
- Kaggle CPU speed relative to this sandbox's Xeon @ 2.1 GHz is unmeasured.

## Q3. Node-weighted and prize-collecting Steiner variants, and epsilon-constraint or weighted-sum sweeps for bi-objective (length versus displacement) design; free implementations

### Takeaway
A weighted-sum sweep (edge weight = length + λ·displacement) costs one Mehlhorn solve per λ. The full 11-λ sweep on a 500-building block took 2.35 s, and it traces a visible length/displacement front. For exact node-weighted or prize-collecting formulations, SCIP-Jack supports NWSTP, PCSTP, RPCSTP and MWCSP under an academic licence. pcst_fast (MIT) is a fast free Goemans–Williamson prize-collecting heuristic that installs on Python 3.12.

### Cited Findings
- SCIP-Jack's 15 problem classes include the Steiner problem in graphs (SPG), node-weighted STP (NWSTP), prize-collecting STP (PCSTP), rooted PCSTP (RPCSTP), maximum-weight connected subgraph (MWCSP, including rooted and budget-constrained versions), degree-constrained (DCSTP), group (GSTP), hop-constrained directed (HCDSTP) and rectilinear (RSMT) — [SCIP-Jack homepage](https://scipjack.zib.de/).
- pcst_fast solves the "prize-collecting Steiner forest (PCSF) problem on graphs" using a "classical Goemans-Williamson approximation scheme" variant with "nearly-linear time" and a "factor-2 approximation guarantee" — [pcst_fast GitHub](https://github.com/fraenkel-lab/pcst_fast).
  - Its API is `pcst_fast(edges, prizes, costs, root, num_clusters, pruning, verbosity_level)`, installed with `pip install pcst_fast`, under the MIT licence. The latest release is 1.0.10 (2024-01-29).
  - It claims: "On instances with up to 350,000 edges, the algorithm typically runs in under 2 seconds on a standard laptop computer from 2010."
  - [Verified-local] `pip install pcst_fast` and `import pcst_fast` succeeded on Python 3.12.11.

**Measured weighted-sum sweep [Verified-local]**

Setup: synthetic blocks as in Q2; displacement for each edge = number of building footprints intersecting a 2 m half-width buffer (4 m road), computed with vectorised `shapely.buffer` and `STRtree.query(predicate="intersects")`; λ in `linspace(0, 50, 11)`; Mehlhorn per λ. Single core.

| Buildings | \|V\| | Tessellation + synth | Graph build | Displacement calc | 11-λ sweep | **Total per block** | Front: (length m, buildings hit) at λ=0 / λ=25 / λ=50 |
|---|---|---|---|---|---|---|---|
| 50 | 532 | 0.05 s | 0.02 s | 0.008 s | 0.20 s | **0.28 s** | (397, 5) / (425, 3) / (425, 3) |
| 100 | 1,102 | 0.06 s | 0.04 s | 0.014 s | 0.27 s | **0.39 s** | (814, 7) / (842, 6) / (842, 6) |
| 200 | 2,235 | 0.13 s | 0.06 s | 0.025 s | 0.76 s | **0.98 s** | (1,746, 19) / (1,826, 14) / (1,826, 14) |
| 500 | 5,636 | 0.30 s | 0.20 s | 0.092 s | 2.35 s | **2.94 s** | (4,469, 36) / (4,631, 23) / (4,631, 23) |

- On the 500-building block, a 3.6% increase in network length cut buildings hit from 36 to 23 (−36%).
- The front was already saturated at λ = 25 (λ = 25 and λ = 50 gave identical results).

### Inferences
- **Use log-spaced λ** (e.g. 0, 0.1, 0.3, 1, 3, 10, 30), because a linear grid wastes solves once the front saturates.
- A weighted-sum sweep only recovers "supported" points on the convex hull of the front. An epsilon-constraint sweep (minimise length subject to displaced ≤ ε) needs an exact or constrained solver: an ILP with a building-indicator variable per building, or SCIP-Jack's budget-constrained MWCS-type models on small blocks. This is standard multi-objective reasoning; no source was retrieved in this session.
- An edge-additive penalty double-counts a building hit by several edges. Two remedies:
  - Model each building's displacement once, as a node with weight or prize (node-weighted / prize-collecting Steiner).
  - Post-count distinct buildings hit, as the sweep above did for its reported metric.
- pcst_fast fits a "budgeted access" variant, where not every building must be connected: prizes are access value and costs are length plus displacement. Its forest output needs `root` set to the street node to get a single tree.

### Gaps
- No free, maintained Python implementation of an exact node-weighted Steiner solver or of epsilon-constraint network design was found, apart from SCIP-Jack (academic licence, on request).
- No literature source on bi-objective Steiner/reblocking sweeps was retrieved.
- pcst_fast was not benchmarked on reblocking graphs. Its README claim dates from 2010-era hardware.

## Q4. Kaggle limits from official sources (CPU cores and RAM, GPU sessions, session length, Save Version background runs, weekly GPU quota, concurrency, internet, disk)

### Takeaway
The official Kaggle docs page could not be read. It is JavaScript-rendered, WebFetch returned only meta tags, and the research proxy blocked direct requests to kaggle.com with a 403. The numbers below therefore come from secondary sources that quote the docs:
- 12 h per CPU or GPU session (9 h for TPU)
- 30 GPU-hours per week
- 20 GB of persistent `/kaggle/working` disk

CPU core counts and RAM are **conflicting and unverified**. The team should run `nproc`, `python -c "import os; print(len(os.sched_getaffinity(0)))"` and `free -g` in a session and record the date.

### Cited Findings
- The Ultralytics Kaggle integration page quotes the Kaggle limits: GPU "up to 30 hours per week"; "12 hours of execution time for CPU and GPU sessions, 9 hours of execution time for TPU sessions"; "20 gigabytes of auto-saved disk space". It states no CPU core or RAM figures. The page was created 2024-07-17 and recently updated — [Ultralytics Kaggle guide](https://docs.ultralytics.com/integrations/kaggle). [Secondary, quotes official docs]
- A user-compiled knowledge base dated 2025-11-21 (secondary) lists:
  - CPU runtime "2× Intel Xeon CPUs, 32 GB RAM"
  - GPU P100 "1× NVIDIA Tesla P100 16 GB VRAM, 32 GB RAM"
  - T4x2 "2× NVIDIA T4 GPUs (16 GB each), 32 GB RAM"
  - "30 hours for GPUs (shared across P100 and T4x2)" and "20 hours for TPU v3–8"
  - "≈12 hours (CPU/GPU)" per session
  - `/kaggle/working` "around 20 GB"
  - It cites https://www.kaggle.com/docs/notebooks — [HF kaggle_20251121.md](https://huggingface.co/datasets/John6666/knowledge_base_md_for_rag_1/blob/main/kaggle_20251121.md).
- Official Kaggle posts found only by title (content unreadable):
  - [Kaggle product-feedback 361104](https://www.kaggle.com/product-feedback/361104): "[Notebooks update] New GPU (T4s) options & more CPU RAM"
  - [Kaggle product-feedback 302908](https://www.kaggle.com/product-feedback/302908): "[Product Update] Increased session runtimes for notebooks"
  - A secondary post titled "Free 29GB RAM and 4CPU Cores Kaggle GPU Notebooks Update", dated about 2025-11-28 — [lilys.ai note](https://lilys.ai/notes/en/google-tpu-20251128/free-kaggle-gpu-29gb-4-cpu-update); also [Medium: Kaggle's New 29GB RAM GPUs](https://medium.com/@fareedkhandev/kaggles-new-29gb-ram-gpus-the-power-you-need-absolutely-free-b458c3c501ba).
- The official docs page is [kaggle.com/docs/notebooks](https://www.kaggle.com/docs/notebooks), which could not be read (JS-rendered). See also [Kaggle efficient GPU usage docs](https://www.kaggle.com/docs/efficient-gpu-usage).
- Concurrency evidence is title-only: [product-feedback 223728](https://www.kaggle.com/product-feedback/223728), "Unable to quick save GPU notebook, if 2 GPU commits running", and [Kaggle discussion 559947](https://www.kaggle.com/general/559947), "Can We Run Multiple Save Versions Simultaneously on One Account?".

### Inferences
- **Conflict:** "2× Intel Xeon CPUs, 32 GB RAM" (HF KB, Nov 2025) versus the widely repeated "4 CPU cores" and "29 GB RAM for GPU sessions" (late-2025 posts). The planning figure used below is **4 cores per CPU session (range 2–4)** and about 29–32 GB RAM. Halve all Kaggle throughput estimates if `nproc` shows 2.
- The title of post 223728 suggests a cap of about 2 concurrent GPU batch sessions. CPU-session concurrency is unknown.
- CPU-only work does not consume the 30 h/week GPU quota. That quota is described as GPU-specific in the sources above, but no source was found explicitly stating that CPU hours are unlimited.
- "Save Version" (Save & Run All) batch commits run in the background up to the same 12 h limit (inference from the session limits above). Long jobs should checkpoint to `/kaggle/working` (20 GB) and resume in a new session.

### Gaps
- No readable official statement was found for:
  - CPU cores and RAM for CPU sessions
  - CPU and GPU concurrent session limits
  - the idle timeout
  - internet access and phone-verification requirements
  - scratch (non-persistent) disk size
  - the Python version of the current Kaggle image
- Recommend the team capture these in-session and cite the date.

## Q5. Other free or student compute accessible in India in 2026

### Takeaway
- **Colab free:** at most 12 h runtimes, idle timeouts, unpublished and fluctuating limits, no background execution.
- **GitHub Codespaces:** 120 free compute-hours per month on GitHub Free and 180 on Pro. Given core-hour pricing, that is about 60 wall-hours on a 2-core machine (inference).
- **Lightning AI:** free-tier details could not be verified (JS-rendered pages).
- **India's NSM:** runs 37 systems (39 PF) serving over 14,000 users from 260+ institutes. Access is through an institutional-email user portal with institutional verification, and allocation is at C-DAC and host-institute discretion, so undergraduates realistically need a faculty-sponsored account.

### Cited Findings
**Google Colab (official FAQ, undated page, accessed 2026-09-30)** — [Colab FAQ](https://research.google.com/colaboratory/faq.html)
- "in the version of Colab that is free of charge notebooks can run for at most 12 hours"
- "Runtimes will time out if you are idle."
- "dynamic usage limits that sometimes fluctuate… Colab does not publish these limits"
- Free users get "VMs with a standard system memory profile" (no core or RAM figures).
- Background execution is not on the free tier: "Colab Pro+ supports continuous code execution for up to 24 hours".
- Using multiple accounts to bypass restrictions is prohibited.

**GitHub Codespaces (official docs, undated, accessed 2026-09-30)** — [GitHub Codespaces billing](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)
- GitHub Free: "120 hrs" compute and "15 GB-month" storage per month.
- GitHub Pro: "180 hrs" and "20 GB-month".
- Pricing is "2 core" $0.18/h and "4 core" $0.36/h.
- No Codespaces-specific student quota is stated on that page.
- A user reports confusion over units — [community discussion #187484](https://github.com/orgs/community/discussions/187484), "Free tier ran out at 7 units, not 120 listed as free per month".

**Lightning AI**
- The official [billing FAQ](https://lightning.ai/docs/platform/overview/faq/billing) and [students page](https://lightning.ai/docs/platform/overview/setups/academia/students) are JS-rendered and unreadable. A student/academia programme page exists.
- One secondary article is titled "Lightning AI Free Plan: 22 GPU Hours/Month Guide (2026)" — [aicreditmart](https://aicreditmart.com/ai-credits-providers/lightning-ai-free-plan-22-gpu-hours-month-guide-2026/). Its content could not be fetched, so this is unverified.

**National Supercomputing Mission (India)**
- The DST page says NSM serves "academia, researchers, MSMEs, and startups". It reports "37 Supercomputers with cumulative capacity of 39 PF" and "More than 14000 users from 260+ institutes", with three PARAM Rudra systems inaugurated in 2024 — [DST NSM page](https://dst.gov.in/national-supercomputing-mission-1).
- NSM's access page says: "Users register by providing their official / institutional email address, city, and institute name". Users upload ID proof and a User Creation Form for institutional verification at the [NSM user portal](https://services.nsmindia.in/userportal/account). "Allocation will be decided by C-DAC and Host Institute as per their policies." Support is at nsmsupport@cdac.in — [NSM Access to PARAM Systems](https://nsmindia.in/access-to-param-systems/).
- Examples of NSM systems at IISc and IIT Kanpur: [IISc PARAM Pravega](https://www.iisc.ac.in/events/param-pravega-an-nsm-supercomputer-at-iisc/), [IIT Kanpur PARAM Sanganak](https://www.iitk.ac.in/param-sanganak).

### Inferences
- For this CPU-bound workload, Codespaces' free core-hours are a small but steady resource: about 60 h on 2 cores, or about 30 h on 4 cores, per month, if the 120 figure is core-hours. That is consistent with the per-core pricing, but not explicitly confirmed.
- Colab's free CPU runtime adds a second 12-hour notebook, though with unpublished limits.
- NSM is the only route to hundreds or thousands of core-hours (e.g. for RL training). Undergraduates should go through a faculty PI at an institution with an NSM node or an existing NSM account. Eligibility of undergraduates is not stated on the NSM page.

### Gaps
- Not researched in this session, for lack of budget:
  - Google Cloud and AWS education credits for Indian students (e.g. AWS Educate, Google Cloud education programmes)
  - GitHub Student Developer Pack Codespaces benefits
- No verified source was found for Lightning AI's free-tier CPU specs and credits in 2026, or for Colab free-tier CPU cores and RAM.
- NSM's policy on undergraduate accounts, and whether academic access is free, were not stated on the pages read.

## Q6. Estimate: blocks of 50 to 500 buildings per Kaggle CPU hour, and a realistic free compute budget (including the RL comparison)

### Takeaway
With a Mehlhorn-based pipeline including an 11-point displacement sweep, one core processes about 1,200 blocks of 500 buildings or about 9,000 blocks of 100 buildings per hour (measured on synthetic blocks). On a 4-core Kaggle CPU session, after a 5× real-data safety factor, **plan for about 1,000 (500-building) to about 7,000 (100-building) blocks per Kaggle CPU hour with the sweep**. Unmodified prclz-style Steiner computation would manage only about 3 to 40 large blocks per core-hour. RL comparison is feasible only for a few blocks of about 120 nodes or fewer.

### Cited Findings
- Measured full-pipeline time per block, single core, including the 11-λ sweep [Verified-local, Q3 table]: 0.28 s at 50 buildings, 0.39 s at 100, 0.98 s at 200 and 2.94 s at 500.
- Measured prclz `reblock()` (real example blocks, one λ) [Verified-local, Q2 table]: 4.02 s at 126 buildings and 92.5 s at 353 buildings. The prclz-style pairwise-loop Steiner step alone took 93.6 s at 500 synthetic buildings, against 0.111 s for Mehlhorn.
- Real prclz parcel graphs were about 20 to 38 nodes per building, against about 11 for synthetic momepy-1.0 graphs [Verified-local]. Mehlhorn scaled roughly linearly in the synthetic tests.
- Kaggle sessions last 12 h — [Ultralytics Kaggle guide](https://docs.ultralytics.com/integrations/kaggle). Core count (2 vs 4) is unverified; see Q4.
- The team-provided RL cost (Zheng et al., KDD 2023, [repo](https://github.com/tsinghua-fib-lab/road-planning-for-slums)) is 9–66 CPU core-hours per training run for 54–117-node graphs, scaling with nodes^2.3 (from the task brief, not re-measured).

### Inferences
**[Estimate] Classical reblocking throughput**

Step 1 — blocks per core-hour = 3600 / seconds per block, from the measured sweep pipeline:

| Buildings per block | Blocks per core-hour (11-λ sweep) |
|---|---|
| 50 | 3600 / 0.28 ≈ 12,900 |
| 100 | 3600 / 0.39 ≈ 9,200 |
| 200 | 3600 / 0.98 ≈ 3,700 |
| 500 | 3600 / 2.94 ≈ 1,220 |

With a single λ (no sweep), 500-building blocks take about 0.30 + 0.20 + 0.09 + 0.21 ≈ 0.8 s, or about 4,500 per core-hour.

Step 2 — real data adds file I/O, invalid footprints, CRS work and 2–3.5× denser graphs. Apply a **5× safety factor**.

Step 3 — use `multiprocessing` across blocks on 4 cores (×4). The resulting planning figures, with the 11-λ sweep:

| Buildings per block | Kaggle 4-core CPU hour | 12 h session |
|---|---|---|
| 50 | ≈ 10,000 | ≈ 120,000 |
| 100 | ≈ 7,400 | ≈ 88,000 |
| 200 | ≈ 3,000 | ≈ 35,000 |
| 500 | ≈ 1,000 | ≈ 12,000 |

Halve these figures if a session has 2 cores.

Step 4 — the comparison with unported prclz Steiner logic. At the 353-building real block (92.5 s for one λ), throughput is about 39 blocks per core-hour, and about 3.5 blocks per core-hour with an 11-λ sweep. That is roughly 300–350× slower, so replacing `metric_closure` is the single most important engineering change.

**[Estimate] Exact validation sample.** If SCIP-Jack solves block instances in about 1–30 min each (from PACE Track B evidence, untested here), 50 blocks cost about 1–25 core-hours. That fits in one or two Kaggle sessions, if SCIP-Jack can be built there. A naive HiGHS ILP is only usable up to about 20 terminals.

**[Estimate] RL comparison budget (nodes^2.3 scaling from the team's 117-node / 66 core-hour point)**
- 200 nodes: 66 × (200/117)^2.3 ≈ 66 × 3.4 ≈ **230 core-hours**
- 500 nodes: 66 × (500/117)^2.3 ≈ 66 × 28 ≈ **1,860 core-hours**
- A 117-node run of 66 core-hours needs at least 16.5 h on 4 perfectly parallel cores, so it spans at least 2 Kaggle 12-hour sessions with checkpointing. If training is effectively single-threaded, it needs about 66 h, or 6 sessions.
- A 54-node run of 9 core-hours fits in one session.
- Realistic free budget: RL on **2–4 small blocks (≤ about 120 nodes)**, with ≥200-node blocks only via NSM/faculty HPC.

**Recommended stack** (from the evidence above)
1. **Parcels:** `momepy.morphological_tessellation` (momepy 1.0 on Python ≥3.12), or momepy 0.11.0 with the legacy `Tessellation` if the platform has Python 3.11. Use `enclosed_tessellation` if street-network enclosures are used.
2. **Graph and costs:** shapely 2 vectorised ops. Compute the displacement penalty with `shapely.buffer` plus `STRtree.query`, and count distinct displaced buildings.
3. **Solver for bulk runs:** `networkx.algorithms.approximation.steiner_tree(method="mehlhorn")`, or an igraph `distances()` + MST port of prclz's logic. Parallelise per block with `multiprocessing`.
4. **Bi-objective:** a weighted-sum sweep with log-spaced λ for all blocks. Run epsilon-constraint or exact runs on a sample with SCIP-Jack (NWSTP/PCSTP/budgeted MWCS, academic licence on request), or with a small HiGHS ILP for ≤ about 20 terminals.
5. **Prize-collecting variant:** `pcst_fast` (MIT, pip-installable on Python 3.12).
6. **RL:** only a handful of blocks of ≤ about 120 nodes on Kaggle, with checkpointing across 12 h sessions. Larger ones need NSM or faculty HPC.

### Gaps
- All throughput numbers come from synthetic blocks plus prclz's Djibouti sample, on a 2.1 GHz Xeon sandbox. Kaggle hardware speed, Kaggle core count, and data-loading overhead for real footprint datasets (e.g. Google Open Buildings or Overture Maps) were not measured. The 5× safety factor is a judgement, not a measurement.
- Multiprocessing scaling efficiency on Kaggle was not measured.
- Whether the Zheng et al. RL code parallelises across cores, which determines wall-clock time per session, was not checked.
- SCIP-Jack buildability on Kaggle, and its licence terms for student use, were not verified.
