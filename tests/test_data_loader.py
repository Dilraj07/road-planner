import os
import sys
import pathlib
import warnings

import geopandas as gpd
import pytest
import shapely
from shapely.geometry import LineString, Polygon, box

warnings.filterwarnings("ignore")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from data_loader import (utm_epsg, s2_files_for_bbox, polygonize_blocks, assign_buildings,  # noqa: E402
                         clean_buildings, load_area)
from reblock_core import tessellate, build_graph, ROAD  # noqa: E402

CRS = 32643


def test_utm_epsg():
    assert utm_epsg(77.59, 12.97) == 32643   # Bengaluru
    assert utm_epsg(-13.23, 8.48) == 32628   # Freetown
    assert utm_epsg(31.05, -17.83) == 32736  # Harare (Epworth)


def test_s2_files_for_bbox_picks_containing_cell():
    import s2sphere
    signed = lambda i: i - 2**64 if i >= 2**63 else i
    leaf = s2sphere.CellId.from_lat_lng(s2sphere.LatLng.from_degrees(12.97, 77.59))
    inside = [signed(leaf.parent(4).id()), signed(leaf.parent(8).id())]
    far = s2sphere.CellId.from_lat_lng(s2sphere.LatLng.from_degrees(-33.9, 18.6)).parent(4).id()
    got = s2_files_for_bbox((77.589, 12.969, 77.591, 12.971), inside + [signed(far)])
    assert sorted(got) == sorted(inside)


def _streets():
    lines = [LineString([(50, 0), (50, 100)]), LineString([(0, 50), (100, 50)]),
             LineString([(60, 60), (90, 60), (90, 90), (60, 90), (60, 60)])]
    return gpd.GeoSeries(lines, crs=CRS)


def test_polygonize_blocks_and_edge_flag():
    blocks = polygonize_blocks(_streets(), box(0, 0, 100, 100))
    assert len(blocks) == 5                       # 4 quadrants (one with a hole) + the ring block
    interior = blocks[~blocks.edge_block]
    assert len(interior) == 1 and abs(interior.area_m2.iloc[0] - 900) < 1e-6


def test_assign_buildings_and_clip():
    blocks = polygonize_blocks(_streets(), box(0, 0, 100, 100))
    bld = gpd.GeoDataFrame(geometry=[box(70, 70, 75, 75), box(10, 10, 15, 15), box(45, 10, 52, 14)], crs=CRS)
    out = assign_buildings(bld, blocks)
    assert len(out) == 3
    ring_id = blocks.index[~blocks.edge_block][0]
    assert (out.block_id == ring_id).sum() == 1
    straddler = out.loc[out.geometry.bounds.miny == 10].sort_values("block_id")
    assert all(g.within(blocks.geometry.loc[b].buffer(1e-6)) for g, b in zip(out.geometry, out.block_id))
    assert straddler.geometry.area.max() < 7 * 4  # the street-crossing building was clipped to one block


def test_clean_buildings():
    bowtie = Polygon([(0, 0), (10, 10), (10, 0), (0, 10)])          # invalid self-intersection
    gdf = gpd.GeoDataFrame(geometry=[bowtie, box(20, 20, 21, 21), box(30, 30, 40, 40), box(30, 30, 40, 40)],
                           crs=CRS)
    out = clean_buildings(gdf, min_area=2.0)
    assert out.geometry.is_valid.all()
    assert (out.geometry.area >= 2.0).all()                           # 1 m² sliver dropped
    assert len(out) == 3                                              # bowtie -> 2 triangles, duplicate dropped


def test_clean_buildings_deduplicates_reversed_rings():
    footprint = shapely.box(0, 0, 10, 10)
    bld = gpd.GeoDataFrame(geometry=[footprint, shapely.reverse(footprint)], crs=32643)
    assert len(clean_buildings(bld)) == 1


def test_only_buildings_without_frontage_are_terminals():
    block = box(0, 0, 30, 30)
    bld = gpd.GeoDataFrame(geometry=[box(x + 3, y + 3, x + 7, y + 7) for x in (0, 10, 20) for y in (0, 10, 20)],
                           crs=CRS)
    G, terms = build_graph(bld, tessellate(bld, block), block)
    assert ROAD in terms and len(terms) == 2                          # only the centre building is landlocked
    _, all_terms = build_graph(bld, tessellate(bld, block), block, skip_accessible=False)
    assert len(all_terms) > len(terms)  # old mode: every building (symmetric neighbours may share a vertex)


@pytest.mark.skipif(not os.environ.get("RUN_NETWORK_TESTS"), reason="set RUN_NETWORK_TESTS=1 (downloads data)")
def test_load_area_bengaluru():
    blocks, bld = load_area((77.615, 12.935, 77.622, 12.942))
    assert blocks.crs.to_epsg() == 32643
    assert len(blocks) > 20 and len(bld) > 500
    assert bld.block_id.isin(blocks.index).all()
