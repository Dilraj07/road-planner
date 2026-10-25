"""Build notebooks/kaggle_drl_transfer.ipynb: DRL transfer test on Kaggle CPU.

Evaluates policies trained on Epworth (seeds 0, 1, 2) on:
- CapeTown1
- CapeTown2
- india

Runs inference in minutes and computes paper metrics (NR, AD, SC) and displacement.
"""
import base64
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]

INTRO = """# R1-b: DRL Generalization & Transfer Test on Kaggle
Evaluates the Epworth-trained reinforcement learning policies (3 seeds) across the other benchmark windows:
- CapeTown1
- CapeTown2
- india

Tests the claim of cross-scenario transfer and records structures in the right-of-way.
Finishes in minutes on Kaggle CPU.
"""

SETUP_CODE = r"""import os, sys, time, json, glob, shutil, subprocess, base64, importlib.util

T_START = time.time()
WORK = "/kaggle/working" if os.path.exists("/kaggle") else os.path.abspath("kaggle_working")
os.makedirs(WORK, exist_ok=True)
RB = "/tmp/rb"
os.makedirs(RB, exist_ok=True)

# 1. Clone Tsinghua repo and apply patch
REPO = f"{RB}/road-planning-for-slums"
if not os.path.isdir(f"{REPO}/.git"):
    print("Cloning road-planning-for-slums...")
    subprocess.run(f"git clone -q https://github.com/tsinghua-fib-lab/road-planning-for-slums.git {REPO}", shell=True, check=True)
subprocess.run(f"git -C {REPO} checkout -q -f a3d86fb", shell=True, check=True)

patch_text = __PATCH__
patch_file = f"{RB}/tsinghua_fixes.patch"
with open(patch_file, "w", newline="\n") as f:
    f.write(patch_text)
subprocess.run(f"git -C {REPO} apply {patch_file}", shell=True, check=True)

# 2. Write embedded tools and models
exporter_text = __EXPORTER__
with open(f"{RB}/drl_export_plan.py", "w", newline="\n") as f:
    f.write(exporter_text)

MODELS_B64 = {
__MODELS_B64__
}

MODELS_DIR = f"{WORK}/models"
os.makedirs(MODELS_DIR, exist_ok=True)
for name, b64_str in MODELS_B64.items():
    p = os.path.join(MODELS_DIR, f"{name}.p")
    with open(p, "wb") as f:
        f.write(base64.b64decode(b64_str))
    print(f"Extracted model: {p} ({os.path.getsize(p)} bytes)")

# 3. Dependencies
need = {"torch": "torch", "shapely": "shapely", "scipy": "scipy", "pandas": "pandas", "networkx": "networkx"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    print(f"Installing missing: {missing}")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
print("Ready in", round(time.time() - T_START, 2), "s")
"""

RUN_TRANSFER_CODE = r"""import csv, os, sys, time, json, shutil
import pandas as pd

WINDOWS = [
    ("CapeTown1", "capetown1"),
    ("CapeTown2", "capetown2"),
    ("india", "india")
]
SEEDS = [0, 1, 2]

results = []
plans_out = os.path.join(WORK, "transfer_plans")
os.makedirs(plans_out, exist_ok=True)

for window, cfg in WINDOWS:
    for seed in SEEDS:
        model_path = os.path.join(MODELS_DIR, f"epworth_seed{seed}.p")
        if not os.path.exists(model_path):
            continue
            
        tag = f"{window}_transfer_epworth_seed{seed}"
        out_dir = os.path.join(plans_out, tag)
        os.makedirs(out_dir, exist_ok=True)
        
        cmd = [
            sys.executable, f"{RB}/drl_export_plan.py",
            "--slum", window,
            "--cfg", cfg,
            "--seed", str(seed),
            "--root_dir", f"{WORK}/tmp_eval",
            "--load_model", model_path,
            "--out", out_dir
        ]
        print(f"Running transfer: {tag}...")
        t0 = time.time()
        res = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
        dt = time.time() - t0
        
        metrics_file = os.path.join(out_dir, "metrics.json")
        if os.path.exists(metrics_file):
            with open(metrics_file) as mf:
                m = json.load(mf)
            m.update(window=window, transfer_from="Epworth_Demo", seed=seed, duration_s=round(dt, 2))
            results.append(m)
            print(f"  -> Success: NR={m['NR_roads_to_full_connection']}, AD={m['AD_mean_face_to_face_distance']:.2f}, SC={m['SC_total_built_road_cost']:.2f} in {dt:.1f}s")
        else:
            print(f"  -> Failed: {res.stderr[-500:]}")

# Save transfer summary
df = pd.DataFrame(results)
summary_csv = os.path.join(WORK, "drl_transfer_summary.csv")
df.to_csv(summary_csv, index=False)
shutil.make_archive(os.path.join(WORK, "drl_transfer_results"), "zip", WORK)
print("\nTransfer evaluation complete! Summary saved to", summary_csv)
print("Created drl_transfer_results.zip in Output.")
"""

def code_cell(source):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source.strip().splitlines(True)}

def md_cell(source):
    return {"cell_type": "markdown", "metadata": {}, "source": source.strip().splitlines(True)}

def build():
    patch_text = (ROOT / "patches" / "tsinghua_fixes.patch").read_text(encoding="utf-8").replace("\r\n", "\n")
    exporter_text = (ROOT / "tools" / "drl" / "drl_export_plan.py").read_text(encoding="utf-8").replace("\r\n", "\n")

    models_b64 = []
    for seed in [0, 1, 2]:
        p = ROOT / "results" / "drl" / f"Epworth_Demo_demo_seed{seed}" / "train_data" / "Epworth_Demo" / "rl-ngnn" / "demo" / str(seed) / "models" / "best.p"
        if p.exists():
            data = base64.b64encode(p.read_bytes()).decode("ascii")
            models_b64.append(f'    "epworth_seed{seed}": "{data}",')
    models_str = "\n".join(models_b64)

    setup_final = (SETUP_CODE
                   .replace("__PATCH__", repr(patch_text))
                   .replace("__EXPORTER__", repr(exporter_text))
                   .replace("__MODELS_B64__", models_str))

    cells = [
        md_cell(INTRO),
        code_cell(setup_final),
        code_cell(RUN_TRANSFER_CODE)
    ]
    return {
        "cells": cells, "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}}
    }

if __name__ == "__main__":
    out_path = ROOT / "notebooks" / "kaggle_drl_transfer.ipynb"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    nb = build()
    out_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
    print(f"Generated: {out_path}")
