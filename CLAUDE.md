# CLAUDE.md — Displacement-aware reblocking

Read this first in every session. Detail lives in `docs/`; evidence lives in `research/`.
Plan from now to the finish line (tasks, venues, constraints): `docs/ROADMAP.md`.
How each result becomes a publishable finding (methods, evidence, manuscript): `docs/PUBLICATION_PLAN.md`.

## The project in one sentence
At a given road width, how many structures and residents does universal street access in an
informal settlement put inside the road, and how much of that can smarter routing avoid for how
much extra road length?

Working title: **"What does a street cost? Displacement-aware reblocking for informal settlements."**
Team: 2–4 CSE-AIML undergraduates, RVCE Bengaluru. Semester: Oct 2026 – Jan 2027. Compute: free Kaggle only.

## The three results (the finish line is these, nothing more)
- **R1 — Benchmark.** On the four windows shipped with Zheng et al. (KDD 2023), score: the DRL planner,
  length-only Steiner, clearance-weighted Steiner (prclz-style), displacement-aware Steiner.
  Metrics: new road length, mean parcel-to-parcel travel distance, structures and residents inside the
  w-metre right-of-way, share of structures within 45 m of a road ≥ 4 m wide.
- **R2 — Tradeoff front.** Length vs structures hit, from a log-spaced λ sweep on every block; exact
  optima on a sample.
- **R3 — City table.** Bengaluru notified slums + Freetown (to extend Soman et al. 2020) at widths
  3, 3.7, 4, 6, 6.1 m, for targets k ≤ 2 and k = 1.

Every outcome is publishable: "routing avoids X% of displacement", "routing doesn't help — width
standards set the cost", "DRL wins on travel distance", or "DRL doesn't reproduce" are all results.

**Finish line: 24 Jan 2027** — frozen 8-page ACM two-column paper, public code, ODbL Bengaluru benchmark.
Targets: CUPUM 2027 (12 Feb 2027, confirmed), KDD 2027 Datasets & Benchmarks (~8 Feb 2027, estimate).

## Non-negotiable rules
1. **Novelty wording is fixed.** Use only the sentences in `docs/CLAIMS.md`. Never write any phrase on its
   "forbidden" list. If you think something new is novel, run a search and log it before claiming it.
2. **Every number in the paper must trace to a script + commit.** No hand-typed results.
3. **Scope test:** before starting any task, name which cell of R1/R2/R3 it fills. If none, it waits.
4. Follow the eligibility criteria in `docs/ROADMAP.md` and the compute decisions in `docs/COMPUTE.md`.
5. **Licences:** do not copy prclz code (GPL-3) — we reimplement. Do not publicly re-host the Tsinghua
   or Brelsford data (no data licence). The public dataset is the Bengaluru ODbL benchmark only.
6. **Compute:** classical pipeline first. DRL runs are capped (~280 core-hours total), none start after week 7.
7. Distinguish "structures affected" (in the right-of-way) from "households relocated off-site".

## Code layout
```
src/              library: reblock_core.py (tessellate -> graph -> displacement -> Steiner front, k targets,
                  hit definitions, 45 m reach), data_loader.py (VIDA + OSM blocks in UTM, city caches),
                  exact_steiner.py (HiGHS group-Steiner MILP)
scripts/          one runnable script per experiment: 03_r1_windows.py (R1), 03_r3_slums.py (R3 Bengaluru),
                  01_slum_audit.py (data gate), 03_run_area.py (any bbox), 03_run_demo.py (synthetic demo)
tools/drl/        DRL baseline: setup/train .ps1 (Windows laptop), drl_export_plan.py, env_probe.py,
                  smoke.yaml, make_drl_summary.py
tools/kaggle/     notebook builders (rebuild after editing the patch, tools/drl/ or the R1 code), kaggle_check.sh
tools/reporting/  05_make_progress_report.py (PDF), 05_make_r3_preview.py + template (shareable R3 page)
notebooks/        generated Kaggle notebooks: kaggle_drl_train.ipynb, kaggle_r1_exact.ipynb, kaggle_r3.ipynb (R3)
patches/          tsinghua_fixes.patch (4 crash fixes + opt-in speedup; docs/TSINGHUA_SETUP.md)
results/          r1/, r3/ metric CSVs (committed); drl/ runs (git-ignored, Tsinghua data)
data/             raw downloads + caches (git-ignored); reports/ generated PDFs (git-ignored)
docs/  research/  plan, claims, data, compute, Kaggle guides; research notes + research/reference/ PDFs
```

## Commands
```bash
pip install -r requirements.txt
python -m pytest -q tests
python scripts/03_run_demo.py --buildings 500 --width 4
python scripts/03_r3_slums.py                 # resumable; appends to results/r3/bengaluru_r3_blocks.csv
python tools/reporting/05_make_progress_report.py
```

## Progress on the code plan
1. Real-data loader — done 4 Oct (`src/data_loader.py`); terminals = buildings deeper than the k target.
2. Distinct-building penalty — done (`plan_distinct`); still open: offset-buffer sensitivity.
3. 45 m emergency-reach metric — done (`emergency_reach_share`).
4. R1 adapter on the Tsinghua windows — done (`scripts/03_r1_windows.py`, scored with their MyGraph code).
5. Exact Steiner — done (`src/exact_steiner.py`, HiGHS, bidirected flow since 7 Oct): R1 shortest networks proven
   optimal on all four windows in minutes; fewest-structures status/gap per row in `results/r1/r1_windows.csv`.
Open decisions: "hit" definition (any / >= 10% / >= 50%), Bengaluru data gate (imagery check), households metric,
venues + presenters (visa/fees), DRL CapeTown1 run (recommended, weeks 2–3). See `docs/ROADMAP.md` section 7.

## Key facts (verified — see research/ for sources)
- Tsinghua repo is official (MIT, commit a3d86fb). Needs patches to run; eval.py is broken (use `train.py --infer`).
- Its four windows are 27–200 m blocks: Epworth (Harare), two Khayelitsha (Cape Town), eastern Mumbai.
- DRL training is CPU-bound: measured ~46 core-hours per Epworth run on Kaggle (docs/COMPUTE.md); CapeTown2
  and india are not retrained (published numbers used). Steiner heuristic: 0.3–3 s per block incl. sweep.
- Paper baselines include no Steiner tree; it never mentions prclz, Million Neighborhoods or Open Reblock.
- Closest prior art: Soman et al. 2020 (zero-width reblocking length, Freetown/Monrovia, "several additional
  hundreds of kilometers"); Bettencourt & Marchio, Nature 2025 (measures k, plans nothing).
- No public GIS dataset of human "after" reblocking plans exists — do not design anything that needs one.

## When unsure
Open `research/Reblocking project novelty and feasibility.md` (the decision report). It supersedes the
older dossier in `research/reference/` where they differ.
