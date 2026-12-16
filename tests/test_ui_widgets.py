"""
Tests for UI widgets — requires QtTest / offscreen QApplication.
"""

from __future__ import annotations

import pytest
from unittest.mock import Mock


@pytest.fixture(scope="module")
def app():
    from PyQt6.QtWidgets import QApplication
    instance = QApplication.instance() or QApplication([])
    yield instance
    # Cancel all pending tile fetches and drain the thread pool gracefully.
    # This prevents QPixmap creation after QApplication is destroyed (qFatal).
    import bimap.ui.map_canvas.tile_fetcher as _tf
    from PyQt6.QtCore import QThreadPool
    _tf._cancelled = True
    for w in instance.topLevelWidgets():
        w.close()
    instance.processEvents()
    QThreadPool.globalInstance().waitForDone(-1)
    _tf._cancelled = False


class TestTileWidget:
    def test_instantiation(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        w = TileWidget()
        assert w is not None

    def test_set_project(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        from bimap.models.project import Project
        w = TileWidget()
        p = Project()
        w.set_project(p)
        assert w.center_lat == p.map_state.center_lat
        assert w.zoom == p.map_state.zoom

    def test_zoom_in_out(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        from bimap.models.project import Project
        w = TileWidget()
        w.set_project(Project())
        initial_zoom = w.zoom
        w.zoom_in()
        assert w.zoom == initial_zoom + 1
        w.zoom_out()
        assert w.zoom == initial_zoom

    def test_zoom_limits(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        from bimap.config import MIN_ZOOM, TILE_PROVIDERS, DEFAULT_TILE_PROVIDER
        from bimap.models.project import Project
        w = TileWidget()
        w.set_project(Project())
        provider_max = TILE_PROVIDERS.get(DEFAULT_TILE_PROVIDER, {}).get("max_zoom", 19)
        for _ in range(30):
            w.zoom_in()
        assert w.zoom == provider_max
        for _ in range(30):
            w.zoom_out()
        assert w.zoom == MIN_ZOOM

    def test_set_tool(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        from bimap.ui.map_canvas.interaction import ToolMode
        w = TileWidget()
        w.set_tool(ToolMode.DRAW_POLYGON)
        assert w.interaction.tool == ToolMode.DRAW_POLYGON

    def test_middle_button_pans_without_leaving_the_tool(self, app):
        from PyQt6.QtCore import QEvent, QPointF, Qt
        from PyQt6.QtGui import QMouseEvent
        from bimap.ui.map_canvas.interaction import ToolMode
        from bimap.ui.map_canvas.tile_widget import TileWidget

        widget = TileWidget()
        widget.resize(400, 300)
        widget.set_tool(ToolMode.DRAW_POLYGON)

        def send(kind, x, y, button, buttons):
            app.sendEvent(widget, QMouseEvent(
                kind, QPointF(x, y), QPointF(x, y), button, buttons,
                Qt.KeyboardModifier.NoModifier))

        left, mid = Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton
        send(QEvent.Type.MouseButtonPress, 100, 100, left, left)
        vertex_before = widget.px_to_lat_lon(100, 100)

        send(QEvent.Type.MouseButtonPress, 200, 150, mid, mid)
        assert widget.cursor().shape() == Qt.CursorShape.ClosedHandCursor
        send(QEvent.Type.MouseMove, 250, 170, Qt.MouseButton.NoButton, mid)
        send(QEvent.Type.MouseButtonRelease, 250, 170, mid, Qt.MouseButton.NoButton)

        assert widget.cursor().shape() == Qt.CursorShape.CrossCursor
        assert widget._interaction.tool == ToolMode.DRAW_POLYGON
        # The half-drawn vertex stays on the same spot of the map
        [vertex] = widget._interaction._polygon_pts
        assert (vertex.x(), vertex.y()) == (150, 120)
        assert widget.px_to_lat_lon(150, 120) == pytest.approx(vertex_before, abs=1e-6)

    def test_wheel_press_and_tilt_do_not_zoom(self, app):
        from PyQt6.QtCore import QPoint, QPointF, Qt
        from PyQt6.QtGui import QWheelEvent
        from bimap.ui.map_canvas.tile_widget import TileWidget

        widget = TileWidget()
        zoom = widget._zoom

        def wheel(dx, dy, buttons):
            app.sendEvent(widget, QWheelEvent(
                QPointF(50, 50), QPointF(50, 50), QPoint(), QPoint(dx, dy), buttons,
                Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))

        wheel(120, 0, Qt.MouseButton.NoButton)         # tilt
        wheel(0, -120, Qt.MouseButton.MiddleButton)    # nudge while pressed
        assert widget._zoom == zoom

    def test_set_tile_provider(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        w = TileWidget()
        w.set_tile_provider("esri_street")
        assert w.tile_provider == "esri_street"

    def test_invalid_provider_ignored(self, app):
        from bimap.ui.map_canvas.tile_widget import TileWidget
        w = TileWidget()
        original = w.tile_provider
        w.set_tile_provider("nonexistent_provider")
        assert w.tile_provider == original

    def test_dismissing_empty_map_context_menu_does_not_fuse_lines(self, app, monkeypatch):
        from PyQt6.QtCore import QPoint
        from PyQt6.QtGui import QContextMenuEvent
        from PyQt6.QtWidgets import QMenu
        from bimap.models.project import Project
        from bimap.ui.map_canvas.tile_widget import TileWidget

        widget = TileWidget()
        widget.set_project(Project())
        actions = []
        widget.context_action_requested.connect(
            lambda action, _etype, _eid: actions.append(action)
        )
        monkeypatch.setattr(QMenu, "exec", lambda *_args, **_kwargs: None)

        event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(5, 5)
        )
        widget.contextMenuEvent(event)

        assert "fuse" not in actions

    def test_vertex_edit_tool_emits_moved_coordinate(self, app):
        from PyQt6.QtCore import QEvent, QPointF, Qt
        from PyQt6.QtGui import QMouseEvent
        from bimap.models.project import Project
        from bimap.models.zone import LatLon, Zone, ZoneType
        from bimap.ui.map_canvas.interaction import ToolMode
        from bimap.ui.map_canvas.tile_widget import TileWidget

        widget = TileWidget()
        widget.resize(400, 300)
        project = Project()
        first = widget.px_to_lat_lon(100, 100)
        second = widget.px_to_lat_lon(300, 100)
        zone = Zone(
            zone_type=ZoneType.LINE,
            coordinates=[
                LatLon(lat=first[0], lon=first[1]),
                LatLon(lat=second[0], lon=second[1]),
            ],
        )
        project.zones.append(zone)
        widget.set_project(project)
        widget.set_tool(ToolMode.EDIT_VERTICES)
        widget.interaction.set_vertex_edit_zone(str(zone.id))
        updates = []
        widget.zone_vertices_changed.connect(
            lambda zone_id, coordinates: updates.append((zone_id, coordinates))
        )

        start = widget.lat_lon_to_px(first[0], first[1])
        target = QPointF(start.x() + 20, start.y() + 20)
        press = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            start,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            target,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        release = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            target,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.interaction.mouse_press(press, widget)
        widget.interaction.mouse_move(move, widget)
        widget.interaction.mouse_release(release, widget)

        assert len(updates) == 1
        zone_id, coordinates = updates[0]
        assert zone_id == str(zone.id)
        assert len(coordinates) == 2
        assert (coordinates[0].lat, coordinates[0].lon) == widget.px_to_lat_lon(
            target.x(), target.y()
        )

    def test_vertex_edit_can_insert_and_delete_polyline_vertices(self, app):
        from PyQt6.QtCore import QPointF
        from bimap.models.project import Project
        from bimap.models.zone import LatLon, Zone, ZoneType
        from bimap.ui.map_canvas.interaction import ToolMode
        from bimap.ui.map_canvas.tile_widget import TileWidget

        widget = TileWidget()
        widget.resize(400, 300)
        project = Project()
        widget.set_project(project)
        pixels = [(100, 100), (200, 100), (300, 200)]
        zone = Zone(
            zone_type=ZoneType.LINE,
            coordinates=[
                LatLon(
                    lat=widget.px_to_lat_lon(x, y)[0],
                    lon=widget.px_to_lat_lon(x, y)[1],
                )
                for x, y in pixels
            ],
        )
        project.zones.append(zone)
        widget.set_tool(ToolMode.EDIT_VERTICES)
        widget.interaction.set_vertex_edit_zone(str(zone.id))
        widget.zone_vertices_changed.connect(
            lambda _zone_id, coordinates: setattr(zone, "coordinates", coordinates)
        )

        point_a = widget.lat_lon_to_px(zone.coordinates[1].lat, zone.coordinates[1].lon)
        point_b = widget.lat_lon_to_px(zone.coordinates[2].lat, zone.coordinates[2].lon)
        probe = QPointF((point_a.x() + point_b.x()) / 2, (point_a.y() + point_b.y()) / 2)
        hit = widget._hit_test(probe.x(), probe.y())
        assert hit == ("zone", str(zone.id))

        widget.interaction._insert_vertex_at(probe, widget)
        assert len(zone.coordinates) == 4
        widget.interaction._vertex_selected_index = 2
        widget.interaction._delete_selected_vertex(widget)
        assert len(zone.coordinates) == 3

    def test_vertex_edit_tool_is_not_in_toolbar(self, app):
        from bimap.ui.map_canvas.interaction import ToolMode
        from bimap.ui.toolbar import MapToolbar

        toolbar = MapToolbar()
        assert ToolMode.EDIT_VERTICES not in toolbar._tool_actions

        toolbar.set_tool(ToolMode.SELECT)
        assert toolbar._tool_actions[ToolMode.SELECT].isChecked()
        toolbar.set_tool(ToolMode.EDIT_VERTICES)
        assert not any(action.isChecked() for action in toolbar._tool_actions.values())


class TestPolylineLabel:
    def test_labels_fit_segments_parallel_to_line(self, app):
        from PyQt6.QtCore import QPointF
        from bimap.models.zone import LatLon, Zone, ZoneType
        from bimap.ui.map_canvas.overlay_renderer import OverlayRenderer

        zone = Zone(
            zone_type=ZoneType.LINE,
            coordinates=[
                LatLon(lat=0, lon=0),
                LatLon(lat=100, lon=100),
                LatLon(lat=110, lon=100),
            ],
        )
        zone.label.text = "Poly"
        renderer = OverlayRenderer()
        renderer._to_px = lambda lat, lon, ctx: QPointF(lon, lat)
        painter = Mock()

        renderer._draw_zone_label(painter, zone, (0, 0, 12, 800, 600))

        assert painter.drawText.call_count == 1
        assert painter.translate.call_args.args[0] == QPointF(50, 50)
        assert painter.rotate.call_args.args[0] == pytest.approx(45)


class TestLayersPanel:
    def test_instantiation(self, app):
        from bimap.ui.panels.layers_panel import LayersPanel
        p = LayersPanel()
        assert p is not None

    def test_refresh(self, app):
        from bimap.ui.panels.layers_panel import LayersPanel
        from bimap.models.project import Project
        from bimap.models.zone import Zone
        lp = LayersPanel()
        proj = Project()
        proj.zones.append(Zone(name="Test"))
        lp.refresh(proj)   # should not raise

    def test_fuse_context_action_only_for_multiple_line_zones(self, app, monkeypatch):
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QMenu
        from bimap.models.project import Project
        from bimap.models.zone import Zone, ZoneType
        from bimap.ui.panels.layers_panel import LayersPanel

        project = Project()
        lines = [
            Zone(name="Line A", zone_type=ZoneType.LINE),
            Zone(name="Line B", zone_type=ZoneType.LINE),
        ]
        polygon = Zone(name="Polygon", zone_type=ZoneType.POLYGON)
        project.zones.extend([*lines, polygon])

        panel = LayersPanel()
        panel.refresh(project)
        panel.resize(320, 500)
        panel.show()
        app.processEvents()
        layer = panel._tree.topLevelItem(0)
        rows = {
            item.data(0, Qt.ItemDataRole.UserRole): item
            for index in range(layer.childCount())
            if (item := layer.child(index)) is not None
        }
        line_rows = [rows[("zone", str(zone.id))] for zone in lines]
        polygon_row = rows[("zone", str(polygon.id))]
        shown_menus = []
        emitted_actions = []
        panel.element_action_requested.connect(
            lambda action, _etype, _eid: emitted_actions.append(action)
        )

        def capture_menu(menu, *_args):
            shown_menus.append([action.text() for action in menu.actions()])
            return None

        monkeypatch.setattr(QMenu, "exec", capture_menu)

        for row in line_rows:
            row.setSelected(True)
        menu_pos = panel._tree.visualItemRect(line_rows[0]).center()
        panel._on_context_menu(menu_pos)
        assert "Fuse Selected Lines" in shown_menus[-1]

        panel._tree.clearSelection()
        line_rows[0].setSelected(True)
        polygon_row.setSelected(True)
        panel._on_context_menu(menu_pos)
        assert "Fuse Selected Lines" not in shown_menus[-1]
        assert "fuse" not in emitted_actions
        panel.close()


class TestMainWindow:
    def test_instantiation(self, app):
        from bimap.ui.main_window import MainWindow
        w = MainWindow()
        assert w is not None

    def test_window_title(self, app):
        from bimap.ui.main_window import MainWindow
        from bimap.config import APP_NAME
        w = MainWindow()
        assert APP_NAME in w.windowTitle()

    def test_attribute_search_suggests_and_selects_zone(self, app, monkeypatch):
        from PyQt6.QtCore import Qt
        from bimap.models.data_layer import DataLayer
        from bimap.models.zone import LatLon, Zone
        from bimap.ui.main_window import MainWindow

        window = MainWindow()
        zone = Zone(
            name="Central Park",
            coordinates=[LatLon(lat=40.4, lon=-3.7), LatLon(lat=40.6, lon=-3.5)],
            metadata={"district": "Old Town"},
        )
        window._project.zones.append(zone)
        window._on_element_search_text_changed("old town")
        selected = []
        monkeypatch.setattr(
            window, "_on_element_selected",
            lambda element_type, element_id: selected.append((element_type, element_id)),
        )

        model = window._search_bar._element_suggestion_model
        assert model.rowCount() == 1
        suggestion = model.item(0)
        assert "metadata.district: Old Town" in suggestion.text()
        target = suggestion.data(Qt.ItemDataRole.UserRole)
        window._on_element_search_requested(target)

        assert window._canvas.center_lat == 40.5
        assert window._canvas.center_lon == -3.6
        assert selected == [("zone", str(zone.id))]

        source_id = "test-data-source"
        window._project.data_layers.append(DataLayer(source_id=source_id))
        window._canvas.update_data_layer_rows(
            source_id,
            [{"_lat": "41.2", "_lon": "-3.8", "business": "Cafe Rojo"}],
        )
        window._on_element_search_text_changed("cafe")
        data_suggestion = window._search_bar._element_suggestion_model.item(0)
        assert "business: Cafe Rojo" in data_suggestion.text()
        assert data_suggestion.data(Qt.ItemDataRole.UserRole) == {
            "type": "data_feature",
            "id": "0",
            "source_id": source_id,
            "row_index": 0,
        }


class TestExtensionsDialog:
    def test_filter_and_duplicate_keep_library_selection(self, app):
        from bimap.models.extension_template import ExtensionTemplate
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog

        page = ExtensionsDialog([
            ExtensionTemplate(name="First", description="Overview"),
            ExtensionTemplate(name="Second", description="Details"),
        ], [], [], page="extensions").extensions_page
        page._filter.setText("details")

        assert page._gallery.count() == 1
        assert page.current.name == "Second"

        page.duplicate_extension()

        assert [e.name for e in page.library] == ["First", "Second", "Second (copy)"]
        assert page.current.name == "Second (copy)"

    def test_build_form_and_assign_to_selected_element(self, app):
        from bimap.models.form_design import FieldType
        from bimap.models.keypoint import Keypoint
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog

        element = Keypoint()
        dialog = ExtensionsDialog([], [], [element], target=("keypoint", "HQ"),
                                  learning=True)
        forms = dialog.forms_page
        forms.add_form(None)
        forms.add_field(FieldType.NUMBER)
        forms.add_field(FieldType.DROPDOWN)
        forms.move_field(1, -1)
        forms.toggle_assign()

        design = dialog.designs[0]
        assert [f.field_type for f in design.fields] == [FieldType.DROPDOWN, FieldType.NUMBER]
        assert dialog.assigned_form_id == str(design.id)
        assert dialog._bar.value() == 200
        assert element.form_design_id == ""  # applied by the window on Save

    def test_xp_only_in_learning_mode(self, app):
        from PyQt6.QtWidgets import QProgressBar
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog

        for page in ("forms", "extensions"):
            plain = ExtensionsDialog([], [], [], page=page)
            learning = ExtensionsDialog([], [], [], page=page, learning=True)
            assert not plain.findChildren(QProgressBar)
            assert learning.findChildren(QProgressBar)

    def test_looks_replace_template_code(self, app):
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog
        from bimap.ui.dialogs.extensions_widgets_page import LOOKS, look_of

        page = ExtensionsDialog([], [], [], page="extensions").extensions_page
        page.add_extension()
        for key, *_ in LOOKS:
            page.apply_look(key)
            assert look_of(page.current.html) == key
            assert page._look_buttons[key].isChecked()


class TestExtensionPayload:
    def test_default_extensions_receive_object_attributes(self, app):
        from bimap.models.keypoint import Keypoint
        from bimap.models.zone import Zone, ZoneType
        from bimap.engine.panel_spec import build_data_payload as _build_data_payload

        zone = Zone(
            zone_type=ZoneType.RECTANGLE,
            width_m=12.5,
            height_m=8.0,
            metadata={"width_m": "12.5"},
            metadata_hidden=["width_m"],
        )
        payload = _build_data_payload(zone, "zone")
        assert payload["attributes"]["width_m"] == 12.5
        assert payload["metadata"] == {}

        keypoint = Keypoint()
        keypoint.info_card.title = "HQ"
        keypoint_payload = _build_data_payload(keypoint, "keypoint")
        assert keypoint_payload["name"] == "HQ"
        assert keypoint_payload["info_card"]["title"] == "HQ"


class TestKeypointIcons:
    def test_icon_catalog_values_are_stable(self, app):
        from bimap.data.icon_font import ICON_CATALOG, icon_entry, icon_value

        assert ICON_CATALOG
        value = icon_value("tree")
        assert value == "fa:tree"
        assert icon_entry(value)[0] == "tree"

    def test_properties_panel_includes_font_icons(self, app):
        from PyQt6.QtWidgets import QComboBox
        from bimap.models.keypoint import Keypoint
        from bimap.ui.panels.properties_panel import PropertiesPanel

        panel = PropertiesPanel()
        panel.show_element(Keypoint(icon="fa:tree"), "keypoint")
        combos = panel.findChildren(QComboBox)
        assert any(combo.findData("fa:tree") >= 0 for combo in combos)

    def test_font_icon_dialog_contains_catalog(self, app):
        from bimap.data.icon_font import ICON_CATALOG
        from bimap.ui.dialogs.icon_font_dialog import IconFontDialog

        dialog = IconFontDialog()
        assert len(dialog._buttons) == len(ICON_CATALOG)
        dialog._search.setText("tree")
        assert sum(not button.isHidden() for button, _, _ in dialog._buttons) == 1


def test_identify_tool_hovers_markers_and_opens_viewer(qapp, monkeypatch):
    from PyQt6.QtCore import QPoint, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    from bimap.models.keypoint import Keypoint
    from bimap.models.project import Project
    from bimap.ui.map_canvas.interaction import ToolMode
    from bimap.ui.map_canvas.tile_widget import TileWidget

    monkeypatch.setattr(TileWidget, "_refresh_tiles", lambda self: None)  # no network
    widget = TileWidget()
    widget.resize(400, 300)
    project = Project(name="p")
    widget.set_project(project)  # recentres the map on the project's view
    # The icon stands on its anchor, so aim at its body, one icon size above.
    lat, lon = widget.px_to_lat_lon(200, 150 + 14)
    kp = Keypoint(lat=lat, lon=lon, extension_html="<p>x</p>")
    project.keypoints.append(kp)
    widget.show()  # hover events are only delivered to a visible widget
    widget.set_tool(ToolMode.IDENTIFY)
    opened, asked, forms = [], [], []
    widget.open_extension_requested.connect(lambda *a: opened.append(a))
    widget.open_form_requested.connect(lambda *a: forms.append(a))
    widget.identify_requested.connect(lambda *a: asked.append(a))

    QTest.mouseMove(widget, QPoint(200, 150))
    assert widget.cursor().shape() == Qt.CursorShape.PointingHandCursor
    # Double click -> form only (the pending single-click viewer is cancelled).
    QTest.mouseDClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(200, 150))
    QTest.qWait(QApplication.doubleClickInterval() + 100)
    assert forms == [("keypoint", str(kp.id))]
    assert opened == []
    # Single click -> viewer after the double-click interval.
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(200, 150))
    QTest.qWait(QApplication.doubleClickInterval() + 100)
    assert opened == [("keypoint", str(kp.id))]
    assert asked == []

    QTest.mouseMove(widget, QPoint(20, 20))
    assert widget.cursor().shape() == Qt.CursorShape.WhatsThisCursor


def test_overlapping_marker_labels_are_dropped(qapp, monkeypatch):
    """Two markers on the same spot must not paint their titles on top of each other."""
    from PyQt6.QtGui import QImage, QPainter

    from bimap.models.keypoint import Keypoint
    from bimap.models.project import Project
    from bimap.ui.map_canvas.tile_widget import TileWidget

    monkeypatch.setattr(TileWidget, "_refresh_tiles", lambda self: None)
    widget = TileWidget()
    widget.resize(400, 300)
    project = Project(name="p")
    widget.set_project(project)
    lat, lon = widget.px_to_lat_lon(200, 150)
    for name in ("Alpha", "Beta"):
        kp = Keypoint(lat=lat, lon=lon)
        kp.info_card.title = name
        project.keypoints.append(kp)
    image = QImage(400, 300, QImage.Format.Format_ARGB32)
    renderer = widget._overlay
    renderer._label_rects = []
    painter = QPainter(image)
    ctx = (widget._center_lat, widget._center_lon, widget._zoom, 400, 300)
    for kp in project.keypoints:
        renderer._draw_keypoint(painter, kp, ctx)
    painter.end()
    assert len(renderer._label_rects) == 1


def test_selected_marker_keeps_its_label(qapp, monkeypatch):
    from PyQt6.QtGui import QImage, QPainter

    from bimap.models.keypoint import Keypoint
    from bimap.models.project import Project
    from bimap.ui.map_canvas.tile_widget import TileWidget

    monkeypatch.setattr(TileWidget, "_refresh_tiles", lambda self: None)
    widget = TileWidget()
    widget.resize(400, 300)
    project = Project(name="p")
    widget.set_project(project)
    lat, lon = widget.px_to_lat_lon(200, 150)
    kps = []
    for name in ("Alpha", "Beta"):
        kp = Keypoint(lat=lat, lon=lon)
        kp.info_card.title = name
        project.keypoints.append(kp)
        kps.append(kp)
    renderer = widget._overlay
    renderer._label_rects = []
    renderer._priority_labels = {str(kps[1].id)}
    image = QImage(400, 300, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    ctx = (widget._center_lat, widget._center_lon, widget._zoom, 400, 300)
    for kp in kps:
        renderer._draw_keypoint(painter, kp, ctx)
    painter.end()
    assert len(renderer._label_rects) == 2


def test_ext_viewer_is_reused_and_follows_edits(qapp, monkeypatch):
    """One viewer per element: reopening raises it; edits/undo reload it."""
    from bimap.engine.panel_spec import new_panel
    from bimap.models.keypoint import Keypoint
    from bimap.ui.main_window import MainWindow

    win = MainWindow()
    kp = Keypoint(lat=40.0, lon=-3.0, extension_html=new_panel("card"))
    win._project.keypoints.append(kp)
    eid = str(kp.id)

    win._open_ext_viewer("keypoint", eid)
    first = win._ext_viewers[("keypoint", eid)]
    win._open_ext_viewer("keypoint", eid)
    assert win._ext_viewers[("keypoint", eid)] is first  # no second window

    # Undo/redo swaps the object: the viewer must pick up the new one.
    replacement = kp.model_copy(deep=True)
    win._project.keypoints[0] = replacement
    assert first.refresh() and first._element is replacement

    # Element removed -> viewer closes itself.
    win._project.keypoints.clear()
    win._refresh_ext_viewers()
    assert not first.isVisible()
    win.close()


def test_data_studio_dialog_values(qtbot):
    from bimap.models.data_layer import DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"name": f"P{i}", "temp": str(i), "_lat": "1", "_lon": "2"} for i in range(20)]
    layer = DataLayer()
    dlg = DataStudioDialog(DataSource(name="S"), layer, rows)
    qtbot.addWidget(dlg)
    dlg._use_as_label("name")
    dlg._use_as_color("temp")
    vals = dlg.values()
    assert vals["label_template"] == "{name}"
    assert vals["color_column"] == "temp" and len(vals["color_rules"]) == 5
    dlg._model.sort(1)
    dlg._search.setText("P1")
    assert dlg._model.rowCount() == 11


def test_data_studio_empty_rows(qtbot):
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    dlg = DataStudioDialog(DataSource(name="S"), None, [])
    qtbot.addWidget(dlg)
    assert dlg.values() == {}


def test_data_studio_filter_category_and_export(qtbot, tmp_path):
    from bimap.models.data_layer import DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"name": f"P{i}", "kind": "ab"[i % 2], "temp": str(i), "_lat": "1", "_lon": "2"}
            for i in range(10)]
    dlg = DataStudioDialog(DataSource(name="S"), DataLayer(), rows)
    qtbot.addWidget(dlg)
    dlg._use_as_color("kind")
    vals = dlg.values()
    assert set(vals["color_categories"]) == {"a", "b"} and vals["color_rules"] == []
    dlg._use_as_color("temp")
    vals = dlg.values()
    assert vals["color_categories"] == {} and vals["color_rules"]
    dlg._filter_on("temp")
    flt = dlg._filter_rows[0]
    flt[2].setCurrentText("≥")
    flt[3].setText("5")
    assert [(f.column, f.op, f.value) for f in dlg.values()["filters"]] == [("temp", "≥", "5")]
    assert "5" in dlg._filter_info.text()
    dlg._search.setText("P3")
    out = tmp_path / "x.csv"
    assert dlg.export_csv(str(out)) == 1
    assert "P3" in out.read_text(encoding="utf-8-sig")


def test_data_studio_reload_keeps_style_and_tab(qtbot):
    from bimap.models.data_layer import DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"name": "A", "temp": "1", "_lat": "1", "_lon": "2"}]
    ds = DataSource(name="S")
    dlg = DataStudioDialog(ds, DataLayer(), [], open_style=True)
    qtbot.addWidget(dlg)
    assert dlg.values() == {}
    with qtbot.waitSignal(dlg.refresh_requested):
        dlg._btn_refresh.click()
    dlg.set_busy(True)
    assert not dlg._btn_refresh.isEnabled()
    dlg.reload(ds, rows)
    assert dlg._btn_refresh.isEnabled() and dlg._tabs.count() == 2
    dlg._label.setText("{name}")
    dlg._tabs.setCurrentIndex(1)
    dlg.reload(ds, rows + [{"name": "B", "temp": "2"}])
    assert dlg._tabs.currentIndex() == 1
    assert dlg.values()["label_template"] == "{name}"
    with qtbot.waitSignal(dlg.edit_requested):
        dlg._more_menu.actions()[0].trigger()


def test_data_studio_detail_pane_and_column_panel(qtbot):
    from bimap.models.data_layer import DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"name": "Alba", "temp": "3", "_lat": "1", "_lon": "2"},
            {"name": "Bea <b>", "temp": "5", "_lat": "1", "_lon": "2"}]
    dlg = DataStudioDialog(DataSource(name="S"), DataLayer(), rows)
    qtbot.addWidget(dlg)
    dlg._view.setCurrentIndex(dlg._model.index(1, 1))
    assert "Bea <b>" in dlg._detail.toPlainText()
    assert dlg._col_shown == "temp"
    dlg._size.setValue(20)
    assert dlg._marker_preview._size == 20


def test_data_studio_simple_controls_drive_advanced(qtbot):
    from bimap.models.data_layer import DataLayer
    from bimap.models.data_source import DataSource
    from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog

    rows = [{"name": "Alba", "temp": "3", "_lat": "1", "_lon": "2"},
            {"name": "Bea", "temp": "5", "_lat": "1", "_lon": "2"}]
    dlg = DataStudioDialog(DataSource(name="S"), DataLayer(), rows, open_style=True)
    qtbot.addWidget(dlg)
    assert not dlg._adv.isVisibleTo(dlg)           # advanced options start collapsed
    dlg._label_combo.setCurrentIndex(dlg._label_combo.findData("name"))
    dlg._label_combo.activated.emit(dlg._label_combo.currentIndex())
    assert dlg.values()["label_template"] == "{name}"
    dlg._tip_actions["name"].setChecked(True)
    dlg._tip_actions["temp"].setChecked(True)
    assert dlg.values()["tooltip_template"] == "name: {name}\\ntemp: {temp}"
    assert "2" in dlg._tip_btn.text()
    dlg._tip_automatic()
    assert dlg.values()["tooltip_template"] == "" and "Automatic" in dlg._tip_btn.text()
    dlg._label.setText("{name} · {temp}")           # custom text → combo shows "Custom"
    assert dlg._label_combo.currentData() == "__custom__"
    dlg._label_combo.setCurrentIndex(0)
    dlg._label_combo.activated.emit(0)
    assert dlg.values()["show_labels"] is False


def test_properties_refresh_ignores_data_feature(qapp):
    from bimap.ui.panels.properties_panel import PropertiesPanel

    panel = PropertiesPanel()
    panel.show_element({"name": "row", "_lat": "1"}, "data_feature")
    panel.refresh_current()          # used to raise AttributeError: 'dict' has no 'id'


def test_inspector_survives_every_element_kind(qapp):
    """Select each kind of element and force every refresh path, with undo/redo."""
    from bimap.models.annotation import Annotation
    from bimap.models.keypoint import Keypoint
    from bimap.models.zone import Zone
    from bimap.ui.main_window import MainWindow

    win = MainWindow()
    zone = Zone(name="Z")
    kp = Keypoint(lat=40.0, lon=-3.0)
    ann = Annotation()
    win._project.zones.append(zone)
    win._project.keypoints.append(kp)
    win._project.annotations.append(ann)
    panel = win._props_panel
    for kind, element in (("zone", zone), ("keypoint", kp), ("annotation", ann)):
        win._on_element_selected(kind, str(element.id))
        panel.refresh_current()
        panel._update_header()
        panel._emit("name", "x")
        win._undo_stack.undo()
        win._undo_stack.redo()
        panel.refresh_current()
    # A data feature is a plain dict, not a project object.
    panel.show_element({"_source_name": "S", "_geom_type": "Point", "a": "1"}, "data_feature")
    panel.refresh_current()
    panel._update_header()
    panel._emit("name", "x")
    panel._on_action("delete") if hasattr(panel, "_on_action") else None
    win._undo_stack.undo()
    win._undo_stack.redo()
    win._props_panel.refresh_current()
    panel.clear()
    panel.refresh_current()
    win.close()
