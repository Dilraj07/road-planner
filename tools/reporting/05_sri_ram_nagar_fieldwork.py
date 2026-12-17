"""Prepare a QGIS fieldwork package for the Sri Ram Nagar planning pilot."""

import argparse
import importlib
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import geopandas as gpd
import pandas as pd
import pyogrio
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = importlib.import_module("03_compare_mapped_layouts").ROOT
from entrance_access import match_entrance_approaches


CRS = 32643
STREET_SNAPSHOT = ROOT / "data/cache/streets_drive_63aae7a1508f.parquet"
SURVEY_LAYERS = {
    "observed_streets": ("LineString", {"usable_width_m": "float64", "max_grade_pct": "float64", "surface": "str"}),
    "entrance_approaches": ("LineString", {"building_id": "str"}),
    "protected_lines": ("LineString", {"feature_type": "str"}),
    "protected_areas": ("Polygon", {"feature_type": "str"}),
    "permitted_works": ("Polygon", {"approval_ref": "str"}),
}


def load_site_reference():
    site = "SRI_RAM_NAGAR"
    raw = ROOT / "data/raw/bengaluru"
    footprint_path = raw / "vida_candidates_imagery_check.geojson"
    boundary_path = raw / "slum_candidates_imagery_check.geojson"
    buildings = gpd.read_file(footprint_path).query("Slum_Name == @site").to_crs(CRS).reset_index(drop=True)
    buildings["building_id"] = [f"SRN-B{i:03d}" for i in range(1, len(buildings) + 1)]
    boundary = gpd.read_file(boundary_path).query("Slum_Name == @site").to_crs(CRS).geometry.iloc[0]
    return buildings, boundary, footprint_path, boundary_path


def accepted_survey(path, buildings, minimum_vehicle_width_m):
    """Validate accepted rows and return only surveyed planning inputs."""
    inputs, counts = {}, {}
    for name, (geometry_type, fields) in SURVEY_LAYERS.items():
        layer = gpd.read_file(path, layer=name).to_crs(CRS)
        required = {"review_status", "observed_date", *fields}
        if missing := required - set(layer.columns):
            raise ValueError(f"{name} is missing fields {', '.join(sorted(missing))}")
        allowed_statuses = {"accepted", "pending", "blocked"}
        if invalid := set(layer.review_status.dropna()) - allowed_statuses:
            raise ValueError(f"{name} has unsupported review_status values {sorted(invalid, key=str)}")
        accepted = layer.loc[layer.review_status.eq("accepted")].reset_index(drop=True)
        bad_geometry = (accepted.geometry.isna() | accepted.geometry.is_empty | ~accepted.geometry.is_valid
                        | ~accepted.geom_type.eq(geometry_type))
        if bad_geometry.any():
            raise ValueError(f"{name} has accepted rows without valid {geometry_type} geometry")
        if pd.to_datetime(accepted.observed_date, format="%Y-%m-%d", errors="coerce").isna().any():
            raise ValueError(f"{name} has accepted rows without an observed_date in YYYY-MM-DD format")
        counts[name] = {"features": len(layer), "accepted": len(accepted)}
        inputs[name] = accepted

    roads = inputs["observed_streets"]
    for field in ("usable_width_m", "max_grade_pct"):
        if not roads[field].map(lambda v: pd.notna(v) and math.isfinite(v) and v >= 0).all():
            raise ValueError(f"accepted street segments need a finite, nonnegative {field}")
    if roads.usable_width_m.eq(0).any():
        raise ValueError("accepted street segments need positive usable_width_m")
    eligible_streets = roads.loc[roads.usable_width_m.ge(minimum_vehicle_width_m)].copy()
    counts["observed_streets"]["eligible_for_selected_envelope"] = len(eligible_streets)

    approaches = list(inputs["entrance_approaches"].geometry)
    _, matched = match_entrance_approaches(buildings.geometry, approaches)
    for index, wanted in enumerate(inputs["entrance_approaches"].building_id):
        actual = buildings.iloc[matched[index]].building_id if index in matched else None
        if not isinstance(wanted, str) or actual != wanted:
            raise ValueError(f"entrance approach {index + 1} for {wanted!r} must start within 0.25 m of its unique footprint boundary")

    protected = list(inputs["protected_lines"].geometry) + list(inputs["protected_areas"].geometry)
    permitted = inputs["permitted_works"].geometry
    return eligible_streets, approaches, unary_union(protected) if protected else None, (
        permitted.union_all() if len(permitted) else None
    ), counts


def write_fieldwork(out, points_path, streets_path):
    buildings, boundary, _, _ = load_site_reference()
    roads = gpd.read_parquet(streets_path).to_crs(CRS).clip(boundary.buffer(45), keep_geom_type=True)
    points = gpd.read_file(points_path).to_crs(CRS)
    # Collapse repeated marks where different options or maneuver directions flag the same location.
    points["coordinate"] = points.geometry.map(lambda point: (round(point.x, 2), round(point.y, 2)))
    locations = []
    for (kind, _), group in points.groupby(["kind", "coordinate"], sort=True):
        priority = "first_visit" if kind in {"street_entry_turn", "proposed_street_contact",
                                             "mapped_street_crosses_footprint"} else "follow_up"
        radii = group.get("radius_m", pd.Series(dtype=float)).dropna()
        locations.append(dict(kind=kind, priority=priority, desktop_marks=len(group),
                              options=", ".join(sorted(set(group.option))),
                              estimated_radius_m=float(radii.min()) if len(radii) else None,
                              review_status="pending", observed_date=None, usable_width_m=float("nan"),
                              max_grade_pct=float("nan"), obstacle=None, notes=None, geometry=group.geometry.iloc[0]))
    review = gpd.GeoDataFrame(locations, geometry="geometry", crs=CRS)
    review = review.sort_values(["priority", "kind"], kind="stable").reset_index(drop=True)
    review["site_check_id"] = [f"SRN-C{i:03d}" for i in range(1, len(review) + 1)]
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        staged = Path(tmp) / out.name
        for name, frame in {
            "study_boundary": gpd.GeoDataFrame(geometry=[boundary], crs=CRS),
            "building_reference": buildings[["building_id", "geometry"]],
            "mapped_street_reference": roads[["geometry"]],
            "review_points": review,
        }.items():
            pyogrio.write_dataframe(frame, staged, layer=name, driver="GPKG")
        for name, (geometry_type, fields) in SURVEY_LAYERS.items():
            columns = {**fields, "review_status": "str", "observed_date": "str", "notes": "str"}
            empty = gpd.GeoDataFrame({key: pd.Series(dtype=dtype) for key, dtype in columns.items()},
                                     geometry=gpd.GeoSeries([], crs=CRS))
            pyogrio.write_dataframe(empty, staged, layer=name, driver="GPKG", geometry_type=geometry_type)
        staged.rename(out)
    return len(review), int(review.priority.eq("first_visit").sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", type=Path, default=ROOT / "reports/sri_ram_nagar_pilot/field_review_points.geojson")
    parser.add_argument("--streets", type=Path, default=STREET_SNAPSHOT)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/sri_ram_nagar_fieldwork/sri_ram_nagar.gpkg")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output already exists. Choose a new package path to preserve existing survey edits")
    if args.out.suffix.lower() != ".gpkg":
        parser.error("--out must end in .gpkg")
    checks, priority = write_fieldwork(args.out, args.points, args.streets)
    print(f"Wrote {args.out} with {checks} check locations, including {priority} first-visit locations.")


if __name__ == "__main__":
    main()
