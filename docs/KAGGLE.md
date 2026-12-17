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
Seeds 1 and 2: change `SEED` and Save Version (one session each, then one resume each).
**Resume check:** about 5 minutes into a resumed run the log must say
`loading model from checkpoint: …iteration_00NN.p` with the iteration where the last session stopped. If it says
`start iteration: 0`, cancel: the notebook's own output was not attached as an input (seed 1 lost a session this way
on 6 Oct).

## CapeTown1 (R1: the only DRL plan on a window with structures; see docs/ROADMAP.md)
Use a **separate copy** of the notebook so its outputs never mix with the Epworth runs. First code cell:
`SLUM = "CapeTown1"`, `CFG = "capetown1"` (the Tsinghua repo's own config), `SEED = 0`, `RUN_SMOKE_TEST = True`
(session 1 only). The notebook saves a checkpoint every iteration (the repo config saves every 10).
Expect ~8–9 min per iteration, ~14–15 h in total: two sessions with the resume step above. Must start
before week 7 (no DRL run starts after it; CLAUDE.md rule 6). Download `results_CapeTown1_capetown1_seed0.zip`
into `results/` when finished.

## R1 exact solves (`notebooks/kaggle_r1_exact.ipynb`)
Long HiGHS runs for the two hard windows (CapeTown2, india) so R1 can report proven optima or a small
certified gap. Same settings: Accelerator **None**, Internet **On**, Private, *Save & Run All (Commit)*.
No input or dataset. ~11 h; 4 solves run in parallel (one per core). Smoke test on CapeTown1 first.
Output: `r1_windows_kaggle.csv`; `gap` = 0 means proven optimal.
Rebuild with `python tools/kaggle/build_kaggle_r1_notebook.py` after changing the solver or the R1 script.
**Status (7 Oct 2026): no longer needed.** The 6 Oct run (filed in `results/r1/kaggle_2026-10-06/`) used the
undirected formulation and stopped at 14–16 % gaps after 10 h; the bidirected formulation now proves the same
problems on a laptop in minutes. Keep the notebook only for the rare fewest-structures solve that does not finish.

## R3 on all Bengaluru slums (`notebooks/kaggle_r3.ipynb`)
Runs R3 entirely on Kaggle (no laptop needed). Settings: Accelerator **None**, Internet **On**, Private,
*Save & Run All (Commit)*. No input needed for the first session.
- **Runs** (`RUNS` in the first cell): `k1_centred` (main: road centred on the plot boundary), `k1_best`
  (sensitivity: a road moves to one side only when that hits fewer buildings), `k2_centred` (k <= 2 target).
  Every row records `max_k` and `buffer_mode`.
- **Checks first:** unit tests, a city-wide download of Bengaluru footprints and streets (~10–25 min), a one-slum
  smoke test per buffer mode. Any failure stops the run with a message and a log in `logs/`.
- **Several sessions are expected.** If `results_summary.json` says "Not finished": *Add Input → Your Work →
  Notebooks →* this notebook (latest version) → *Save Version* again. Finished slums are skipped.
- **Output:** `bengaluru_r3_<run>.csv`, shard files, `results_summary.json` (includes a centred-vs-best comparison
  at 4 m). Download everything into `results/r3/kaggle_<date>/`.
- Rebuild with `python tools/kaggle/build_kaggle_r3_notebook.py` after changing `src/`, `scripts/03_r3_slums.py` or the tests.

## R2 exact Pareto fronts (`notebooks/kaggle_r2.ipynb`)
Runs R2 entirely on Kaggle CPU across 4 parallel workers.
- **Goal:** Evaluates exact $\epsilon$-constraint Pareto frontiers across 198 stratified Bengaluru slum blocks, stepping through integer hit targets $H \in [H_{\min}, \dots, H_{\max}]$ with HiGHS MILP. Compares the heuristic $\lambda$-sweep front on the exact same blocks and reports the optimality gap.
- **Kaggle settings:** Accelerator **None (CPU)**, Internet **On**, Private, *Save & Run All (Commit)*.
- **Checks first:** Unit tests, city-wide footprints + streets download (~15 min).
- **Execution:** 4 parallel processes handle shards 0–3 across the 198 blocks.
- **Output:** `exact_fronts.csv`, per-core shard files, and `r2_summary.json` (contains median/mean optimality gap and front statistics). Download into `results/r2/`.
- Rebuild with `python tools/kaggle/build_kaggle_r2_notebook.py` after changing `src/`, `scripts/03_r2_exact_fronts.py` or the tests.

