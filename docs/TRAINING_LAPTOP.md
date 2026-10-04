# Training the DRL baseline on a Windows laptop (R1)

Fills R1, row "DRL planner". We train Zheng et al.'s model unchanged on their windows, then score its
plans against our Steiner variants. Start with **Epworth** (smallest window). The RL gate is week 7
(22 Nov 2026): if it has not finished or does not reproduce by then, we stop and use the paper's numbers.

## What you need (once)
- Windows laptop, plugged in. NVIDIA GPU is used if present, but most time is CPU (environment steps).
- **Python 3.11** from python.org (tick "Add python.exe to PATH" and "py launcher").
- **Git** from git-scm.com.
- NVIDIA driver updated (GeForce Experience / nvidia.com). An old driver only means CPU training.
- ~6 GB free disk (PyTorch with CUDA is ~3 GB).

## Step 1 — get the code
Open **PowerShell** in the folder where you keep projects:
```
git clone https://github.com/Dilraj07/road-planner.git
cd road-planner
```

## Step 2 — set up (15–30 min, mostly downloads)
```
powershell -ExecutionPolicy Bypass -File tools\drl\setup_drl.ps1
```
It creates `.venv`, clones the Tsinghua repo at commit a3d86fb, applies our patch, installs PyTorch and
everything else, then runs checks. It must end with **"Setup OK"**. It also prints `CUDA GPU: True/False`.
- `CUDA GPU: False` on a GPU laptop → update the driver, or re-run with `-Cuda cu126`. CPU-only is fine too.
- Re-running is safe; finished steps are skipped.

## Step 3 — smoke test (a few minutes)
```
powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1 -Smoke
```
Must end with **"Done in X min"** (2 tiny iterations — this only proves everything works).
If it fails, send the `console_*.txt` file it names to the team.

## Step 4 — full Epworth run (overnight, likely 6–15 h)
Before starting: Settings → System → Power → **Sleep: Never** while plugged in. Then:
```
powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1
```
Leave the window open. A checkpoint is saved after every iteration (100 iterations in total).
After each iteration a line like `0  T_sample 380.12  T_update 25.40  T_eval ...  ETA 10:59:00` is printed:
`ETA` is the time left. Post the first ETA in the team chat.

## If the laptop restarts or you stop it (Ctrl+C)
```
powershell -ExecutionPolicy Bypass -File tools\drl\train_drl.ps1 -Resume
```
Continues from the last saved iteration.

## What to send back
Zip and share (Drive): `plans\Epworth_Demo_demo_seed0_ckpt-best\` (built roads `plan_edges.csv`, `metrics.json`
with the paper's NR/AD/SC, `final.svg` — written automatically after training) and `train_data\Epworth_Demo\rl-ngnn\demo\0\` — contains `models\best.p`,
`models\iteration_0100.p`, `log\`, `tb\` (TensorBoard curves) and the `console_*.txt` files.
Also post in the team chat: laptop CPU/GPU model, smoke-test minutes, full-run hours.
Do **not** upload these files publicly (data licence — see CLAUDE.md rule 5).

## Watching progress (optional)
```
.venv\Scripts\tensorboard --logdir train_data
```
then open http://localhost:6006. The paper says reward usually converges within 100 iterations.

## Options
| Flag | Meaning |
|---|---|
| `-Seed 1` | Second seed (plan: 2 extra seeds on Epworth, after the first run works) |
| `-Cpu` | Ignore the GPU |
| `-Slum CapeTown1 -Cfg capetown1` | Other windows — **not yet**: see below |
| `-Threads 4` | Parallel sampling. **Untested on Windows**; may crash when worker processes start. Keep 1 unless someone tests it. For parallel runs use Kaggle or WSL2 (Linux) instead. |

## Known caveats (why the defaults are what they are)
- `--cfg demo` for Epworth: the original code always loaded `demo.yaml` whatever `--cfg` said, so the
  paper's runs most likely used it, and it saves a checkpoint every iteration.
- Per-window configs (`capetown1.yaml`, …) save only every 10 iterations and use `gamma 0.995`.
  `demo.yaml` caps episodes at 33 steps, too short for CapeTown2 (~72 steps) and india (~87).
  Decide the config for those windows after the Epworth run; do not start them yet.
- The README asks for PyTorch 1.10.1, which does not exist for Python 3.11. We use current PyTorch;
  checkpoints are plain pickles, so the PyTorch 2.6 `torch.load` change does not affect them.
