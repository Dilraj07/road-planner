"""Build notebooks/kaggle_freetown.ipynb: R3 city-scale reblocking for Freetown on Kaggle CPU.

    python tools/kaggle/build_kaggle_freetown_notebook.py

Extends Soman et al. (2020) on Freetown:
- Downloads VIDA Sierra Leone building footprints (country_iso=SLE) and OSM drive network (3 retries)
- Evaluates 4 parallel workers across all eligible street blocks
- Sweeps widths (3, 3.7, 4, 6, 6.1m) and lambda in {0, 1, 10, 100}
- Runs both k=1 (full frontage) and k<=2 (Soman et al. access target)
"""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = ["src/reblock_core.py", "src/data_loader.py", "src/exact_steiner.py", "scripts/03_r3_freetown.py",
         "tests/test_core.py", "tests/test_exact.py", "tests/test_freetown.py"]

INTRO = """# R3 on Kaggle: Universal street access in Freetown, Sierra Leone
Extends Soman et al. (2020) by computing true right-of-way displacement across widths 3.0, 3.7, 4.0, 6.0, 6.1 m
and comparing full street frontage (k = 1) with Soman et al.'s target (k <= 2).

**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. Resumable: attach the previous version's output as input.
**Scope:** all eligible blocks in an approximate bbox, not the verified city boundary. Blocks whose terminals are
cut off from the street are reported as unresolved; nothing is patched.
"""

CONFIG = """# ---- settings ----
RUNS = [
    ("freetown_k1_centred", 1, "centred"),
    ("freetown_k2_centred", 2, "centred"),
    ("freetown_k1_best", 1, "best"),
]
WORKERS = 4
TIME_BUDGET_HOURS = 11.0
RUN_TESTS = True
BBOX = [-13.295, 8.42, -13.17, 8.51]   # approximate Freetown extent, NOT the verified city boundary
INPUT_ROOT = "/kaggle/input"           # earlier versions of this notebook attached here are resumed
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
    p = os.path.join(RB, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", newline="\n", encoding="utf-8") as f:
        f.write(text)

sys.path.insert(0, os.path.join(RB, "src"))
sys.path.insert(0, os.path.join(RB, "scripts"))

# Dependencies
need = {"duckdb": "duckdb", "geopandas": "geopandas", "osmnx": "osmnx", "momepy": "momepy",
        "s2sphere": "s2sphere", "highspy": "highspy", "shapely": "shapely", "scipy": "scipy", "pandas": "pandas",
        "pyarrow": "pyarrow", "pytest": "pytest", "networkx": "networkx"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    print(f"Installing missing packages: {missing}")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)

def run_logged(cmd, log_name, timeout):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=RB)
    open(os.path.join(WORK, "logs", log_name), "w").write(r.stdout + chr(10) + r.stderr)
    return r

# resume: copy shard files from an earlier version of this notebook attached as input
for f in glob.glob(os.path.join(INPUT_ROOT, "**", "freetown_*_shard*.csv"), recursive=True):
    dst = os.path.join(WORK, os.path.basename(f))
    if not os.path.exists(dst):
        shutil.copy(f, dst); print("resumed", os.path.basename(f))
print("Environment ready! CPU cores:", os.cpu_count())
"""

CACHE_CELL = r"""code = f'''
import sys, time
sys.path.insert(0, "{RB}/src")
import data_loader as dl
bbox = {BBOX!r}
t = time.time(); b = dl.download_area(bbox, "SLE"); print("footprints", len(b), round(time.time() - t), "s", flush=True)
t = time.time(); st = dl.download_streets(bbox); print("street segments", len(st), round(time.time() - t), "s", flush=True)
'''
for attempt in range(3):                       # Overpass 502 / VIDA hiccups: retry
    r = run_logged([sys.executable, "-c", code], "city_cache.txt", 5400)
    print(r.stdout[-800:])
    if r.returncode == 0:
        break
    print("city download failed (attempt", attempt + 1, "):", r.stderr[-1500:]); time.sleep(120)
else:
    raise RuntimeError("CITY DOWNLOAD FAILED - see logs/city_cache.txt")
"""

SMOKE_CELL = r"""import pandas as pd
r = run_logged([sys.executable, "-u", "scripts/03_r3_freetown.py", "--limit-blocks", "3",
                "--out", os.path.join(WORK, "smoke_freetown.csv")], "smoke_freetown.txt", 3600)
print(r.stdout[-1500:])
if r.returncode != 0:
    raise RuntimeError("SMOKE TEST FAILED - see logs/smoke_freetown.txt")
_s = pd.read_csv(os.path.join(WORK, "smoke_freetown.csv"))
print(_s.status.value_counts().to_dict())
if not (_s.status == "ok").any():
    raise RuntimeError("SMOKE TEST: no block solved")
os.remove(os.path.join(WORK, "smoke_freetown.csv"))
print("SMOKE TEST PASSED")
"""

RUN_TESTS_CELL = r"""if RUN_TESTS:
    print("Running unit tests on embedded code...")
    res = subprocess.run([sys.executable, "-m", "pytest", "-q", f"{RB}/tests"], capture_output=True, text=True)
    print(res.stdout)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("Unit tests failed!")
"""

RUN_WORKERS_CELL = r"""stop_file = "/tmp/freetown_stop"
stop_at = T_START + (TIME_BUDGET_HOURS - 0.75) * 3600     # ask workers to stop between blocks
kill_at = T_START + (TIME_BUDGET_HOURS - 0.35) * 3600     # then stop them hard

def merge(run_name):
    files = sorted(glob.glob(os.path.join(WORK, f"{run_name}_shard*.csv")))
    frames = [pd.read_csv(f, on_bad_lines="skip") for f in files if os.path.getsize(f) > 0]
    if not frames:
        return None
    d = pd.concat(frames, ignore_index=True)
    done = d[d.status.isin(["ok", "unconnected"])]
    pend = d[d.status == "error"]
    solved = set(zip(done.block_id, done.width_m))
    pend = pend[[(b, w) not in solved for b, w in zip(pend.block_id, pend.width_m)]]
    d = pd.concat([done, pend], ignore_index=True)           # an error later solved on resume is dropped
    d.to_csv(os.path.join(WORK, f"{run_name}.csv"), index=False)
    return d

for run_name, max_k, buf_mode in RUNS:
    if time.time() > stop_at:
        print(f"{run_name}: no time left in this session"); break
    print(f"\n=== {run_name} (max_k={max_k}, buffer={buf_mode}) ===", flush=True)
    procs = []
    for w in range(WORKERS):
        log = open(os.path.join(WORK, "logs", f"{run_name}_shard{w}.txt"), "a", buffering=1)
        cmd = [sys.executable, "-u", f"{RB}/scripts/03_r3_freetown.py", "--max-k", str(max_k), "--buffer-mode", buf_mode,
               "--shard", f"{w}/{WORKERS}", "--stop-file", stop_file,
               "--out", os.path.join(WORK, f"{run_name}_shard{w}.csv")]
        procs.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=RB), log))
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
        if time.time() - last > 600:
            last = time.time(); print(f"{(time.time() - T_START) / 3600:5.2f} h  {run_name} running", flush=True)
    for p, log in procs:
        log.close()
    d = merge(run_name)
    print(f"{run_name}: {0 if d is None else len(d)} rows merged", flush=True)
print("Freetown runs finished in", round((time.time() - T_START) / 3600.0, 2), "hours.")
"""

CONNECT_CELL = r"""# Second pass (METHOD CHANGE, separate files): rerun only blocks left unconnected, with one straight connector edge
# per cut-off component. Main results above are untouched; the team decides which version is reported.
for run_name, max_k, buf_mode in RUNS:
    p = os.path.join(WORK, f"{run_name}.csv")
    if not os.path.exists(p) or time.time() > stop_at:
        continue
    d = pd.read_csv(p)
    ids = sorted(int(i) for i in d[d.status == "unconnected"].block_id.unique())
    if not ids:
        print(f"{run_name}: no unconnected blocks"); continue
    out = os.path.join(WORK, f"{run_name}_connect_shard0.csv")
    r = run_logged([sys.executable, "-u", f"{RB}/scripts/03_r3_freetown.py", "--max-k", str(max_k), "--buffer-mode", buf_mode,
                    "--connect-cut-off", "--only-blocks", ",".join(map(str, ids)), "--out", out],
                   f"{run_name}_connect.txt", 7200)
    print(run_name, "connector pass for blocks", ids, "-> exit", r.returncode)
    if os.path.exists(out):
        pd.read_csv(out).to_csv(os.path.join(WORK, f"{run_name}_connect.csv"), index=False)
"""

SUMMARY_CELL = r"""# Coverage is stated by BLOCK count. Unresolved (unconnected) and error blocks are reported, never dropped or patched.
summary = {"time_hours": round((time.time() - T_START) / 3600.0, 2), "bbox": BBOX,
           "bbox_note": "approximate; not the verified Freetown City Council boundary",
           "scope": "all eligible blocks in the bbox (not edge blocks; 3 to 600 buildings)"}
sys.path.insert(0, f"{RB}/src")
import data_loader as _dl
_blocks, _ = _dl.load_area(tuple(BBOX), iso="SLE", network_type="drive")
_elig = _blocks[(~_blocks.edge_block) & (_blocks.n_buildings >= 3) & (_blocks.n_buildings <= 600)]
summary["blocks_loaded"] = int(len(_blocks)); summary["blocks_eligible"] = int(len(_elig))
for run_name, _, _ in RUNS:
    p = os.path.join(WORK, f"{run_name}.csv")
    if not os.path.exists(p):
        continue
    d = pd.read_csv(p)
    per = d.groupby("block_id").status.agg(lambda s: "error" if (s == "error").any()
                                           else ("unconnected" if (s == "unconnected").any() else "ok"))
    summary[run_name] = {"rows": int(len(d)), "blocks_ok": int((per == "ok").sum()),
                         "blocks_unconnected": sorted(int(i) for i in per[per == "unconnected"].index),
                         "blocks_error": sorted(int(i) for i in per[per == "error"].index),
                         "blocks_not_attempted": int(len(_elig) - len(per)),
                         "complete": bool(len(per) >= len(_elig))}
    pc = os.path.join(WORK, f"{run_name}_connect.csv")
    if os.path.exists(pc):
        c = pd.read_csv(pc)
        summary[run_name]["connector_pass"] = {"blocks": sorted(int(i) for i in c.block_id.unique()),
                                               "blocks_solved": int(c[c.status == "ok"].block_id.nunique()),
                                               "note": "method change: straight connector edge per cut-off component"}
with open(os.path.join(WORK, "freetown_summary.json"), "w") as f:
    json.dump(summary, f, indent=2)
print("Summary:", json.dumps(summary, indent=2))
"""

def code_cell(source):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source.strip().splitlines(True)}

def md_cell(source):
    return {"cell_type": "markdown", "metadata": {}, "source": source.strip().splitlines(True)}

def build():
    embedded_lines = []
    for rel in EMBED:
        content = (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        embedded_lines.append(f"    {rel!r}: {content!r},")
    embedded_str = "\n".join(embedded_lines)
    setup_code = SETUP.replace("__EMBEDDED__", embedded_str)

    cells = [
        md_cell(INTRO),
        code_cell(CONFIG),
        code_cell(setup_code),
        code_cell(RUN_TESTS_CELL),
        code_cell(CACHE_CELL),
        code_cell(SMOKE_CELL),
        code_cell(RUN_WORKERS_CELL),
        code_cell(CONNECT_CELL),
        code_cell(SUMMARY_CELL)
    ]
    return {
        "cells": cells, "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}}
    }

if __name__ == "__main__":
    out_path = ROOT / "notebooks" / "kaggle_freetown.ipynb"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    nb = build()
    out_path.write_text(json.dumps(nb, indent=1), encoding="utf-8")
    print(f"Generated: {out_path}")
