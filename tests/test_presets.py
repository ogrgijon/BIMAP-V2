"""Tests for the preset palette: drag payloads, placing, packs, commands, UI."""

from __future__ import annotations

import pytest
from PyQt6.QtCore import QMimeData, QPointF, Qt
from PyQt6.QtGui import QDropEvent

from bimap.engine import presets as pr
from bimap.engine.commands import SetProjectListsCommand
from bimap.engine.project_templates import TemplateOptions, build_project
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project
from bimap.models.style import StylePreset
from bimap.models.symbol_palette import PaletteSymbol


def _shutdown(widget) -> None:
    """Close a widget and let pending tile downloads finish before the next test."""
    from PyQt6.QtCore import QThreadPool
    if hasattr(widget, "_confirm_discard"):      # never show the "unsaved changes" modal
        widget._confirm_discard = lambda: True
    widget.close()
    QThreadPool.globalInstance().waitForDone(5000)
    widget.deleteLater()


def _proj(tid="electric") -> Project:
    return build_project(tid, TemplateOptions(language="en"))


# ── Pure logic ────────────────────────────────────────────────────────────────

def test_payload_roundtrip_and_rejects_garbage():
    assert pr.decode_preset(pr.encode_preset("marker", "abc")) == ("marker", "abc")
    assert pr.decode_preset(pr.encode_preset("style", "HV line")) == ("style", "HV line")
    for bad in ("", "nope", '{"kind":"x","key":"y"}', '{"kind":"marker"}', "[]"):
        assert pr.decode_preset(bad) is None


def test_keypoint_from_preset_copies_look_and_defaults():
    preset = PaletteSymbol(icon="sym:wa_hydrant", label="Hydrant", color="#C62828",
                           icon_size=20, layer="Hydrants", group="Fire",
                           form_design_id="f1", metadata={"Pressure": "4 bar"})
    kp = pr.keypoint_from_preset(preset, 40.1, -3.2)
    assert (kp.lat, kp.lon) == (40.1, -3.2)
    assert kp.icon == "sym:wa_hydrant" and kp.icon_color == "#C62828" and kp.icon_size == 20
    assert kp.layer == "Hydrants" and kp.group == "Fire" and kp.form_design_id == "f1"
    assert kp.info_card.title == "Hydrant" and kp.metadata["Pressure"] == "4 bar"
    kp.metadata["Pressure"] = "x"
    assert preset.metadata["Pressure"] == "4 bar"          # not shared


def test_preset_from_keypoint_skips_auto_metadata():
    kp = Keypoint(icon="sym:el_pole", icon_color="#123456", layer="MV")
    kp.info_card.title = "Pole"
    kp.metadata.update({"lat": "1", "lon": "2", "Owner": "Acme"})
    p = pr.preset_from_keypoint(kp)
    assert p.label == "Pole" and p.metadata == {"Owner": "Acme"} and p.group == "MV"
    assert pr.preset_from_keypoint(Keypoint()).icon == "sym:ge_pin"   # legacy "pin"
    assert p.id != pr.preset_from_keypoint(kp).id


def test_merge_pack_adds_and_is_idempotent():
    proj = _proj("electric")
    lists = pr.snapshot_lists(proj)
    first = pr.merge_template_into(lists, "water", "en")
    assert first.added["symbol_palette"] > 0 and first.added["layers"] > 0
    assert first.added["form_designs"] > 0 and first.added["style_presets"] > 0
    form_ids = {str(f.id) for f in lists["form_designs"]}
    layers = {l.name for l in lists["layers"]}
    for p in lists["symbol_palette"]:
        assert not p.form_design_id or p.form_design_id in form_ids
        assert p.layer in layers
    again = pr.merge_template_into(lists, "water", "en")
    assert again.total == 0


def test_merge_reuses_existing_form_by_name():
    proj = _proj("electric")
    lists = pr.snapshot_lists(proj)
    n_forms = len(lists["form_designs"])
    pr.merge_template_into(lists, "electric", "en")      # same pack again
    assert len(lists["form_designs"]) == n_forms


def test_snapshot_is_deep_copy():
    proj = _proj()
    lists = pr.snapshot_lists(proj)
    lists["symbol_palette"][0].label = "changed"
    assert proj.symbol_palette[0].label != "changed"


def test_old_palette_entries_without_new_fields_load():
    p = PaletteSymbol.model_validate({"icon": "sym:el_pole", "label": "x"})
    assert p.id and p.icon_size == 14 and p.metadata == {}


# ── Command ───────────────────────────────────────────────────────────────────

def test_set_lists_command_undo_redo(qapp):
    proj = _proj()
    before = [p.label for p in proj.symbol_palette]
    new = [p.model_copy(deep=True) for p in proj.symbol_palette][:2]
    calls = []
    cmd = SetProjectListsCommand(proj, {"symbol_palette": new}, "x", lambda: calls.append(1))
    cmd.redo()
    assert len(proj.symbol_palette) == 2
    cmd.undo()
    assert [p.label for p in proj.symbol_palette] == before
    assert len(calls) == 2


def test_set_lists_command_rejects_unknown_attr():
    with pytest.raises(ValueError):
        SetProjectListsCommand(Project(), {"zones": []}, "x")


# ── Widgets ───────────────────────────────────────────────────────────────────

def test_drag_list_builds_payload(qapp):
    from PyQt6.QtWidgets import QListWidgetItem
    from bimap.ui.panels.palette_panel import _DragList
    lst = _DragList("marker")
    item = QListWidgetItem("Pole")
    item.setData(Qt.ItemDataRole.UserRole, "abc123")
    lst.addItem(item)
    mime = lst.mimeData([item])
    assert mime.hasFormat(pr.PRESET_MIME)
    assert pr.decode_preset(bytes(mime.data(pr.PRESET_MIME)).decode()) == ("marker", "abc123")
    assert lst.mimeData([]).formats() == []


def test_panel_lists_presets_and_filters(qapp):
    from bimap.ui.panels.palette_panel import PalettePanel
    proj = _proj()
    panel = PalettePanel()
    panel.refresh(proj)
    assert panel._markers.count() == len(proj.symbol_palette)
    assert panel._styles.count() == len(proj.style_presets)
    panel._search.setText("pole")
    assert 0 < panel._markers.count() < len(proj.symbol_palette)
    panel._search.setText("")
    panel._group.setCurrentIndex(1)
    assert 0 < panel._markers.count() < len(proj.symbol_palette)


def test_panel_delete_and_duplicate_emit_changes(qapp):
    from bimap.ui.panels.palette_panel import PalettePanel
    proj = _proj()
    panel = PalettePanel()
    panel.refresh(proj)
    got = []
    panel.change_requested.connect(lambda ch, txt: got.append((ch, txt)))
    panel._markers.setCurrentRow(0)
    victim = proj.symbol_palette[0].id
    panel._delete_marker()
    changes, _ = got[-1]
    assert len(changes["symbol_palette"]) == len(proj.symbol_palette) - 1
    assert victim not in {p.id for p in changes["symbol_palette"]}
    panel._duplicate_marker()
    dup = got[-1][0]["symbol_palette"]
    assert len(dup) == len(proj.symbol_palette) + 1
    assert len({p.id for p in dup}) == len(dup)
    assert len(proj.symbol_palette) == len(build_project("electric", TemplateOptions(language="en")).symbol_palette)


def test_panel_from_selection_needs_a_keypoint(qapp):
    from bimap.ui.panels.palette_panel import PalettePanel
    panel = PalettePanel()
    panel.refresh(_proj())
    assert not panel._btn_from_sel.isEnabled()
    panel.set_selected_keypoint(Keypoint())
    assert panel._btn_from_sel.isEnabled()


def test_marker_dialog_roundtrip(qapp):
    from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog
    proj = _proj()
    src = proj.symbol_palette[0]
    src.metadata = {"Owner": "Acme"}
    dlg = MarkerPresetDialog(proj, src)
    out = dlg.preset()
    assert out.id == src.id and out.label == src.label and out.icon == src.icon
    assert out.metadata == {"Owner": "Acme"} and out.layer == src.layer
    assert out.form_design_id == src.form_design_id
    dlg._label.setText("Renamed")
    dlg._size.setValue(22)
    dlg._add_attr_row("Voltage", "20 kV")
    out = dlg.preset()
    assert out.label == "Renamed" and out.icon_size == 22
    assert out.metadata == {"Owner": "Acme", "Voltage": "20 kV"}


def test_new_marker_dialog_defaults_to_first_layer(qapp):
    from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog
    proj = _proj()
    out = MarkerPresetDialog(proj).preset()
    assert out.layer == proj.layers[0].name and out.group == proj.layers[0].name


def test_style_dialog_roundtrip(qapp):
    from bimap.ui.dialogs.preset_dialogs import StylePresetDialog
    style = _proj().style_presets[0]
    out = StylePresetDialog(style, {style.name}).preset()
    assert out.name == style.name
    assert out.zone_style == style.zone_style
    dlg = StylePresetDialog(None, {"A"})
    dlg._name.setText("New line")
    dlg._width.setValue(7)
    made = dlg.preset()
    assert made.zone_style.border_width == 7 and made.zone_style.fill_alpha == 0


def test_pack_dialog_lists_every_template(qapp):
    from bimap.engine.project_templates import TEMPLATES
    from bimap.ui.dialogs.preset_dialogs import PresetPackDialog
    dlg = PresetPackDialog(Project())
    assert dlg._list.count() == len(TEMPLATES)
    assert dlg.selected_ids() == []
    dlg._list.item(2).setCheckState(Qt.CheckState.Checked)
    assert dlg.selected_ids() == [TEMPLATES[2].id]


def test_canvas_drop_emits_preset(qapp):
    from bimap.ui.map_canvas import TileWidget
    canvas = TileWidget()
    canvas.resize(400, 300)
    try:
        _check_canvas_drop(canvas)
    finally:
        _shutdown(canvas)


def _check_canvas_drop(canvas):
    got = []
    canvas.preset_dropped.connect(lambda *a: got.append(a))
    mime = QMimeData()
    mime.setData(pr.PRESET_MIME, pr.encode_preset("marker", "abc").encode())
    ev = QDropEvent(QPointF(200, 150), Qt.DropAction.CopyAction, mime,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    canvas.dropEvent(ev)
    assert len(got) == 1 and got[0][:2] == ("marker", "abc")
    assert abs(got[0][2] - canvas.center_lat) < 0.05           # centre of the widget
    # foreign drops are ignored
    other = QMimeData()
    other.setText("hello")
    canvas.dropEvent(QDropEvent(QPointF(1, 1), Qt.DropAction.CopyAction, other,
                                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    assert len(got) == 1


# ── Main window integration ───────────────────────────────────────────────────

@pytest.fixture
def window(qapp):
    from bimap.ui.main_window import MainWindow
    w = MainWindow()
    w._set_project(_proj())
    yield w
    _shutdown(w)


def test_drop_marker_places_configured_keypoint_and_undoes(window):
    preset = window._project.symbol_palette[0]
    n = len(window._project.keypoints)
    window._on_preset_dropped("marker", preset.id, 43.5, -5.6, 10, 10)
    assert len(window._project.keypoints) == n + 1
    kp = window._project.keypoints[-1]
    assert kp.icon == preset.icon and kp.layer == preset.layer
    assert kp.form_design_id == preset.form_design_id
    window._undo_stack.undo()
    assert len(window._project.keypoints) == n


def test_unknown_marker_drop_is_ignored(window):
    window._on_preset_dropped("marker", "does-not-exist", 0, 0, 0, 0)
    assert window._project.keypoints == []


def test_palette_change_is_undoable(window):
    before = len(window._project.symbol_palette)
    window._on_palette_change({"symbol_palette": window._project.symbol_palette[:3]}, "x")
    assert len(window._project.symbol_palette) == 3
    window._undo_stack.undo()
    assert len(window._project.symbol_palette) == before
    assert window._palette_panel._markers.count() == before


def test_arm_place_several_then_disarm(window):
    from bimap.ui.map_canvas import ToolMode
    preset = window._project.symbol_palette[1]
    window._on_marker_activated(preset.id)
    assert window._canvas.sticky_keypoint_tool and window._armed_preset is preset
    # two placements through the normal draw path keep the tool armed
    for lat in (43.5, 43.6):
        kp = Keypoint(lat=lat, lon=-5.6)
        kp.info_card.title = "New Point"
        window._canvas._on_draw_finished("keypoint", kp)
    placed = window._project.keypoints[-2:]
    assert all(k.icon == preset.icon and k.info_card.title == preset.label for k in placed)
    assert window._canvas._interaction.tool == ToolMode.DRAW_KEYPOINT
    # leaving the tool disarms
    window._canvas.set_tool(ToolMode.SELECT)
    assert window._armed_preset is None and not window._canvas.sticky_keypoint_tool


def test_style_drop_applies_to_zone_under_cursor(window, monkeypatch):
    from bimap.models.zone import LatLon, Zone
    zone = Zone(name="Z", coordinates=[LatLon(lat=43.5, lon=-5.7), LatLon(lat=43.6, lon=-5.6),
                                       LatLon(lat=43.5, lon=-5.6)])
    window._project.zones.append(zone)
    monkeypatch.setattr(window._canvas, "_hit_test", lambda x, y: ("zone", str(zone.id)))
    style = window._project.style_presets[0]
    window._on_preset_dropped("style", style.name, 0, 0, 5, 5)
    assert window._project.zones[0].style.border_color == style.zone_style.border_color
    # dropping on empty map does nothing
    monkeypatch.setattr(window._canvas, "_hit_test", lambda x, y: ("", ""))
    window._on_preset_dropped("style", window._project.style_presets[1].name, 0, 0, 5, 5)
    assert window._project.zones[0].style.border_color == style.zone_style.border_color


# ── Form and viewer: one behaviour for marker types and placed markers ────────

def test_marker_type_passes_form_and_viewer_to_placed_markers():
    from bimap.models.form_design import FormDesign, FormField

    form = FormDesign(name="F", fields=[FormField(label="Owner", default_value="Acme")])
    preset = PaletteSymbol(label="Pole", form_design_id=str(form.id),
                           extension_html="<p>x</p>", extension_name="Card")
    kp = pr.keypoint_from_preset(preset, 1.0, 2.0)
    assert (kp.extension_html, kp.extension_name) == ("<p>x</p>", "Card")
    pr.apply_form_defaults(kp, [form])
    assert kp.metadata["Owner"] == "Acme"
    assert pr.preset_from_keypoint(kp).extension_html == "<p>x</p>"


def test_marker_dialog_offers_form_and_viewer(qapp):
    from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog

    proj = _proj()
    dlg = MarkerPresetDialog(proj, PaletteSymbol(label="x"))
    box = dlg.behaviour
    box.form_combo.setCurrentIndex(1)
    box.viewer_combo.setCurrentIndex(1)      # ready-made looks exist in any project
    out = dlg.preset()
    assert out.form_design_id and out.extension_html and out.extension_name


def test_inspector_sets_form_and_viewer_of_a_placed_marker(qapp):
    from bimap.ui.dialogs.behaviour_section import BehaviourSection
    from bimap.ui.main_window import MainWindow

    from bimap.models.form_design import FormDesign, FormField

    w = MainWindow()
    w._project.form_designs.append(FormDesign(name="F", fields=[FormField(label="Owner")]))
    w._on_draw_finished("keypoint", Keypoint(lat=1, lon=1))
    section = w._props_panel.findChildren(BehaviourSection)[-1]
    section.viewer_combo.setCurrentIndex(1)
    assert w._project.keypoints[0].extension_html
    qapp.processEvents()                      # the panel re-renders afterwards
    section = w._props_panel.findChildren(BehaviourSection)[-1]
    section.form_combo.setCurrentIndex(1)
    kp = w._project.keypoints[0]
    assert kp.form_design_id and "Owner" in kp.metadata
    _shutdown(w)


def test_configuring_a_library_marker_saves_it(qapp, monkeypatch):
    from PyQt6.QtWidgets import QDialog

    from bimap.ui import main_window as mw

    w = mw.MainWindow()

    def accept(dialog):
        dialog.behaviour.viewer_combo.setCurrentIndex(1)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(mw.MarkerPresetDialog, "exec", accept)
    pid = w._configure_marker("pack", "water", "sym:wa_hydrant")
    assert w._find_marker_preset(pid).extension_html
    _shutdown(w)
