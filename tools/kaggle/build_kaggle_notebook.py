"""Build notebooks/kaggle_drl_train.ipynb from the repo's own files (single source of truth).

    python tools/kaggle/build_kaggle_notebook.py
    python tools/kaggle/build_kaggle_notebook.py --out test.ipynb --set TIME_BUDGET_HOURS=0.1 --set INPUT_ROOT='"x"'

The notebook embeds patches/tsinghua_fixes.patch, tools/drl/smoke.yaml, tools/drl/drl_export_plan.py
and tools/drl/env_probe.py, so it needs nothing from this (private) repo on Kaggle. Re-run after editing any
of them. --set overrides a line `NAME = ...` in the config cell (used for local testing).
"""
import argparse
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = {
    "PATCH": "patches/tsinghua_fixes.patch",
    "SMOKE_YAML": "tools/drl/smoke.yaml",
    "EXPORTER": "tools/drl/drl_export_plan.py",
    "ENV_PROBE": "tools/drl/env_probe.py",
}

INTRO = """# DRL baseline training on Kaggle — R1, row "DRL planner"
Trains Zheng et al. (KDD 2023) unchanged on one window, then exports its road plan for R1 scoring.
Built by `tools/kaggle/build_kaggle_notebook.py` — edit the repo files and rebuild rather than editing here.

**Kaggle settings (right panel):** Accelerator **None (CPU)** · Internet **On** · Persistence **No persistence**.
**Run:** *Save Version* → *Save & Run All (Commit)*. You can close the browser; it runs up to 12 h.

**What it does:** environment check → get code + patch → smoke test (aborts in minutes if anything is broken)
→ train until done or the time budget → export plan + metrics → `results_*.zip` in Output.

**Resume (run did not finish in one session):** open the notebook → *Add Input* → *Your Work* → *Notebooks* →
this notebook's previous version. Then *Save Version* again. It finds the checkpoints and continues.

**Do not make this notebook or its output public** (window data has no licence; CLAUDE.md rule 5)."""

CONFIG = """# ---- settings: change these only ----
SLUM = "Epworth_Demo"         # Epworth_Demo | CapeTown1 | CapeTown2 | india  (start with Epworth_Demo)
CFG = "demo"                  # demo for Epworth_Demo, capetown1 for CapeTown1 (the repo's own configs)
SEED = 0                      # plan: seed 0 first, then 1 and 2 on Epworth
TIME_BUDGET_HOURS = 11.0      # whole notebook; Kaggle hard limit is 12 h
EXPORT_RESERVE_MIN = 20       # stop training this long before the budget to export + save
RUN_SMOKE_TEST = True         # 2 tiny iterations + export; aborts early if anything is broken
MAX_RETRIES = 3               # restart training from the last checkpoint after a crash
RUN_ENV_PROBE = True          # ~1-2 min; per-step timings for docs/COMPUTE.md
NUM_THREADS = 0               # 0 = all CPU cores (parallel episode sampling)
FAST_UPDATE = False           # True = network update on all cores (~15-20% faster; still being tested)
INPUT_ROOT = "/kaggle/input"  # where previous runs are attached for resume
WORK = "/kaggle/working"      # saved as notebook output
REPO = "/tmp/road-planning-for-slums"  # code + data clone (not saved to output)"""

SETUP = r"""import os, sys, time, json, glob, shutil, subprocess, signal, platform, importlib.util
T_START = time.time()
if not os.path.isdir(os.path.dirname(WORK.rstrip("/")) or "."):
    WORK = os.path.abspath("kaggle_working")          # running outside Kaggle
os.makedirs(WORK, exist_ok=True)
NUM_THREADS = NUM_THREADS or os.cpu_count() or 1
TRAIN_ROOT = os.path.join(WORK, "train_data")
RUN_DIR = os.path.join(TRAIN_ROOT, SLUM, "rl-ngnn", CFG, str(SEED))
COMMIT = "a3d86fb"
os.environ["OMP_NUM_THREADS"] = "1"                 # sampling workers: 1 thread each
os.environ["UPDATE_THREADS"] = str(os.cpu_count() or 1) if FAST_UPDATE else "0"  # patch fix 5
os.environ["MPLBACKEND"] = "Agg"

def elapsed_h():
    return (time.time() - T_START) / 3600

def ram_gb():
    try:
        with open("/proc/meminfo") as f:
            return round(int(f.readline().split()[1]) / 1e6, 1)
    except OSError:
        return None

def ver(m):
    try:
        return getattr(__import__(m), "__version__", "?")
    except Exception:
        return "missing"

env = dict(date=time.strftime("%Y-%m-%d"), nproc=os.cpu_count(), ram_gb=ram_gb(),
           python=platform.python_version(), torch=ver("torch"), geopandas=ver("geopandas"),
           networkx=ver("networkx"), shapely=ver("shapely"), num_threads_used=NUM_THREADS,
           slum=SLUM, cfg=CFG, seed=SEED)
try:
    import torch
    env["cuda"] = torch.cuda.is_available()
except Exception:
    env["cuda"] = None
with open(os.path.join(WORK, "env_check.json"), "w") as f:
    json.dump(env, f, indent=2)
print(json.dumps(env, indent=2))
if env["nproc"] and env["nproc"] < 4:
    print(f"NOTE: only {env['nproc']} cores - training will be slower than docs/COMPUTE.md assumes.")
if env["cuda"]:
    print("NOTE: GPU session detected. Not needed (training is CPU-bound); prefer Accelerator = None.")"""

FILES = """# Files embedded from the repo by tools/kaggle/build_kaggle_notebook.py
EMBEDDED = {
%s
}
os.makedirs("/tmp/rb_tools", exist_ok=True)
for name, text in EMBEDDED.items():
    with open(f"/tmp/rb_tools/{name}", "w", newline="\\n") as f:
        f.write(text)
print("wrote", sorted(EMBEDDED))"""

GET_CODE = r"""def sh(cmd, **kw):
    print("$", cmd)
    r = subprocess.run(cmd, shell=True, text=True, capture_output=True, **kw)
    if r.stdout.strip(): print(r.stdout.strip()[-2000:])
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise RuntimeError(f"command failed ({r.returncode}): {cmd}")
    return r

if not os.path.isdir(os.path.join(REPO, ".git")):
    sh(f"git clone -q https://github.com/tsinghua-fib-lab/road-planning-for-slums.git {REPO}")
sh(f"git -C {REPO} checkout -q -f {COMMIT}")        # -f: reset any earlier edits, then patch fresh
sh(f"git -C {REPO} apply /tmp/rb_tools/tsinghua_fixes.patch")
shutil.copy("/tmp/rb_tools/smoke.yaml", os.path.join(REPO, "road_planning/cfg/smoke.yaml"))
# checkpoint every iteration (capetown1.yaml saves every 10) so a session cut-off loses at most one
# iteration on resume; this changes only how often weights are saved, not the training itself
import re as _re
_cfg = os.path.join(REPO, "road_planning/cfg", CFG + ".yaml")
if os.path.exists(_cfg):
    _txt = open(_cfg).read()
    open(_cfg, "w").write(_re.sub(r"(?m)^save_model_interval:.*$", "save_model_interval: 1", _txt))
assert os.path.exists(os.path.join(REPO, f"data/{SLUM}.mg")), f"no data/{SLUM}.mg - check SLUM spelling"

# install only what the training code imports and the image lacks
need = {"shapefile": "pyshp", "setproctitle": "setproctitle", "absl": "absl-py", "yaml": "pyyaml",
        "tensorboard": "tensorboard", "geopandas": "geopandas", "networkx": "networkx",
        "matplotlib": "matplotlib", "pandas": "pandas", "scipy": "scipy", "shapely": "shapely",
        "torch": "torch"}
missing = [pkg for mod, pkg in need.items() if importlib.util.find_spec(mod) is None]
if missing:
    sh(f"{sys.executable} -m pip install -q " + " ".join(missing))
print("code ready; installed:", missing or "nothing")"""

PROBE = r"""if RUN_ENV_PROBE:
    r = subprocess.run([sys.executable, "/tmp/rb_tools/env_probe.py", REPO], text=True,
                       capture_output=True, cwd=REPO, timeout=900)
    out = "\n".join(l for l in r.stdout.splitlines() if not l.startswith(("node:", "td_init")))
    print(out); print(r.stderr[-2000:] if r.returncode else "")
    with open(os.path.join(WORK, "env_probe.txt"), "w") as f:
        f.write(out)
    if r.returncode != 0:
        print("WARNING: env probe failed (timings only) - continuing.")"""

RUNNER = r"""def run_logged(args, log_path, timeout_s, cwd=REPO):
    # Stream a subprocess to the cell output and a log file; kill its whole process group on timeout.
    print("$", " ".join(map(str, args)), f"   [timeout {timeout_s/3600:.2f} h]")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    t0 = time.time(); timed_out = False
    with open(log_path, "a") as log:
        p = subprocess.Popen(list(map(str, args)), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1, start_new_session=True)
        os.set_blocking(p.stdout.fileno(), False)
        def readline():
            try:
                return p.stdout.readline() or ""
            except (TypeError, BlockingIOError):   # non-blocking pipe with no data after a hard kill
                return ""
        while True:
            line = readline()
            if line:
                log.write(line); log.flush()
                print(line.rstrip()[:400], flush=True)
                continue
            if p.poll() is not None:
                while True:                        # drain what is left, then clear orphaned workers
                    line = readline()
                    if not line:
                        break
                    log.write(line); print(line.rstrip()[:400], flush=True)
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except OSError:
                    pass
                break
            if time.time() - t0 > timeout_s:
                timed_out = True
                print(f"\n[time budget reached after {(time.time()-t0)/3600:.2f} h - stopping; checkpoints are kept]")
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(30)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL); p.wait()
                break
            time.sleep(0.5)
    return p.returncode, timed_out

def train_args(cfg, root, iteration="0"):
    return [sys.executable, "-m", "road_planning.train", "--slum_name", SLUM, "--cfg", cfg,
            "--global_seed", SEED, "--num_threads", NUM_THREADS, "--root_dir", root,
            "--iteration", iteration, "--nouse_nvidia_gpu"]

def export_args(cfg, root, checkpoint, out):
    return [sys.executable, "/tmp/rb_tools/drl_export_plan.py", "--slum", SLUM, "--cfg", cfg, "--seed", SEED,
            "--root_dir", root, "--checkpoint", checkpoint, "--out", out]

def last_iteration(models_dir):
    its = sorted(glob.glob(os.path.join(models_dir, "iteration_*.p")))
    return int(os.path.basename(its[-1])[10:14]) if its else 0"""

SMOKE = r"""if RUN_SMOKE_TEST:
    smoke_root = "/tmp/smoke_data"
    shutil.rmtree(smoke_root, ignore_errors=True)
    log = os.path.join(WORK, "logs", "smoke.txt")
    code, _ = run_logged(train_args("smoke", smoke_root), log, timeout_s=1800)
    if code != 0:
        raise RuntimeError(f"SMOKE TEST FAILED (training, exit {code}). See {log}. Nothing else was run.")
    code, _ = run_logged(export_args("smoke", smoke_root, "best", "/tmp/smoke_export"), log, timeout_s=600)
    if code != 0 or not os.path.exists("/tmp/smoke_export/plan_edges.csv"):
        raise RuntimeError(f"SMOKE TEST FAILED (export, exit {code}). See {log}.")
    print("\nSMOKE TEST PASSED in", round(elapsed_h() * 60, 1), "min since start")"""

RESUME = r"""# Resume: copy the newest checkpoints from an attached previous version, if any.
os.makedirs(RUN_DIR, exist_ok=True)
models = os.path.join(RUN_DIR, "models")
cands = glob.glob(os.path.join(INPUT_ROOT, "**", "train_data", SLUM, "rl-ngnn", CFG, str(SEED), "models"),
                  recursive=True)
best_prev = max(cands, key=last_iteration, default=None)
if best_prev and last_iteration(best_prev) > last_iteration(models):
    prev_run = os.path.dirname(best_prev)
    print(f"resuming from {prev_run} (iteration {last_iteration(best_prev)})")
    shutil.copytree(prev_run, RUN_DIR, dirs_exist_ok=True)
START_IT = last_iteration(models)
print("start iteration:", START_IT, "| attached inputs found:", len(cands))"""

TRAIN = r"""MAX_IT = 100
for line in open(os.path.join(REPO, "road_planning/cfg", CFG + ".yaml")):
    if line.startswith("max_num_iterations:"):
        MAX_IT = int(line.split(":")[1])
train_log = os.path.join(WORK, "logs", f"train_{SLUM}_{CFG}_seed{SEED}.txt")
train_status, crashes = "already complete", 0
if START_IT >= MAX_IT:
    print(f"all {MAX_IT} iterations already done - skipping training")
while START_IT < MAX_IT:
    it0 = last_iteration(models)
    budget_s = (TIME_BUDGET_HOURS - elapsed_h()) * 3600 - EXPORT_RESERVE_MIN * 60
    if budget_s < 600:
        train_status = "stopped: time budget used up"; break
    code, timed_out = run_logged(train_args(CFG, TRAIN_ROOT, str(it0)), train_log, budget_s)
    if timed_out:
        train_status = "stopped at time budget"; break
    if code == 0:
        train_status = "finished"; break
    crashes += 1
    progressed = last_iteration(models) > it0
    train_status = f"crashed (exit {code}) {crashes}x"
    # retry from the last checkpoint; a crash that saved nothing new twice in a row is a real bug
    if crashes > MAX_RETRIES or (not progressed and crashes >= 2):
        print(f"\n[giving up after {crashes} crashes - send {train_log} to the team]"); break
    print(f"\n[crash (exit {code}), new checkpoints this attempt: {progressed} - retry {crashes}/{MAX_RETRIES} "
          f"from iteration {last_iteration(models)}]")
DONE_IT = last_iteration(models)
print(f"\nTRAINING: {train_status}; iterations saved: {DONE_IT}/{MAX_IT}")"""

EXPORT = r"""results = dict(slum=SLUM, cfg=CFG, seed=SEED, train_status=train_status, iterations_done=DONE_IT,
               iterations_total=MAX_IT, hours_this_session=round(elapsed_h(), 2), env=env, exports={})
for ckpt in ["best", str(DONE_IT)]:
    if ckpt in results["exports"] or (ckpt == "best" and not os.path.exists(os.path.join(models, "best.p"))) \
            or ckpt == "0":
        continue
    out = os.path.join(WORK, "plans", f"{SLUM}_{CFG}_seed{SEED}_ckpt-{ckpt}")
    code, _ = run_logged(export_args(CFG, TRAIN_ROOT, ckpt, out), os.path.join(WORK, "logs", "export.txt"), 1200)
    mfile = os.path.join(out, "metrics.json")
    results["exports"][ckpt] = json.load(open(mfile)) if code == 0 and os.path.exists(mfile) else f"failed (exit {code})"

complete = DONE_IT >= MAX_IT
results["next_step"] = ("Done. Download results zip; report metrics in the team sheet." if complete else
                        "Not finished: Add Input -> this notebook's latest version, then Save Version again.")
with open(os.path.join(WORK, "results_summary.json"), "w") as f:
    json.dump(results, f, indent=2)
zip_base = os.path.join(WORK, f"results_{SLUM}_{CFG}_seed{SEED}")
tmp_zip = shutil.make_archive("/tmp/results", "zip", WORK)
shutil.move(tmp_zip, zip_base + ".zip")
print(json.dumps({k: v for k, v in results.items() if k != "env"}, indent=2))
print(f"\n{'=' * 60}\n{results['next_step']}\nOutput: {zip_base}.zip  ({elapsed_h():.2f} h this session)\n{'=' * 60}")"""


def code_cell(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": src.splitlines(keepends=True)}


def md_cell(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)}


def build(overrides):
    config = CONFIG
    for ov in overrides:
        name, val = ov.split("=", 1)
        config, n = re.subn(rf"^{name} = .*?(\s+#.*)?$", lambda m: f"{name} = {val}" + (m.group(1) or ""),
                            config, flags=re.M)
        assert n == 1, f"no config line for {name}"
    names = {"PATCH": "tsinghua_fixes.patch", "SMOKE_YAML": "smoke.yaml", "EXPORTER": "drl_export_plan.py",
             "ENV_PROBE": "env_probe.py"}
    embedded = ",\n".join(f"    {names[k]!r}: {(ROOT / p).read_text(encoding='utf-8').replace(chr(13), '')!r}"
                          for k, p in EMBED.items())
    cells = [md_cell(INTRO), code_cell(config), code_cell(SETUP), code_cell(FILES % embedded),
             code_cell(GET_CODE), code_cell(PROBE), code_cell(RUNNER), code_cell(SMOKE), code_cell(RESUME),
             code_cell(TRAIN), code_cell(EXPORT)]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "notebooks" / "kaggle_drl_train.ipynb"))
    ap.add_argument("--set", action="append", default=[], help="NAME=python_literal override")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(a.set), indent=1), encoding="utf-8", newline="\n")
    print("wrote", out)
