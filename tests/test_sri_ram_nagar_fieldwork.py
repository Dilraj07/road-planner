import importlib
from pathlib import Path
import sys

import geopandas as gpd
import pyogrio
import pytest
from shapely.geometry import LineString, Point, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "reporting"))
fieldwork = importlib.import_module("05_sri_ram_nagar_fieldwork")  # noqa: E402
externally_connected_streets = importlib.import_module("03_run_sri_ram_nagar_pilot").externally_connected_streets  # noqa: E402


def test_field_package_round_trip_filters_pending_and_narrow_streets(tmp_path, monkeypatch):
    buildings = gpd.GeoDataFrame({"building_id": ["SRN-B001"]}, geometry=[box(1, 1, 3, 3)], crs=fieldwork.CRS)
    boundary = box(0, 0, 6, 6)
    monkeypatch.setattr(fieldwork, "load_site_reference", lambda: (buildings, boundary, None, None))
    roads = gpd.GeoDataFrame(geometry=[LineString([(0, 0), (0, 8)])], crs=fieldwork.CRS)
    streets_path = tmp_path / "streets.parquet"
    roads.to_parquet(streets_path)
    points_path = tmp_path / "review.geojson"
    gpd.GeoDataFrame({"option": ["walking", "screened"], "kind": ["proposed_street_contact"] * 2},
                     geometry=[Point(0, 2)] * 2, crs=fieldwork.CRS).to_file(points_path)
    package = tmp_path / "survey.gpkg"
    assert fieldwork.write_fieldwork(package, points_path, streets_path) == (1, 1)
    streets, approaches, _, _, _ = fieldwork.accepted_survey(package, buildings, 4.0)
    assert streets.empty and approaches == []

    pyogrio.write_dataframe(gpd.GeoDataFrame({
        "usable_width_m": [4.2, 3.2, 5.0], "max_grade_pct": [3.0, 5.0, 0.0], "surface": ["paved"] * 3,
        "review_status": ["accepted", "accepted", "pending"], "observed_date": ["2026-12-16", "2026-12-16", None],
    }, geometry=[LineString([(0, 0), (0, 4)]), LineString([(0, 4), (0, 6)]), LineString([(0, 6), (0, 8)])],
        crs=fieldwork.CRS), package, layer="observed_streets", append=True)

    door = gpd.GeoDataFrame({"building_id": ["SRN-B001"], "review_status": ["accepted"],
                             "observed_date": ["2026-12-16"]},
                            geometry=[LineString([(1, 2), (0, 2)])], crs=fieldwork.CRS)
    pyogrio.write_dataframe(door, package, layer="entrance_approaches", append=True)
    streets, approaches, barriers, allowed, counts = fieldwork.accepted_survey(package, buildings, 4.0)
    assert streets.usable_width_m.tolist() == [4.2]
    assert approaches == list(door.geometry)
    assert barriers is None and allowed is None
    assert counts["observed_streets"] == {"features": 3, "accepted": 2, "eligible_for_selected_envelope": 1}

    pyogrio.write_dataframe(door.assign(building_id="SRN-B999"), package, layer="entrance_approaches", append=True)
    with pytest.raises(ValueError, match="SRN-B999"):
        fieldwork.accepted_survey(package, buildings, 4.0)


def test_street_roots_require_an_exterior_connection():
    boundary = box(0, 0, 6, 6)
    linked = [LineString([(-1, 2), (2, 2)]), LineString([(2, 2), (3, 2)])]
    isolated = LineString([(4, 4), (5, 4)])
    roads = gpd.GeoSeries(linked + [isolated], crs=fieldwork.CRS).union_all()
    connected = externally_connected_streets(roads, boundary, fieldwork.CRS)
    assert connected.union_all().length == 4
    assert not connected.union_all().intersects(isolated)
