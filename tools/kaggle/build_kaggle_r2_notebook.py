"""Build notebooks/kaggle_r2.ipynb: R2 exact epsilon-constraint Pareto fronts on Kaggle CPU.

    python tools/kaggle/build_kaggle_r2_notebook.py
    python tools/kaggle/build_kaggle_r2_notebook.py --out test.ipynb

Embeds src/, scripts/03_r2_exact_fronts.py, unit tests, BBMP slum boundaries, and the
stratified 198-block candidate sample. Bengaluru footprints and streets are downloaded
city-wide once in the setup step. Runs 4 parallel workers across all 4 CPU cores.
"""
import argparse
import json
import pathlib
import re

from build_kaggle_notebook import code_cell, md_cell

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = [
    "src/reblock_core.py",
    "src/data_loader.py",
    "src/exact_steiner.py",
    "scripts/03_r2_exact_fronts.py",
    "tests/test_core.py",
    "tests/test_exact.py",
    "data/raw/bengaluru/slum_boundaries.geojson",
    "data/raw/bengaluru/r2_sample_blocks.csv"
]

INTRO = """# R2 on Kaggle: exact bi-objective Pareto fronts via epsilon-constraint MILP
Runs `scripts/03_r2_exact_fronts.py` on a stratified sample of representative Bengaluru slum blocks.
Proves the true integer-exact Pareto frontier between new road length and building displacement,
and measures the exact optimality gap of the fast heuristic λ-sweep. Built by
`tools/kaggle/build_kaggle_r2_notebook.py`.

**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. Takes ~1–3 h; you can close the browser.

**What happens:**
1. Unit tests of solver and graph algorithms (~1 min).
2. City-wide Bengaluru footprints and streets cached once (~15 min).
3. 4 parallel workers solve exact epsilon-constraint fronts across 4 CPU cores.
4. Summary metrics and `r2_summary.json` generated.

**Output:** `exact_fronts.csv`, per-core shard files, and `r2_summary.json`. Download and put in `results/r2/`."""

CONFIG = """# ---- settings: change these only ----
WORKERS = 4                   # parallel processes (Kaggle CPU has 4 cores)
WIDTH = 4.0                   # road width standard (m)
BUFFER_MODE = "best"          # best (intelligent offset) | centred
TIME_LIMIT_PER_MIP = 60.0     # max seconds per MILP solve
TIME_BUDGET_HOURS = 11.0      # whole notebook; Kaggle hard limit is 12 h
RUN_TESTS = True              # unit tests of the embedded code before anything else
INPUT_ROOT = "/kaggle/input"  # earlier versions of this notebook attached here are resumed
WORK = "/kaggle/working"
"""

SETUP = r"""import os, sys, time, json, glob, shutil, subprocess, importlib.util
T_START = time.time()
if not os.path.isdir(os.path.dirname(WORK.rstrip("/")) or "."):
    WORK = os.path.abspath("kaggle_working")
os.makedirs(os.path.join(WORK, "logs"), exist_ok=True)
RB = "/tmp/rb"
EMBEDDED = {
__EMBEDDED__
}
for rel, text in EMBEDDED.items():
    os.makedirs(os.path.dirname(os.path.join(RB, rel)), exist_ok=True)
    with open(os.path.join(RB, rel), "w", newline="\n", encoding="utf-8") as f:
        f.write(text)
need = {"geopandas": "geopandas", "shapely": "shapely", "momepy": "momepy", "networkx": "networkx",
        "osmnx": "osmnx", "duckdb": "duckdb", "s2sphere": "s2sphere", "highspy": "highspy", "scipy": "scipy",
        "pyarrow": "pyarrow", "pytest": "pytest"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)

with open(f"{RB}/data/raw/bengaluru/r2_sample_blocks.csv", encoding="utf-8") as _f:
    N_BLOCKS = len(_f.readlines()) - 1

def run_logged(cmd, log_name, timeout):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=RB)
    open(os.path.join(WORK, "logs", log_name), "w").write(r.stdout + "\n" + r.stderr)
    return r

# resume: copy shard files from an earlier version of this notebook attached as input
for f in glob.glob(os.path.join(INPUT_ROOT, "**", "r2_shard*.csv"), recursive=True):
    dst = os.path.join(WORK, os.path.basename(f))
    if not os.path.exists(dst):
        shutil.copy(f, dst); print("resumed", os.path.basename(f))
print("ready; installed:", missing or "nothing", "| cores:", os.cpu_count(), "| sample blocks:", N_BLOCKS)"""

TESTS = r"""if RUN_TESTS:
    r = run_logged([sys.executable, "-m", "pytest", "-q", "tests/test_core.py", "tests/test_exact.py"], "tests.txt", 1800)
    print(r.stdout[-1500:])
    if r.returncode != 0:
        raise RuntimeError("UNIT TESTS FAILED - see logs/tests.txt. Nothing else was run.")
    print("UNIT TESTS PASSED")"""

CACHE = r"""code = f'''
import sys, json, time, geopandas as gpd
sys.path.insert(0, "{RB}/src")
import data_loader as dl
s = gpd.read_file("{RB}/data/raw/bengaluru/slum_boundaries.geojson")
x0, y0, x1, y1 = s.total_bounds
bbox = [round(x0 - 0.02, 4), round(y0 - 0.02, 4), round(x1 + 0.02, 4), round(y1 + 0.02, 4)]
t = time.time(); b = dl.download_area(bbox); print("footprints", len(b), round(time.time() - t), "s", flush=True)
t = time.time(); st = dl.download_streets(bbox); print("street segments", len(st), round(time.time() - t), "s", flush=True)
'''
for attempt in range(3):
    r = run_logged([sys.executable, "-c", code], "city_cache.txt", 5400)
    print(r.stdout[-800:])
    if r.returncode == 0:
        break
    print("city download failed (attempt", attempt + 1, "):", r.stderr[-1500:]); time.sleep(120)
else:
    raise RuntimeError("CITY DOWNLOAD FAILED - see logs/city_cache.txt")"""

RUN = r"""import pandas as pd
stop_file = "/tmp/r2_stop"
stop_at = T_START + (TIME_BUDGET_HOURS - 0.75) * 3600
kill_at = T_START + (TIME_BUDGET_HOURS - 0.35) * 3600

def blocks_done():
    blocks = set()
    for f in glob.glob(os.path.join(WORK, "r2_shard*.csv")):
        try:
            d = pd.read_csv(f, usecols=["slum_name", "block_id"], dtype=str, on_bad_lines="skip")
            blocks |= set(zip(d.slum_name.fillna(""), d.block_id.fillna("")))
        except Exception:
            pass
    return len(blocks)

if blocks_done() >= N_BLOCKS:
    print(f"R2: all {N_BLOCKS} blocks already complete")
else:
    procs = []
    for i in range(WORKERS):
        log = open(os.path.join(WORK, "logs", f"r2_shard{i}.txt"), "a")
        cmd = [sys.executable, "-u", "scripts/03_r2_exact_fronts.py",
               "--shard", f"{i}/{WORKERS}", "--stop-file", stop_file,
               "--width", str(WIDTH), "--buffer-mode", BUFFER_MODE,
               "--time-limit", str(TIME_LIMIT_PER_MIP),
               "--out", os.path.join(WORK, f"r2_shard{i}.csv")]
        procs.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=RB), log))
    print(f"R2: started {WORKERS} workers across {N_BLOCKS} blocks", flush=True)
    last = 0
    while any(p.poll() is None for p, _ in procs):
        time.sleep(30)
        if time.time() > stop_at and not os.path.exists(stop_file):
            open(stop_file, "w").close(); print("time budget: asking workers to stop after their current block")
        if time.time() > kill_at:
            for p, _ in procs:
                if p.poll() is None:
                    p.kill()
            print("time budget: workers stopped"); break
        if time.time() - last > 300:
            last = time.time()
            print(f"{(time.time() - T_START) / 3600:5.2f} h  R2: {blocks_done()}/{N_BLOCKS} blocks done", flush=True)
    for p, log in procs:
        log.close()
    print(f"R2: {blocks_done()}/{N_BLOCKS} blocks done", flush=True)"""

SUMMARY = r"""import numpy as np, pandas as pd
files = sorted(glob.glob(os.path.join(WORK, "r2_shard*.csv")))
if files:
    d = pd.concat([pd.read_csv(f, on_bad_lines="skip") for f in files], ignore_index=True)
    out_csv = os.path.join(WORK, "exact_fronts.csv")
    d.to_csv(out_csv, index=False)
    print(f"\nWrote combined results: {out_csv} ({len(d)} rows)")

    exact = d[d.frontier_type == "exact_epsilon"]
    heur = d[d.frontier_type == "heuristic_lambda"]
    n_blocks = d.groupby(["slum_name", "block_id"]).ngroups
    pct_opt = 100.0 * (exact.status == "Optimal").mean() if len(exact) else 0.0

    valid_gaps = heur.opt_gap_pct.dropna()
    med_gap = float(valid_gaps.median()) if len(valid_gaps) else 0.0
    mean_gap = float(valid_gaps.mean()) if len(valid_gaps) else 0.0
    under_5pct = float((valid_gaps <= 5.0).mean() * 100.0) if len(valid_gaps) else 0.0

    summary = {
        "n_blocks_evaluated": int(n_blocks),
        "n_blocks_total": int(N_BLOCKS),
        "n_exact_points": int(len(exact)),
        "pct_exact_optimal": round(pct_opt, 2),
        "median_heuristic_gap_pct": round(med_gap, 2),
        "mean_heuristic_gap_pct": round(mean_gap, 2),
        "share_heuristic_within_5pct_optimal": round(under_5pct, 2),
        "hours_this_session": round((time.time() - T_START) / 3600, 2),
        "status": "finished" if n_blocks >= N_BLOCKS else "in_progress"
    }
    json.dump(summary, open(os.path.join(WORK, "r2_summary.json"), "w"), indent=2)

    print("\n" + "=" * 60)
    print("R2 EXACT FRONTS SUMMARY")
    print("=" * 60)
    print(f"Blocks evaluated:            {n_blocks}/{N_BLOCKS}")
    print(f"Exact epsilon-points:        {len(exact)}")
    print(f"Exact points proven optimal: {pct_opt:.1f}%")
    print(f"Median heuristic gap:        {med_gap:.2f}%")
    print(f"Mean heuristic gap:          {mean_gap:.2f}%")
    print(f"Heuristic within <= 5% gap:  {under_5pct:.1f}% of solutions")
    print("=" * 60)
    if summary["status"] == "finished":
        print("Done! Download Output and place files in results/r2/")
    else:
        print("To finish remaining blocks: Add Input -> this notebook, then Save Version again.")
"""


def build(overrides):
    config = CONFIG
    for ov in overrides:
        name, val = ov.split("=", 1)
        config, n = re.subn(rf"^{name} = .*?(\s+#.*)?$", lambda m: f"{name} = {val}" + (m.group(1) or ""),
                            config, flags=re.M)
        assert n == 1, f"no config line for {name}"
    embedded = ",\n".join(f"    {rel!r}: {(ROOT / rel).read_text(encoding='utf-8').replace(chr(13), '')!r}"
                          for rel in EMBED)
    cells = [md_cell(INTRO), code_cell(config), code_cell(SETUP.replace("__EMBEDDED__", embedded)),
             code_cell(TESTS), code_cell(CACHE), code_cell(RUN), code_cell(SUMMARY)]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "notebooks" / "kaggle_r2.ipynb"))
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(a.set), indent=1), encoding="utf-8", newline="\n")
    print("wrote", out)
