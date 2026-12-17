"""Build notebooks/kaggle_r1_exact.ipynb: long exact Steiner solves for R1 on Kaggle CPU.

    python tools/kaggle/build_kaggle_r1_notebook.py
    python tools/kaggle/build_kaggle_r1_notebook.py --out test.ipynb --set HOURS_PER_SOLVE=0.02 --set WORK='"/tmp/w"'

Embeds src/exact_steiner.py, src/reblock_core.py and scripts/03_r1_windows.py (no private repo access needed);
clones the public Tsinghua repo for the window data. Rebuild after editing any of them.
"""
import argparse
import json
import pathlib
import re

from build_kaggle_notebook import code_cell, md_cell

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = {"src/exact_steiner.py": "src/exact_steiner.py", "src/reblock_core.py": "src/reblock_core.py",
         "scripts/03_r1_windows.py": "scripts/03_r1_windows.py"}

INTRO = """# R1 exact Steiner solves on Kaggle (CapeTown2, india)
Runs the hard group-Steiner MILPs for R1 with hours instead of minutes, so the paper can report proven optima
(or a small certified gap). Built by `tools/kaggle/build_kaggle_r1_notebook.py`.

**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. About 11 h. No dataset or input needed.

**What it does:** smoke test on CapeTown1 (~1 min) → 4 solves in parallel, one per CPU core
(CapeTown2 and india × {shortest, fewest structures} at 4 m) → `r1_windows_kaggle.csv` in Output.
Each row records `status` and `gap` (0 = proven optimal)."""

CONFIG = """# ---- settings ----
HOURS_PER_SOLVE = 10.0        # MILP time limit per solve (4 solves run in parallel)
TIME_BUDGET_HOURS = 11.3      # whole notebook; Kaggle hard limit is 12 h
WIDTH = 4.0                   # right-of-way width for the min-structures solve (R1 main width)
WORK = "/kaggle/working\""""

SETUP = r"""import os, sys, time, json, glob, shutil, subprocess, importlib.util
T_START = time.time()
if not os.path.isdir(os.path.dirname(WORK.rstrip("/")) or "."):
    WORK = os.path.abspath("kaggle_working")
os.makedirs(os.path.join(WORK, "logs"), exist_ok=True)
RB = "/tmp/rb"
EMBEDDED = {
%s
}
for rel, text in EMBEDDED.items():
    os.makedirs(os.path.dirname(os.path.join(RB, rel)), exist_ok=True)
    with open(os.path.join(RB, rel), "w", newline="\n") as f:
        f.write(text)
if not os.path.isdir(f"{RB}/road-planning-for-slums/.git"):
    subprocess.run(f"git clone -q https://github.com/tsinghua-fib-lab/road-planning-for-slums.git {RB}/road-planning-for-slums",
                   shell=True, check=True)
subprocess.run(f"git -C {RB}/road-planning-for-slums checkout -q -f a3d86fb", shell=True, check=True)
need = {"highspy": "highspy", "shapefile": "pyshp", "momepy": "momepy", "geopandas": "geopandas",
        "shapely": "shapely", "networkx": "networkx", "scipy": "scipy", "matplotlib": "matplotlib", "pandas": "pandas"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
print("ready; installed:", missing or "nothing", "| cores:", os.cpu_count())"""

SMOKE = r"""r = subprocess.run([sys.executable, f"{RB}/scripts/03_r1_windows.py", "--windows", "CapeTown1", "--methods", "length", "min_hit",
                    "--widths", str(WIDTH), "--time-limit", "120", "--out", "/tmp/smoke.csv"],
                   capture_output=True, text=True, timeout=1200)
open(os.path.join(WORK, "logs", "smoke.txt"), "w").write(r.stdout + r.stderr)
print("\n".join(l for l in r.stdout.splitlines() if "Warning" not in l))
if r.returncode != 0 or not os.path.exists("/tmp/smoke.csv"):
    print(r.stderr[-3000:])
    raise RuntimeError("SMOKE TEST FAILED - see logs/smoke.txt. Nothing else was run.")
print("SMOKE TEST PASSED")"""

RUN = r"""jobs = [("CapeTown2", ["length", "clearance", "paper"]), ("CapeTown2", ["min_hit"]),
        ("india", ["length", "clearance", "paper"]), ("india", ["min_hit"])]
left_h = TIME_BUDGET_HOURS - (time.time() - T_START) / 3600 - 0.5          # keep 30 min for scoring + saving
limit_s = int(max(60, min(HOURS_PER_SOLVE, left_h) * 3600))
procs = []
for window, methods in jobs:
    tag = f"{window}_{'_'.join(methods)}"
    log = open(os.path.join(WORK, "logs", f"{tag}.txt"), "w")
    cmd = [sys.executable, "-u", f"{RB}/scripts/03_r1_windows.py", "--windows", window, "--methods", *methods,
           "--widths", "3", "4", "6", "--time-limit", str(limit_s), "--threads", "1",
           "--out", os.path.join(WORK, f"r1_{tag}.csv")]
    procs.append((tag, subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT), log))
print(f"started {len(procs)} solves, {limit_s/3600:.2f} h limit each")
deadline = T_START + (TIME_BUDGET_HOURS - 0.25) * 3600
while any(p.poll() is None for _, p, _ in procs):
    if time.time() > deadline:
        for tag, p, _ in procs:
            if p.poll() is None:
                p.kill(); print("killed (budget):", tag)
        break
    time.sleep(60)
    done = [tag for tag, p, _ in procs if p.poll() is not None]
    print(f"{(time.time()-T_START)/3600:5.2f} h  finished: {done}", flush=True)
for tag, p, log in procs:
    log.close(); print(tag, "exit", p.returncode)"""

MERGE = r"""import csv
rows = []
for f in sorted(glob.glob(os.path.join(WORK, "r1_*.csv"))):
    rows += list(csv.DictReader(open(f)))
keys = list(dict.fromkeys(k for r in rows for k in r))
out = os.path.join(WORK, "r1_windows_kaggle.csv")
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
for r in rows:
    if r["method"].startswith("steiner"):
        print(f"{r['window']:10s} {r['method']:18s} {float(r['length_m']):7.1f} m  hit {r.get('structures_hit','-'):>3}  "
              f"status {r.get('status','')}  gap {r.get('gap','')}")
print(f"\nwrote {out} ({len(rows)} rows) in {(time.time()-T_START)/3600:.2f} h - download it from Output")"""


def build(overrides):
    config = CONFIG
    for ov in overrides:
        name, val = ov.split("=", 1)
        config, n = re.subn(rf"^{name} = .*?(\s+#.*)?$", lambda m: f"{name} = {val}" + (m.group(1) or ""),
                            config, flags=re.M)
        assert n == 1, f"no config line for {name}"
    embedded = ",\n".join(f"    {dst!r}: {(ROOT / src).read_text(encoding='utf-8').replace(chr(13), '')!r}"
                          for dst, src in EMBED.items())
    cells = [md_cell(INTRO), code_cell(config), code_cell(SETUP % embedded), code_cell(SMOKE),
             code_cell(RUN), code_cell(MERGE)]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "notebooks" / "kaggle_r1_exact.ipynb"))
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(a.set), indent=1), encoding="utf-8", newline="\n")
    print("wrote", out)
