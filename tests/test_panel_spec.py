from __future__ import annotations

import hashlib
from types import SimpleNamespace

import pytest

from bimap.engine import panel_spec as ps


def test_new_panel_roundtrip_and_unknown_look():
    spec = ps.parse_panel(ps.new_panel("gauge"))
    assert spec is not None and spec.look == "gauge"
    assert ps.parse_panel(ps.new_panel("nope")).look == "card"


def test_empty_and_garbage_are_not_panels():
    assert ps.parse_panel("") is None
    assert ps.parse_panel("{not json") is None
    assert ps.parse_panel('{"look": "bars"}') is None        # missing marker
    assert not ps.is_unsupported("")


def test_legacy_custom_html_is_never_run_only_flagged():
    html = "<html><script>alert(1)</script></html>"
    assert ps.parse_panel(html) is None
    assert ps.is_unsupported(html)
    assert ps.look_of(html) == ""


def test_legacy_builtin_html_maps_to_native_look(monkeypatch):
    html = "<html>a built-in viewer</html>"
    key = hashlib.sha256(html.encode()).hexdigest()[:16]
    monkeypatch.setitem(ps._LEGACY_HTML, key, "table")
    assert ps.look_of(html) == "table"
    assert ps.canonical(html) == ps.canonical(ps.new_panel("table"))


def test_numeric_series_filters_and_keys():
    payload = {"attributes": {"a": "3", "b": "x", "c": "4,5", "d": True}}
    assert ps.numeric_series(payload) == [("a", 3.0), ("c", 4.5)]
    assert ps.numeric_series(payload, ["c", "zz"]) == [("c", 4.5)]
    assert ps.table_rows(payload, ["b"]) == [("b", "x")]


def test_payload_hides_metadata_but_keeps_attributes():
    from bimap.models.keypoint import Keypoint
    from bimap.models.zone import Zone, ZoneType

    zone = Zone(zone_type=ZoneType.RECTANGLE, width_m=12.5, height_m=8.0,
                metadata={"width_m": "12.5"}, metadata_hidden=["width_m"])
    payload = ps.build_data_payload(zone, "zone")
    assert payload["attributes"]["width_m"] == 12.5
    assert payload["metadata"] == {}

    keypoint = Keypoint()
    keypoint.info_card.title = "HQ"
    payload = ps.build_data_payload(keypoint, "keypoint")
    assert payload["name"] == "HQ" and payload["info_card"]["title"] == "HQ"


@pytest.mark.parametrize("look", ps.LOOK_NAMES)
def test_every_look_paints(qapp, look):
    from bimap.ui.dialogs.extension_viewer_dialog import PanelView

    payload = {"type": "zone", "name": "Z", "attributes": {"a": 3, "b": 5, "c": 8, "d": 2}}
    view = PanelView(payload, ps.PanelSpec(look=look))
    view.resize(500, 400)
    assert not view.grab().isNull()
    view.set_data({"type": "zone", "name": "Z", "attributes": {}}, ps.PanelSpec(look=look))
    assert not view.grab().isNull()


def test_viewer_dialog_flags_legacy_html(qapp):
    from bimap.ui.dialogs.extension_viewer_dialog import ExtensionViewerDialog

    element = SimpleNamespace(name="E", id="1", extension_html="<script>1</script>",
                              metadata={}, metadata_hidden=[])
    dialog = ExtensionViewerDialog(element, "zone")
    assert dialog._view is None
    element.extension_html = ps.new_panel("bars")
    assert ExtensionViewerDialog(element, "zone")._view is not None
