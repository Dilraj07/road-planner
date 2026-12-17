"""Demo: displacement tradeoff front on a synthetic block.

    python scripts/03_run_demo.py --buildings 200 --width 4
"""
import argparse
import time
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from reblock_core import synth_block, tradeoff_front


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--buildings", type=int, default=200)
    ap.add_argument("--width", type=float, default=4.0, help="road right-of-way width in metres")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    bld, block = synth_block(a.buildings, a.seed)
    t = time.perf_counter()
    rows = tradeoff_front(bld, block, width=a.width)
    dt = time.perf_counter() - t

    base = rows[0]
    print(f"{a.buildings} buildings, {a.width} m road, {len(rows)}-point sweep in {dt:.2f} s")
    print(f"{'lambda':>8} {'length_m':>9} {'+len%':>6} {'hit':>4} {'-hit%':>6}")
    for r in rows:
        dl = 100 * (r["length_m"] / base["length_m"] - 1)
        dh = 100 * (1 - r["buildings_hit"] / base["buildings_hit"]) if base["buildings_hit"] else 0.0
        print(f"{r['lam']:8.2f} {r['length_m']:9.1f} {dl:6.1f} {r['buildings_hit']:4d} {dh:6.1f}")
    assert all(r["all_terminals_connected"] for r in rows), "some building left unconnected"


if __name__ == "__main__":
    main()
