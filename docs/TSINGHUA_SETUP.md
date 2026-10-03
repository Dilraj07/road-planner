# Running the Tsinghua DRL planner (for R1 only)

Repo: https://github.com/tsinghua-fib-lab/road-planning-for-slums (MIT, verified official, commit a3d86fb).

## Setup
On Kaggle, use `notebooks/kaggle_drl_train.ipynb` (self-contained; also exports the plan for R1).
On a Windows laptop, follow `docs/TRAINING_LAPTOP.md`. Below is the manual Linux route.

```bash
git clone https://github.com/tsinghua-fib-lab/road-planning-for-slums.git
cd road-planning-for-slums
git apply ../patches/tsinghua_fixes.patch      # from this kit
pip install -r requirements.txt                  # README tested PyTorch 1.10.1; requirements allow newer
export OMP_NUM_THREADS=1
python -m road_planning.train --slum_name Epworth_Demo --cfg demo --global_seed 0 --num_threads 4 \
       --root_dir /kaggle/working/train_data
```

## What the patch fixes (each verified by execution)
1. `khrylib/utils/load_save.py`: raised `ValueError: Unknown hostname` on any non-author machine.
2. `road_planning/envs/my_graph.py` `save_step_data`: wrote to `/data2/suhongyuan/...` → `OSError` at every
   episode end. Now writes only if `STEP_DATA_CSV` is set.
3. `road_planning/utils/config.py`: always loaded `demo.yaml`. Now loads `cfg/<--cfg>.yaml`
   (note the misspelt file `epwoth.yaml`).
4. `road_planning/envs/my_graph.py` `build_road_from_action`: `int(action)` on a 1-element array is a
   `TypeError` in NumPy 2.x, crashing the per-iteration eval. Found by the Kaggle-notebook test (3 Oct 2026).
5. Speed only, opt-in: if `UPDATE_THREADS=n` is set, the PPO update uses n torch threads (default code
   pins everything to 1 thread). Sampling is unchanged. Our notebook and `train_drl.ps1` set it.

## Not patched
- Gradient clipping is effectively off after the first update: `policy_grad_clip` holds
  `self.policy_net.parameters()` generators, which are exhausted after one use (hence the
  "`parameters` is an empty generator" warning). Kept as-is to reproduce the paper's code faithfully.
4. `eval.py` passes `Config` args in the wrong order and has no settlement flag → use `train.py --infer`.
- `eval.py` default `root_dir` points at the authors' machine; always pass `--root_dir`.
- Reward docstring lists parameters that no longer exist; trust the code.
- `rl-dgnn` and `ga` agents exist but aren't in the `--agent` enum; GA runs via `train_ga.py`.
- Because the shipped loader ignored per-settlement configs, the configs behind the paper's numbers are
  unknown. Target "close to reported", not exact.

## Facts about the model (from source)
- Observation: numerical(4), node features (N×10), edge features (E×5), edge_index, binary edge mask, stage.
- Mask priority rule: while unconnected places remain, only edges touching them are allowed.
  A random policy reaches full connectivity every episode.
- Reward = connected_ration + 12·dis_weight·travel_distance − 0.8·cost_weight·road_cost (per step).
- Two stages: connecting → full_connected → done. Encoder NGNN: 2 rounds of node↔edge message passing.
- Places = faces (32–92 per window). Windows are 27–200 m across.
