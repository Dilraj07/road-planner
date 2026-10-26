# Kaggle R1 exact run, 26 Oct 2026

- **What:** `notebooks/kaggle_r1_exact.ipynb`, private Kaggle CPU session (4 cores).
- **Code:** bidirected formulation with warm-start (`directed=True`, `src/exact_steiner.py`).
- **Results:**
  - **CapeTown2 steiner_min_hit**: all three widths (3.0, 4.0, 6.0 m) proven **Optimal** (0.0 gap)!
    - w = 3.0 m: 115.6 m, **25 / 59** structures hit (1008.5 s, Optimal) — improves on 6 Oct timeout (28 hit, 24.4% gap).
    - w = 4.0 m: 115.6 m, **25 / 59** structures hit (409.1 s, Optimal) — matches 6 Oct optimal plan.
    - w = 6.0 m: 112.7 m, **27 / 59** structures hit (801.8 s, Optimal) — improves on 6 Oct timeout (28 hit, 25.6% gap).
  - **india steiner_min_hit**: w = 3.0 m reached 34 structures hit at 77.6 m (down from 36 hit in previous runs) before time limit.
- **Files:** `r1_windows_kaggle.csv`, per-job CSVs (`r1_CapeTown2_length_clearance_paper.csv`, `r1_CapeTown2_min_hit.csv`, `r1_india_length_clearance_paper.csv`) and `logs/`.
