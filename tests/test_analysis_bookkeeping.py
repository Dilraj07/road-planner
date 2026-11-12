"""Bookkeeping in the R3 analysis scripts: duplicate rows, slum-type spellings, unconnected blocks, coverage."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_freetown as af  # noqa: E402
import analyze_r3 as ar  # noqa: E402


def _rows(code, name, block, stype="Notified", connected=True, lams=(0.0, 10.0)):
    return [dict(slum_code=code, slum_name=name, slum_type=stype, block_id=block, width_m=4.0, lam=lam,
                 length_m=10.0 + lam, hit_any=3, hit_50pct=1, n_buildings=7,
                 all_terminals_connected=connected, error=np.nan, note=np.nan) for lam in lams]


def test_slum_type_spellings():
    assert ar.slum_type("Notified") == ar.slum_type("Notofied") == "Notified"
    for s in ("Non-Notified", "Non_Notified", "Non Notified", "Non_Notofied"):
        assert ar.slum_type(s) == "Non-Notified"
    assert ar.slum_type(np.nan) == "Unknown"


def test_clean_drops_exact_duplicates_and_counts():
    rows = (_rows(1.0, "A", 1) + _rows(1.0, "A", 1)            # one slum written twice (REDDY_PALYA case)
            + _rows(2.0, "B", 5, stype="Non_Notofied", connected=False)
            + _rows(0.0, "C", 1, stype=np.nan)                  # missing code in the source, different name
            + _rows(0.0, "D", 1, stype=np.nan)
            + [dict(slum_code=3.0, slum_name="E", note="no runnable block", error=np.nan)])
    solved, c = ar.clean(pd.DataFrame(rows))
    assert c["exact_duplicate_rows_dropped"] == 2
    assert c["conflicting_duplicate_rows_dropped"] == 0
    assert c["blocks_solved"] == 4                              # (code, name, block): A1, B5, C1, D1
    assert c["slums_with_solved_blocks"] == 4                   # C and D share code 0 but are different slums
    assert c["slums_with_rows"] == 5
    assert c["slums_with_solved_blocks_by_type"] == {"Notified": 1, "Non-Notified": 1, "Unknown": 2}
    assert c["blocks_not_fully_connected"] == [dict(slum_code="2", slum_name="B", block_id=5)]
    assert len(solved) == 8 and solved.lam.notna().all()


def test_freetown_coverage_counts_footprints_per_block_once():
    df = pd.DataFrame(
        [dict(block_id=1, status="ok", n_buildings=10)] * 3
        + [dict(block_id=2, status="ok", n_buildings=20)] * 3
        + [dict(block_id=3, status="unconnected", n_buildings=5)])
    c = af.coverage(df)
    assert c == dict(blocks_eligible=3, blocks_solved=2, blocks_unresolved=[3],
                     footprints_in_eligible_blocks=35, footprints_in_solved_blocks=30)


def test_freetown_city_summary_generation(tmp_path):
    rows = []
    for w in [3.0, 4.0]:
        for lam in [0.0, 10.0]:
            rows.append(dict(block_id=1, status="ok", width_m=w, lam=lam,
                             length_m=100.0, hit_any=5, hit_50pct=1, share_reach=0.95))
    df = pd.DataFrame(rows)
    df.to_csv(tmp_path / "freetown_k1_centred.csv", index=False)
    af.generate_city_summary(tmp_path)
    out_csv = tmp_path / "freetown_city_summary.csv"
    assert out_csv.exists()
    res = pd.read_csv(out_csv)
    assert len(res) == 4
    assert "New Road (km)" in res.columns
    assert (tmp_path / "freetown_city_summary.tex").exists()
