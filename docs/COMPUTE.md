# Compute budget (free Kaggle only, no GPU needed)

| Workload | Unit cost | Planned volume | Budget |
|---|---|---|---|
| DRL training (R1) | 9–66 core-h per run (measured: 8–60 ms/step) | 1 run per window + 2 extra seeds on Epworth; none after week 7 | ≤ ~280 core-h |
| Steiner + 11-λ sweep (R2, R3) | 0.28 s (50 bldgs), 0.39 s (100), 0.98 s (200), 2.94 s (500) per block, single core | windows: seconds; 10k city blocks ≈ 1–3.5 Kaggle-hours at ≤200 bldgs | ≤ ~100 core-h |
| Exact validation | HiGHS ≤ ~20 terminals; SCIP-Jack ~1–30 min/block (estimate) | 50 sampled blocks | ≤ ~25 core-h |
| **Total** | | | **≤ ~400 core-h ≈ 8 sessions of 12 h × 4 cores** |

## DRL per-run time on Kaggle (100 iterations, environment only)
| Window | Core-h | 4 cores | 2 cores | Sessions |
|---|---|---|---|---|
| Epworth | ~9 | ~2.2 h | ~4.5 h | 1 |
| CapeTown1 | ~11 | ~2.7 h | ~5.4 h | 1 |
| CapeTown2 | ~32 | ~8 h | ~16 h | 1–2 |
| india | ~66 | ~17 h | ~33 h | 2–3 |
Memory: ~0.7–1.6 GB stored experience per iteration; peak RAM ~2–5 GB; forward passes chunked at 1,024.
Resume: checkpoints every iteration (demo.yaml); `train.py --iteration <n|best>`; write to `/kaggle/working`,
save output as a dataset, attach next session. Use "Save Version" for background runs.

## Measured on Kaggle (3–4 Oct 2026) — replaces the env-only estimate above
Epworth seed 0, `demo` cfg, 4 sampling workers: ~6.8 min/iteration (sampling ~280 s + PPO update ~130 s)
→ **~11.5 h wall ≈ 46 core-h per run**, 5× the env-only estimate (that table omits the network's forward
passes and the update). Source: `results/drl/Epworth_Demo_demo_seed0/logs/`, `tools/drl/make_drl_summary.py`.

Projected per run (scaled by episode length × ms/step from env_probe; rough):
| Window | Core-h | Kaggle sessions | Decision (DRL cap ~280 core-h) |
|---|---|---|---|
| Epworth ×3 seeds | ~140 | 2 each | run (seed 0 done) |
| CapeTown1 | ~60 | 2 | run after Epworth seeds, once its cfg is decided |
| CapeTown2 | ~330 | ~8 | do not train: score Steiner against the paper's published DRL numbers |
| india | ~830 | ~20 | do not train: same |
This is the RL-gate pivot in `docs/PLAN.md` applied up front for the two large windows.
`FAST_UPDATE=True` in the notebook (untested) could cut ~20–25% if needed.

## Rules
- Run `tools/kaggle/kaggle_check.sh` at the start of each account's first session and log it below.
  If `nproc` = 2, halve every throughput figure.
- Use CPU sessions (work is CPU-bound); keep the 30 GPU-hours/week for nothing in particular.
- Do NOT use prclz's Steiner loop: 93.6 s at 500 buildings vs 0.11 s with networkx Mehlhorn.
- Extra free compute: GitHub Codespaces (120 core-hours/month free). NSM PARAM needs faculty sponsorship.

## Kaggle environment log
| Date | Account | nproc | RAM | Python | Notes |
|---|---|---|---|---|---|
| 2026-10-03 | dilraj07 | 4 | 32.9 GB | 3.13.15 | torch 2.11.0+cpu, no GPU. Epworth seed 0: 100 it in 2 sessions (10.67 h + 0.83 h). env_probe ms/step: Epworth 10.8, CapeTown1 12.3, CapeTown2 34.9, india 73.8 |
