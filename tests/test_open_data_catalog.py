"""Open-data catalogue + WFS GML axis/polygon handling (offline)."""
from __future__ import annotations

import json

from bimap.data import build_connector
from bimap.data.open_data_catalog import build_catalog
from bimap.data.wfs_source import WfsSource, _is_latlon

GML = """<?xml version="1.0"?>
<gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
  xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:x="urn:x">
 <wfs:member><x:Parcel gml:id="p1">
  <x:ref>ABC123</x:ref>
  <x:geom><gml:Polygon srsName="urn:ogc:def:crs:EPSG::4326">
   <gml:exterior><gml:LinearRing><gml:posList srsDimension="2">40.0 -3.0 40.0 -3.1 40.1 -3.1 40.0 -3.0</gml:posList></gml:LinearRing></gml:exterior>
  </gml:Polygon></x:geom>
 </x:Parcel></wfs:member>
 <wfs:member><x:Addr gml:id="a1">
  <x:geom><gml:Point srsName="urn:ogc:def:crs:EPSG::4326"><gml:pos>40.4 -3.7</gml:pos></gml:Point></x:geom>
 </x:Addr></wfs:member>
</gml:FeatureCollection>"""


def test_gml_axis_swapped_and_polygon_parsed():
    rows = WfsSource._parse_gml(GML)
    assert rows[0]["_geom_type"] == "Polygon"
    ring = json.loads(rows[0]["_coordinates"])[0]
    assert ring[0] == [-3.0, 40.0]          # lon, lat after swap
    assert rows[1]["_geom_type"] == "Point"
    assert (rows[1]["_lon"], rows[1]["_lat"]) == ("-3.7", "40.4")


def test_axis_detection():
    assert _is_latlon("urn:ogc:def:crs:EPSG::4326")
    assert not _is_latlon("urn:ogc:def:crs:EPSG::25830")
    assert not _is_latlon("")


def test_catalog_entries_build_connectors():
    pack = build_catalog()
    ids = [e.id for e in pack.sources]
    assert len(ids) == len(set(ids)) and len(ids) >= 10
    assert any(i.startswith("es-cat-") for i in ids)
    for e in pack.sources:
        ds = e.build_data_source()
        assert build_connector(ds) is not None
        if e.source_type == "wfs":
            assert ds.connection["viewport_bbox"] == "true"


# ── Export: area-limited sources are downloaded for the exported frame ─────────

def _viewport_ds():
    """A lat,lon-axis area-limited WFS (the Catastro-style case)."""
    from bimap.models.data_source import DataSource, SourceType
    return DataSource(source_type=SourceType.WFS, connection={
        "url": "https://example.test/wfs", "type_name": "x:Parcel", "viewport_bbox": "true",
        "bbox_axis": "latlon", "srsname": "urn:ogc:def:crs:EPSG::4326", "max_features": "300"})


def test_export_provider_downloads_grid_cells_dedupes_and_caches(monkeypatch):
    from bimap.engine import export_data as ed
    calls: list[str] = []

    def fake_fetch(self):
        calls.append(self._bbox)
        return [{"_geom_type": "Point", "_lat": "40.4", "_lon": "-3.7"}]   # same row in every cell

    monkeypatch.setattr(ed.WfsSource, "fetch", fake_fetch)
    ds = _viewport_ds()
    prov = ed.ExportDataProvider([ds], {"other-src": [{"a": 1}]})
    bbox = (40.4150, -3.7080, 40.4190, -3.7000)             # several 0.002° cells
    rows = prov.rows_for(bbox)
    assert rows["other-src"] == [{"a": 1}]                  # non-area sources untouched
    assert len(rows[str(ds.id)]) == 1                       # duplicates across cells removed
    cells = ed._grid_cells(bbox)
    assert len(cells) > 1 and len(calls) == len(cells)
    assert all(c.endswith("urn:ogc:def:crs:EPSG::4326") for c in calls)
    for s_, w_, n_, e_ in cells:                            # cells cover the frame
        assert s_ <= bbox[2] and n_ >= bbox[0] and w_ <= bbox[3] and e_ >= bbox[1]
    prov.rows_for(bbox)                                     # same frame again → cached
    assert len(calls) == len(cells)
    prov.rows_for((40.4150, -3.7040, 40.4160, -3.7020))     # overlapping frame reuses cells
    assert len(calls) <= len(cells) + 1


def test_export_provider_skips_huge_frames_and_reports_errors(monkeypatch):
    from bimap.engine import export_data as ed
    ds = _viewport_ds()
    prov = ed.ExportDataProvider([ds], {})
    assert prov.rows_for((36.0, -9.0, 43.0, 3.0))[str(ds.id)] == []   # all of Spain
    assert prov.downloads == 0 and prov.warnings

    def boom(self):
        raise ValueError("service down")
    monkeypatch.setattr(ed.WfsSource, "fetch", boom)
    prov2 = ed.ExportDataProvider([ds], {})
    assert prov2.rows_for((40.41, -3.71, 40.42, -3.70))[str(ds.id)] == []
    assert any("service down" in w for w in prov2.warnings)       # export goes on


# ── Single-page PDF export paints every ACTIVE layer (and only those) ──────────

def _page_has_ink(monkeypatch, *, data_visible: bool, kp_visible: bool) -> bool:
    from PyQt6.QtGui import QColor, QImage, QPainter
    from bimap.engine import pdf_renderer as pr
    from bimap.models.data_layer import DataLayer
    from bimap.models.keypoint import Keypoint
    from bimap.models.project import Project

    monkeypatch.setattr(pr, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(pr, "_render_title_block", lambda *a, **k: None)
    monkeypatch.setattr(pr, "_render_info_box", lambda *a, **k: None)
    monkeypatch.setattr(pr, "_render_keynote_table", lambda *a, **k: None)
    proj = Project()
    proj.pdf_layout.tb_enabled = False
    proj.pdf_layout.show_legend = False
    proj.map_state.center_lat, proj.map_state.center_lon, proj.map_state.zoom = 40.0, -3.0, 15
    proj.keypoints.append(Keypoint(lat=40.0, lon=-3.0, icon_size=40, visible=kp_visible))
    layer = DataLayer(name="d", source_id="src", visible=data_visible, icon_size=30)
    proj.data_layers.append(layer)
    rows = {"src": [{"_geom_type": "Point", "_coordinates": "[-3.0005, 40.0005]",
                     "_lat": "40.0005", "_lon": "-3.0005"}]}
    img = QImage(600, 450, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    pr._render_page(p, proj, 600, 450, 96, {"data_layer_rows": rows})
    p.end()
    return any(img.pixelColor(x, y) != QColor("white")
               for x in range(0, 600, 2) for y in range(0, 450, 2))


def test_single_page_export_paints_active_data_layer(monkeypatch):
    assert _page_has_ink(monkeypatch, data_visible=True, kp_visible=False)


def test_single_page_export_skips_inactive_layers(monkeypatch):
    assert not _page_has_ink(monkeypatch, data_visible=False, kp_visible=False)


def test_single_page_export_paints_active_keypoints(monkeypatch):
    assert _page_has_ink(monkeypatch, data_visible=False, kp_visible=True)


# ── WMS image layers: the efficient way for parcel maps ───────────────────────

def test_catalog_has_image_layers_with_identify_and_no_catastro_wfs():
    pack = build_catalog()
    by_id = {e.id: e for e in pack.sources}
    for sid in ("es-cat-map", "es-cat-parcels", "es-sigpac-recinto"):
        ds = by_id[sid].build_data_source()
        assert ds.source_type.value == "wms" and ds.connection["mode"] == "image"
        assert ds.connection["identify"] in ("catastro", "wms_json")
    # the slow vector download of Catastro parcels must not be offered
    assert not any(e.source_type == "wfs" and "catastro" in e.params[0].value for e in pack.sources)


def test_image_source_connector_does_no_network():
    from bimap.data.wms_source import ImageSource
    ds = next(e for e in build_catalog().sources if e.id == "es-cat-map").build_data_source()
    c = build_connector(ds)
    assert isinstance(c, ImageSource)
    c.connect()
    assert c.fetch() == []


def test_getmap_params_use_crs_or_srs_by_version():
    from bimap.engine.wms_image import bbox_3857, getmap_params
    box = bbox_3857(40.0, -3.0, 40.1, -2.9)
    new = getmap_params({"layers": "L", "version": "1.3.0"}, box, 100, 50)
    old = getmap_params({"layers": "L", "version": "1.1.1"}, box, 100, 50)
    assert new["CRS"] == "EPSG:3857" and "SRS" not in new
    assert old["SRS"] == "EPSG:3857" and "CRS" not in old
    assert new["WIDTH"] == 100 and new["LAYERS"] == "L"


def test_3857_roundtrip_and_size_cap():
    from bimap.engine.wms_image import MAX_IMAGE_SIDE, fit_size, from_3857, to_3857
    lat, lon = from_3857(*to_3857(40.4168, -3.7038))
    assert abs(lat - 40.4168) < 1e-6 and abs(lon + 3.7038) < 1e-6
    w, h = fit_size(10000, 5000)
    assert max(w, h) == MAX_IMAGE_SIDE and abs(w / h - 2) < 0.01


class _Resp:
    def __init__(self, text="", content=b"", ctype="application/json"):
        self.text, self.content, self.headers, self.status_code = text, content, {"Content-Type": ctype}, 200
    def raise_for_status(self): ...


def test_identify_sigpac_json_hides_empty_values(monkeypatch):
    from bimap.engine import wms_image as wi
    body = ('{"features":[{"properties":{"provincia":"47 - VALLADOLID","poligono":11,'
            '"admisibilidad":null,"incidencias":[""],"superficie_ha":1.5}}]}')
    seen = {}
    def fake_get(url, params=None, **k):
        seen.update(params); return _Resp(text=body)
    monkeypatch.setattr(wi.requests, "get", fake_get)
    rows = wi.identify({"identify": "wms_json", "url": "https://x/wms", "layers": "A",
                        "info_layer": "B", "version": "1.3.0"}, 41.65, -4.72)
    assert dict(rows) == {"provincia": "47 - VALLADOLID", "poligono": "11", "superficie_ha": "1.5"}
    assert seen["QUERY_LAYERS"] == "B" and seen["I"] == 50


def test_identify_catastro_parses_reference_and_address(monkeypatch):
    from bimap.engine import wms_image as wi
    xml = ('<?xml version="1.0"?><c xmlns="http://www.catastro.meh.es/"><control><cuerr>0</cuerr></control>'
           '<coordenadas><coord><pc><pc1>0443510</pc1><pc2>VK4704C</pc2></pc>'
           '<ldt>CL CARRETAS 13 MADRID</ldt></coord></coordenadas></c>')
    monkeypatch.setattr(wi.requests, "get", lambda *a, **k: _Resp(content=xml.encode(), ctype="text/xml"))
    rows = dict(wi.identify({"identify": "catastro"}, 40.416, -3.703))
    assert rows["Cadastral reference"] == "0443510VK4704C"
    assert rows["Address"] == "CL CARRETAS 13 MADRID"
    assert rows["Sede Electrónica del Catastro"].startswith("https://www1.sedecatastro")


def test_export_provider_downloads_one_picture_per_image_layer(monkeypatch):
    from PyQt6.QtGui import QColor, QImage
    from bimap.engine import export_data as ed
    from bimap.models.data_layer import DataLayer
    from PyQt6.QtCore import QBuffer, QByteArray
    img = QImage(10, 10, QImage.Format.Format_ARGB32); img.fill(QColor("red"))
    buf = QByteArray(); b = QBuffer(buf); b.open(QBuffer.OpenModeFlag.WriteOnly); img.save(b, "PNG"); b.close()
    calls = []
    monkeypatch.setattr(ed, "fetch_image_bytes", lambda conn, box, w, h, timeout=0: calls.append((w, h)) or bytes(buf))
    ds = next(e for e in build_catalog().sources if e.id == "es-sigpac-recinto").build_data_source()
    on = DataLayer(name="a", source_id=str(ds.id), visible=True, opacity=0.5)
    off = DataLayer(name="b", source_id=str(ds.id), visible=False)
    prov = ed.ExportDataProvider([ds], {}, data_layers=[on, off])
    got = prov.images_for((40.0, -3.0, 40.01, -2.99), 3000, 2000)
    assert len(got) == 1 and got[0][0] == 0.5                  # hidden layer skipped
    assert calls == [(3000, 2000)]
    prov.images_for((40.0, -3.0, 40.01, -2.99), 3000, 2000)    # same frame → cached
    assert len(calls) == 1


def test_wms_dialog_roundtrip_keeps_hidden_settings(qapp):
    from bimap.ui.dialogs.data_source_dialog import DataSourceDialog
    ds = next(e for e in build_catalog().sources if e.id == "es-cat-map").build_data_source()
    d = DataSourceDialog(ds)
    d._on_accept()
    c = d.source.connection
    assert c["identify"] == "catastro" and c["mode"] == "image" and c["layers"] == "Catastro"
    assert c["version"] == "1.1.1" and c["format"] == "image/png"


def test_wfs_fetch_does_not_retry_formats_on_timeout(monkeypatch):
    import requests
    from bimap.data import wfs_source as ws
    calls = []
    def slow(*a, **k):
        calls.append(1); raise requests.Timeout("slow")
    monkeypatch.setattr(ws.requests, "get", slow)
    try:
        ws.WfsSource("https://slow.example/wfs", "x:y").fetch()
    except ValueError as exc:
        assert "in time" in str(exc)
    assert len(calls) == 1                                       # not 6 × 30 s


def test_gijon_open_data_entries_are_rest_sources():
    pack = build_catalog()
    gijon = [e for e in pack.sources if e.id.startswith("es-gijon-")]
    assert {"es-gijon-aire", "es-gijon-meteo", "es-gijon-alojamientos"} <= {e.id for e in gijon}
    for e in gijon:
        ds = e.build_data_source()
        assert ds.source_type == "rest_api"
        assert ds.connection["url"].startswith("https://opendata.gijon.es/")


def test_rest_source_draws_records_with_coordinates(monkeypatch):
    from bimap.data.api_source import ApiSource

    class _Resp:
        def raise_for_status(self): ...
        def json(self):
            return {"d": [{"n": "a", "latitud": 43.5, "longitud": -5.6},
                          {"n": "b", "latitud": "", "longitud": ""},
                          {"n": "c", "loc": "Lon: -5.7, Lat: 43.4"}]}

    monkeypatch.setattr("bimap.data.api_source.requests.get", lambda *a, **k: _Resp())
    src = ApiSource("https://x.test", "d", lat_field="latitud", lon_field="longitud", location_field="loc")
    rows = src.fetch()
    assert [r.get("_geom_type") for r in rows] == ["Point", None, "Point"]
    assert json.loads(rows[0]["_coordinates"]) == [-5.6, 43.5]
    assert (rows[2]["_lat"], rows[2]["_lon"]) == ("43.4", "-5.7")
    assert src.get_extent() == [43.4, -5.7, 43.5, -5.6]


def test_rest_source_keeps_latest_reading_per_station_with_label(monkeypatch):
    from bimap.data.api_source import ApiSource

    class _Resp:
        def raise_for_status(self): ...
        def json(self):
            rows = [
                {"st": 1, "fecha": "2026-12-16", "periodo": 2, "tmp": 6.6, "la": 43.5, "lo": -5.6},
                {"st": 1, "fecha": "2026-12-16", "periodo": 10, "tmp": "", "la": 43.5, "lo": -5.6},
                {"st": 1, "fecha": "2026-12-15", "periodo": 24, "tmp": 9, "la": 43.5, "lo": -5.6},
                {"st": 2, "fecha": "2026-12-16", "periodo": 1, "tmp": "", "la": 43.4, "lo": -5.7},
            ]
            return {"d": rows}

    monkeypatch.setattr("bimap.data.api_source.requests.get", lambda *a, **k: _Resp())
    src = ApiSource("https://x.test", "d", lat_field="la", lon_field="lo", latest_by="st",
                    latest_order="fecha,periodo", latest_require="tmp", label_template="{tmp} °C")
    rows = src.fetch()
    assert [(r["st"], r["tmp"], r["_label"]) for r in rows] == [(1, 6.6, "6.6 °C")]
    assert "_label" in src.get_columns()
    assert rows[0]["_geom_type"] == "Point"


def test_data_layer_colour_thresholds_and_label_template():
    from bimap.models.data_layer import ColorRule, DataLayer

    layer = DataLayer(icon_color="#111111", color_column="tmp", label_template="{tmp} °C · {nombre}",
                      color_rules=[ColorRule(threshold=20, color="#f00"), ColorRule(threshold=10, color="#0f0")])
    assert layer.color_for({"tmp": 5}) == "#111111"        # below every threshold
    assert layer.color_for({"tmp": "10"}) == "#0f0"
    assert layer.color_for({"tmp": 25.5}) == "#f00"
    assert layer.color_for({"tmp": ""}) == "#111111"        # no value → base colour
    assert layer.label_for({"tmp": 8, "nombre": "A"}) == "8 °C · A"
    assert layer.label_for({"nombre": "A"}) == "°C · A"      # missing field prints nothing


def test_old_data_layer_loads_and_catalog_styles_exist():
    from bimap.data.open_data_catalog import LAYER_STYLE
    from bimap.models.data_layer import DataLayer

    old = DataLayer.model_validate({"name": "x", "source_id": "1"})   # saved before styles existed
    assert old.icon == "circle" and old.color_rules == []
    assert set(LAYER_STYLE) == {"es-gijon-meteo", "es-gijon-aire"}


def test_studio_style_roundtrip_with_manual_thresholds(qapp):
    from bimap.models.data_layer import ColorRule, DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"no2": str(v), "pm10": "1", "_lat": "1", "_lon": "2"} for v in (10, 50, 120)]
    layer = DataLayer(label_template="{no2}", color_column="no2", icon="square",
                      color_rules=[ColorRule(threshold=40, color="#eab308")])
    dlg = DataStudioDialog(DataSource(name="S"), layer, rows, open_style=True)
    vals = dlg.values()
    assert vals["label_template"] == "{no2}" and vals["icon"] == "square"
    assert [(r.threshold, r.color) for r in vals["color_rules"]] == [(40.0, "#eab308")]
    dlg._add_rule()
    assert len(dlg.values()["color_rules"]) == 2
    dlg._rules_table.cellWidget(0, 0).setValue(5)
    assert dlg.values()["color_rules"][0].threshold == 5


def test_data_layer_tooltip_template_and_catalog_default():
    from bimap.data.open_data_catalog import LAYER_STYLE
    from bimap.models.data_layer import DataLayer

    row = {"estacion": "Argentina", "tmp": "18"}
    layer = DataLayer(label_template="{estacion}", tooltip_template="{estacion}\\nTemp: {tmp} °C")
    assert layer.label_for(row) == "Argentina"
    assert layer.tooltip_for(row) == "Argentina\nTemp: 18 °C"
    assert DataLayer().tooltip_for(row) == ""
    assert DataLayer().show_labels is True
    assert LAYER_STYLE["es-gijon-aire"]["label_template"] == "{estacion}"
