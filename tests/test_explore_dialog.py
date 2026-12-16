"""Explore gallery, “Advanced” external-data dialog and catalogue viewports (offline)."""
from __future__ import annotations

import pytest

from bimap.data.open_data_catalog import build_catalog, target_view


def _entry(entry_id: str):
    return next(e for e in build_catalog().sources if e.id == entry_id)


@pytest.fixture
def window(qapp, monkeypatch):
    """A MainWindow that never talks to the map servers and leaves nothing running."""
    from bimap.ui.main_window import MainWindow
    from bimap.ui.map_canvas.image_overlay import ImageOverlay
    monkeypatch.setattr(ImageOverlay, "refresh", lambda *_a: None)
    w = MainWindow()
    monkeypatch.setattr(w._refresh_manager, "refresh_now", lambda _sid: None)
    yield w
    w._canvas._image_timer.stop()
    w.shutdown()


def test_every_catalog_entry_has_a_view_and_a_theme():
    from bimap.ui.dialogs.explore_dialog import theme_of
    for e in build_catalog().sources:
        assert target_view(e.id, 0.0, -150.0, 1) != (0.0, -150.0, 1), e.id
        assert (theme_of(e.id) == "world") == e.id.startswith("ne-"), e.id


def test_target_view_stays_near_when_inside_the_covered_area():
    assert target_view("es-cat-map", 41.0, -4.0, 6) == (41.0, -4.0, 17)      # only zooms in
    assert target_view("es-cat-map", 48.8, 2.3, 18) == (40.4168, -3.7038, 18)  # outside Spain
    assert target_view("usgs-quakes-day", 40.0, -3.0, 18) == (40.0, -3.0, 4)   # zooms out
    assert target_view("unknown", 1.0, 2.0, 3) == (1.0, 2.0, 3)


def test_explore_filters_and_picks(qapp):
    from bimap.ui.dialogs.explore_dialog import ExploreDialog
    dlg = ExploreDialog(added={"es-cat-map"})
    assert len(dlg.visible_entry_ids()) == len(build_catalog().sources)
    dlg.theme_buttons["quakes"].click()
    assert dlg.visible_entry_ids() and all(i.startswith("usgs-") for i in dlg.visible_entry_ids())
    dlg.search.setText("zzzz-nothing")
    assert dlg.visible_entry_ids() == []
    dlg.search.clear()
    card = next(c for c in dlg.cards if c.entry.id == "usgs-quakes-day")
    card.button.click()
    assert dlg.selected_entry.id == "usgs-quakes-day" and not dlg.customise_requested


def test_external_data_menu_is_short_and_advanced_keeps_every_action(window):
    from bimap.ui.dialogs.advanced_sources_dialog import AdvancedSourcesDialog
    w = window
    menu = next(a.menu() for a in w.menuBar().actions() if a.text() == "External Data")
    assert [a.text() for a in menu.actions() if not a.isSeparator()] == [
        "Explore open data…", "Refresh All Sources", "Add sensors…", "Advanced…"]

    dlg = AdvancedSourcesDialog(w._advanced_source_actions(), parent=w)
    assert set(dlg.buttons) == {
        "Add Data Source…", "Browse OGC Catalog…", "Open Data Catalog…", "Add Live Feed…",
        "Manage Live Feeds…", "Import Source Pack…", "Export Source Pack…"}
    dlg.buttons["Add Data Source…"].click()
    assert dlg.selected == w._cmd_add_data_source


def test_adding_a_catalog_layer_twice_keeps_one_source(window, monkeypatch):
    from bimap.ui.map_canvas.interaction import ToolMode
    w = window
    tools: list = []
    monkeypatch.setattr(w._canvas, "set_tool", tools.append)
    w._add_catalog_entry(_entry("es-cat-map"))
    w._add_catalog_entry(_entry("es-cat-map"))
    assert len(w._project.data_sources) == 1 and len(w._project.data_layers) == 1
    assert w._canvas.zoom >= 17
    assert tools == [ToolMode.IDENTIFY, ToolMode.IDENTIFY]
    assert w._added_catalog_ids() == {"es-cat-map"}


def test_photo_layers_go_underneath_and_areas_are_see_through(window, monkeypatch):
    w = window
    monkeypatch.setattr(w._canvas, "set_tool", lambda _mode: None)
    w._add_catalog_entry(_entry("es-nat-q100"))
    w._add_catalog_entry(_entry("es-img-pnoa"))
    assert [(dl.name, dl.opacity) for dl in w._project.data_layers] == [
        (_entry("es-img-pnoa").name, 1.0), (_entry("es-nat-q100").name, 0.6)]


def test_asturias_click_uses_geojson_scaled_window_and_drops_server_noise(monkeypatch):
    from bimap.engine import wms_image as wi
    conn = dict(_entry("es-ast-miradores").build_data_source().connection)
    conn["identify_half"] = "400"
    seen: dict = {}

    class _Resp:
        text = ('{"features":[{"properties":{"OBJECTID":"1","Shape":"Point",'
                '"NOMBRE":"Mirador","FICHA":"Null"}}]}')

        def raise_for_status(self): ...

    def fake_get(url, params=None, **_kw):
        seen.update(params)
        return _Resp()

    monkeypatch.setattr(wi.requests, "get", fake_get)
    assert wi.identify(conn, 43.36, -5.85) == [("NOMBRE", "Mirador")]
    assert seen["INFO_FORMAT"] == "application/geo+json"
    assert (seen["WIDTH"], seen["I"]) == (21, 10)
