# CLAUDE.md — Displacement-aware reblocking

Read this first in every session. Detail lives in `docs/`; evidence lives in `research/`.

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
4. **Respect gates** in `docs/PLAN.md`. A failed gate means the documented pivot, not more effort.
5. **Licences:** do not copy prclz code (GPL-3) — we reimplement. Do not publicly re-host the Tsinghua
   or Brelsford data (no data licence). The public dataset is the Bengaluru ODbL benchmark only.
6. **Compute:** classical pipeline first. DRL runs are capped (~280 core-hours total), none start after week 7.
7. Distinguish "structures affected" (in the right-of-way) from "households relocated off-site".

## Code layout
- `src/reblock_core.py` — tessellate → boundary graph → per-edge displacement → Steiner sweep → front.
  Tested on Python 3.11 (momepy 0.11) and 3.12 (momepy 1.0). Read its docstring for the stated simplifications.
- `src/run_demo.py` — `python src/run_demo.py --buildings 200 --width 4` (~1 s).
- `tests/test_core.py` — `python -m pytest -q tests`.
- `patches/tsinghua_fixes.patch` — fixes 3 blockers in the Tsinghua repo; see `docs/TSINGHUA_SETUP.md`.
- `tools/env_probe.py` — times the Tsinghua environment on CPU without torch.
- `tools/setup_drl.ps1`, `tools/train_drl.ps1` — Windows laptop DRL setup/training; guide in `docs/TRAINING_LAPTOP.md`.
- `tools/kaggle_check.sh` — run first in every new Kaggle account; record output in `docs/COMPUTE.md`.

## Commands
```bash
pip install -r requirements.txt
python -m pytest -q tests
python src/run_demo.py --buildings 500 --width 4
```

## Next code to write (in order)
1. Real-data loader: buildings (VIDA/Open Buildings GeoParquet via DuckDB bbox) + OSM blocks (osmnx),
   reprojected to a metric UTM CRS.
2. Distinct-building penalty variant (avoid double counting) and offset-buffer sensitivity.
3. 45 m emergency-reach metric.
4. Adapter: run the Steiner pipeline on the Tsinghua windows' plot polygons (each place ≈ one structure
   in Cape Town and Mumbai windows) so R1 compares like with like.
5. HiGHS exact Steiner for blocks with ≤ ~20 terminals; SCIP-Jack if the licence arrives.

## Key facts (verified — see research/ for sources)
- Tsinghua repo is official (MIT, commit a3d86fb). Needs patches to run; eval.py is broken (use `train.py --infer`).
- Its four windows are 27–200 m blocks: Epworth (Harare), two Khayelitsha (Cape Town), eastern Mumbai.
- DRL training is CPU-bound: 8–60 ms/step, ~9–66 core-hours per run. Steiner: 0.3–3 s per block incl. sweep.
- Paper baselines include no Steiner tree; it never mentions prclz, Million Neighborhoods or Open Reblock.
- Closest prior art: Soman et al. 2020 (zero-width reblocking length, Freetown/Monrovia, "several additional
  hundreds of kilometers"); Bettencourt & Marchio, Nature 2025 (measures k, plans nothing).
- No public GIS dataset of human "after" reblocking plans exists — do not design anything that needs one.

## When unsure
Open `research/Reblocking project novelty and feasibility.md` (the decision report). It supersedes the
older dossier in `reference/` where they differ.
