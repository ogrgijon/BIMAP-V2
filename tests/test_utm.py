"""UTM conversion and UTM-coordinate REST sources (offline)."""
from __future__ import annotations

import pytest

from bimap.data.api_source import ApiSource
from bimap.engine.utm import epsg_to_latlon, utm_to_latlon, zone_of_epsg


def test_zone_of_epsg():
    assert zone_of_epsg(25830) == (30, True)
    assert zone_of_epsg("EPSG:32630") == (30, True)
    assert zone_of_epsg(32725) == (25, False)
    with pytest.raises(ValueError):
        zone_of_epsg(4326)


def test_central_meridian_and_equator():
    lat, lon = utm_to_latlon(500_000, 0, 30)
    assert abs(lat) < 1e-9 and abs(lon - (-3.0)) < 1e-9


def test_known_point_madrid():
    # Puerta del Sol, ETRS89 / UTM 30N
    lat, lon = epsg_to_latlon(440_293, 4_474_286, 25830)
    assert abs(lat - 40.4168) < 0.001 and abs(lon - (-3.7038)) < 0.001


def test_southern_hemisphere():
    lat, lon = utm_to_latlon(333_000, 6_250_000, 56, north=False)   # near Sydney
    assert -34.5 < lat < -33.0 and 150.0 < lon < 152.0


def test_api_source_utm_fields_and_unique(monkeypatch):
    class _Resp:
        def raise_for_status(self): ...
        def json(self):
            return {"d": [{"id": 1, "n": "A", "x": 281406, "y": 4824474},
                          {"id": 1, "n": "A", "x": 281406, "y": 4824474},     # same stop, other line
                          {"id": 2, "n": "B", "x": "", "y": ""}]}

    monkeypatch.setattr("bimap.data.api_source.requests.get", lambda *a, **k: _Resp())
    src = ApiSource("https://x.test", "d", utm_x_field="x", utm_y_field="y", utm_epsg="25830", unique_by="id")
    rows = src.fetch()
    assert len(rows) == 2
    assert rows[0]["_geom_type"] == "Point" and "_geom_type" not in rows[1]
    assert 43.4 < float(rows[0]["_lat"]) < 43.7 and -5.9 < float(rows[0]["_lon"]) < -5.5


def test_ed50_applies_datum_shift():
    # Same numbers read as ED50 land ~200 m away from the ETRS89 reading.
    la1, lo1 = epsg_to_latlon(281_406, 4_824_474, 25830)
    la2, lo2 = epsg_to_latlon(281_406, 4_824_474, 23030)
    metres = (((la2 - la1) * 111_000) ** 2 + ((lo2 - lo1) * 80_500) ** 2) ** 0.5
    assert 150 < metres < 260
    # a Gijón bus stop checked against OpenStreetMap
    assert abs(la2 - 43.5393) < 0.0003 and abs(lo2 - (-5.7069)) < 0.0003
