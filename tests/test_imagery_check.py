"""Unit tests for imagery check comparison tool (Publication Plan R3-c / Week 6 Data Gate)."""
import importlib
import pathlib
import sys
import tempfile
import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point, Polygon, box

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
cic = importlib.import_module("01_compare_imagery_check")  # noqa: E402


def test_load_traced_file_geojson(tmp_path):
    poly = box(77.5, 12.9, 77.501, 12.901)
    gdf = gpd.GeoDataFrame(geometry=[poly], crs=4326)
    geojson_path = tmp_path / "test_traced.geojson"
    gdf.to_file(geojson_path, driver="GeoJSON")

    loaded = cic.load_traced_file(geojson_path, target_crs=4326)
    assert len(loaded) == 1
    assert loaded.crs.to_epsg() == 4326


def test_load_traced_file_osm_xml(tmp_path):
    osm_content = """<?xml version='1.0' encoding='utf-8'?>
<osm version="0.6">
  <node id="1" lat="12.9" lon="77.5" version="1" />
  <node id="2" lat="12.9" lon="77.501" version="1" />
  <node id="3" lat="12.901" lon="77.501" version="1" />
  <node id="4" lat="12.901" lon="77.5" version="1" />
  <way id="10" version="1">
    <nd ref="1" /><nd ref="2" /><nd ref="3" /><nd ref="4" /><nd ref="1" />
  </way>
</osm>"""
    osm_path = tmp_path / "test_traced.osm"
    osm_path.write_text(osm_content, encoding="utf-8")

    loaded = cic.load_traced_file(osm_path, target_crs=4326)
    assert len(loaded) == 1
    assert isinstance(loaded.geometry.iloc[0], Polygon)


def test_merged_roof_detection(tmp_path, monkeypatch):
    # Slum boundary
    slum_poly = box(77.5, 12.9, 77.6, 13.0)
    slums_gdf = gpd.GeoDataFrame([{"Slum_Name": "TEST_SLUM", "Slum_Code": "123"}],
                                 geometry=[slum_poly], crs=4326)
    slum_candidates_path = tmp_path / "slums.geojson"
    slums_gdf.to_file(slum_candidates_path, driver="GeoJSON")

    # One big VIDA footprint
    vida_poly = box(77.51, 12.91, 77.53, 12.93)
    vida_gdf = gpd.GeoDataFrame([{"Slum_Name": "TEST_SLUM"}], geometry=[vida_poly], crs=4326)
    vida_path = tmp_path / "vida.geojson"
    vida_gdf.to_file(vida_path, driver="GeoJSON")

    # Two small traced footprints inside the single VIDA footprint (merged roof scenario)
    t1 = box(77.511, 12.911, 77.515, 12.915)
    t2 = box(77.520, 12.920, 77.525, 12.925)
    traced_gdf = gpd.GeoDataFrame(geometry=[t1, t2], crs=4326)
    traced_path = tmp_path / "traced.geojson"
    traced_gdf.to_file(traced_path, driver="GeoJSON")

    out_csv = tmp_path / "summary.csv"

    # Patch constants in cic
    monkeypatch.setattr(cic, "CANDIDATES_GEOJSON", slum_candidates_path)
    monkeypatch.setattr(cic, "VIDA_GEOJSON", vida_path)
    monkeypatch.setattr(cic, "OUT_CSV", out_csv)

    # Run main with test args
    test_args = ["01_compare_imagery_check.py", "--traced", str(traced_path),
                 "--slum", "TEST_SLUM", "--out", str(out_csv)]
    monkeypatch.setattr(sys, "argv", test_args)

    cic.main()

    assert out_csv.exists()
    df = pd.read_csv(out_csv)
    assert len(df) == 1
    row = df.iloc[0]
    assert row["slum_name"] == "TEST_SLUM"
    assert row["n_traced"] == 2
    assert row["n_vida"] == 1
    assert row["ratio_traced_vida"] == 2.0
    assert row["vida_merged_roofs"] == 1
    assert row["gate_pass"] == True

