# Roadmap to a publishable paper (written 7 Oct 2026, week 1)

> Technical plan per contribution (methods, evidence, reviewer answers, manuscript outline): `docs/PUBLICATION_PLAN.md` (11 Oct).

What this document is: the detailed plan from today to a submitted paper, with what to do, how, who, and what could
stop publication. It follows the team's decision in `docs/PLAN.md` (PR #2, 5 Oct): **journal first (Environment and
Planning B or CEUS)**, conferences optional. The evidence for every constraint is in
`research/notes/publication_constraints.md`. Every task names the result cell it fills (CLAUDE.md rule 3); nothing
here adds a fourth result. Section 2b reviews the 5 Oct methodology changes; section 7 lists decisions only the team
can make.

---

## 1. Verdict in one screen

**Novelty: intact.** Claims A–D (`docs/CLAIMS.md`) were re-checked on 7 Oct against everything published since the
4 Oct check: citers of Zheng et al., Brelsford et al. and Soman et al., recent arXiv work on learned road planning
(CityPlanner, Sep 2026; USTBench) and new informal-settlement papers. Nobody plans a universal-access network and
counts the structures inside its right-of-way, and nobody compares the DRL planner with Steiner reblocking. A fifth
claim (E, the public benchmark) is drafted in `CLAIMS.md` for the team to approve.

**Restrictions: none that block publication.**
| Worry | Finding | What we must do |
|---|---|---|
| Base work is from Tsinghua (China) | Code is MIT-licensed; India's rule needs Home/External Affairs approval only for MoUs, exchange programmes or agreements with Chinese institutions; US export rules exclude published research | Keep their MIT notice with our patch (done: `patches/NOTICE`); no formal agreement or co-authorship with Tsinghua without RVCE clearance |
| Their four windows' data | No data licence (from Brelsford/SDI) | Use, cite, publish metrics; never re-host geometry (rule 5); ask SDI/Brelsford before printing window maps |
| Indian map rules | Since Feb 2021 Indian entities need no approval to make and publish geospatial data (except a negative list of sensitive sites) | Keep maps at slum/ward scale; no national outline |
| Ethics | Building-level "inside the road" layers could be misread as demolition lists | Publish aggregates only; frame as the cost of in-situ access; ethics statement |
| Money and travel | The journal route (team decision) needs neither: EPB charges no fees. Conferences would: KDD needs an author in San Jose (US visa waits in India: 6.5–12 months) plus fees; CUPUM papers need an author in Sydney (posters can be virtual) | Add conferences only where travel is funded or virtual (section 5) |
| arXiv preprint | First-time submitters need an endorser (since Jan 2026) | Mentor finds an endorser by December |

**The five things that matter most now**
1. **Train the DRL model on CapeTown1** (one run, ~60 core-hours, must start before week 7). Without it, R1 has no
   DRL plan on a window with structures, so "how many structures does the learned planner put inside the road?" stays
   unanswered. Budget allows it: ~185 of 280 DRL core-hours used.
2. **Fix the buffer rule, then redo R3 from scratch on Kaggle** (the laptop disk is full). The 92 finished slums
   used centred buffers; the 5 Oct offset buffers change every hit count, so they must not be resumed into the same
   file (section 2b). Then all 509 slums at k = 1 and k ≤ 2, then Freetown.
3. **Exact answers everywhere they are cheap.** The new solver formulation proves R1 optima in minutes; use it for
   exact trade-off fronts (R2) on a sample of real blocks.
4. **The imagery check** (R3 + data checkpoint, week 6): trace 3 slums and compare with the satellite footprints, so
   reviewers cannot dismiss the structure counts. (Households: the team chose geometric displacement only; see 2b.)
5. **Settle the open decisions in section 7** (buffer rule, claims wording, gates and freeze) and find an arXiv
   endorser.

---

## 2. Where each result stands (7 Oct)

| Cell | Status | Evidence |
|---|---|---|
| R1 · shortest Steiner, 4 windows | **proven optimal on all four** (bidirected flow formulation, minutes per window) | `results/r1/r1_windows.csv`, `src/exact_steiner.py` |
| R1 · clearance-weighted Steiner | degenerate on the windows: places *are* the structures, so every edge has zero clearance and the plan equals the shortest one. Report this; run the clearance baseline on Bengaluru blocks instead | `note` column in the R1 CSV |
| R1 · fewest-structures Steiner | CapeTown1 optimal at 3/4/6 m; CapeTown2 optimal at 4 m (25 structures, Kaggle); india 4 m: 35 (gap 14 %); 3 m and 6 m on both: 15-min solves, gaps 24–47 %, and the 3 m plans hit *more* structures than the 4 m ones, so they are far from optimal → warm starts (S2) | `results/r1/r1_windows.csv` (`source` column) |
| R1 · DRL rerun | Epworth seeds 0 (done), 1 and 2 (resuming). Epworth has plots, not structures | `results/drl/` (local), `results/drl/README.md` |
| R1 · DRL on a window with structures | **missing** → CapeTown1 run (task R1-3) | — |
| R1 · residents | not possible on the windows (no population data); report structures only, say so | — |
| R2 · λ sweep | λ = 0, 1, 10, 100 on 91 Bengaluru slums at 5 widths | `results/r3/bengaluru_r3_blocks.csv` |
| R2 · exact fronts on a sample | not started (now feasible) | — |
| R3 · Bengaluru k = 1 | 92 of 509 slums, computed **before** the offset-buffer change (centred buffers) → preview only; recompute after the buffer decision | same CSV |
| R3 · Bengaluru k ≤ 2 | code done (`--max-k 2`), not run | `scripts/r3_slums.py` |
| R3 · Freetown | not started (download failed: full disk) | — |
| R3 · residents in right-of-way | not started | — |
| Data gate (week 6) | partly: count check passes where a referee exists; imagery check of 3 slums pending | `docs/DATA.md` |

We are in week 1, but much of the weeks 3–5 work is already done. Use the slack for the strengtheners in section 3,
not for new results.

## 2b. Review of the 5 Oct methodology changes (PR #2): please read before the next R3 run

Tests pass on the merged code. Four points need a team decision; none was changed in this review.

1. **Offset buffers: tie order.** `edge_displacement` picks, per candidate edge, the centred, left or right buffer
   with the fewest buildings touched, but on a tie it prefers left, then right, over centred. On synthetic blocks
   (8,125 candidate edges, 80–400 buildings) the centred road was among the best on 99 % of edges, yet an offset was
   chosen on 59 % of those ties; an offset was strictly better on only 1 %. So most offsets come from the tie order,
   not from fewer hits. Fix (one line): keep centred unless an offset is strictly better.
2. **Offset buffers: method.** Each edge chooses its side independently, so consecutive edges of one road can jump
   between sides, and maps draw the centreline while hits use the offset buffer. Choosing by raw intersection counts
   also does not minimise hits under the ≥ 10 % / ≥ 50 % definitions. Recommendation: centred as the default (it is
   what the claims describe), "best side per road" as a sensitivity (S9). Either way, record the buffer mode in every
   results row and **rerun R3 from scratch** with one mode.
3. **Network reach is always 1.0 here.** `network_reach_share` zeroes the planned edges and measures path length
   from the road; every plan connects all terminals, so every row gets 1.0 (checked on synthetic blocks at
   λ = 0, 10, 100). The 45 m straight-line emergency reach (`share_reach`) remains the informative access metric.
4. **TLS certificate checks are switched off for the whole process** (`ssl._create_default_https_context =
   ssl._create_unverified_context` in `src/data_loader.py`). Downloads could then be silently altered. Fix: use the
   `certifi` CA bundle for the failing request (or set `SSL_CERT_FILE`) and remove the global switch.

Also decided in PR #2: report geometric (structure) displacement only, because footprints do not match household
counts. That is consistent with the audit, but claims B and C in `CLAIMS.md` still say "structures and residents" /
"modelled residents": their wording must change with that decision (team sign-off, rule 1).

---

## 3. What makes the paper strong (and what reviewers will check)

The paper's argument, with placeholders to fill (every XX comes from a script + commit, rule 2):
> At w = 4 m, giving every structure street frontage in Bengaluru's XX notified slums needs XX km of new road and
> puts XX structures inside the right-of-way; routing around structures avoids XX % of them
> for XX % more road. At 6 m, the Indian fire-access width, the count rises to XX. On the four benchmark windows the
> learned planner builds XX× more road than the proven-shortest network, buys XX % shorter trips, and puts XX
> structures inside the road where the fewest-structures plan puts XX.

Strengtheners, ranked by value for effort:

| # | Strengthener | Cell | Why reviewers care | Effort |
|---|---|---|---|---|
| S1 | DRL plan on CapeTown1 scored for structures | R1 | Only way to compare learned vs Steiner on displacement | 2 Kaggle sessions |
| S2 | Proven optima at 3/4/6 m on all windows: done for shortest (seconds). Fewest-structures is the hard case: 15 min leaves 20–42 % gaps; only CapeTown2 at 4 m is proven (Kaggle, 10 h) | R1 | "Is your baseline weak?" is the first question | done / see below |
| S3 | Exact fronts (ε-constraint: min length s.t. ≤ H structures) on ~200 sampled Bengaluru blocks; heuristic gap per block | R2 | Turns "our heuristic" into "within X % of optimal" | 1–2 weeks |
| S4 | *Optional (team chose structures only, 5 Oct):* a households range as context (KSDB 2011 households allocated by footprint area; WorldPop cross-check); "affected" ≠ "relocated" (rule 7) | R3 | Reviewers will ask what a structure means in people (≈ 4 households per footprint) | 1 week |
| S5 | Imagery check of 3 slums + footprint-source sensitivity (Google vs Microsoft footprints; traced footprints) | R3 / data gate | ML footprints merge shack roofs | 2–3 person-days |
| S6 | Width standards tied to sources: 3 m, 3.7 m, 4 m (Cape Town by-law s.12), 6 m (NBC 2016, primary text still to read), 6.1 m (IFC 503.2.1) | R3 | Makes the width curve a policy result | done in code; cite |
| S7 | k ≤ 2 vs k = 1 (Soman et al.'s target vs full frontage) | R3 | Direct comparison with prior targets | Kaggle hours |
| S8 | Freetown at the same widths, set against Soman et al.'s "several additional hundreds of kilometers" (read their Figs 8b/9b for km) | R3 | Extends the closest prior art on its own city | 1–2 weeks |
| S9 | Sensitivity: hit definition (any / ≥ 10 % / ≥ 50 %), road offset, street definition (drivable vs all OSM ways) | R2/R3 | Robustness of the headline numbers | days (Kaggle) |
| S10 | Clearance-weighted baseline on Bengaluru blocks | R1/R2 | Completes the baseline set where it is meaningful | 1 day |
| S11 | Public benchmark (instances + evaluator + datasheet + Croissant + DOI) | R3 → claim E | Needed for an EPB Urban Data/Code article and NeurIPS E&D | 1–2 weeks |

Cut order if time runs short (from `PLAN.md`): cut widths before cities; cut S9 variants before S4/S5; Monrovia
is never on the critical path.

---

## 4. Week-by-week plan

Week 1 starts Mon 5 Oct 2026. The journal plan in `PLAN.md` no longer lists the gates; until the team decides
(section 7), the old gates are kept below as internal checkpoints, evaluated with `/gate <name>`. A journal has no
deadline, so the dates are milestones the team sets for itself; the 24 Jan freeze is the one in `CLAUDE.md`.

| Week (dates) | Tasks → cell | Output | Gate |
|---|---|---|---|
| **1** (5–11 Oct) | Exact re-run of R1 at 3/4/6 m (R1) ✓; file Kaggle R1 run as cross-check ✓; DRL seeds 1–2 resume (R1); team reads this roadmap; mentor actions M1–M4 (section 5) | `results/r1/`, docs | — |
| **2** (12–18 Oct) | **Start DRL CapeTown1, session 1** (R1-3); team decides the buffer rule (section 2b), then build the `kaggle_r3` notebook and rerun **all** Bengaluru slums at k = 1 into a fresh CSV (R3); Scopus/WoS search in the RVCE library (novelty gate); placeholder abstract with XX if not yet written; follow up the SDI/Brelsford emails | DRL checkpoint; R3 CSV | **Novelty gate** (wk 2) |
| **3** (19–25 Oct) | CapeTown1 session 2 + plan export → structures hit by DRL (R1); Bengaluru k ≤ 2 (R3); exact ε-fronts on the 3 windows with structures (R2) | R1 table complete | — |
| **4** (26 Oct–1 Nov) | Freetown pull + k = 1 and k ≤ 2 on Kaggle (R3); stratified block sample + exact fronts (R2); imagery check, slums 1–2 (data gate) | R2 sample CSV | Decide conference add-ons (sec. 5) |
| **5** (2–8 Nov) | Fronts on Epworth_Before (gate requirement); clearance baseline on Bengaluru blocks (R1/R2); imagery check, slum 3 | | **Pipeline gate** (wk 5) |
| **6** (9–15 Nov) | Data-gate evidence: imagery vs VIDA counts and merged roofs; decide Bengaluru = primary or sensitivity case (R3) | `docs/DATA.md` update | **Data gate** (wk 6) |
| **7** (16–22 Nov) | No DRL run may start after this week; AAAI-27 workshop paper (due 20 Nov) only if a matching workshop is listed | 4-page cut (optional) | **RL gate** (wk 7) |
| **8** (23–29 Nov) | R1 table and R2 fronts final; all figures drafted; related work written (must-cite list) | figures in `reports/` | **Midpoint gate** |
| **9–11** (30 Nov–20 Dec) | R3 final: 5 widths × k ≤ 2 / k = 1 × Bengaluru + Freetown; sensitivities S9; exact-optimum sample; Freetown vs Soman | `results/r3/` final | cut widths before cities |
| **12–13** (21 Dec–3 Jan) | Full draft in EPB format (about 8,000 words); a short conference cut only if one is added; benchmark packaged (ODbL, datasheet, Croissant, Zenodo DOI); arXiv endorser confirmed | draft PDF | WWW workshop (4 Jan) if matching |
| **14–15** (4–17 Jan) | Faculty review and revision; ethics statement; reproducibility check from a clean clone | revised draft | IJCAI AI4SG only with a written partner |
| **16** (18–24 Jan) | **Freeze**; code + data public; arXiv preprint; CUPUM paper/poster drafted | frozen PDF, DOI | finish line |
| after | Journal submission (EPB, or CEUS) when the draft is ready · optional CUPUM poster (12 Feb, virtual) · optional NeurIPS E&D (~May) | | |

### How to do the main tasks

**R1-3 · DRL on CapeTown1** (`notebooks/kaggle_drl_train.ipynb`, guide `docs/KAGGLE.md`)
- New notebook copy, settings: `SLUM = "CapeTown1"`, `CFG = "capetown1"`, `SEED = 0`, `RUN_SMOKE_TEST = True` in
  session 1 only. The notebook now saves a checkpoint every iteration (the repo's `capetown1.yaml` saves every 10).
- ~8–9 min per iteration × 100 ≈ 14–15 h → 2 sessions. Resume exactly as for the Epworth seeds (attach the
  notebook's own latest output; check the log says it loaded the latest checkpoint).
- Then: `python scripts/r1_windows.py` picks up `results/drl/CapeTown1_capetown1_seed0/plans/*ckpt-best/` and
  scores the DRL plan with the same evaluator, including structures inside the right-of-way.

**R3 on Kaggle** (built 10 Oct, running since 11 Oct: `notebooks/kaggle_r3.ipynb`; centred and "best" buffers side by side, so the buffer decision in 2b can be made from real results)
- Embed `src/` and `scripts/r3_slums.py`; download the BBMP slum polygons from OpenCity; read VIDA by bounding box
  with DuckDB; attach the cached Bengaluru street network as a private Kaggle dataset (avoids Overpass limits).
- Run slums in parallel (4 cores), resumable (the script already skips finished slums), 11 h per session. Start a
  fresh CSV after the buffer decision and record the buffer mode in every row, so no file mixes two methods.
- Same notebook with Freetown settings (VIDA `country_iso=SLE`, OSM streets, Million Neighborhoods blocks for
  comparison).

**S2 · closing the fewest-structures gaps** (optional; report certified gaps if not done)
- First, warm starts: every plan is feasible at every width, and a narrower road can only touch fewer structures, so
  each width's solve should start from the best plan found at any width (and save its plan for the next solve). This
  alone removes the current inconsistency (3 m plans worse than the 4 m optimum).
- Then, if gaps stay large: one more Kaggle session of `kaggle_r1_exact.ipynb` (rebuild first: it now uses the
  bidirected formulation) for CapeTown2/india at 3 and 6 m, 10 h each, 4 in parallel.
- Stronger: give HiGHS the heuristic plan as a starting solution, and add cut constraints on the place-adjacency
  graph (a road to a landlocked place must cross every ring of places around it). Try SCIP only if both fail.

**S3 · exact fronts** (new small script `scripts/r2_exact_fronts.py`)
- Sample ~200 blocks stratified by size; for each, solve min hits (H*), then min length with ≤ H structures for
  H = H*, …, hits of the shortest plan (ε-constraint) with `solve_group_steiner`; compare with the λ-sweep front.
- Report per-block gap of the heuristic front and the share of blocks solved to optimality.

**S4 · households range (optional)**
- Allocate each slum's KSDB 2011 households to its footprints by area; households in the right-of-way = sum over hit
  footprints. Cross-check with WorldPop 100 m (CC BY 4.0). State clearly: 2011 counts, 2023–24 buildings.

**S5 · imagery check** (one person, ~1 day per slum)
- Pick 3 slums of different density. Trace buildings over imagery licensed for tracing (Bing or Esri World Imagery in
  the OSM iD/JOSM editors; never trace Google imagery). Compare counts, sizes and merged roofs with VIDA; rerun hits
  with traced footprints.

---

## 5. Publication plan

**Path, following the team's journal-first decision** (no travel or fees needed for the core outputs):
1. **Journal (primary): Environment and Planning B: Urban Analytics and City Science** (no fees; double-anonymised;
   original manuscripts about 8,000 words, each figure or table counting 250–500 words; an *Urban Data/Code* article
   of 3,000 words can describe the benchmark separately). Alternative: **CEUS** (free subscription route; median about
   169 days to acceptance). Submit when the paper is ready; the internal freeze stays 24 Jan.
2. **arXiv preprint** at freeze, to timestamp the claims (needs an endorser; check the journal's preprint policy).
3. **Optional conference visibility:** CUPUM 2027 (12 Feb): poster (virtual presentation allowed), or a conference
   paper if someone can travel to Sydney (check Australian visa times; fees are announced in Feb). NeurIPS 2027
   Evaluations & Datasets (about May, Europe) suits the benchmark and the reproduction results. An AAAI-27 workshop
   (20 Nov; Canada visa about 1 month) only if a matching workshop is listed.
4. **Not recommended: KDD 2027 D&B.** It needs an author in San Jose at the standard registration rate (US visa
   appointments in India: 6.5–12 months) and an article fee unless RVCE is in ACM Open.

**Mentor actions (please start this month)**
- **M1:** only if an ACM venue is added later: check whether RVCE is in ACM Open (the participants list).
- **M2:** find an arXiv endorser (any faculty member with arXiv papers in cs.* or physics.soc-ph).
- **M3:** only if an in-person conference is added: travel funding (RVCE; ACM India–IARCS travel grants).
- **M4:** approve the ethics approach (aggregated release) and, if possible, one contact with a residents'
  organisation or urban-research institute for feedback (needed anyway for IJCAI AI4SG).

**Paper package checklist**
- [ ] Format: EPB original manuscript (about 8,000 words incl. figures) as the main text; an 8-page ACM cut only if a conference is chosen
- [ ] Claims only in `CLAIMS.md` wording; no forbidden phrases; must-cite list complete (incl. 7 Oct additions)
- [ ] Every number from a script + commit (a table in the appendix maps figure → script → commit)
- [ ] "Structures affected" vs "households relocated" kept distinct (rule 7)
- [ ] Data availability: windows fetched from the Tsinghua repo by the reader; Bengaluru/Freetown benchmark on Zenodo (ODbL)
- [ ] Code licence for our code (MIT suggested); `patches/NOTICE` keeps Tsinghua's MIT notice
- [ ] Ethics statement: aggregated outputs, purpose (in-situ access), no human subjects, limitations
- [ ] Datasheet + Croissant metadata for the benchmark; reproducibility instructions from a clean clone
- [ ] ORCID iDs for all authors; author contributions statement

---

## 6. Risks and what we do about each

| Risk | Signal | Response (documented pivots first) |
|---|---|---|
| Scooped (Bettencourt group, Tsinghua lab) | new citer or arXiv paper | `/novelty-check` on it; novelty-gate pivot in `PLAN.md`; arXiv preprint at freeze |
| Data gate fails (merged roofs, sources > 2× apart) | week-6 imagery check | Bengaluru becomes a sensitivity case; Freetown carries R3 (`PLAN.md`) |
| Fewest-structures solves don't finish on some blocks | `status` ≠ Optimal | report the certified gap; heuristic front stays; exact sample smaller |
| CapeTown1 DRL not done by week 7 | RL gate | stop retraining; score Steiner against published DRL numbers; report the gap |
| No travel money / visa | October decision | journal + CUPUM poster + arXiv; no in-person venues |
| Team is 2 people | — | fallback shape in `PLAN.md` from the start |
| Laptop disk full | R3 crash | all heavy runs on Kaggle |
| Results misread as eviction lists | ethics review | aggregate only; framing; partner feedback |
| Reviewer: "footprints overstate displacement" | — | three hit levels, households, imagery check, sensitivity |
| Reviewer: "HS-MC already is reblocking" | — | answer in `CLAIMS.md` A (Steiner bound, proven optima, displacement metrics) |

---

## 7. Decisions needed from the team and mentor

| Decision | Recommendation | By |
|---|---|---|
| Headline "hit" definition | Report two levels: *affected* (any overlap) and *largely inside* (≥ 50 % of footprint); ≥ 10 % in sensitivity | week 3 |
| Start CapeTown1 DRL now | Yes: fills R1's missing displacement comparison, fits the compute cap | week 2 |
| R3 location | Kaggle notebook (and free the laptop disk anyway) | week 2 |
| Conference add-ons to the journal | CUPUM poster (virtual) if wanted; no KDD | end of Oct |
| Claim E | Approve after the benchmark DOI exists | week 13 |
| Release granularity | Instances + evaluator public; per-slum results only aggregated; no per-building hit flags | week 12 |
| Monrovia | Only after Bengaluru + Freetown are complete | week 11 |
| Offset-buffer default and tie order (2b, points 1–2) | Centred default, offset only when strictly better; "best side per road" as a sensitivity; buffer mode recorded per row | before the next R3 run |
| Claims B/C wording after "geometric displacement only" (2b) | Replace "structures and residents" / "modelled residents" with structure counts, or keep a households range as context | week 3 |
| Gates and the 24 Jan freeze vs the journal plan | Keep 24 Jan as the internal freeze and the week-7 DRL cutoff (CLAUDE.md rule 6); keep the gates as checkpoints; update CLAUDE.md (rule 4 and the finish line) to match the journal plan | week 2 |
| TLS fix in `data_loader.py` (2b, point 4) | certifi bundle instead of the global switch | week 2 |

---

## 8. Parking lot (after the paper; not in scope now)
Community-facing editing tool (OpenReblock-style) · costs in rupees per structure and per km · other Indian cities
(Mumbai, Delhi) · learned surrogate for the exact solver · LLM planning agents as extra baselines · drainage and
water networks on the same blocks.
