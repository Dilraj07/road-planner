# Training the DRL baseline on Kaggle (R1)

Notebook: `notebooks/kaggle_drl_train.ipynb` (self-contained: it downloads the Tsinghua code itself and
carries our patch inside — **no dataset upload, no GitHub token**). Rebuild it with
`python tools/kaggle/build_kaggle_notebook.py` after changing the patch or `tools/drl/`.

## One-time account setup
- Verify your phone number (Kaggle → Settings → Phone verification). Without it, Internet stays off.
- Run nothing else heavy at the same time on the same account if you can avoid it.

## Create the notebook
1. kaggle.com → **Create → New Notebook**.
2. **File → Import Notebook** → upload `notebooks/kaggle_drl_train.ipynb`.
3. Right panel → **Session options**:
   | Setting | Value | Why |
   |---|---|---|
   | Accelerator | **None** (CPU) | Training is CPU-bound; GPU quota (30 h/week) gives no speedup |
   | Internet | **On** | Downloads the Tsinghua code and two small packages |
   | Persistence | No persistence | Results go to the notebook Output |
   | Environment | Latest (default) | Tested with Python 3.11, PyTorch 2.x, NumPy 2.x |
4. Make sure the notebook is **Private** (default). Never make it or its output public — the window data
   has no licence (CLAUDE.md rule 5).
5. Only edit the first code cell (`SLUM`, `SEED`, …). Defaults train Epworth, seed 0.

## Run
**Save Version → Save & Run All (Commit) → Save.** You can close the browser. Watch progress under
*View Active Events*, or open the version's **Logs**.
- Minute ~3–5: `SMOKE TEST PASSED`. If it says `SMOKE TEST FAILED`, the run stops — download
  `logs/smoke.txt` from Output and send it to the team.
- Training prints one line per iteration with `ETA`. Epworth ≈ 100 iterations.
- The notebook stops itself 20 min before 11 h, exports and saves — Kaggle's 12 h limit is never hit.
- If training crashes (e.g. out of memory), it restarts from the last checkpoint automatically, up to
  `MAX_RETRIES = 3` times. It gives up early if a crash repeats without new progress (a real bug).

## Results (version → Output tab)
`results_<SLUM>_<CFG>_seed<SEED>.zip` contains everything:
- `plans/<...>_ckpt-best/plan_edges.csv` — the roads the DRL model built (R1 input)
- `plans/<...>/metrics.json` — paper metrics NR, AD, SC; `final.svg` — picture of the plan
- `train_data/...` — checkpoints (`best.p`, `iteration_XXXX.p`), logs, TensorBoard
- `results_summary.json` — status and the next step; `env_check.json`, `env_probe.txt` → `docs/COMPUTE.md`

## If it did not finish in one session (`results_summary.json` → "Not finished")
Open the notebook → **Add Input → Your Work → Notebooks →** this notebook (latest version) → Add.
Then **Save Version** again. It finds the newest checkpoint and continues.

## After Epworth seed 0
Seeds 1 and 2: change `SEED` and Save Version (one session each). Other windows need a config decision
first (`docs/TRAINING_LAPTOP.md`, "Known caveats") — ask before starting them.

## R1 exact solves (`notebooks/kaggle_r1_exact.ipynb`)
Long HiGHS runs for the two hard windows (CapeTown2, india) so R1 can report proven optima or a small
certified gap. Same settings: Accelerator **None**, Internet **On**, Private, *Save & Run All (Commit)*.
No input or dataset. ~11 h; 4 solves run in parallel (one per core). Smoke test on CapeTown1 first.
Output: `r1_windows_kaggle.csv` (download → put in `kaggle_results/`); `gap` = 0 means proven optimal.
Rebuild with `python tools/kaggle/build_kaggle_r1_notebook.py` after changing the solver or the R1 script.
