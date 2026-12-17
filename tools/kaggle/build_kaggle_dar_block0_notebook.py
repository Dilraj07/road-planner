"""Build notebooks/kaggle_dar_block0.ipynb: the one Dar es Salaam (Tandale) block too large for a 15 GB laptop.

    python tools/kaggle/build_kaggle_dar_block0_notebook.py

Block 0 of the Tandale clean site (860 buildings) ran out of memory ("bad allocation") in every civic mode on the
laptop. This notebook embeds the solver code at the current commit (Kaggle caps the source at 1 MB, so the site's four
GeoPackages travel as a private Kaggle dataset: notebooks/dar_tandale_site.zip, written by this script), then runs scripts/03_hierarchical_eval.py on that block alone with the laptop runs' settings
(--graph medial --max-inaccessible 1000 --time-limit 1800) for --civic structures and none, one after the other.
Output: dar_block0_<mode>.csv rows in the hier_blocks.csv format, with the commit column set to the embedded commit.
"""
import json
import pathlib
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = ["src/data_loader.py", "src/exact_steiner.py", "src/hierarchical_plan.py", "src/medial_graph.py",
         "src/reblock_core.py", "scripts/03_hierarchical_eval.py", "scripts/01_fetch_clean_sites.py"]
SITE = "data/clean_sites/dar_tandale"
LAYERS = ["roads_drive.gpkg", "existing_alleys.gpkg", "buildings.gpkg", "civic_anchors.gpkg"]

INTRO = """# Dar es Salaam (Tandale) block 0 on Kaggle: hierarchical vs flat, medial graph
The one Tandale block (860 buildings) that runs out of memory on a 15 GB laptop. Same settings as the laptop runs
in `results/hierarchical/dar_tandale_medial_*` (medial graph, 1800 s per MILP solve), civic modes `structures` and `none`.

**Input:** add the private dataset made from `dar_tandale_site.zip` (Add Input → Upload); any path under /kaggle/input works.
**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** (pip installs) · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. Takes up to ~3.5 h. Download `dar_block0_*.csv` and `logs/` from Output.
"""

CONFIG = """# ---- settings ----
MODES = ["structures", "none"]      # run one after the other (memory)
TIME_LIMIT = 1800                   # seconds per MILP solve, as on the laptop
THREADS = 4
WORK = "/kaggle/working"
"""

SETUP = r"""import os, sys, glob, time, shutil, resource, subprocess, importlib.util
if not os.path.isdir("/kaggle"):
    WORK = os.path.abspath("kaggle_working")
os.makedirs(os.path.join(WORK, "logs"), exist_ok=True)
RB = "/tmp/rb"
COMMIT = "__COMMIT__"
EMBEDDED = {
__EMBEDDED__
}
SITE_LAYERS = __LAYERS__
for rel, text in EMBEDDED.items():
    p = os.path.join(RB, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", newline="\n", encoding="utf-8").write(text)
site_dir = os.path.join(RB, "data", "clean_sites", "dar_tandale"); os.makedirs(site_dir, exist_ok=True)
for name in SITE_LAYERS:                      # the uploaded dataset (zip or loose files), anywhere under /kaggle/input
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True)
    if not hits:
        raise FileNotFoundError(f"{name} not found under /kaggle/input: attach the dar_tandale_site dataset")
    shutil.copy(hits[0], os.path.join(site_dir, name)); print("site layer", hits[0])
need = {"geopandas": "geopandas", "momepy": "momepy", "highspy": "highspy", "shapely": "shapely", "scipy": "scipy",
        "networkx": "networkx", "pandas": "pandas"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
print("ready; CPU cores", os.cpu_count()); os.system("free -g")
"""

CHECK = r"""# which block does shard 0/8 pick? It must be block 0 with ~860 buildings, as on the laptop.
code = '''
import importlib, sys; sys.argv = ["x"]
sys.path.insert(0, "/tmp/rb/src"); sys.path.insert(0, "/tmp/rb/scripts")
he = importlib.import_module("03_hierarchical_eval")
s = he.load_clean_site("dar_tandale")
t = he.site_targets("dar_tandale", s[0], s[1], 1000)
print(t.to_string())
'''
r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=RB)
print(r.stdout[-3000:], r.stderr[-3000:])
"""

RUN = r"""import pandas as pd
for mode in MODES:
    out = os.path.join(WORK, f"dar_block0_{mode}.csv")
    cmd = [sys.executable, "-u", "scripts/03_hierarchical_eval.py", "--site", "dar_tandale", "--civic", mode,
           "--max-inaccessible", "1000", "--graph", "medial", "--time-limit", str(TIME_LIMIT),
           "--threads", str(THREADS), "--shard", "0/8", "--out", out]
    t = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=RB)
    open(os.path.join(WORK, "logs", f"block0_{mode}.txt"), "w").write(r.stdout + "\n" + r.stderr)
    peak_gb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024 ** 2
    print(f"{mode}: {round(time.time() - t)} s, peak memory so far {peak_gb:.1f} GB")
    print(r.stdout[-1500:], r.stderr[-1500:])
    for f in glob.glob(out[:-4] + "*.csv"):           # the script appends the shard (_s0of8) to the name
        if os.path.getsize(f) == 0:
            continue
        d = pd.read_csv(f)
        d["commit"] = d["commit"].astype(str).str.replace("no-git", COMMIT)
        d.to_csv(f, index=False)
        print(d[["block_id", "n_buildings", "status", "spine_m", "spur_m", "flat_m", "flat_status", "stage1_gap",
                 "flat_gap", "severe", "flat_severe", "note"]].to_string())
"""


def cell(kind, src):
    c = {"cell_type": kind, "metadata": {}, "source": src.splitlines(keepends=True)}
    if kind == "code":
        c.update(outputs=[], execution_count=None)
    return c


def main():
    dirty = subprocess.run(["git", "status", "--porcelain", *EMBED], cwd=ROOT, capture_output=True, text=True).stdout
    if dirty.strip():
        raise SystemExit(f"commit the embedded files first:\n{dirty}")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    emb = ",\n".join(f"{rel!r}: {(ROOT / rel).read_text(encoding='utf-8')!r}" for rel in EMBED)
    setup = SETUP.replace("__EMBEDDED__", emb).replace("__LAYERS__", repr(LAYERS)).replace("__COMMIT__", commit)
    nb = {"cells": [cell("markdown", INTRO), cell("code", CONFIG), cell("code", setup), cell("code", CHECK),
                    cell("code", RUN)],
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 5}
    out = ROOT / "notebooks" / "kaggle_dar_block0.ipynb"
    out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.2f} MB, commit {commit})")
    z = ROOT / "notebooks" / "dar_tandale_site.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for n in LAYERS:
            f.write(ROOT / SITE / n, n)
    print(f"wrote {z.relative_to(ROOT)} ({z.stat().st_size / 1e6:.2f} MB): upload as a private Kaggle dataset")


if __name__ == "__main__":
    main()
