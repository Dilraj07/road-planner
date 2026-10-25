"""Build notebooks/kaggle_freetown.ipynb: R3 city-scale reblocking for Freetown on Kaggle CPU.

    python tools/kaggle/build_kaggle_freetown_notebook.py

Extends Soman et al. (2020) on Freetown:
- Downloads VIDA Sierra Leone building footprints (country_iso=SLE) and OSM drive network
- Evaluates 4 parallel workers across all eligible street blocks
- Sweeps widths (3, 3.7, 4, 6, 6.1m) and lambda in {0, 1, 10, 100}
- Runs both k=1 (full frontage) and k<=2 (Soman et al. access target)
"""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = ["src/reblock_core.py", "src/data_loader.py", "src/exact_steiner.py", "scripts/r3_freetown.py",
         "tests/test_core.py", "tests/test_exact.py"]

INTRO = """# R3 on Kaggle: Universal street access in Freetown, Sierra Leone
Extends Soman et al. (2020) by computing true right-of-way displacement across widths 3.0, 3.7, 4.0, 6.0, 6.1 m
and comparing full street frontage (k = 1) with Soman et al.'s target (k <= 2).

**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. Resumable across sessions.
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
        "s2sphere": "s2sphere", "highspy": "highspy", "shapely": "shapely", "scipy": "scipy", "pandas": "pandas"}
missing = [p for m, p in need.items() if importlib.util.find_spec(m) is None]
if missing:
    print(f"Installing missing packages: {missing}")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
print("Environment ready! CPU cores:", os.cpu_count())
"""

RUN_TESTS_CELL = r"""if RUN_TESTS:
    print("Running unit tests on embedded code...")
    res = subprocess.run([sys.executable, "-m", "pytest", "-q", f"{RB}/tests"], capture_output=True, text=True)
    print(res.stdout)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("Unit tests failed!")
"""

RUN_WORKERS_CELL = r"""import pandas as pd

def run_freetown():
    for run_name, max_k, buf_mode in RUNS:
        print(f"\n================ Starting {run_name} (max_k={max_k}, buffer={buf_mode}) ================")
        out_csv = os.path.join(WORK, f"{run_name}.csv")
        procs = []
        logs = []
        
        for w in range(WORKERS):
            shard_str = f"{w}/{WORKERS}"
            shard_out = os.path.join(WORK, f"{run_name}_shard{w}.csv")
            log_path = os.path.join(WORK, "logs", f"{run_name}_shard{w}.txt")
            log_file = open(log_path, "w", buffering=1)
            logs.append(log_file)
            
            cmd = [
                sys.executable, "-u", f"{RB}/scripts/r3_freetown.py",
                "--max-k", str(max_k),
                "--buffer-mode", buf_mode,
                "--shard", shard_str,
                "--out", shard_out
            ]
            p = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
            procs.append((w, p))
            
        print(f"Launched {WORKERS} worker shards. Monitoring...")
        while any(p.poll() is None for _, p in procs):
            time.sleep(30)
            elapsed = (time.time() - T_START) / 3600.0
            if elapsed > (TIME_BUDGET_HOURS - 0.25):
                print("Time budget reached! Terminating workers...")
                for _, p in procs:
                    if p.poll() is None:
                        p.terminate()
                break
                
        for _, p in procs:
            if p.poll() is None:
                p.wait()
        for lf in logs:
            lf.close()
            
        # Merge shards
        shards = glob.glob(os.path.join(WORK, f"{run_name}_shard*.csv"))
        if shards:
            df_list = [pd.read_csv(s) for s in shards if os.path.getsize(s) > 0]
            if df_list:
                merged = pd.concat(df_list, ignore_index=True)
                merged.to_csv(out_csv, index=False)
                print(f"Successfully created {out_csv} with {len(merged)} rows.")

run_freetown()
print("All Freetown runs finished in", round((time.time() - T_START)/3600.0, 2), "hours.")
"""

SUMMARY_CELL = r"""summary = {"time_hours": round((time.time() - T_START)/3600.0, 2)}
for run_name, _, _ in RUNS:
    p = os.path.join(WORK, f"{run_name}.csv")
    if os.path.exists(p):
        df = pd.read_csv(p)
        summary[run_name] = {"rows": len(df), "blocks": df.block_id.nunique()}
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
        code_cell(RUN_WORKERS_CELL),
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
