"""Export the DRL planner's road plan for one trained run (R1, row "DRL planner").

The Tsinghua eval code logs only summary numbers (and hardcodes f2f_dis_avg = 0), not which edges
were built, so R1 cannot score its plans for structures in the right-of-way. This script rolls out
the trained policy deterministically (mean action) and writes:

    <out>/plan_edges.csv   every graph edge: endpoints, length, is_initial_road, build_order, stage
    <out>/metrics.json     paper metrics NR (roads to full connectivity), AD (mean face-to-face
                           distance), SC (total built road cost) + bookkeeping
    <out>/final.svg        plot of the final plan

Coordinates are in the .mg graph's local units (rebased); map them to the shapefiles for
geolocation (docs/DATA.md). Run from inside the Tsinghua repo (it reads data/ and cfg/ from cwd):

    python <path>/drl_export_plan.py --slum Epworth_Demo --cfg demo --seed 0 \
        --root_dir <train_data> --checkpoint best --out <dir>
"""
import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())  # the Tsinghua repo; this script lives outside it
sys.path.append(os.path.join(os.getcwd(), "road_planning/envs"))  # pickles reference 'my_graph'
os.environ.setdefault("MPLBACKEND", "Agg")

import torch  # noqa: E402
from road_planning.utils.config import Config  # noqa: E402
from road_planning.agents.road_planning_agent import RoadPlanningAgent, tensorfy  # noqa: E402
from khrylib.utils.torch import to_test  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slum", default="Epworth_Demo")
    ap.add_argument("--cfg", default="demo")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--agent", default="rl-ngnn")
    ap.add_argument("--root_dir", required=True)
    ap.add_argument("--checkpoint", default="best", help="'best' or an iteration number")
    ap.add_argument("--load_model", default="", help="custom path to trained .p model weights (transfer test)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import pickle
    ckpt = int(a.checkpoint) if a.checkpoint.isnumeric() else a.checkpoint
    cfg = Config(a.cfg, a.slum, a.seed, False, a.root_dir, a.agent)
    torch.set_default_dtype(torch.float32)
    load_ckpt = 0 if a.load_model else ckpt
    agent = RoadPlanningAgent(cfg=cfg, dtype=torch.float32, device=torch.device("cpu"),
                              num_threads=1, training=False, checkpoint=load_ckpt)
    if a.load_model:
        model_cp = pickle.load(open(a.load_model, "rb"))
        agent.actor_critic_net.load_state_dict(model_cp['actor_critic_dict'])
        agent.best_rewards = model_cp.get('best_rewards', 0.0)
    env = agent.env
    to_test(*agent.sample_modules)
    env.eval()

    t0 = time.time()
    state = env.reset()
    n_initial = len(env._mg.road_edges)
    reward, steps = None, 0
    with torch.no_grad():
        for steps in range(1, 10000):
            action = agent.policy_net.select_action(tensorfy([state]), True).numpy()
            state, reward, done, _ = env.step(action, agent.logger)
            if done:
                break
    success = reward not in (env.FAILURE_REWARD, env.INTERMEDIATE_REWARD)
    mg = env._mg

    os.makedirs(a.out, exist_ok=True)
    order = {e: i for i, e in enumerate(mg.road_edges[n_initial:], start=1)}
    stage2 = set(mg.stage2edges)
    with open(os.path.join(a.out, "plan_edges.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x0", "y0", "x1", "y1", "length", "is_initial_road", "build_order", "stage"])
        initial = set(mg.road_edges[:n_initial])
        for e in mg.myedges():
            n0, n1 = e.nodes
            bo = order.get(e, "")
            stage = "" if bo == "" else ("after_full_connection" if e in stage2 else "connecting")
            w.writerow([n0.x, n0.y, n1.x, n1.y, mg.G[n0][n1]["weight"], int(e in initial), bo, stage])

    metrics = dict(
        slum=a.slum, cfg=a.cfg, seed=a.seed, agent=a.agent, checkpoint=str(a.checkpoint),
        episode_success=bool(success), steps=steps,
        NR_roads_to_full_connection=int(mg.full_connected_road_num),
        AD_mean_face_to_face_distance=float(mg.face2face_avg()),
        SC_total_built_road_cost=float(mg.total_cost()),
        n_built_edges=len(order), n_initial_road_edges=n_initial, n_graph_edges=len(mg.myedges()),
        interior_parcels_left=len(mg.interior_parcels), n_places=len(mg.inner_facelist),
        best_train_reward=float(agent.best_rewards), rollout_seconds=round(time.time() - t0, 2),
        units="local .mg units (rebased); see docs/DATA.md",
    )
    with open(os.path.join(a.out, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    env.visualize(save_fig=True, path=os.path.join(a.out, "final.svg"))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
