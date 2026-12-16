"""Missions engine and right-hand game hub."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDockWidget

from bimap.engine.commands import AddKeypointCommand
from bimap.engine.missions import MISSIONS, evaluate
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project


def test_empty_project_starts_at_level_one() -> None:
    progress = evaluate(Project())
    assert (progress.level, progress.xp) == (1, 0)
    assert progress.next_mission is MISSIONS[0]


def test_progress_follows_project_content() -> None:
    project = Project()
    project.keypoints.append(Keypoint(lat=0, lon=0, keynote_number=1))
    assert evaluate(project).done == {"keypoint", "keynote"}
    assert evaluate(project).level == 2


def test_only_layers_dock_on_the_left(qapp) -> None:
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    left = [d for d in w.findChildren(QDockWidget)
            if w.dockWidgetArea(d) == Qt.DockWidgetArea.LeftDockWidgetArea]
    assert [d.widget() for d in left] == [w._layers_panel]
    assert w._hub.isAncestorOf(w._palette_panel)


def test_hub_tracks_commands_and_selection(qapp) -> None:
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    kp = Keypoint(lat=1, lon=1)
    w._undo_stack.push(AddKeypointCommand(w._project, kp, w._notify_canvas))
    assert "keypoint" in w._mission_state[1]
    assert w._hub._sections["points"].button.text().endswith("·1")
    w._on_element_selected("keypoint", str(kp.id))
    assert w._hub.current_section() == "inspector"
    w._undo_stack.undo()
    assert "keypoint" not in w._mission_state[1]


def test_data_panel_add_opens_the_explorer(qapp, monkeypatch) -> None:
    from bimap.ui.main_window import MainWindow

    opened: list[str] = []
    monkeypatch.setattr(MainWindow, "_cmd_explore_open_data", lambda self: opened.append("explore"))
    monkeypatch.setattr(MainWindow, "_cmd_add_data_source", lambda self: opened.append("own"))
    w = MainWindow()
    w._data_panel.add_requested.emit()
    w._data_panel.add_own_requested.emit()
    assert opened == ["explore", "own"]


def test_renumber_keynotes_closes_gaps_and_duplicates(qapp) -> None:
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    a, b, c, d = (Keypoint(lat=i, lon=i) for i in range(4))
    a.keynote_number, b.keynote_number, c.keynote_number = 5, 5, 2
    w._project.keypoints.extend([a, b, c, d])
    w._renumber_keynotes()
    nums = {str(k.id): k.keynote_number for k in w._project.keypoints}
    assert nums[str(c.id)] == 1 and nums[str(a.id)] == 2 and nums[str(b.id)] == 3
    assert nums[str(d.id)] is None
    w._undo_stack.undo()
    assert w._project.keypoints[0].keynote_number == 5


def test_markers_panel_selection_sync_and_filter(qapp) -> None:
    from bimap.models.project import Project
    from bimap.ui.panels.keynotes_panel import KeynotesPanel

    project = Project(name="p")
    kp = Keypoint(lat=1, lon=1)
    kp.info_card.title = "Well"
    other = Keypoint(lat=2, lon=2)
    other.info_card.title = "Tower"
    project.keypoints.extend([kp, other])
    panel = KeynotesPanel()
    panel.refresh(project)
    picked: list[str] = []
    panel.keynote_selected.connect(picked.append)
    panel.select_keypoint(str(other.id))      # from the map: no signal
    assert picked == [] and panel._current_id() == str(other.id)
    panel._list.setCurrentRow(0)              # user navigation: signal
    assert picked == [panel._current_id()]
    panel._search.setText("well")
    assert panel._list.count() == 1


def test_marker_hit_test_covers_icon_body(qapp) -> None:
    from PyQt6.QtCore import QPointF

    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    kp = Keypoint(lat=w._canvas.center_lat if hasattr(w._canvas, "center_lat") else 0.0,
                  lon=0.0, icon_size=14)
    w._project.keypoints.append(kp)
    anchor = w._canvas.lat_lon_to_px(kp.lat, kp.lon)
    handler = w._canvas._interaction
    # Top of the icon body (≈ 2*size above the tip) must hit; far away must not.
    assert handler._keypoint_at(QPointF(anchor.x(), anchor.y() - 24), w._canvas) is kp
    assert handler._keypoint_at(QPointF(anchor.x(), anchor.y() - 60), w._canvas) is None


def test_keynote_and_layer_edits_can_be_undone(qapp) -> None:
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    kp = Keypoint(lat=1, lon=1, layer="Extra")
    w._project.keypoints.append(kp)
    w._assign_keynote(str(kp.id))
    assert w._project.keypoints[0].keynote_number == 1
    assert not w._undo_stack.isClean()
    w._undo_stack.undo()
    assert w._project.keypoints[0].keynote_number is None
    w._on_layer_remove_requested("Extra")
    assert w._project.keypoints[0].layer == "Default"
    w._undo_stack.undo()
    assert w._project.keypoints[0].layer == "Extra"


def test_data_source_layer_follows_add_and_remove() -> None:
    from unittest.mock import MagicMock

    from bimap.engine.commands import AddDataSourceCommand, RemoveDataSourceCommand
    from bimap.models.data_source import DataSource, SourceType

    project = Project()
    source = DataSource(name="Pts", source_type=SourceType.CSV)
    add = AddDataSourceCommand(project, source, MagicMock(), None)
    add.redo()
    assert [layer.name for layer in project.data_layers] == ["Pts"]
    remove = RemoveDataSourceCommand(project, str(source.id), MagicMock())
    remove.redo()
    assert not project.data_layers
    remove.undo()
    assert len(project.data_layers) == 1
    add.undo()
    assert not project.data_layers and not project.data_sources


def test_visibility_and_opacity_can_be_undone(qapp) -> None:
    from bimap.models.data_layer import DataLayer
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    kp = Keypoint(lat=1, lon=1)
    layer = DataLayer(name="Pts", source_id="s")
    w._project.keypoints.append(kp)
    w._project.data_layers.append(layer)
    w._refresh_all()

    w._on_layer_visibility_changed("Default", False)
    assert not w._project.is_shown(w._project.keypoints[0])
    w._undo_stack.undo()
    assert w._project.is_shown(w._project.keypoints[0])

    start = w._undo_stack.index()
    for opacity in (0.8, 0.6, 0.4):  # one slider drag
        w._on_data_layer_opacity_changed(layer.id, opacity)
    assert w._undo_stack.index() == start + 1
    w._undo_stack.undo()
    assert w._project.data_layers[0].opacity == 1.0


def test_guide_and_xp_only_in_learning_mode(qapp) -> None:
    from bimap.config import load_user_settings
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    w._act_learning.setChecked(False)
    assert not w._hub.learning()
    w._act_learning.setChecked(True)
    assert w._hub.learning() and load_user_settings().learning_mode
    w._hub.learning_closed.emit()
    assert not w._act_learning.isChecked() and not w._hub.learning()
    assert not load_user_settings().learning_mode


def test_extensions_window_applies_to_selection_and_undoes(qapp, monkeypatch) -> None:
    from bimap.models.form_design import FieldType
    from bimap.models.keypoint import Keypoint
    from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    w._project.keypoints.append(Keypoint())
    eid = str(w._project.keypoints[0].id)
    w._selected = ("keypoint", eid)
    w._project.form_designs.clear()

    def fill(dialog) -> int:
        if dialog.forms_page:
            dialog.forms_page.add_form(None)
            dialog.forms_page.add_field(FieldType.TEXT)
            dialog.forms_page.toggle_assign()
        else:
            dialog.extensions_page.add_extension()
            dialog.extensions_page.toggle_assign()
        return 1

    monkeypatch.setattr(ExtensionsDialog, "exec", fill)
    w._cmd_extensions("forms")
    w._cmd_extensions("extensions")

    element = w._find_element("keypoint", eid)
    assert element.form_design_id == str(w._project.form_designs[0].id)
    assert element.extension_html == w._project.extension_library[0].html
    assert "New Field" in element.metadata or "Nuevo Campo" in element.metadata

    w._undo_stack.undo()
    w._undo_stack.undo()
    element = w._find_element("keypoint", eid)
    assert not element.form_design_id and not element.extension_html and not element.metadata
    assert not w._project.form_designs and not w._project.extension_library


def test_viewers_menu_replaces_data_menu(qapp) -> None:
    from bimap.i18n import t
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    menus = {a.text(): a.menu() for a in w.menuBar().actions()}
    assert t("Data") not in menus
    assert [a.text() for a in menus[t("Viewers")].actions()] == [
        t("Viewer Manager") + "…", t("Forms") + "…"]


def test_types_and_placed_points_share_one_section(qapp) -> None:
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    assert "inventory" not in w._hub._sections
    assert w._palette_panel.isAncestorOf(w._keynotes_panel)
    w._show_key_points(catalog=False)
    assert w._hub.current_section() == "points"
    assert w._palette_panel._tabs.currentWidget() is w._keynotes_panel
    assert w._palette_panel._search.isHidden()
    w._show_key_points(catalog=True)
    assert w._palette_panel._tabs.currentWidget() is w._palette_panel._catalog
    assert not w._palette_panel._search.isHidden()


def test_key_point_tool_asks_for_the_type_first(qapp, monkeypatch) -> None:
    from PyQt6.QtWidgets import QDialog

    from bimap.ui import main_window as mw
    from bimap.ui.map_canvas.interaction import ToolMode

    w = mw.MainWindow()
    answers: list[tuple | None] = []

    class FakePicker:
        DialogCode = QDialog.DialogCode

        def __init__(self, *_args) -> None:
            self.answer = answers.pop(0)

        def exec(self):
            return QDialog.DialogCode.Accepted if self.answer else QDialog.DialogCode.Rejected

        def choice(self):
            return self.answer

    monkeypatch.setattr(mw, "TypePickerDialog", FakePicker)

    answers.append(None)                              # cancelled: tool unchanged
    w._on_tool_selected(ToolMode.DRAW_KEYPOINT.value)
    assert w._canvas._interaction.tool != ToolMode.DRAW_KEYPOINT

    answers.append(("pack", "water", "sym:wa_hydrant"))   # imports just that type
    w._on_tool_selected(ToolMode.DRAW_KEYPOINT.value)
    assert [p.icon for p in w._project.symbol_palette] == ["sym:wa_hydrant"]
    assert w._armed_preset.icon == "sym:wa_hydrant"
    assert w._canvas._interaction.tool == ToolMode.DRAW_KEYPOINT
    w._undo_stack.undo()
    assert w._project.symbol_palette == []


def test_type_picker_lists_pack_types(qapp) -> None:
    from bimap.models.project import Project
    from bimap.ui.dialogs.type_picker_dialog import TypePickerDialog

    d = TypePickerDialog(Project())
    assert d._types.count() > 0
    d._accept_selected()
    assert d.choice()[0] == "pack"


def test_move_label_by_dragging(qapp) -> None:
    from PyQt6.QtCore import QEvent, QPointF, Qt
    from PyQt6.QtGui import QMouseEvent

    from bimap.models.zone import LatLon, Zone, ZoneType
    from bimap.ui.main_window import MainWindow
    from bimap.ui.map_canvas.interaction import ToolMode

    w = MainWindow()
    zone = Zone(zone_type=ZoneType.POLYGON, coordinates=[
        LatLon(lat=0, lon=0), LatLon(lat=1, lon=0), LatLon(lat=1, lon=1)])
    zone.label.text = "A"
    w._project.zones.append(zone)
    w._on_context_action("move_label", "zone", str(zone.id))
    assert w._canvas._interaction.tool == ToolMode.MOVE_LABEL
    assert w._props_panel._tabs.currentWidget() is w._props_panel._label_tab

    def send(kind, x, y):
        event = QMouseEvent(kind, QPointF(x, y), QPointF(x, y), Qt.MouseButton.LeftButton,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        {QEvent.Type.MouseButtonPress: w._canvas.mousePressEvent,
         QEvent.Type.MouseMove: w._canvas.mouseMoveEvent,
         QEvent.Type.MouseButtonRelease: w._canvas.mouseReleaseEvent}[kind](event)

    send(QEvent.Type.MouseButtonPress, 100, 100)
    send(QEvent.Type.MouseMove, 130, 90)
    assert [e.value() for e in w._props_panel._offset_edits] == [30.0, -10.0]
    send(QEvent.Type.MouseButtonRelease, 140, 80)
    label = w._project.zones[0].label
    assert (label.offset_x, label.offset_y) == (40.0, -20.0)
    w._undo_stack.undo()
    label = w._project.zones[0].label
    assert (label.offset_x, label.offset_y) == (0.0, 0.0)


def test_clicking_the_active_section_folds_the_hub(qapp) -> None:
    from bimap.ui.main_window import MainWindow
    from bimap.ui.panels.game_hub import RAIL_WIDTH

    w = MainWindow()
    button = w._hub._sections["points"].button
    button.click()
    assert w._hub.collapsed() and w._hub_dock.maximumWidth() == RAIL_WIDTH
    kp = Keypoint(lat=1, lon=1)
    w._undo_stack.push(AddKeypointCommand(w._project, kp, w._notify_canvas))
    w._on_element_selected("keypoint", str(kp.id))
    assert w._hub.collapsed() and w._hub.current_section() == "inspector"
    assert not any(s.button.isChecked() for s in w._hub._sections.values())
    button.click()
    assert not w._hub.collapsed() and w._hub.current_section() == "points"
    assert w._hub_dock.minimumWidth() == 360
    assert [k for k, s in w._hub._sections.items() if s.button.isChecked()] == ["points"]


def test_inspector_edits_reach_the_project(qapp) -> None:
    from PyQt6.QtWidgets import QComboBox, QLabel, QLineEdit, QPushButton

    from bimap.models.zone import Zone
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    zone = Zone(name="Old")
    zone.label.text = "Old"
    w._project.zones.append(zone)
    w._on_element_selected("zone", str(zone.id))
    panel = w._props_panel

    def stored():
        return w._project.zones[0]

    def button(text):
        return next(b for b in panel.findChildren(QPushButton) if text in b.text())

    # The label follows the name while both are equal, and the header updates.
    name = next(e for e in panel._content.findChildren(QLineEdit) if e.text() == "Old")
    name.setText("New")
    name.editingFinished.emit()
    assert (stored().name, stored().label.text) == ("New", "New")
    assert panel._title.text() == "New"

    panel._visible_button.click()
    assert not stored().visible

    combo = next(c for c in panel._meta_tab.findChildren(QComboBox) if c.isEditable())
    combo.setEditText("Owner")
    button("Add attribute").click()
    qapp.processEvents()
    assert stored().metadata["Owner"] == ""
    assert any(lbl.text() == "Owner" for lbl in panel._meta_tab.findChildren(QLabel))
    w.shutdown()


def test_inspector_shows_data_features(qapp) -> None:
    from bimap.ui.panels.properties_panel import PropertiesPanel

    panel = PropertiesPanel()
    panel.show_element({"_source_name": "Parcels", "_geom_type": "Point", "ref": "1"},
                       "data_feature")
    assert panel._title.text() == "Parcels"
    assert panel._actions.isHidden()


def test_missions_cover_forms_viewers_and_layout() -> None:
    from bimap.models.form_design import FormDesign
    from bimap.models.pdf_layout import PDFLayout

    project = Project()
    assert not {"form", "viewer", "layout"} & evaluate(project).done
    project.form_designs.append(FormDesign(name="f"))
    project.pdf_layout = PDFLayout(tb_drawn_by="me")
    assert {"form", "layout"} <= evaluate(project).done
