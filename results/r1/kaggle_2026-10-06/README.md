# Kaggle R1 exact run, 6 Oct 2026 (cross-check; superseded)

- **What:** `notebooks/kaggle_r1_exact.ipynb`, private Kaggle CPU session (4 cores), four HiGHS solves in parallel,
  10 h limit each: CapeTown2 and india × {shortest + clearance, fewest structures} at w = 4 m. Smoke test CapeTown1.
- **Code:** the notebook embeds `src/exact_steiner.py` and the R1 script exactly as of commit 17f14c1 (solver and
  R1 logic unchanged until 7 Oct; builds 88fb5b3 and e8b3f56 differ only in paths). Formulation: **undirected**
  multi-commodity flow (`directed=False` in the current solver).
- **Files:** `r1_windows_kaggle.csv` (8 rows), per-job CSVs and `logs/`; `kaggle_output.zip` is the download as
  received (git-ignored).
- **Status:** superseded for the shortest networks. The bidirected formulation (7 Oct) proves CapeTown2 optimal at
  103.9 m in 0.9 s and india at 66.5 m in 17 s, below this run's 104.7 m and 66.8 m after 10 h (gaps 14.3 %, 15.9 %).
  This run's CapeTown2 fewest-structures plan (25 structures, 115.6 m, proven optimal) is the reference the local
  solver must reproduce. Numbers in the paper come from `results/r1/r1_windows.csv`, not from this folder.
