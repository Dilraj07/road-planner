# Audit Report: Displacement-aware Reblocking

| | |
|---|---|
| **Repository** | `github.com/Dilraj07/road-planner` (private), branch `main` at commit `f7b2027` (merged 5 Nov 2026) |
| **Reference paper** | Zheng, Su, Ding, Jin & Li, "Road Planning for Slums via Deep Reinforcement Learning", KDD 2023 (arXiv 2305.13060, v3 HTML) |
| **Audit date** | 12 Nov 2026 |
| **Mode** | Strictly read-only (repository cloned into a temporary folder; no file in the repo or the work folder was changed) |

---

## Verdict

The core code is mostly sound. The exact Steiner MILP is correct. The R1 adapter scores plans with the Tsinghua evaluator, so NR, AD and SC match the paper's definitions, and the DRL rerun reproduces the paper reasonably well.

However, the manuscript in the repository (`docs/CONFERENCE_PAPER.md`) is **not supported by the repository's own results**:

- Most of its R1 and Bengaluru numbers appear in no committed CSV or JSON.
- Its Bengaluru section uses an old partial run.
- Its exact-vs-DRL comparison is not like-for-like.
- It breaks the project's own wording rules.

No synthetic, demo or mock data feeds any committed result; the problems are hand-typed and hardcoded numbers. The Freetown R3 results are internally sound (section 6). Their main caveat is that solved blocks hold about 37% of the footprints loaded.

---

## 1. Scope and method

- **Code read:** `src/reblock_core.py`, `src/exact_steiner.py`, `scripts/r1_windows.py`, `scripts/r2_exact_fronts.py`, `scripts/r3_slums.py`, `scripts/analyze_r3.py`, `tools/reporting/explainability_analysis.py`, `tools/reporting/make_r3_preview.py` and `tools/kaggle/build_kaggle_drl_transfer_notebook.py`.
- **Results checked:** every committed file under `results/r1`, `results/r2` and `results/r3`, plus `results/explainability_summary.json`.
- **Recomputed:** aggregates were recomputed with pandas from the committed CSVs and compared with the manuscript and the summary files.
- **Paper:** the reference paper is not in the repository. It was read from arXiv v3 (HTML). The KDD camera-ready may differ slightly (unverified).

---

## 2. What the reference paper does (for comparison)

| Item | Zheng et al. (2023) |
|---|---|
| **Road model** | Zero-width line segments along the spacing between places (§2, App. A.3). No width and no demolition cost; houses are avoided by construction. |
| **Objective** | Connect every place to the road system, minimise travel distance between place pairs, and minimise construction cost (§2). |
| **Metrics (§4.1)** | **NR:** road segments used to reach universal connectivity. **AD:** average distance between any pair of places over the road network. **SC:** sum of segment costs (length) of all planned roads. Lengths are normalised (§3.2). |
| **Budget and stopping** | Budget = 50% of candidate segments (§4.2). Planning continues after connectivity (Stage II reduces travel distance) until the budget is used up (App. E.3). |
| **Data (Table 2)** | Harare (32 places / 85 segments), Cape Town A (34 / 91), Cape Town B (59 / 164), Mumbai (92 / 208), from Brelsford et al. 2018. |
| **Splits** | No train/test split. One model per slum. Transfer test = pre-train on Harare and fine-tune on Cape Town (§4.4). |
| **Baselines** | Random, Greedy-A/C, MST, GA-G, GA-S, HS-MC, GAN, VAE. No Steiner tree. |
| **Seeds** | None reported; no variance or error bars. |

**Paper Table 3, DRL-GNN row (NR / AD / SC):**

| Window | NR / AD / SC |
|---|---|
| Harare | 9 / 0.50 / 4.60 |
| Cape A | 13 / 0.93 / 8.24 |
| Cape B | 31 / 1.51 / 15.62 |
| Mumbai | 29 / 1.51 / 22.82 |

The repo's constants in `scripts/r1_windows.py:49-50` match these exactly. **Verified.**

---

## 3. Findings in order of severity

### CRITICAL

#### C1. Manuscript Table 1 (exact vs DRL) has no source in the repository

`docs/CONFERENCE_PAPER.md:132-139` against `results/r1/r1_windows.csv`, width 4 m:

| Window | Manuscript: exact Steiner | Repo: shortest Steiner | Repo: fewest-structures Steiner |
|---|---|---|---|
| Epworth | 184.2 m, 12 hit, 1 severe, 1.2 s | 136.3 m, no structure metric (places are plots, `r1_windows.py:16-17`), 0.3 s | not run |
| CapeTown1 | 312.8 m, 28 hit, 3 severe, 4.6 s | 43.8 m, 17 hit, 0.7 s | 50.2 m, 13 hit, 82.7 s, Optimal |
| CapeTown2 | omitted | 103.9 m, 37 hit, 2.6 s | 115.6 m, 25 hit, 409 s, Optimal |
| India | 245.0 m, 19 hit, 2.1 s, "Proven Optimal" | 66.5 m, 52 hit, 42.6 s | 82.4 m, 35 hit, time limit, gap 14.3%, 36,000 s |

- The DRL rows (468.5 m, 1,324.0 m, 782.4 m; 34 / 86 / 58 hit) appear in no committed file.
- No "severe demolitions" metric exists for R1.
- CapeTown2 is the only window where fewest-structures is proven optimal at every width (3, 4 and 6 m), yet the manuscript leaves it out.

#### C2. The Bengaluru section uses a stale partial run, and most of its numbers do not trace

**Source.** The section (`docs/CONFERENCE_PAPER.md:15, 150-216`) uses `results/r3/bengaluru_r3_blocks.csv`. Commit `e73d944` (4 Oct) describes that file as "R3 partial results: 92 Bengaluru slums at k = 1 (run interrupted by full disk)". The manuscript calls the sample "92 officially notified BBMP slums", but it contains 44 notified (42 "Notified" plus 2 spelled "Notofied") and 48 non-notified slums.

**What traces.** `tools/reporting/explainability_analysis.py` aggregates the CSV into `results/explainability_summary.json`. Only five manuscript numbers match it: 30,749 buildings, 1,013 spared, +3.5%, 4.04 m per structure, and 202 → 1,452 severe.

| Claim | Manuscript | Computed from the same CSV (4 m) |
|---|---|---|
| λ = 0 | 182.4 km; 2,360 structures | 96.0 km; 16,105 structures (any overlap) |
| λ = 1 | 184.2 km; 1,840 | 96.1 km; 15,903 |
| λ = 10 ("knee") | 188.8 km; 1,347; "43% reduction" | 99.4 km; 15,092; 6.3% reduction |
| λ = 100 | 196.2 km; 1,280; marginal cost 110.4 m/structure | 101.4 km; 14,974; marginal cost 16.7 m/structure |
| 3 m width row | 178.6 km; 1,642; 114 severe; reach 99.4% | 96.0 km; 15,699; 29 severe; reach 97.7% |
| 4 m width row | 188.8 km; 1,347 "at λ=10"; 202 severe | 202 severe is the λ = 0 value; at λ = 10 it is 215 |
| 6 m width row | 214.2 km; 3,890; 1,452 severe | 96.0 km; 16,802; 1,452 severe |
| 8 m width row | 242.0 km; 6,120; 3,210 severe | never run (widths run: 3, 3.7, 4, 6, 6.1 m) |
| "~5,800 human beings evicted" | Assumes 4 households per footprint | No data. Also breaks `CLAUDE.md` rule 7 (affected structures, not households relocated). |

**Superseded.** The current full run gives different totals again: k = 1 centred, 4 m, λ = 0 is 169.8 km with 28,664 structures affected (`results/r3/table3_city_summary.csv`).

#### C3. Manuscript Table 2 (case studies) does not match the committed CSV

| Slum (4 m) | Manuscript λ=0 | CSV λ=0 | Manuscript λ=10 | CSV λ=10 |
|---|---|---|---|---|
| Appajappa Garden | 2,279.5 m; 274 | 2,269.3 m; 312 | 2,432.0 m; 240 | 2,351.6 m; 290 |
| Vinobha Nagar | 3,094.8 m; 349 | 3,094.8 m; 384 | 3,186.3 m; 324 | 3,149.6 m; 366 |

**Source.** The manuscript's figures match the data embedded in `results/r3/preview.html`. That page re-plans the slums with later code (`tools/reporting/make_r3_preview.py:54`) rather than reading the CSV.

**Unverified:** why the re-plan and the CSV differ, and the "675 buildings" stated for Old Bagalur. The CSV's name match combines `OLD_BAGALUR` and `NEW_BAGALUR` (1,381 buildings).

---

### HIGH

#### H1. The exact-vs-DRL comparison is not like-for-like

**Length.** In the paper, DRL keeps building after every place is connected (Stage II) until the 50% budget runs out, so SC covers the whole network (§3.4, §4.2, App. E.3). Steiner builds only what connection needs. The manuscript's "2.5× to 4.2× longer" compares DRL's full-budget network with Steiner's connect-only tree. The repo already stores the fair quantity, `length_to_full_connection_m`:

| Window | Steiner (connect-only) | DRL rerun: full network | DRL rerun: length to full connection | AD Steiner / DRL (paper units) |
|---|---|---|---|---|
| Epworth (seeds 0-2) | 136.3 m | 572.8-575.4 m | 145.1-178.4 m | 1.35 / 0.56-0.59 |
| CapeTown1 (seed 0, 75 it.) | 43.8 m | 129.9 m | 47.9 m | 2.55 / 1.02 |

Measured to universal access, DRL is about **1.1-1.3× longer**, not 2.5-4.2×. DRL wins clearly on travel distance (AD). The manuscript omits this.

**Transfer protocol.** The manuscript's "Transfer test" rows run an Epworth-trained policy on the other windows without retraining (`tools/kaggle/build_kaggle_drl_transfer_notebook.py:3, 89`). The paper trains one model per slum, and its own transfer test fine-tunes (§4.4). Comparing exact Steiner against an untuned transferred policy is unfair to DRL.

#### H2. R1 structure and clearance metrics break down on the Tsinghua windows

- **Hits track segment count.** Structures are the paper's "places" (polygons), and the paper's roads run along shared place boundaries (§2). Any road with width *w* > 0 overlaps the places on both sides, so structures hit largely follows the number of segments used.
- **Clearance baseline is empty.** Every candidate edge has zero clearance, so "clearance-weighted Steiner" is identical to length-only Steiner in every row (`scripts/r1_windows.py:192-193`). The R1 cell "clearance-weighted (prclz-style)" is effectively empty.
- **Epworth has no structure metrics.** Its places are plots.
- **Place count mismatch.** India has 88 polygons in the repo, against 92 places in paper Table 2 (unverified why). CapeTown1 (34) and CapeTown2 (59) match.

#### H3. The 45 m emergency-reach metric is saturated by construction

- **Already high before any road.** Building-weighted reach before any new road is 97.7% (both R3 CSVs).
- **Narrow roads are excluded.** Planned roads count toward reach only if width ≥ 4 m (`src/reblock_core.py:397`). So reach after planning is 97.7% at 3 m and 100% at every width ≥ 4 m.
- **The manuscript's claim is a tautology.** "Demanding 6.0 m delivers zero additional accessibility" (`docs/CONFERENCE_PAPER.md:215`) follows from the definition. The manuscript's 3 m value (99.4%) also does not match the data (97.7%).
- **Same on R1.** All rows have `share_reach_45m = 1.0`, so the metric does not separate methods.

#### H4. R3 counts are inconsistent and some rows are double-counted

- **Duplicates.** Each config CSV (`bengaluru_r3_k1_centred` / `k2_centred` / `k1_best.csv`) contains 60 exactly duplicated rows: `REDDY_PALYA` blocks 29, 30 and 32, 20 rows each. Table 3 therefore double-counts them. At 4 m, λ = 0 the excess is 109.4 m and 20 structures.
- **Block counts disagree.** Table 3 says 2,166 blocks; there are 2,163 distinct; `results_summary.json` says 2,160.
- **Caption is wrong.** `scripts/analyze_r3.py:98` reads "509 notified slums". The table itself counts 332 slums, and 288 of the 509 polygons are non-notified.
- **Codes are broken in the input data.** 28 slums have no code and 37 codes are duplicated (`bengaluru_slum_audit.csv`); five slums share code 0. Any grouping by code alone merges different slums.
- **Known, still undisclosed.** Two (slum, block) pairs have `all_terminals_connected=False` while the summary reports `error_rows: 0, complete: true`.

#### H5. The manuscript breaks the project's claim and wording rules

- **Claim wording.** It uses "first rigorous head-to-head comparison", "first citywide derivation of the Marginal Cost of Avoidance", "universal Pareto knee point" and "proving". `docs/CLAIMS.md` fixes the allowed wording, and these phrases are not in it.
- **Displacement wording.** It uses "homes", "evicts", "demolition" and "households" where `CLAUDE.md` rule 7 requires "structures affected (in the right-of-way)".
- **Exact vs heuristic.** It presents Bengaluru as results of the exact MILP. R3 actually uses the networkx Mehlhorn heuristic, a (2 − 2/l)-approximation (`src/reblock_core.py:13-21`).
- **Wrong citation.** Reference [5] is "Street network planning for informal settlements via deep reinforcement learning", Y. Zheng, Y. Min et al. The correct reference is "Road Planning for Slums via Deep Reinforcement Learning", Zheng, Su, Ding, Jin, Li, KDD 2023.

#### H6. Figure labels are hardcoded and the summary JSON is stale

- **Hardcoded runtime.** `tools/reporting/explainability_analysis.py:73` sets `drl_time = 46 h` for every window. That value was measured for Epworth training only.
- **Hardcoded labels.** Lines 181, 187, 236 and 247 hardcode "1,013 homes saved", "7.2×" and "92 Bengaluru slums" as fixed strings, so the figures will not update if the data change.
- **Stale JSON.** `results/explainability_summary.json` has a CapeTown2 fewest-structures time of 828.8 s, which is not in the current `r1_windows.csv` (409.1 s at 4 m).

---

### MEDIUM

#### M1. Terminals are defined differently in R1, R2 and R3

- R1 (exact) uses the true group condition: any vertex of the landlocked place may connect. This matches paper §2.
- R3 (heuristic) and R2 ("exact" fronts) use a single vertex, the one nearest the building centroid (`src/reblock_core.py:166-170`; `scripts/r2_exact_fronts.py:70`).
- **Consequences.** R2's "100% proven optimal" is optimal for the single-vertex problem only, and R3 lengths are upper bounds for the group problem. The core docstring states this simplification; the manuscript does not.

#### M2. "Structure hit" is defined differently

R1 counts a structure only if the road covers at least 0.1 m² of it (`scripts/r1_windows.py:116-123`). R3 `hit_any` counts any intersection (`src/reblock_core.py:258`). Statements that mix R1 and R3 counts need to say this.

#### M3. The default "best" offset buffer is not a continuous corridor

- **Side switching.** The side (centred, left or right) is chosen per edge independently (`src/reblock_core.py:252-256`), so a single road can switch sides at every vertex.
- **Large effect.** Severe hits (≥50%) at 4 m, λ = 0 rise from 385 (centred) to 2,234 (best).
- **Default in use.** "Best" is the default in `tradeoff_front` and in R2 (`scripts/r2_exact_fronts.py:108, 115`). Which buffer mode is the headline has not been decided.

#### M4. λ = 0 is not the true shortest network

λ = 0 is a heuristic result picked from a pool of candidates, so its length changes with width (96.011 km at 3 m vs 95.975 km at 6 m on the old CSV). A true length-only optimum would not depend on width.

#### M5. Some R1 rows cannot be traced to committed files

- **Missing source file.** Transfer rows in `r1_windows.csv` name `results\r1\r1_windows_with_transfer.csv` as their source, which is not committed.
- **Ignored plan files.** The DRL plans come from `results/drl/`, which is git-ignored by design.
- **README claim not in CSV.** `results/r1/kaggle_2026-10-26/README.md` claims India at 3 m reached "34 structures at 77.6 m". The committed CSV has 36 at 92.7 m.
- **Seed questions.** Epworth DRL seeds 0 and 2 have identical AD, SC and network length. The CSV has seeds 0, 1 and 2, while the project handover notes say seeds 0, 2, 3 and 4 were trained. Unverified.

#### M6. R2 is unfinished but reported as complete

`results/r2/r2_summary.json` says `"status": "in_progress"` with 165 of 199 blocks evaluated. `table2_exact_summary.csv` lists 160 blocks (49 + 52 + 59).

#### M7. The manuscript's method section describes things that are not implemented

- "This reduction prunes up to 28% of candidate variables" (`docs/CONFERENCE_PAPER.md:121`) has no source in the repo.
- The "boundary cleansing" rule (line 119) is not what `prune_steiner_graph` does. The code removes only edges with both endpoints on the root, plus non-terminal leaves.
- "Voronoi-Delaunay candidate graph" (line 92) is in fact momepy morphological tessellation.

---

### LOW / OK

- **L1.** "Paper DRL length" = SC × fitted metres-per-unit scale. It is derived, not reported by the paper, but it agrees with the rerun (578.6 m vs 572.8-575.4 m on Epworth). Label it as derived in the paper.
- **L2.** The exact MILP (`src/exact_steiner.py`) is correct: bidirected flow (`auv + avu ≤ y`), `f ≤ a` capacity, structure linking `zb ≥ ye`, and safe leaf pruning. Verified by reading.
- **L3.** `notebooks/kaggle_drl_transfer.ipynb` embeds trained Epworth model weights (base64). This is fine while the repo is private; review it before the planned public code release (`CLAUDE.md` rule 5).
- **L4.** The CapeTown1 DRL rerun used 75 iterations. Paper Table 7 reports convergence within 100 iterations (31 for Cape Town A), so this is acceptable.

---

## 4. Results side by side: paper vs repository

### 4.1 DRL reproduction (paper Table 3, DRL-GNN, vs repo reruns)

| Window | Paper NR / AD / SC | Repo rerun NR / AD / SC | Setting | Comparable? |
|---|---|---|---|---|
| Epworth (Harare) | 9 / 0.50 / 4.60 | 10 / 0.56-0.59 / 4.57-4.58 | Trained per window, 3 seeds | Yes. Same data, metrics and evaluator; AD 12-18% higher. |
| CapeTown1 (Cape A) | 13 / 0.93 / 8.24 | 14 / 1.02 / 7.98 | Trained per window, 75 it., 1 seed | Yes, with a single seed. |
| CapeTown2 (Cape B) | 31 / 1.51 / 15.62 | 31-32 / 1.69-1.80 / 15.5-16.7 | Epworth policy, no retraining | No. Different protocol from the paper. |
| India (Mumbai) | 29 / 1.51 / 22.82 | 29-32 / 1.81-1.98 / 22.2-23.4 | Epworth policy, no retraining | No. Different protocol; 88 vs 92 places. |

The paper reports no seeds or variance, so none of these differences can be tested for significance.

### 4.2 Validity of the comparisons

| Aspect | Assessment |
|---|---|
| **Datasets** | The same four windows shipped with the Tsinghua repository (commit `a3d86fb`). Valid for R1. India has 88 polygons against 92 places in the paper (unverified). |
| **Splits** | The paper has no train/test split. The repo's per-window reruns follow that; the "transfer" rows do not. |
| **Metrics** | NR, AD and SC are computed with the paper's own `MyGraph` code: valid. Structures hit and 45 m reach are new metrics. They are not in the paper and are degenerate on these windows (H2, H3). |
| **Evaluation setting** | The paper's DRL plans to a 50% segment budget; Steiner plans to connectivity only. Compare length at full connection, and report AD alongside it. |

---

## 5. Demo, synthetic, mock and hardcoded data: trace

| Item | Location | Feeds reported results? |
|---|---|---|
| Synthetic block generator `synth_block` | `src/reblock_core.py:53` | No. Used only by `scripts/run_demo.py` and the tests. |
| Paper DRL constants `PAPER_DRL` | `scripts/r1_windows.py:49-50` | Yes, labelled `drl_paper_reported`. Values match the paper. |
| DRL runtime fixed at 46 h | `tools/reporting/explainability_analysis.py:73` | Yes. Applied to all windows; measured on Epworth only. |
| Figure labels ("1,013 homes", "7.2×", "92 slums") | `explainability_analysis.py:181, 187, 236, 247` | Yes. Fixed strings in the figures. |
| `slums_total = 509` | `tools/reporting/make_r3_preview.py:91` | Yes. Shown on the preview page. |
| Manuscript numbers (Tables 1-3, abstract, conclusion) | `docs/CONFERENCE_PAPER.md` | Yes. Typed by hand; most have no source (C1-C3). Breaks `CLAUDE.md` rule 2. |
| "4 households per footprint" | `docs/CONFERENCE_PAPER.md:214` | Yes. An assumption with no data. |

---

## 6. Freetown R3 results (`results/r3/kaggle_2026-11-02`)

**Verdict.** Internally sound. The Freetown CSVs have none of the duplicate or count problems found in Bengaluru, and coverage matches the summary and the README. The caveats below concern scope and interpretation, not data integrity.

### 6.1 Integrity checks (all three configs passed)

| Check | k1_centred | k2_centred | k1_best |
|---|---|---|---|
| Rows; blocks in file | 24,015; 1,203 | 24,030; 1,203 | 24,015; 1,203 |
| Solved / unresolved blocks | 1,200 / 947, 1162, 1300 | 1,201 / 947, 1162 | 1,200 / 947, 1162, 1300 |
| Duplicate (block, width, λ) rows | 0 | 0 | 0 |
| Missing lengths | 0 | 0 | 0 |
| Rows per solved block (5 widths × 4 λ) | 20 for all | 20 for all | 20 for all |
| Solved rows with a terminal not connected | 0 | 0 | 0 |
| Structures hit rising with λ | never | never | never |
| Connector pass (`*_connect.csv`) | 3 blocks solved; edges 0.9 / 13.2 / 2.5 m | 2 blocks solved; 0.9 / 13.2 m | 3 blocks solved; 0.9 / 13.2 / 2.5 m |

The summary (`freetown_summary.json`) and the README agree with these counts, and the unresolved blocks are reported rather than dropped or patched.

### 6.2 City totals from the CSVs (preview, not paper numbers)

| Config, width | λ | New road (km) | Structures hit (any overlap) | Hit ≥ 50% |
|---|---|---|---|---|
| k = 1 centred, 4 m | 0 | 654.3 | 63,023 | 1,181 |
| | 10 | 665.2 | 60,489 (−4.0%) | 1,182 |
| k ≤ 2 centred, 4 m | 0 | 332.1 | 29,928 | 642 |
| | 10 | 340.6 | 27,817 (−7.1%) | 630 |
| k = 1 best offset, 4 m | 0 | 654.2 | 54,739 | 5,366 |
| | 10 | 674.6 | 50,714 (−7.4%) | 5,281 |

*Computed ad hoc from the committed CSVs, solved blocks only (unresolved blocks excluded). A paper version must come from a committed script (`CLAUDE.md` rule 2).*

### 6.3 Caveats

#### HIGH

- **F1. Footprint coverage is about 37%.** The solved blocks contain 87,538 of the 236,228 footprints loaded (k = 1). Blocks touching the bbox edge and blocks with fewer than 3 or more than 600 footprints are skipped (`scripts/r3_freetown.py:127-128`). "1,200 of 1,203 eligible blocks" is accurate but reads as complete coverage. The largest blocks, probably the densest areas, are excluded. Report coverage by footprints as well as by blocks. *Unverified:* how the missing footprints split between edge blocks, blocks over 600, and footprints outside any block.
- **F2. The study area is a whole-city bbox, not settlement polygons.** Freetown uses every eligible OSM drive-network block in an approximate bbox, formal blocks included. Bengaluru uses notified and non-notified slum polygons. The two cities are therefore not like-for-like in R3. The totals (654 km at k = 1, 332 km at k ≤ 2) are in the same range as Soman et al.'s "several additional hundreds of kilometers", but area, street source and block definition may differ (unverified). Do not present it as a direct reproduction.

#### MEDIUM

- **F3. 45 m reach: the jump at 4 m comes from the rule.** Building-weighted reach is 78.5% before any new road (k = 1). It stays 78.5% at 3 m because planned roads under 4 m are not counted (`src/reblock_core.py:397`), and becomes 99.99% at every width from 4 m. The metric is more informative than in Bengaluru (where reach is already 97.7% before any road), but the jump at 4 m is definitional.
- **F4. λ = 0 is a heuristic shortest network.** Its length changes with width in 358 of 1,200 blocks (k = 1 centred), by up to 33 m per block (53 m at k ≤ 2). City totals still agree to 0.1 km. Describe it as the heuristic shortest network, not the exact one.
- **F5. Same method choices as Bengaluru.** Freetown inherits the method choices in M1-M3:
  - one terminal vertex per building;
  - any overlap counts as a hit;
  - the "best" offset buffer, which can switch sides along a road. At 4 m, λ = 0 it gives 5,366 severe hits against 1,181 with a centred buffer.

#### LOW

- **F6. Bookkeeping details.**
  - The download log (`logs/city_cache.txt`) says 236,354 footprints; the README says 236,228. Probably a later filter (unverified).
  - `time_hours: 0.18` in the summary covers only the resume run; the total was about 2.3 h.
  - The README's "Code commit: 57430f1" is right for the resume run. Version 1 ran on the code before the `steiner_tree` guard, and the README says its other rows are byte-identical.

#### OPEN

- **F7. Decision pending.** The team still has to decide which treatment is the headline: unresolved blocks (default, in the main CSVs) or connectors (method change). The two differ by about 1% of city totals.

---

## 7. Could not be verified

- The DRL plan files, model checkpoints and seed list under `results/drl/` (git-ignored).
- The canonical `slum_boundaries.geojson` and the VIDA cache used for R3.
- Why the preview re-plan differs from the committed R3 CSV (C3).
- Why India has 88 polygons against the paper's 92 places.
- Paper figures (budget curves, transfer curves, sensitivity sweeps): they are images, with no numbers in the text.
- Any differences between arXiv v3 and the KDD camera-ready version.

---

## 8. Recommended next steps (for the team to decide)

1. **Regenerate the manuscript numbers.** Rebuild every number in `docs/CONFERENCE_PAPER.md` with a script from the current CSVs (`k1_centred` / `k2_centred` / `k1_best`), not from `bengaluru_r3_blocks.csv`. Remove the 8 m row and the household estimate.
2. **Make the DRL comparison fair.** Compare length at full connection and report AD. Either retrain DRL per window or label the transfer rows as zero-shot.
3. **Fix the R3 bookkeeping.** Deduplicate the `REDDY_PALYA` rows, key every analysis on (slum code, slum name, block), correct the "509 notified" caption, and disclose the two unconnected blocks.
4. **Choose one definition each** for terminal, hit and buffer mode, and state it once in the methods.
5. **Report reach honestly.** Report 45 m reach as "before / after" and explain the ≥ 4 m rule, or drop the width-reach claim.
6. **Fix the wording.** Restore the `docs/CLAIMS.md` wording and correct reference [5].
7. **Freetown reporting.** Report footprint coverage alongside block coverage, describe the area as "all eligible blocks in an approximate bbox", and decide unresolved vs connector.

---

*Prepared from a read-only clone of `main` at `f7b2027`. Line numbers refer to that commit.*
