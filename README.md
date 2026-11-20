# What does a street cost? Displacement-aware reblocking for informal settlements

When every home in a slum is given street access, how many structures end up inside the new roads, and how
much of that can smarter routing avoid, for how much extra road length? Research project, RVCE Bengaluru,
Oct 2026 – Jan 2027. Project rules and status: [`CLAUDE.md`](CLAUDE.md). Plan and gates: [`docs/PLAN.md`](docs/PLAN.md).

## Quick start
```bash
pip install -r requirements.txt
python -m pytest -q tests
python scripts/run_demo.py --buildings 200 --width 4
```

## Repository layout
| Path | Contents |
|---|---|
| `src/` | Library: road planner (`reblock_core.py`), real-data loader (`data_loader.py`), exact solver (`exact_steiner.py`) |
| `scripts/` | One script per experiment: R1 benchmark, R3 Bengaluru slums, slum footprint audit, any-area run, demo |
| `tools/drl/` | Baseline AI planner (Zheng et al. 2023): laptop setup/training, plan export, summary page |
| `tools/kaggle/` | Builders for the Kaggle notebooks, account check script |
| `tools/reporting/` | Progress-report PDF and the shareable R3 preview page |
| `notebooks/` | Generated Kaggle notebooks (DRL training, exact R1 solves); guide in `docs/KAGGLE.md` |
| `patches/` | Fixes applied to the Tsinghua code before training |
| `results/` | `r1/`, `r3/` metric tables (committed); `drl/` training runs (local only) |
| `tests/` | Automated tests for the library |
| `docs/` | Technical reports, audits, novelty claims, roadmaps, and manuals (`docs/audits/`, `docs/reports/`) |
| `presentations/` | Slide decks and presentations for capstone evaluations |
| `research/` | Decision report, research notes, earlier dossier PDFs (`research/reference/`) |

Local only (git-ignored): `data/` downloads and caches, `reports/` generated PDFs, `results/drl/`,
`road-planning-for-slums/` (Tsinghua clone), `.venv/`.

## Main commands
| Task | Command |
|---|---|
| R1 benchmark on the 4 Tsinghua windows | `python scripts/r1_windows.py --widths 3 4 6` |
| R3 on all Bengaluru slums (resumable) | `python scripts/r3_slums.py` (add `--max-k 2` for the k ≤ 2 target) |
| Footprint audit (data gate) | `python scripts/slum_audit.py --osm-limit 0` |
| Progress report PDF | `python tools/reporting/make_progress_report.py` |
| R3 preview page | `python tools/reporting/make_r3_preview.py` |
| Rebuild Kaggle notebooks | `python tools/kaggle/build_kaggle_notebook.py` · `python tools/kaggle/build_kaggle_r1_notebook.py` |

## Data and licences
Bengaluru slum boundaries: BBMP via OpenCity (public domain). Building footprints: Google and Microsoft via
VIDA (ODbL). Streets: OpenStreetMap (ODbL). The Tsinghua/Brelsford windows have no data licence: they are used
for research but never re-hosted, so `results/drl/` and anything drawn from them stay out of this repository.
