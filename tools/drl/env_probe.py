"""Usage: python tools/drl/env_probe.py path/to/road-planning-for-slums

Probe the shipped RoadEnv logic without torch, to measure CPU cost per step
and check dossier claims. Replicates road.py step/reward logic verbatim."""
import sys, types, time, copy, math, pickle, random, os
REPO = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'road-planning-for-slums')
os.chdir(REPO)
sys.path.insert(0, REPO)

# Stub package inits so importing envs/my_graph does not pull in torch via road.py
for name, path in [('road_planning', 'road_planning'), ('road_planning.envs', 'road_planning/envs')]:
    m = types.ModuleType(name); m.__path__ = [os.path.join(REPO, path)]; sys.modules[name] = m
import road_planning.envs.my_graph as mgmod
sys.modules['my_graph'] = mgmod  # pickles reference top-level 'my_graph'

import numpy as np

DIS_W, COST_W, BUILD = 0.5 * 12, 0.5 * -0.8, 0.5   # demo.yaml as wired in road.py


def load(slum):
    mg = pickle.loads(open(f'data/{slum}.mg', 'rb').read())
    mg.define_roads(); mg.define_interior_parcels(); mg.td_dict_init(); mg.feature_init()
    return mg


def reward(mg):
    td = DIS_W * mg.travel_distance(); rc = COST_W * mg.road_cost(); cr = mg.connected_ration()
    return cr + td + rc


def run_episode(cmg, rng):
    mg = copy.deepcopy(cmg)
    total = len(mg.myedges()) - len(mg.road_edges)
    stage, c_steps, f_steps, n = 'connecting', 0, 0, 0
    t_obs = t_act = t_rew = 0.0
    while stage != 'done':
        t = time.perf_counter(); obs = mg.get_obs(); t_obs += time.perf_counter() - t
        mask = np.array(obs[4]); cand = np.flatnonzero(mask > 0)
        if len(cand) == 0:
            return dict(steps=n, stall=True, t_obs=t_obs, t_act=t_act, t_rew=t_rew)
        a = int(rng.choice(cand))
        t = time.perf_counter(); mg.build_road_from_action(a); t_act += time.perf_counter() - t
        n += 1
        if stage == 'connecting':
            c_steps += 1
            if c_steps >= math.floor(total * BUILD) or len(mg.interior_parcels) == 0:
                stage = 'full_connected'
        elif stage == 'full_connected':
            f_steps += 1
            if f_steps + c_steps > total * BUILD:
                stage = 'done'
        t = time.perf_counter(); reward(mg); t_rew += time.perf_counter() - t
    # road.py calls save_step_data() when stage becomes 'done'
    try:
        mg.save_step_data(); saved = 'ok'
    except Exception as e:
        saved = f'{type(e).__name__}: {e}'
    return dict(steps=n, stall=False, t_obs=t_obs, t_act=t_act, t_rew=t_rew, save=saved,
                final_interior=len(mg.interior_parcels))


if __name__ == '__main__':
    rng = np.random.default_rng(0)
    print(f"{'settlement':14s} {'N':>4s} {'E':>4s} {'F':>3s} {'int0':>4s} {'steps':>5s} "
          f"{'ms/step':>8s} {'obs%':>5s} {'act%':>5s} {'rew%':>5s}  node_dim  mask_vals")
    for slum in ['Epworth_Demo', 'CapeTown1', 'CapeTown2', 'india']:
        cmg = load(slum)
        o = cmg.get_obs()
        node_dim = np.array(o[1]).shape[-1]; edge_dim = np.array(o[2]).shape[-1]
        mask_vals = sorted(set(np.array(o[4]).tolist()))
        int0 = len(cmg.interior_parcels)
        runs = [run_episode(cmg, rng) for _ in range(5)]
        steps = np.mean([r['steps'] for r in runs])
        tt = [r['t_obs'] + r['t_act'] + r['t_rew'] for r in runs]
        ms = 1000 * np.sum(tt) / np.sum([r['steps'] for r in runs])
        f = lambda k: 100 * np.sum([r[k] for r in runs]) / np.sum(tt)
        print(f"{slum:14s} {cmg.G.number_of_nodes():4d} {cmg.G.number_of_edges():4d} "
              f"{len(cmg.inner_facelist):3d} {int0:4d} {steps:5.1f} {ms:8.2f} {f('t_obs'):5.0f} "
              f"{f('t_act'):5.0f} {f('t_rew'):5.0f}  {node_dim}/{edge_dim}   {mask_vals}")
        print(f"   stalls={sum(r['stall'] for r in runs)}  final_interior={[r.get('final_interior') for r in runs]}"
              f"  save_step_data -> {runs[0].get('save')}")
