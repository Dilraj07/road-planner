import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data_loader import get_city_crs, utm_epsg


def test_freetown_crs_is_utm_28n():
    """
    Regression test for audited CRS: Freetown MUST be EPSG:32628 (UTM 28N),
    never EPSG:32737 (UTM 37S).
    """
    assert get_city_crs("bengaluru") == "EPSG:32643"
    assert get_city_crs("freetown") == "EPSG:32628"
    assert utm_epsg(-13.23, 8.48) == 32628
    assert utm_epsg(77.59, 12.97) == 32643

