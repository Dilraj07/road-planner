"""Build notebooks/kaggle_r3.ipynb: R3 on all Bengaluru BBMP slums on Kaggle CPU (no laptop disk needed).

    python tools/kaggle/build_kaggle_r3_notebook.py
    python tools/kaggle/build_kaggle_r3_notebook.py --out test.ipynb --set LIMIT=4 --set TIME_BUDGET_HOURS=0.5

Embeds src/, scripts/03_r3_slums.py, the unit tests and the BBMP slum polygons (OpenCity, public domain), so it
needs nothing from this private repo. Footprints (VIDA, ODbL) and streets (OSM, ODbL) are downloaded city-wide
once per session. Each configuration in RUNS (k target x buffer mode) runs on all cores, resumable across
sessions. Rebuild after editing any embedded file.
"""
import argparse
import json
import pathlib
import re

from build_kaggle_notebook import code_cell, md_cell

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMBED = ["src/reblock_core.py", "src/data_loader.py", "src/exact_steiner.py", "scripts/03_r3_slums.py",
         "tests/test_core.py", "tests/test_exact.py", "data/raw/bengaluru/slum_boundaries.geojson"]

INTRO = """# R3 on Kaggle: universal street access in all Bengaluru slums
Runs `scripts/03_r3_slums.py` for every BBMP slum at widths 3, 3.7, 4, 6, 6.1 m and λ = 0, 1, 10, 100, for each
configuration in `RUNS` (access target k and road-buffer mode). Built by `tools/kaggle/build_kaggle_r3_notebook.py`.

**Kaggle settings:** Accelerator **None (CPU)** · Internet **On** · keep **Private**.
**Run:** *Save Version* → *Save & Run All (Commit)*. Up to ~11 h; you can close the browser.

**What happens:** unit tests (~2 min) → Bengaluru footprints + streets downloaded once (~10–25 min) → smoke test on
one slum → each configuration on all cores → summary + `results_summary.json`.

**Not finished in one session?** Open the notebook → *Add Input* → *Your Work* → *Notebooks* → this notebook (latest
version) → *Save Version* again. Finished slums are skipped.

**Output:** `bengaluru_r3_<run>.csv` per configuration (+ per-core shard files) and `results_summary.json`.
Download with *Download notebook output* and put the files in `results/r3/kaggle_<date>/`."""

CONFIG = """# ---- settings: change these only ----
RUNS = [                       # (name, access target k, road-buffer mode); run in this order
    ("k1_centred", 1, "centred"),   # main: right-of-way centred on the plot boundary
    ("k1_best", 1, "best"),         # sensitivity: shift a road to one side only when that hits fewer buildings
    ("k2_centred", 2, "centred"),   # Soman et al. target: every building within one plot of a street
]
LIMIT = 0                     # 0 = all 509 slums; N = only the N largest (for testing)
WORKERS = 4                   # parallel processes (Kaggle CPU has 4 cores)
TIME_BUDGET_HOURS = 11.0      # whole notebook; Kaggle hard limit is 12 h
RUN_TESTS = True              # unit tests of the embedded code before anything else
INPUT_ROOT = "/kaggle/input"  # earlier versions of this notebook attached here are resumed
WORK = "/kaggle/working\""""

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
with open(f"{RB}/data/raw/bengaluru/slum_boundaries.geojson", encoding="utf-8") as _f:
    _raw = _f.read()
try:
    N_SLUMS = len(json.loads(_raw).get("features", []))
except Exception:
    N_SLUMS = sum(1 for _l in _raw.splitlines() if _l.strip())
if LIMIT:
    N_SLUMS = min(N_SLUMS, LIMIT)
LIMIT_ARGS = ["--limit", str(LIMIT)] if LIMIT else []

def run_logged(cmd, log_name, timeout):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=RB)
    open(os.path.join(WORK, "logs", log_name), "w").write(r.stdout + "\n" + r.stderr)
    return r

# resume: copy shard files from an earlier version of this notebook attached as input
for f in glob.glob(os.path.join(INPUT_ROOT, "**", "r3_*_shard*.csv"), recursive=True):
    dst = os.path.join(WORK, os.path.basename(f))
    if not os.path.exists(dst):
        shutil.copy(f, dst); print("resumed", os.path.basename(f))
print("ready; installed:", missing or "nothing", "| cores:", os.cpu_count(), "| slums:", N_SLUMS)"""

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
for attempt in range(3):                       # Overpass/VIDA hiccups: retry
    r = run_logged([sys.executable, "-c", code], "city_cache.txt", 5400)
    print(r.stdout[-800:])
    if r.returncode == 0:
        break
    print("city download failed (attempt", attempt + 1, "):", r.stderr[-1500:]); time.sleep(120)
else:
    raise RuntimeError("CITY DOWNLOAD FAILED - see logs/city_cache.txt")"""

SMOKE = r"""import pandas as pd
for mode in sorted({m for _, _, m in RUNS}):
    out = f"/tmp/smoke_{mode}.csv"
    if os.path.exists(out):
        os.remove(out)
    r = run_logged([sys.executable, "-u", "scripts/03_r3_slums.py", "--limit", "1", "--buffer-mode", mode, "--out", out],
                   f"smoke_{mode}.txt", 3600)
    ok = r.returncode == 0 and os.path.exists(out)
    d = pd.read_csv(out) if ok else None
    if not ok or d.lam.notna().sum() == 0 or set(d.buffer_mode.dropna()) != {mode}:
        print(r.stdout[-2000:], r.stderr[-3000:])
        raise RuntimeError(f"SMOKE TEST FAILED ({mode}) - see logs/smoke_{mode}.txt")
    print(f"smoke {mode}: {len(d)} rows, errors {int(d.error.notna().sum())}")
print("SMOKE TEST PASSED")"""

RUN = r"""stop_file = "/tmp/r3_stop"
stop_at = T_START + (TIME_BUDGET_HOURS - 0.75) * 3600     # ask workers to stop between slums
kill_at = T_START + (TIME_BUDGET_HOURS - 0.35) * 3600     # then stop them hard
def slums_done(tag):
    n = set()
    for f in glob.glob(os.path.join(WORK, f"r3_{tag}_shard*.csv")):
        try:
            d_s = pd.read_csv(f, usecols=["slum_name", "slum_code"], dtype=str, on_bad_lines="skip")
            n |= set(zip(d_s.slum_name.fillna(""), d_s.slum_code.fillna("")))
        except Exception:
            pass
    return len(n)
for tag, k, mode in RUNS:
    if slums_done(tag) >= N_SLUMS - 2:
        print(f"{tag}: already complete"); continue
    if time.time() > stop_at:
        print(f"{tag}: no time left in this session"); break
    procs = []
    for i in range(WORKERS):
        log = open(os.path.join(WORK, "logs", f"{tag}_shard{i}.txt"), "a")
        cmd = [sys.executable, "-u", "scripts/03_r3_slums.py", "--max-k", str(k), "--buffer-mode", mode,
               "--shard", f"{i}/{WORKERS}", "--stop-file", stop_file, *LIMIT_ARGS,
               "--out", os.path.join(WORK, f"r3_{tag}_shard{i}.csv")]
        procs.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=RB), log))
    print(f"{tag}: started {WORKERS} workers (k={k}, buffer={mode})", flush=True)
    last = 0
    while any(p.poll() is None for p, _ in procs):
        time.sleep(30)
        if time.time() > stop_at and not os.path.exists(stop_file):
            open(stop_file, "w").close(); print("time budget: asking workers to stop after their current slum")
        if time.time() > kill_at:
            for p, _ in procs:
                if p.poll() is None:
                    p.kill()
            print("time budget: workers stopped"); break
        if time.time() - last > 600:
            last = time.time()
            print(f"{(time.time() - T_START) / 3600:5.2f} h  {tag}: {slums_done(tag)}/{N_SLUMS} slums", flush=True)
    for p, log in procs:
        log.close()
    print(f"{tag}: {slums_done(tag)}/{N_SLUMS} slums done", flush=True)"""

SUMMARY = r"""import numpy as np
summary, frames = {}, {}
for tag, k, mode in RUNS:
    files = sorted(glob.glob(os.path.join(WORK, f"r3_{tag}_shard*.csv")))
    if not files:
        continue
    d = pd.concat([pd.read_csv(f, dtype={"slum_code": str}, on_bad_lines="skip") for f in files], ignore_index=True)
    d.to_csv(os.path.join(WORK, f"bengaluru_r3_{tag}.csv"), index=False)
    ok = d[d.error.isna() & d.lam.notna()]
    frames[tag] = ok
    n = d.groupby([d.slum_name.fillna(""), d.slum_code.fillna("")]).ngroups
    summary[tag] = dict(k=k, buffer_mode=mode, slums_done=int(n), slums_total=N_SLUMS,
                        error_rows=int(d.error.notna().sum()), complete=bool(n >= N_SLUMS - 2))
    print(f"\n== {tag}: {n}/{N_SLUMS} slums, {ok.groupby(['slum_name', 'block_id']).ngroups} blocks, "
          f"error rows {summary[tag]['error_rows']}")
    g = ok.groupby(["width_m", "lam"])[["length_m", "hit_any", "hit_50pct"]].sum()
    for w in sorted(ok.width_m.unique()):
        if (w, 0.0) in g.index and (w, 100.0) in g.index:
            a, b = g.loc[(w, 0.0)], g.loc[(w, 100.0)]
            print(f"  {w:>4} m  shortest: {a.length_m / 1000:6.1f} km, {a.hit_any:7.0f} touched, {a.hit_50pct:6.0f} >=50%"
                  f"  |  fewest: {b.length_m / 1000:6.1f} km, {b.hit_any:7.0f} touched, {b.hit_50pct:6.0f} >=50%")
if "k1_centred" in frames and "k1_best" in frames:            # evidence for the buffer-rule decision
    c, b = frames["k1_centred"], frames["k1_best"]
    common = set(c.slum_code) & set(b.slum_code)
    cmp = {}
    for name, f in (("centred", c), ("best", b)):
        x = f[f.slum_code.isin(common) & (f.width_m == 4.0)].groupby("lam")[["length_m", "hit_any", "hit_50pct"]].sum()
        cmp[name] = x.round(1).to_dict(orient="index")
    summary["buffer_comparison_4m_common_slums"] = dict(n_slums=len(common), **cmp)
    print(f"\n== buffer modes at 4 m on {len(common)} common slums:")
    for name in ("centred", "best"):
        for lam in (0.0, 100.0):
            v = cmp[name].get(lam, {})
            print(f"  {name:8s} lam {lam:>5}: {v.get('length_m', 0) / 1000:6.1f} km, {v.get('hit_any', 0):7.0f} touched, "
                  f"{v.get('hit_50pct', 0):6.0f} >=50%")
done = all(v.get("complete") for key, v in summary.items() if key in {t for t, _, _ in RUNS}) and \
       len([t for t, _, _ in RUNS if t in summary]) == len(RUNS)
summary["status"] = "finished" if done else "not finished"
summary["next_step"] = ("Download the output; put it in results/r3/kaggle_<date>/." if done else
                        "Not finished: Add Input -> this notebook's latest version, then Save Version again.")
summary["hours_this_session"] = round((time.time() - T_START) / 3600, 2)
json.dump(summary, open(os.path.join(WORK, "results_summary.json"), "w"), indent=1)
print("\n" + "=" * 60 + f"\n{summary['next_step']}\n" + "=" * 60)"""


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
             code_cell(TESTS), code_cell(CACHE), code_cell(SMOKE), code_cell(RUN), code_cell(SUMMARY)]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "notebooks" / "kaggle_r3.ipynb"))
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(a.set), indent=1), encoding="utf-8", newline="\n")
    print("wrote", out)
