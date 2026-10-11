# Publication plan: how each result becomes a defensible, novel finding

Written 11 Oct 2026 (week 1, day 7) after a second research pass. `docs/ROADMAP.md` is the schedule and the list of
constraints; this file is the **technical plan**: for every contribution, what question it answers, how we implement
it (files, functions, commands), what evidence reviewers will demand, and what "done" means. Every task names its
result cell (CLAUDE.md rule 3). Novelty sentences are only *referenced* here; their exact wording lives in
`docs/CLAIMS.md` (rule 1). Sources are listed at the end.

---

## 0. The paper in one paragraph

Universal street access is the standard aim of slum upgrading, but every planner in the literature (Brelsford et al.
2018; prclz/Soman et al. 2020; Zheng et al. 2023) draws new roads as zero-width lines and counts metres. Real roads
are 3–6 m wide and pass through homes. We give every planned road its real width and count the structures inside it.
We show (R1) how a learned planner and exact Steiner reblocking compare on the same benchmark windows once
displacement is counted; (R2) how much displacement routing can avoid and at what extra length, with exact
trade-off fronts; (R3) what universal access costs in structures across all of Bengaluru's notified slums and in
Freetown, and how strongly that cost depends on the width standard. Kenyan resettlement plans, where planners cut
road reserves from 9/6 m to 4/3 m to reduce displacement, show this trade-off is real.

Target (team decision, PR #2): **Environment and Planning B: Urban Analytics and City Science** (≈ 8,000 words),
CEUS as alternative; benchmark as a separate EPB *Urban Data/Code* article; NeurIPS 2027 Evaluations & Datasets
optional. Internal freeze 24 Jan 2027.

---

## 1. Contribution map: claim → result → evidence → status

| Claim (`CLAIMS.md`) | Result cell | Evidence that makes it hold | Status 11 Oct |
|---|---|---|---|
| A. Learned planner vs Steiner on identical blocks | R1 | Exact optima with certificates; DRL rerun (3 seeds) + paper numbers; displacement of DRL plans (CapeTown1 training **and** transfer test); same evaluator (their MyGraph code) | 70 %: shortest optima proven; DRL displacement missing |
| B. Displacement as an explicit objective, trade-off front | R2 | λ-sweep fronts on every block; **exact ε-constraint fronts** on a stratified sample; heuristic gap | 40 %: heuristic fronts on 91 slums |
| C. Structures in the right-of-way at city scale | R3 | All 509 Bengaluru slums × 5 widths × k ∈ {1, ≤ 2}; Freetown citywide; footprint-quality robustness | 25 %: preview; full run on Kaggle since 11 Oct |
| D. Width standard and its displacement cost | R3 | Width curves 3–6.1 m tied to sourced standards; Kenyan RAP plausibility check | 20 % |
| E. Public benchmark (proposed, not approved) | R3 | Released instances + evaluator + DOI | 0 % (needs R3 final) |

---

## 2. R1: learned vs exact, done the way the optimisation community expects

**Why this framing.** The ML-for-optimisation literature has a known evaluation problem: learned solvers are often
compared with weak heuristics, without optimality gaps, on in-distribution instances only. Accorsi, Lodi & Vigo
(Oper. Res. Lett. 2022) published testing guidelines for exactly this; Joshi et al. (CP 2021) and Geisler et al.
(ICLR 2022) show learned solvers fail to generalise beyond training sizes or under small perturbations; Liu et al.
(2022) find learned solvers trail classical ones on nearly all criteria. We follow those guidelines, so R1 is a
contribution reviewers from both communities accept.

**Evaluation protocol (write it as a numbered list in the paper's Methods).**
1. Same instances, same evaluator: all plans scored by the Tsinghua `MyGraph` code (NR, AD, SC) plus our metrics
   (length in metres, structures in the w-m right-of-way, 45 m emergency reach). ✓ `scripts/r1_windows.py`
2. Strong baseline with certificates: exact group-Steiner MILP, bidirected flow formulation; report status and gap
   for every row. ✓ shortest networks proven optimal everywhere.
3. Variance: 3 DRL seeds on Epworth (seed 0 done, 1–2 resuming); report mean and range, plus the "best checkpoint vs
   last checkpoint" difference (seed 1: NR 10 vs 8).
4. Compute honestly: DRL training ~46 core-h per run vs exact solve seconds; put both in the table.
5. Generalisation (new): **transfer test**. Run the Epworth-trained policies (3 seeds) in inference on CapeTown1,
   CapeTown2 and india, and score their plans for structures hit. Costs minutes, not core-hours. Zheng et al. claim
   transfer from simple to complex scenarios, so testing it is fair and directly relevant.
6. In-distribution DRL with structures: train one DRL run on CapeTown1 (`capetown1` cfg, ~60 core-h, before week 7).
   Compare transfer vs trained on the same window.

**Implementation tasks**
| Task | How | Output | Week |
|---|---|---|---|
| R1-a Warm starts + saved plans | `exact_steiner.solve_group_steiner(..., start=edge_ids)`: build a full feasible start (BFS arborescence → arcs, flows, group choice, z) and pass it to HiGHS `setSolution`; `r1_windows.py --save-plans results/r1/plans/` (git-ignored); seed each width's fewest-structures solve with the best plan found at any width (a narrower road touches only a subset of what a wider one touches) | consistent 3/4/6 m rows; smaller gaps | 2 (Kaggle R1 notebook) |
| R1-b Transfer test | `tools/drl/drl_export_plan.py --load-from <run dir of another window>`: build the env for `--slum`, load weights from the given checkpoint; add the plans as `drl_transfer_<from>_seed<k>` rows in `r1_windows.py` | DRL displacement on 3 windows × 3 seeds | 2–3 |
| R1-c CapeTown1 training | Kaggle DRL notebook, `SLUM="CapeTown1"`, `CFG="capetown1"` (guide `docs/KAGGLE.md`) | `drl_rerun_seed0` row on CapeTown1 | 2–4 |
| R1-d Paper table + figure | `tools/reporting/` script: one table (rows = methods, columns = metrics, cells = value [gap]); one figure: plans of shortest / fewest-structures / DRL on CapeTown1, structures coloured by hit | Table 1, Fig. 3 | 8 |

**Definition of done:** every Steiner row optimal or with a stated gap ≤ 10 %, DRL rows for 3 seeds + transfer +
CapeTown1, all from one commit; the clearance baseline reported as degenerate on these windows (every edge touches a
structure) with its proper test on Bengaluru blocks (R2-d).

---

## 3. R2: the trade-off front, exact where it matters

**Question.** How many structures can routing avoid, and what does each avoided structure cost in extra road?

**Method.** Heuristic front: λ ∈ {0, 1, 10, 100} (extend to log-spaced {0, 0.3, 1, 3, 10, 30, 100}) with the
distinct-building penalty, per block. Exact front: the ε-constraint method, the standard exact approach for
bi-objective Steiner problems (Leitner, Ljubić & Sinnl, prize-collecting variant; delay-constrained variant at TU Wien):
minimise length subject to "structures hit ≤ H" for H from the fewest-structures optimum H* up to the hits of the
shortest plan, warm-starting each solve from the previous point. We use the method; we do not claim it.

**Implementation tasks**
| Task | How | Output | Week |
|---|---|---|---|
| R2-a Hit-budget constraint | add `max_hits=H` to `solve_group_steiner` (Σ z_b ≤ H) | solver option + unit test vs brute force | 2 |
| R2-b `scripts/r2_exact_fronts.py` | stratified sample of ~200 Bengaluru blocks (by size and k); per block: H*, then ε-steps; record status/gap per point; compare with the λ front | `results/r2/exact_fronts.csv` | 3–5 (Kaggle) |
| R2-c Front statistics | per block: % structures avoidable for ≤ 5 % / 10 % / 20 % extra length; marginal metres per avoided structure; knee point | Fig. 4 (pooled front + distribution), Table 2 | 6–8 |
| R2-d Clearance baseline on real blocks | prclz-style cost length/clearance via `reblock_core` on the same sample | one more line in Fig. 4 | 5 |
| R2-e Heuristic quality | share of blocks where the λ-front point is on the exact front; median gap | one sentence + appendix table | 8 |

**Definition of done:** exact fronts on ≥ 150 blocks with ≥ 90 % of ε-points proven optimal; heuristic gap reported.

---

## 4. R3: what universal access costs a city

**Units and data**
- **Bengaluru:** the 509 BBMP notified slums (OpenCity, public domain); blocks from OSM drivable streets; VIDA
  footprints (ODbL). Running on Kaggle (`notebooks/kaggle_r3.ipynb`): `k1_centred`, `k1_best`, `k2_centred`.
- **Freetown:** no official settlement boundaries exist (Freetown City Council/SLURC publish names and locations;
  CODOHSAPA/FEDURP's 2023 survey put them in OSM as points). So, like Soman et al. (2020), use **every street block
  in the city**; the blocks that need new roads are those with k ≥ 2 (for the k = 1 target) and k ≥ 3 (for the
  k ≤ 2 target). This makes the comparison
  with their "several additional hundreds of kilometers" direct. Optional cross-check: blocks near the OSM
  settlement points.

**Analyses (each one figure or table)**
| Analysis | What it shows | Cell |
|---|---|---|
| City totals per width × k: km of new road, structures touched, ≥ 50 % inside | the headline numbers | R3 |
| Width curve 3 → 6.1 m with sourced standards (3 m, 3.7 m, Cape Town 4 m s.12, NBC 6 m (primary text still to read), IFC 6.1 m) | width elasticity: extra structures per extra metre | R3/D |
| k = 1 vs k ≤ 2 | how much a looser target saves (Soman et al.'s target vs full frontage) | R3 |
| Concentration | share of all hits in the top 10 % of blocks (if high, targeted re-planning matters) | R3 |
| Centred vs best-side buffers (from the Kaggle run) | robustness to road placement; decides the buffer rule (ROADMAP 2b) | R3 |
| Bengaluru vs Freetown | do conclusions transfer across morphologies? | R3 |

**Implementation tasks**
| Task | How | Week |
|---|---|---|
| R3-a Collect and merge Kaggle runs | `results/r3/kaggle_<date>/`; `tools/reporting/make_r3_tables.py` (new) builds all R3 tables from the CSVs | 3–4 |
| R3-b Freetown notebook | copy of the R3 builder with `country_iso=SLE`, city bbox from the Freetown City Council boundary (OSM admin relation), unit = every block; a `--blocks-all` mode in a small `scripts/r3_city.py` | 4–5 |
| R3-c Footprint robustness | (i) Google-only vs Microsoft-only footprints (`load_buildings(sources=...)`); (ii) erode/dilate footprints by 0.5 m; (iii) traced footprints on 3 slums (imagery check, below); report change in structures touched | 5–7 |
| R3-d Street-definition robustness | `network_type="drive"` vs `"all"` on a sample (footpaths count as access?) | 7 |
| R3-e Maps | 2–3 slums: shortest vs fewest-structures plans, centred buffers (Fig. 6); aggregate only, no per-building flags in public files (ethics) | 9 |

**Imagery check (data checkpoint, week 6).** Trace 3 slums of different density over imagery licensed for tracing
(Bing or Esri World Imagery in the OSM iD/JOSM editors; never Google imagery). Compare counts, sizes, merged roofs with
VIDA; rerun R3 on traced footprints. Published evaluations report Open Buildings under-represents informal areas
(Accra, Caracas) and is trained mostly on non-Indian buildings, so this check is what keeps the Bengaluru numbers credible.

---

## 5. External plausibility check: Kenyan resettlement plans (new, high value)

**What we found.** Kenya's World Bank–funded slum upgrading programme (KISIP) publishes a Resettlement Action Plan
(RAP/ARAP) for each settlement, with road widths and counts of affected structure owners. Two show our trade-off
directly:
- **Jiwe Leupe (Kilifi):** the conventional layout affected 99 structure-owner PAPs; planners then reduced some road
  reserves from 9 m and 6 m to 4 m and 3 m to lower the impact.
- **Makaburini (Kilifi):** a 15/12/9/6 m road hierarchy affected 193 PAPs (56 structure owners, 137 tenants).
The RAPs call this "adoptive planning standards": negotiated, non-conventional wayleave widths.

**How we use it** (R3 robustness; not a new result).
1. Pick 3–5 KISIP settlements with RAPs that give both widths and structure counts (Jiwe Leupe, Makaburini, plus
   Nyeri/Kilifi ones).
2. Get each settlement outline (RAP maps → digitise roughly in QGIS, or OSM if mapped).
3. Run our pipeline (VIDA Kenya footprints `country_iso=KEN`, OSM streets) at the RAP's conventional and reduced widths.
4. Compare: direction (narrower → fewer structures) and order of magnitude (our count vs RAP structure owners).
**Caveats to state:** RAP layouts are not our layouts; persons ≠ structures; disclosure copies may differ from what
was built. This is a plausibility check, not ground truth. Effort: ~1 week, one person, Kaggle or any machine.
Week 7–9.

---

## 6. The benchmark release (claim E, proposed)

| Item | Content | Tooling |
|---|---|---|
| Instances | per Bengaluru block: block polygon, footprints (clipped), terminals at k = 1 and k ≤ 2, candidate edge graph | GeoParquet + JSON graph |
| Reference plans | shortest and fewest-structures plans per width; exact where proven (status, gap) | CSV of edge ids |
| Evaluator | `evaluate_plan(instance, plan, width)` → length, structures touched (3 levels), 45 m reach | small pip-installable module or script |
| Baselines | heuristic λ-front, exact, clearance-weighted | numbers in the README |
| Documentation | datasheet (Gebru et al.), Croissant metadata with RAI fields (needed for NeurIPS E&D), ODbL attribution | `croissant` file |
| Hosting | Zenodo (DOI) + optional Hugging Face/Kaggle Datasets mirror | |
| Ethics | no per-building "hit" flags; slum names allowed (public BBMP data) but results aggregated per slum | statement in README |

Second paper: EPB **Urban Data/Code** article (3,000 words) describing the benchmark; optional NeurIPS 2027 E&D paper
(benchmark + learned-vs-exact evaluation). Tsinghua windows are never included (no data licence).

---

## 7. The manuscript (EPB, ≈ 8,000 words, each figure/table counts 250–500 words)

| Section | Words | Content | Figures/tables |
|---|---|---|---|
| 1 Introduction | 900 | the zero-width assumption; why width matters; KISIP adoptive standards as motivation; contributions (A–D wording) | Fig. 1: zero-width vs w-m road through a block |
| 2 Related work | 900 | reblocking/topology (Brelsford, Soman, Bettencourt & Marchio); learned planning (Zheng, CityPlanner, Yun); right-of-way costing (Jha & Schonfeld); resettlement practice; ML-vs-OR evaluation (Accorsi; Joshi; Geisler) | — |
| 3 Data | 700 | windows; BBMP slums; VIDA; OSM; Freetown; data quality and the imagery check | Table: data sources + licences |
| 4 Methods | 1,500 | tessellation → graph; k targets; right-of-way and hit levels; distinct-building objective; exact MILP (bidirected flow) and ε-constraint; evaluation protocol | Fig. 2: pipeline |
| 5 R1 | 900 | table + plan maps; transfer test | Table 1, Fig. 3 |
| 6 R2 | 800 | fronts, exact vs heuristic | Fig. 4, Table 2 |
| 7 R3 | 1,000 | city tables, width curves, k, concentration, Freetown | Fig. 5, Table 3, Fig. 6 |
| 8 Robustness | 500 | footprints, buffers, street definition, KISIP check | Table 4 |
| 9 Discussion | 600 | policy (width standards, adoptive planning), limitations (structures ≠ households, 2011 boundaries), ethics | — |
| Appendix | — | provenance table: every number → script → commit; solver details | — |

**Writing rules:** claims only in `CLAIMS.md` wording; "structures affected (in the right-of-way)" never called
"households relocated" (rule 7); every number generated (rule 2), never typed.

---

## 8. What reviewers will ask, and our answer

| Objection | Answer and where the evidence is |
|---|---|
| "Your Steiner baseline is a heuristic" | Exact MILP with certificates; status/gap per row (R1, R2-e) |
| "DRL was tuned for its windows; unfair" | We use their code, configs and windows; report their published numbers next to our reruns (3 seeds) |
| "DRL generalises, you just did not test it" | Transfer test (R1-b) + in-window training (R1-c) |
| "HS-MC already stands in for reblocking" | `CLAIMS.md` A: Steiner has a stated bound, proven optima, and displacement metrics no baseline has |
| "Satellite footprints merge shacks" | Imagery check on 3 slums; Google vs Microsoft; erode/dilate; Kibera comparison (VIDA 1.54× OSM) |
| "Touching a wall is not displacement" | Three hit levels (any / ≥ 10 % / ≥ 50 %); "affected" vs "relocated" kept apart |
| "Road placement is arbitrary" | Centred vs best-side buffers both reported |
| "Is this real?" | KISIP RAPs: narrower reserves (9/6 → 4/3 m) adopted to reduce displacement; our check vs their counts |
| "Footprints are not people" | Team decision: structures only; ≈ 4 households per footprint (audit) stated as context |
| "Boundaries are from 2011" | Stated; sensitivity: blocks ≥ 50 % inside; buildings are 2023–24 |
| "Only one Indian city" | Bengaluru + Freetown + Kenyan check; pipeline public for other cities |

---

## 9. Keeping the novelty safe until submission
- `/novelty-check` on any new paper citing Zheng et al., Brelsford et al. or Soman et al. (OpenAlex alerts, weekly).
- Library search (Scopus/WoS) in week 2 (`CLAIMS.md` "Still unverified").
- arXiv preprint at freeze (endorser needed) to timestamp the claims.
- Do not claim the ε-constraint method, the exact formulation or the offset buffers as new: they are tools.
  Novelty is in the question (structures in the right-of-way of universal-access networks), the comparison (A),
  the trade-off at network level (B), the city-scale counts (C), the width cost (D) and the benchmark (E).

---

## 10. Order of work (fits `ROADMAP.md` weeks; heavy runs on Kaggle)

| Week | Do | Cells |
|---|---|---|
| 2 (12–18 Oct) | R3 Kaggle run continues; R1-a warm starts in the R1 notebook; R1-b transfer exporter; R2-a hit budget; CapeTown1 session 1; library search | R1, R2, R3 |
| 3 (19–25 Oct) | R1-b transfer run; CapeTown1 session 2; R3-a tables from the Kaggle output; buffer-rule decision | R1, R3 |
| 4–5 (26 Oct–8 Nov) | R2-b exact fronts (Kaggle); R3-b Freetown; R2-d clearance; imagery check slums 1–2 | R2, R3 |
| 6–7 (9–22 Nov) | Data checkpoint; R3-c/d robustness; KISIP check starts; RL cutoff | R3 |
| 8 (23–29 Nov) | R1 and R2 final; figures 1–4; related work | R1, R2 |
| 9–11 (30 Nov–20 Dec) | R3 final both cities; KISIP check; Fig. 5–6; Tables 3–4 | R3 |
| 12–13 (21 Dec–3 Jan) | full EPB draft; benchmark package (datasheet, Croissant, DOI) | all |
| 14–16 (4–24 Jan) | mentor review; provenance appendix; freeze; arXiv; submit EPB; then Urban Data/Code article | all |

**Owners (adapt to team size):** pipeline + exact (R1-a, R2) · DRL + transfer (R1-b/c) · data + Freetown + imagery +
KISIP (R3-b/c, §5) · writing + figures + novelty watch (§7, §9).

---

## Sources (research of 11 Oct 2026; earlier evidence in `research/notes/`)
- Accorsi, Lodi & Vigo (2022), Guidelines for the computational testing of ML approaches to vehicle routing problems,
  Oper. Res. Lett. 50(2):229–234 — [arXiv 2109.13983](https://arxiv.org/abs/2109.13983v1)
- Joshi et al. (2021), learned TSP solvers do not generalise beyond training sizes — [arXiv 2006.07054](https://arxiv.org/pdf/2006.07054)
- Geisler et al. (ICLR 2022), generalisation of neural combinatorial solvers / adversarial robustness — [project page](https://www.cs.cit.tum.de/daml/robustness-combinatorial-solvers)
- Liu et al. (2022), How good is neural combinatorial optimization? — [DeepAI](https://www.deepai.org/publication/how-good-is-neural-combinatorial-optimization)
- Rehfeldt & Koch, exact Steiner tree branch-and-cut (Math. Programming) — [Springer](https://link.springer.com/article/10.1007/s10107-021-01757-5)
- Leitner, Ljubić & Sinnl, exact approaches for the bi-objective prize-collecting Steiner tree problem (INFORMS JOC) — [doi 10.1287/ijoc.2014.0614](https://pubsonline.informs.org/doi/fpi/10.1287/ijoc.2014.0614)
- Bi-objective Steiner tree with delays, ε-constraint (TU Wien) — [PDF](https://www.ac.tuwien.ac.at/files/pub/brandstaetter_15.pdf)
- EPB *Urban Data/Code* section — [Northumbria record](https://researchportal.northumbria.ac.uk/en/publications/urban-datacode-a-new-ep-b-section/)
- In-situ upgrading vs relocation in Chile (upgrading about one-third cheaper per household) — [NBER w34560](https://www.nber.org/papers/w34560)
- KISIP RAP disclosures (Kenya Ministry of Housing and Urban Development): [Jiwe Leupe](https://housingandurban.go.ke/wp-content/uploads/2020/12/Jiwe-Leupe-RAP-Disclosure-copy.pdf), [Makaburini](https://www.housingandurban.go.ke/wp-content/uploads/2019/10/Makaburini-Informal-Settlement-Kilifi-ARAP-Final.pdf), [Kiaruhiu](https://www.housingandurban.go.ke/wp-content/uploads/2019/05/Kiaruhiu-Informal-Settlement-Nyeri-RAP-Final.pdf)
- Kibera road developments technical brief (KDI, AAK, ITDP 2021): road-reserve standards should be reconsidered — [PDF](https://www.kounkuey.org/uploads/1700017/1618917898194/Technical_Brief_on_Kibera_Road_Developments_2021_AAK-KDI-ITDP_1_1_2.pdf)
- Open building dataset quality: Okyere, Lu & Brunn 2025 — [arXiv 2508.12872](https://arxiv.org/abs/2508.12872v1); comparative assessment of global building datasets (Sept 2026) — [arXiv 2609.28154](https://arxiv.org/pdf/2609.28154); Open Buildings on Indian heritage sites (ISPRS Annals 2025) — [PDF](https://isprs-annals.copernicus.org/articles/X-M-2-2025/73/2025/isprs-annals-X-M-2-2025-73-2025.pdf)
- Freetown settlements in OSM (CODOHSAPA/FEDURP 2023 survey) — [OSM wiki](https://wiki.openstreetmap.org/wiki/Freetown); SLURC community mapping — [blog](https://slurc.org/blog/community-led-mapping-with-urban-ark)
