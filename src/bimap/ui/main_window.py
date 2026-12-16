"""
Main application window.

Wires together:
  - TileWidget (map canvas)
  - LayersPanel, PropertiesPanel, DataPanel, KeynotesPanel (dock widgets)
  - MapToolbar
  - Menu bar (File, Edit, View, Map, Data, Export, Help)
  - QUndoStack (Edit → Undo/Redo)
  - DataRefreshManager
  - Project state management (new, open, save, autosave)
"""

from __future__ import annotations

import ast
import collections
import contextlib
import copy
import heapq
import json
import os
import math
import operator as _op
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from PyQt6.QtCore import QSettings, QTimer, Qt, QThreadPool
from PyQt6.QtGui import QAction, QKeySequence, QPainter, QUndoStack
from PyQt6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStatusBar,
    QWidget,
)

from bimap.config import APP_NAME, APP_VERSION, PROJECT_FILE_EXTENSION, load_user_settings, save_user_settings, Settings
from bimap.data.icon_font import set_icon_font_family
from bimap.i18n import get_language, set_language, t
from bimap.data import DataRefreshManager, build_connector
from bimap.engine.commands import (
    AddAnnotationCommand,
    AddDataSourceCommand,
    EditDataSourceCommand,
    AddKeypointCommand,
    PanelEditCommand,
    SetViewStateCommand,
    SetProjectListsCommand,
    AddZoneCommand,
    EditAnnotationCommand,
    EditKeypointCommand,
    EditZoneCommand,
    MoveElementCommand,
    RemoveAnnotationCommand,
    RemoveDataSourceCommand,
    RemoveKeypointCommand,
    RemoveMultipleCommand,
    RemoveZoneCommand,
    SetMetadataCommand,
)
from bimap.engine.live_feed_fetcher import LiveFeedFetcher
from bimap.engine.missions import MISSIONS, XP_PER_MISSION
from bimap.engine.missions import evaluate as evaluate_missions
from bimap.engine.project_io import (
    ProjectIOError, export_backup, export_elements_csv, export_elements_geopackage,
    export_elements_excel, import_elements_csv, import_elements_excel, import_elements_geopackage, import_backup,
    load_project, resolve_element_conflict, save_project,
)
from bimap.models.data_source import DataSource, RefreshMode
from bimap.models.annotation import Annotation, AnnotationType
from bimap.models.keypoint import Keypoint
from bimap.models.live_layer import LiveLayer
from bimap.models.project import DEFAULT_LAYER, Project
from bimap.models.zone import LatLon, Zone, ZoneType
from bimap.models.form_design import FieldType, FormDesign, FormField
from bimap.ui.dialogs import DataSourceDialog, DelimitationDialog, GeocodeDialog, MapComposerDialog, MetadataViewDialog
from bimap.ui.dialogs.live_layer_dialog import LiveLayerDialog
from bimap.ui.map_canvas import TileWidget, ToolMode
from bimap.ui.map_canvas.interaction import _format_distance_m, _haversine_m
from bimap.ui.panels import DataPanel, KeynotesPanel, LayersPanel, PropertiesPanel
from bimap.ui.panels.game_hub import RAIL_WIDTH, GameHub
from bimap.ui.panels.live_layers_panel import LiveLayersPanel
from bimap.ui.panels.palette_panel import PalettePanel
from bimap.engine.presets import (
    apply_form_defaults,
    apply_preset_to_keypoint,
    keypoint_from_preset,
    merge_template_into,
    snapshot_lists,
)
from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog
from bimap.ui.dialogs.type_picker_dialog import TypePickerDialog
from bimap.ui.toolbar import (
    MapToolbar,
    NetworkIndicator,
    SearchBar,
    StatusField,
    status_separator,
)
from bimap.ui._utils import _set_nested_attr, ask_question

_RECENT_FILES_KEY = "recentFiles"
_MAX_RECENT = 10


def _parse_geojson_uuid(value: Any) -> UUID | None:
    """Parse an exported element id without rejecting external GeoJSON."""
    if not value:
        return None
    try:
        return UUID(str(value))
    except (ValueError, AttributeError):
        return None


def _join_line_coordinates(
    lines: list[list[LatLon]], max_gap_m: float = 100.0
) -> list[LatLon] | None:
    """Join line paths through their closest endpoints.

    Each next path may be reversed, and the current chain may be reversed, so
    the closest available endpoint is always used.  The two endpoints are
    replaced by their midpoint to make the join explicit and avoid a small
    residual gap.
    """
    if len(lines) < 2 or any(len(line) < 2 for line in lines):
        return None

    chain = list(lines[0])
    remaining = [list(line) for line in lines[1:]]
    while remaining:
        best: tuple[float, bool, int, bool] | None = None
        for index, line in enumerate(remaining):
            for chain_at_start in (True, False):
                chain_vertex = chain[0] if chain_at_start else chain[-1]
                for line_at_start in (True, False):
                    line_vertex = line[0] if line_at_start else line[-1]
                    distance = _haversine_m(
                        chain_vertex.lat, chain_vertex.lon,
                        line_vertex.lat, line_vertex.lon,
                    )
                    if best is None or distance < best[0]:
                        best = (distance, chain_at_start, index, line_at_start)

        assert best is not None
        distance, chain_at_start, index, line_at_start = best
        if distance > max_gap_m:
            return None

        if chain_at_start:
            chain.reverse()
        candidate = remaining.pop(index)
        if not line_at_start:
            candidate.reverse()

        join_lat = (chain[-1].lat + candidate[0].lat) / 2
        join_lon = (chain[-1].lon + candidate[0].lon) / 2
        join_vertex = LatLon(lat=join_lat, lon=join_lon)
        chain[-1] = join_vertex
        candidate[0] = join_vertex
        chain.extend(candidate[1:])
    return chain


def _flatten_search_attributes(
    value: Any, prefix: str = ""
) -> list[tuple[str, str]]:
    """Flatten nested attributes into searchable field/value pairs."""
    attributes: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).startswith("_"):
                continue
            field = f"{prefix}.{key}" if prefix else str(key)
            attributes.extend(_flatten_search_attributes(child, field))
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            attributes.extend(_flatten_search_attributes(child, f"{prefix}.{index}"))
    elif isinstance(value, (str, int, float, bool)) and value is not None:
        text = str(value).strip()
        if text:
            attributes.append((prefix, text))
    return attributes


# ── Safe expression evaluator for field-mapping transforms ─────────────────────

_SAFE_BINOPS: dict = {
    ast.Add: _op.add,
    ast.Sub: _op.sub,
    ast.Mult: _op.mul,
    ast.Div: _op.truediv,
    ast.FloorDiv: _op.floordiv,
    ast.Mod: _op.mod,
    ast.Pow: _op.pow,
}
_SAFE_UNARYOPS: dict = {ast.USub: _op.neg, ast.UAdd: _op.pos}
_SAFE_CALLS: dict = {"str": str, "int": int, "float": float, "round": round, "abs": abs}


_MAX_POW = 1000          # |exponent| limit: 9**9**9 would never finish
_MAX_SEQ = 10_000        # longest string a transform may build


def _guarded_binop(op: type, fn: Any, left: Any, right: Any) -> Any:
    """Apply *fn* unless the operands would make it run for too long or use too much memory."""
    numeric = (int, float)
    if op is ast.Pow:
        if not (isinstance(left, numeric) and isinstance(right, numeric)) or abs(right) > _MAX_POW \
                or abs(left) > 1e9:
            raise ValueError("Exponent or base is too large for a transform.")
    elif op is ast.Mult:
        for seq, count in ((left, right), (right, left)):
            if isinstance(seq, (str, bytes)) and isinstance(count, int) and len(seq) * max(count, 0) > _MAX_SEQ:
                raise ValueError("Result of the transform is too long.")
    return fn(left, right)


def _safe_eval_transform(expr: str, value: Any) -> Any:
    """Evaluate an arithmetic transform expression with ``value`` as the input.

    Supported: numeric/string literals, the name ``value``, arithmetic
    operators (+, -, *, /, //, %, **), and a whitelist of built-in calls
    (str, int, float, round, abs).  Everything else raises ``ValueError``.
    """
    if len(expr) > 500:
        raise ValueError("Transform expression is too long.")
    tree = ast.parse(expr, mode="eval")

    def _eval(node: ast.AST) -> Any:
        match node:
            case ast.Constant():
                return node.value
            case ast.Name(id="value"):
                return value
            case ast.BinOp():
                fn = _SAFE_BINOPS.get(type(node.op))
                if fn is None:
                    raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
                return _guarded_binop(type(node.op), fn, _eval(node.left), _eval(node.right))
            case ast.UnaryOp():
                fn = _SAFE_UNARYOPS.get(type(node.op))
                if fn is None:
                    raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
                return fn(_eval(node.operand))
            case ast.Call():
                if not isinstance(node.func, ast.Name) or node.func.id not in _SAFE_CALLS:
                    raise ValueError("Only whitelisted calls are allowed: str/int/float/round/abs")
                return _SAFE_CALLS[node.func.id](*(_eval(a) for a in node.args))
            case _:
                raise ValueError(f"Unsupported expression node: {ast.dump(node)}")

    return _eval(tree.body)


def _make_general_info_form() -> FormDesign:
    """Return a pre-built General Information FormDesign for new projects."""
    return FormDesign(
        name=t("General Information"),
        description=t("Standard general-purpose information form for zones and keypoints."),
        target="both",
        fields=[
            FormField(label=t("Name"), field_type=FieldType.TEXT, required=True, default_value=""),
            FormField(label=t("Description"), field_type=FieldType.TEXTAREA, default_value=""),
            FormField(label=t("Status"), field_type=FieldType.DROPDOWN,
                      options=[t("Active"), t("Inactive"), t("Pending"), t("Under Review")],
                      default_value=t("Active")),
            FormField(label=t("Priority"), field_type=FieldType.DROPDOWN,
                      options=[t("Low"), t("Medium"), t("High"), t("Critical")],
                      default_value=t("Medium")),
            FormField(label=t("Notes"), field_type=FieldType.TEXTAREA, default_value=""),
            FormField(label=t("Tags"), field_type=FieldType.TEXT, default_value=""),
            FormField(label=t("Date"), field_type=FieldType.DATE, default_value=""),
        ],
    )


class MainWindow(QMainWindow):

    def __init__(self) -> None:
        super().__init__()
        self._project: Project = Project()
        self._undo_stack = QUndoStack(self)
        self._refresh_manager = DataRefreshManager(self)
        self._fetcher = LiveFeedFetcher(self)
        self._shutting_down = False
        self._selected: tuple[str, str] | None = None   # (element_type, id_str)
        self._map_book_pending = False                  # waiting for a drawn zone → reopen wizard
        self._settings = QSettings(APP_NAME, APP_NAME)
        # Trail history: {layer_id: {marker_id: deque[{lat, lon}]}}
        self._live_trails: dict[str, dict[str, collections.deque]] = {}

        # Load persisted preferences
        self._prefs: Settings = load_user_settings()
        set_icon_font_family(self._prefs.keypoint_icon_font_family)

        # Apply persisted language before building any UI strings
        set_language(self._prefs.language)

        self._undo_stack.setUndoLimit(self._prefs.undo_stack_limit)

        # Debounce timer: delays the undo-command push from the rotate spinbox
        self._rotate_spinbox_timer = QTimer(self)
        self._rotate_spinbox_timer.setSingleShot(True)
        self._rotate_spinbox_timer.setInterval(400)
        self._rotate_spinbox_timer.timeout.connect(self._commit_rotate_from_spinbox)

        self._setup_ui()
        self._setup_menus()
        self._setup_autosave()
        self._connect_signals()
        self._refresh_all()

        # About-dialog triple-click counter (debug log hidden feature)
        self._about_click_count: int = 0
        self._about_click_timer = QTimer(self)
        self._about_click_timer.setSingleShot(True)
        self._about_click_timer.setInterval(1500)
        self._about_click_timer.timeout.connect(lambda: setattr(self, "_about_click_count", 0))

        self.setWindowTitle(f"{APP_NAME} — {self._project.name}")
        self.resize(1280, 800)

    # ── UI Setup ───────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        # Tool toolbar (top)
        self._toolbar = MapToolbar(self)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        # Location search + tile provider (placed in the status bar below)
        self._search_bar = SearchBar(self)
        self._toolbar.add_right_widget(self._search_bar.element_search_widget)

        # Central map canvas
        self._canvas = TileWidget(self)
        self._canvas.set_project(self._project)
        self.setCentralWidget(self._canvas)

        # Dock: Layers — the only panel on the left
        self._layers_panel = LayersPanel()
        layers_dock = QDockWidget(t("Layers"), self)
        layers_dock.setWidget(self._layers_panel)
        layers_dock.setMinimumWidth(200)
        layers_dock.setTitleBarWidget(QWidget(layers_dock))  # panel has its own header
        layers_dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, layers_dock)

        # Dock: everything else lives in the game hub on the right
        self._props_panel = PropertiesPanel()
        self._props_panel.set_project(self._project)
        self._keynotes_panel = KeynotesPanel()
        self._palette_panel = PalettePanel(points_list=self._keynotes_panel)
        self._data_panel = DataPanel()
        self._live_panel = LiveLayersPanel()
        self._armed_preset = None
        self._live_configs = {
            l.id: l.model_dump() for l in self._project.live_layers}

        self._hub = GameHub()
        self._hub.add_section(
            "points", self._palette_panel, help=self._keynotes_panel._show_help, icon="📍",
            label=t("Markers"), title=t("Markers"), color="#EF4444",
            hint=t("Drag a type onto the map to place a marker."))
        self._hub.add_section(
            "inspector", self._props_panel, icon="🔍", label=t("Inspect"),
            title=t("Inspector"), color="#3B82F6",
            hint=t("Tune whatever you have selected."))
        self._hub.add_section(
            "data", self._data_panel, help=self._data_panel._show_help, icon="📊", label=t("Data"),
            title=t("Data Sources"), color="#10B981",
            hint=t("Connect files, databases or services to your map."))
        self._hub.add_section(
            "live", self._live_panel, help=self._live_panel._show_help, icon="📡", label=t("Live"),
            title=t("Live Feeds"), color="#A855F7",
            hint=t("Follow positions that move in real time."))

        self._hub.set_learning(self._prefs.learning_mode)

        self._hub_dock = QDockWidget(self)
        self._hub_dock.setTitleBarWidget(QWidget(self._hub_dock))  # no title bar
        self._hub_dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self._hub_dock.setWidget(self._hub)
        self._hub_dock.setMinimumWidth(360)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._hub_dock)
        self._hub_width = 360
        self._hub.collapsed_changed.connect(self._on_hub_collapsed)
        self._mission_state: tuple[Project, frozenset[str]] | None = None

        # Status bar
        self._status_bar = self.statusBar()
        self._status_bar.setSizeGripEnabled(False)
        self._coord_label = StatusField("Lat / Lon", "—")
        # Fixed room for the widest coordinates, so the bar does not shift.
        self._coord_label.setMinimumWidth(175)
        self._zoom_label = StatusField(t("Zoom"), "—")
        self._source_label = StatusField(t("Sources"), "0")
        self._layer_label = StatusField(t("Active layer"), "Default")
        self._net_label = NetworkIndicator()
        self._status_bar.addPermanentWidget(self._search_bar)
        for field in (
            self._coord_label,
            self._zoom_label,
            self._layer_label,
            self._source_label,
            self._net_label,
        ):
            self._status_bar.addPermanentWidget(status_separator())
            self._status_bar.addPermanentWidget(field)
        self._refresh_tiles_btn = QPushButton("↻ " + t("Refresh"))
        self._refresh_tiles_btn.setObjectName("statusButton")
        self._refresh_tiles_btn.setToolTip(t("Refresh map tiles"))
        self._refresh_tiles_btn.clicked.connect(self._canvas.refresh_tiles)
        self._refresh_tiles_btn.setVisible(False)
        self._status_bar.addPermanentWidget(self._refresh_tiles_btn)

    def _setup_menus(self) -> None:
        mb = self.menuBar()

        # ── File ────────────────────────────────
        file_menu = mb.addMenu(t("File"))
        act_new = QAction(t("New Project"), self)
        act_new.setShortcut(QKeySequence.StandardKey.New)
        act_new.triggered.connect(self._cmd_new)
        file_menu.addAction(act_new)

        act_open = QAction(t("Open…"), self)
        act_open.setShortcut(QKeySequence.StandardKey.Open)
        act_open.triggered.connect(self._cmd_open)
        file_menu.addAction(act_open)

        # Recent files sub-menu
        self._recent_menu = file_menu.addMenu(t("Recent Projects"))
        self._rebuild_recent_menu()

        file_menu.addSeparator()

        act_save = QAction(t("Save"), self)
        act_save.setShortcut(QKeySequence.StandardKey.Save)
        act_save.triggered.connect(self._cmd_save)
        file_menu.addAction(act_save)

        act_save_as = QAction(t("Save As…"), self)
        act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_save_as.triggered.connect(self._cmd_save_as)
        file_menu.addAction(act_save_as)

        file_menu.addSeparator()
        file_menu.addSeparator()
        file_menu.addSeparator()
        act_export_elements = QAction(t("Export elements…"), self)
        act_export_elements.triggered.connect(self._cmd_export_elements_unified)
        file_menu.addAction(act_export_elements)
        act_import_elements = QAction(t("Import elements…"), self)
        act_import_elements.triggered.connect(self._cmd_import_elements_unified)
        file_menu.addAction(act_import_elements)

        file_menu.addSeparator()
        act_export = QAction(t("Print / Export PDF…"), self)
        act_export.setShortcut(QKeySequence("Ctrl+P"))
        act_export.triggered.connect(self._cmd_print_export)
        file_menu.addAction(act_export)

        act_map_book = QAction(t("Generate Map Book…"), self)
        act_map_book.setToolTip(t("Split the selected zone(s) into numbered sheets with a master index"))
        act_map_book.triggered.connect(self._cmd_generate_map_book)
        file_menu.addAction(act_map_book)

        file_menu.addSeparator()
        act_quit = QAction(t("Quit"), self)
        act_quit.setShortcut(QKeySequence.StandardKey.Quit)
        act_quit.triggered.connect(QApplication.quit)
        file_menu.addAction(act_quit)

        # ── Edit ────────────────────────────────
        edit_menu = mb.addMenu(t("Edit"))
        act_undo = self._undo_stack.createUndoAction(self, t("Undo"))
        act_undo.setShortcut(QKeySequence.StandardKey.Undo)
        edit_menu.addAction(act_undo)

        act_redo = self._undo_stack.createRedoAction(self, t("Redo"))
        act_redo.setShortcut(QKeySequence.StandardKey.Redo)
        edit_menu.addAction(act_redo)

        edit_menu.addSeparator()
        act_del = QAction(t("Delete Selected"), self)
        act_del.setShortcut(QKeySequence.StandardKey.Delete)
        act_del.triggered.connect(self._cmd_delete_selected)
        edit_menu.addAction(act_del)

        # ── Single-key map tool shortcuts ─────────────────────────────────
        _tool_shortcuts = [
            ("Cursor / Select", "C", ToolMode.SELECT),
            ("Pan", "H", ToolMode.PAN),
            ("Rotate", "R", ToolMode.ROTATE_ELEMENT),
            ("Move", "G", ToolMode.MOVE_ELEMENT),
            ("Edit Vertices", "V", ToolMode.EDIT_VERTICES),
            ("Lasso Selector", "L", ToolMode.MAGIC_WAND),
        ]
        for label, shortcut, mode in _tool_shortcuts:
            act = QAction(t(label), self)
            act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(lambda _checked=False, m=mode: self._canvas.set_tool(m))
            edit_menu.addAction(act)

        # ── Create (quick access for new users) ──
        edit_menu.addSeparator()
        _create_tools = [
            ("Draw Polygon Zone",    "Ctrl+Shift+P", "P", ToolMode.DRAW_POLYGON),
            ("Draw Line",             "Ctrl+Shift+L", "L", ToolMode.DRAW_LINE),
            ("Draw Polyline",         "Ctrl+Shift+Y", "Y", ToolMode.DRAW_POLYLINE),
            ("Draw Rectangle Zone", "Ctrl+Shift+R", "B", ToolMode.DRAW_RECTANGLE),
            ("Draw Circle Zone",     "Ctrl+Shift+C", "O", ToolMode.DRAW_CIRCLE),
            ("Place marker",       "Ctrl+Shift+K", "K", ToolMode.DRAW_KEYPOINT),
            ("Place Text Annotation","Ctrl+Shift+T", "T", ToolMode.DRAW_TEXT),
        ]
        for label, shortcut, quick_shortcut, mode in _create_tools:
            act = QAction(t(label), self)
            act.setToolTip(t(label))
            act.setShortcuts([QKeySequence(shortcut), QKeySequence(quick_shortcut)])
            act.triggered.connect(lambda _checked=False, m=mode: self._activate_tool(m))
            edit_menu.addAction(act)
        act_fuse = QAction(t("Fuse Selected Lines"), self)
        act_fuse.triggered.connect(self._cmd_fuse_selected_lines)
        edit_menu.addAction(act_fuse)

        edit_menu.addSeparator()
        act_prefs = QAction(t("Preferences…"), self)
        act_prefs.setShortcut(QKeySequence("Ctrl+,"))
        act_prefs.triggered.connect(self._cmd_preferences)
        edit_menu.addAction(act_prefs)

        # ── View ────────────────────────────────
        view_menu = mb.addMenu(t("View"))
        act_save_bm = QAction(t("Save Bookmark…"), self)
        act_save_bm.setShortcut(QKeySequence("Ctrl+B"))
        act_save_bm.triggered.connect(self._cmd_save_bookmark)
        view_menu.addAction(act_save_bm)

        self._bookmarks_menu = view_menu.addMenu(t("Bookmarks"))
        self._rebuild_bookmarks_menu()

        view_menu.addSeparator()
        act_show_palette = QAction(t("Show Marker Types"), self)
        act_show_palette.setShortcut(QKeySequence("Ctrl+Shift+I"))
        act_show_palette.triggered.connect(
            lambda: self._show_key_points(catalog=True)
        )
        view_menu.addAction(act_show_palette)

        act_show_keynotes = QAction(t("Show Markers"), self)
        act_show_keynotes.setShortcut(QKeySequence("Ctrl+Shift+N"))
        act_show_keynotes.triggered.connect(
            lambda: self._show_key_points(catalog=False)
        )
        view_menu.addAction(act_show_keynotes)

        act_show_data = QAction(t("Show Data Sources"), self)
        act_show_data.setShortcut(QKeySequence("Ctrl+Shift+D"))
        act_show_data.triggered.connect(
            lambda: self._hub.show_section("data")
        )
        view_menu.addAction(act_show_data)

        act_show_live = QAction(t("Show Live Feeds"), self)
        act_show_live.triggered.connect(self._cmd_manage_live_feeds)
        view_menu.addAction(act_show_live)

        # ── Map ─────────────────────────────────
        map_menu = mb.addMenu(t("Map"))
        act_search = QAction(t("Search Location…"), self)
        act_search.setShortcut(QKeySequence("Ctrl+F"))
        act_search.triggered.connect(self._cmd_search_location)
        map_menu.addAction(act_search)

        act_zoom_in = QAction(t("Zoom In"), self)
        act_zoom_in.setShortcut(QKeySequence("+"))
        act_zoom_in.triggered.connect(self._cmd_zoom_in)
        map_menu.addAction(act_zoom_in)

        act_zoom_out = QAction(t("Zoom Out"), self)
        act_zoom_out.setShortcut(QKeySequence("-"))
        act_zoom_out.triggered.connect(self._cmd_zoom_out)
        map_menu.addAction(act_zoom_out)

        map_menu.addSeparator()
        act_delimit = QAction(t("Set Delimitation…"), self)
        act_delimit.triggered.connect(self._cmd_set_delimitation)
        map_menu.addAction(act_delimit)

        act_clear_delimit = QAction(t("Clear Delimitation"), self)
        act_clear_delimit.triggered.connect(self._cmd_clear_delimitation)
        map_menu.addAction(act_clear_delimit)

        map_menu.addSeparator()
        act_goto_coords = QAction(t("Place by Coordinates…"), self)
        act_goto_coords.setShortcut(QKeySequence("Ctrl+G"))
        act_goto_coords.triggered.connect(self._cmd_goto_coords)
        map_menu.addAction(act_goto_coords)

        map_menu.addSeparator()
        act_offline = QAction(t("Offline Map…"), self)
        act_offline.setToolTip(t("Download and cache map tiles for the current region so the map works without internet access"))
        act_offline.triggered.connect(self._cmd_work_offline)
        map_menu.addAction(act_offline)

        # ── Extensions ────────────────────────────────
        extensions_menu = mb.addMenu(t("Viewers"))
        act_manager = QAction(t("Viewer Manager") + "…", self)
        act_manager.setToolTip(t("Cards and charts that show an element's data"))
        act_manager.triggered.connect(lambda _checked=False: self._cmd_extensions("extensions"))
        extensions_menu.addAction(act_manager)
        act_forms = QAction(t("Forms") + "…", self)
        act_forms.setToolTip(t("Design forms to fill in on zones and keypoints"))
        act_forms.triggered.connect(lambda _checked=False: self._cmd_extensions("forms"))
        extensions_menu.addAction(act_forms)

        # ── External Data ────────────────────────────────
        ext_menu = mb.addMenu(t("External Data"))

        act_explore = QAction(t("Explore open data…"), self)
        act_explore.setShortcut(QKeySequence("Ctrl+E"))
        act_explore.setToolTip(t("Browse ready-made free geodata (Catastro, Eurostat, USGS…) and add it with one click"))
        act_explore.triggered.connect(self._cmd_explore_open_data)
        ext_menu.addAction(act_explore)

        act_refresh_all = QAction(t("Refresh All Sources"), self)
        act_refresh_all.triggered.connect(self._cmd_refresh_all_sources)
        ext_menu.addAction(act_refresh_all)

        ext_menu.addSeparator()
        act_sensors = QAction(t("Add sensors…"), self)
        act_sensors.setToolTip(t("Connect markers to real sensors (SQL or REST) with live values and history"))
        act_sensors.triggered.connect(self._cmd_add_sensors)
        ext_menu.addAction(act_sensors)

        ext_menu.addSeparator()
        act_advanced = QAction(t("Advanced…"), self)
        act_advanced.setToolTip(t("Your own sources, live feeds, OGC catalogues and source packs"))
        act_advanced.triggered.connect(self._cmd_advanced_sources)
        ext_menu.addAction(act_advanced)

        # ── Measurement ─────────────────────────────────────────────────────────
        meas_menu = mb.addMenu(t("Measurement"))

        act_start_meas = QAction(t("Start Measuring"), self)
        act_start_meas.setShortcut(QKeySequence("M"))
        act_start_meas.triggered.connect(
            lambda: self._canvas.set_tool(ToolMode.MEASURE)
        )
        meas_menu.addAction(act_start_meas)

        act_dimension = QAction(t("Place Dimension"), self)
        act_dimension.setShortcut(QKeySequence("D"))
        act_dimension.triggered.connect(
            lambda: self._canvas.set_tool(ToolMode.DIMENSION)
        )
        meas_menu.addAction(act_dimension)

        act_clear_meas = QAction(t("Clear Measurement"), self)
        act_clear_meas.setShortcut(QKeySequence("Ctrl+M"))
        act_clear_meas.triggered.connect(self._cmd_clear_measurement)
        meas_menu.addAction(act_clear_meas)

        # ── Help ────────────────────────────────
        help_menu = mb.addMenu(t("Help"))

        act_manual = QAction(t("📖 User manual"), self)
        act_manual.setShortcut(QKeySequence("F1"))
        act_manual.setToolTip(t("Illustrated guide to every part of the application"))
        act_manual.triggered.connect(self._cmd_show_manual)
        help_menu.addAction(act_manual)

        self._act_learning = QAction(t("🎓 Learning mode"), self)
        self._act_learning.setCheckable(True)
        self._act_learning.setChecked(self._prefs.learning_mode)
        self._act_learning.setToolTip(t("Step-by-step guide with progress and XP"))
        self._act_learning.toggled.connect(self._set_learning_mode)
        help_menu.addAction(self._act_learning)
        view_menu.addAction(self._act_learning)
        help_menu.addSeparator()

        # Language sub-menu
        lang_menu = help_menu.addMenu(t("Language"))
        act_lang_en = QAction(t("English"), self)
        act_lang_en.setCheckable(True)
        act_lang_en.setChecked(get_language() == "en")
        act_lang_en.triggered.connect(lambda: self._cmd_set_language("en"))
        lang_menu.addAction(act_lang_en)

        act_lang_es = QAction(t("Spanish"), self)
        act_lang_es.setCheckable(True)
        act_lang_es.setChecked(get_language() == "es")
        act_lang_es.triggered.connect(lambda: self._cmd_set_language("es"))
        lang_menu.addAction(act_lang_es)

        help_menu.addSeparator()
        act_about = QAction(t("About MerekaiBIMAP"), self)
        act_about.triggered.connect(self._cmd_about)
        help_menu.addAction(act_about)

    def _setup_autosave(self) -> None:
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(self._prefs.autosave_interval_ms)
        self._autosave_timer.timeout.connect(self._autosave)
        self._autosave_timer.start()
        # WFS viewport-tracking: re-fetch after 700 ms of pan/zoom inactivity
        self._wfs_viewport_debounce = QTimer(self)
        self._wfs_viewport_debounce.setSingleShot(True)
        self._wfs_viewport_debounce.setInterval(700)
        self._wfs_viewport_debounce.timeout.connect(self._on_wfs_viewport_refresh)

    # ── Signal connections ─────────────────────────────────────────────────────

    def _connect_signals(self) -> None:
        # Toolbar
        self._toolbar.tool_selected.connect(self._on_tool_selected)
        self._toolbar.import_requested.connect(self._cmd_import_elements_unified)
        self._toolbar.print_requested.connect(self._cmd_print_export)
        self._toolbar.toggle_grid_requested.connect(self._on_toggle_grid)
        self._toolbar.rotate_degree_changed.connect(self._on_rotate_degree_from_toolbar)
        # Search bar
        self._search_bar.tile_provider_changed.connect(self._on_provider_changed)
        self._toolbar.zoom_in_requested.connect(self._cmd_zoom_in)
        self._toolbar.zoom_out_requested.connect(self._cmd_zoom_out)
        self._search_bar.search_requested.connect(self._on_search_requested)
        self._search_bar.element_search_text_changed.connect(
            self._on_element_search_text_changed
        )
        self._search_bar.element_search_requested.connect(
            self._on_element_search_requested
        )

        # Map canvas
        self._canvas.viewport_changed.connect(self._on_viewport_changed)
        self._canvas.tool_changed.connect(self._on_canvas_tool_changed)
        self._canvas.draw_finished.connect(self._on_draw_finished)
        self._canvas.element_selected.connect(self._on_element_selected)
        self._canvas.coordinates_changed.connect(self._on_coords_changed)
        self._canvas.context_action_requested.connect(self._on_context_action)
        self._canvas.multi_select_finished.connect(self._on_multi_select)
        self._canvas.selection_box_finished.connect(self._on_selection_box)
        self._canvas.element_move_dropped.connect(self._on_element_move_dropped)
        self._canvas.add_annotation_requested.connect(self._on_add_annotation_at)
        self._canvas.open_extension_requested.connect(self._on_open_extension)
        self._canvas.open_form_requested.connect(
            lambda etype, eid: self._on_context_action("edit_info", etype, eid))
        self._canvas.element_rotated.connect(self._on_element_rotated)
        self._canvas.zone_vertices_changed.connect(self._on_zone_vertices_changed)
        self._canvas.label_dragged.connect(
            lambda x, y: self._props_panel.show_label_offset(x, y))
        self._canvas.label_moved.connect(self._on_label_moved)
        self._canvas.network_status_changed.connect(self._on_network_status_changed)
        self._canvas.data_feature_selected.connect(self._on_data_feature_selected)
        self._canvas.identify_requested.connect(self._on_identify)
        self._canvas.identify_feature_requested.connect(self._on_identify_feature)
        self._canvas.image_overlay.error.connect(self._on_image_layer_error)
        self._canvas.preset_dropped.connect(self._on_preset_dropped)

        # Palette panel
        self._palette_panel.change_requested.connect(self._on_palette_change)
        self._palette_panel.marker_activated.connect(self._on_marker_activated)
        self._palette_panel.style_activated.connect(self._on_style_activated)

        # Layers panel
        self._layers_panel.element_selected.connect(self._on_element_selected)
        self._layers_panel.elements_selected.connect(self._on_layers_multi_select)
        self._layers_panel.element_visibility_changed.connect(self._on_visibility_changed)
        self._layers_panel.element_delete_requested.connect(
            lambda et, eid: self._delete_element(et, eid)
        )
        self._layers_panel.layer_visibility_changed.connect(self._on_layer_visibility_changed)
        self._layers_panel.data_layer_visibility_changed.connect(
            self._on_data_layer_visibility_changed
        )
        self._layers_panel.data_layer_opacity_changed.connect(
            self._on_data_layer_opacity_changed
        )
        self._layers_panel.data_layer_edit_requested.connect(self._cmd_edit_data_source)
        self._layers_panel.layer_add_requested.connect(self._on_layer_add_requested)
        self._layers_panel.layer_remove_requested.connect(self._on_layer_remove_requested)
        self._layers_panel.element_action_requested.connect(self._on_layer_element_action)
        self._layers_panel.elements_layer_changed.connect(self._on_elements_layer_changed)
        self._layers_panel.active_layer_requested.connect(self._on_active_layer_requested)
        self._layers_panel.layer_rename_requested.connect(self._on_layer_rename_requested)

        # Properties panel
        self._props_panel.element_changed.connect(self._on_property_changed)
        self._props_panel.preset_applied.connect(self._on_preset_applied)
        self._props_panel.metadata_changed.connect(self._on_metadata_changed)
        self._props_panel.metadata_hidden_changed.connect(self._on_metadata_hidden_changed)
        self._props_panel.metadata_binding_changed.connect(self._on_metadata_binding_changed)
        self._props_panel.open_form_designer_requested.connect(lambda: self._cmd_extensions("forms"))

        # Keynotes panel
        self._keynotes_panel.assign_keynote_requested.connect(self._assign_keynote)
        self._keynotes_panel.clear_keynote_requested.connect(self._clear_keynote)
        self._keynotes_panel.keynote_selected.connect(self._on_keynote_selected)
        self._keynotes_panel.edit_requested.connect(
            lambda eid: self._on_context_action("edit", "keypoint", eid)
        )
        self._keynotes_panel.place_requested.connect(
            lambda: self._activate_tool(ToolMode.DRAW_KEYPOINT)
        )
        self._keynotes_panel.delete_requested.connect(
            lambda eid: self._on_context_action("remove", "keypoint", eid)
        )
        self._keynotes_panel.renumber_requested.connect(self._renumber_keynotes)

        # Data panel
        self._data_panel.add_requested.connect(self._cmd_explore_open_data)
        self._data_panel.add_own_requested.connect(self._cmd_add_data_source)
        self._data_panel.edit_requested.connect(self._cmd_edit_data_source)
        self._data_panel.remove_requested.connect(self._cmd_remove_data_source)
        self._data_panel.refresh_requested.connect(self._refresh_manager.refresh_now)
        self._data_panel.fit_requested.connect(self._on_fit_data_source)
        self._data_panel.inspect_requested.connect(self._cmd_inspect_data_source)
        self._data_panel.refresh_all_requested.connect(self._cmd_refresh_all_sources)

        # Live feed fetcher
        self._fetcher.positions_updated.connect(self._on_live_positions_updated)
        self._fetcher.fetch_error.connect(self._on_live_fetch_error)

        # Live layers panel
        self._live_panel.layer_add_requested.connect(self._cmd_add_live_feed)
        self._live_panel.layer_edit_requested.connect(self._cmd_edit_live_feed)
        self._live_panel.layer_toggle_requested.connect(self._cmd_toggle_live_feed)
        self._live_panel.layer_remove_requested.connect(self._cmd_remove_live_feed)

        self._layers_panel.data_layer_action_requested.connect(self._on_data_layer_action)
        self._props_panel.action_requested.connect(self._on_layer_element_action)
        self._props_panel.add_source_handler = self._add_data_source_from_model

        # Game hub
        self._hub.mission_requested.connect(self._on_mission_requested)
        self._hub.learning_closed.connect(lambda: self._act_learning.setChecked(False))
        self._props_panel.tool_requested.connect(
            lambda mode: self._activate_tool(ToolMode(mode))
        )
        self._undo_stack.indexChanged.connect(self._update_hub)

        # Refresh manager
        self._refresh_manager.data_refreshed.connect(self._on_data_refreshed)
        self._refresh_manager.refresh_error.connect(self._on_refresh_error)
        self._refresh_manager.refresh_started.connect(self._on_refresh_started)
        self._refresh_manager.refresh_stats.connect(self._on_refresh_stats)

    # ── Refresh / update helpers ───────────────────────────────────────────────

    def _refresh_all(self) -> None:
        selected = list(getattr(self._canvas._interaction, "multi_selected", []))
        self._refresh_layer_tree()
        if len(selected) > 1:
            self._layers_panel.select_elements(selected)
            self._canvas.set_multi_selected(selected)
        self._keynotes_panel.refresh(self._project)
        self._data_panel.refresh(self._project)
        self._palette_panel.refresh(self._project)
        self._live_panel.load_layers(self._project.live_layers)
        self._update_hub()
        self._on_element_search_text_changed(self._search_bar.element_search_text())
        self._canvas.update()
        self._canvas.refresh_images()
        self._zoom_label.set_value(str(self._project.map_state.zoom))
        self._source_label.set_value(str(len(self._project.data_sources)))
        # Defer properties panel rebuild to avoid segfault when called from
        # inside a signal handler (e.g. QDoubleSpinBox editingFinished).
        QTimer.singleShot(0, self._props_panel.refresh_current)

    def _update_hub(self, _index: int = 0) -> None:
        """Sync the hub badges and mission progress with the project."""
        project = self._project
        self._hub.set_badge("points", len(project.keypoints))
        self._hub.set_badge("data", len(project.data_sources))
        self._hub.set_badge("live", len(project.live_layers))
        progress = evaluate_missions(project)
        self._hub.set_progress(progress)
        previous = self._mission_state
        self._mission_state = (project, progress.done)
        # Celebrate only what was just achieved, not what a loaded file had.
        if previous is None or previous[0] is not project or not self._hub.learning():
            return
        for mission in MISSIONS:
            if mission.key in progress.done - previous[1]:
                self.statusBar().showMessage(
                    t("🏆 Step completed: {title} (+{xp} XP)").format(
                        title=t(mission.title), xp=XP_PER_MISSION),
                    5000,
                )

    def _set_learning_mode(self, enabled: bool) -> None:
        self._prefs.learning_mode = enabled
        save_user_settings(self._prefs)
        self._hub.set_learning(enabled)
        if enabled:
            self._hub.set_collapsed(False)

    def _on_hub_collapsed(self, collapsed: bool) -> None:
        """Give the map the room of a folded sidebar, and take it back later."""
        dock = self._hub_dock
        if collapsed:
            self._hub_width = max(dock.width(), 360)
            dock.setMinimumWidth(RAIL_WIDTH)
            dock.setMaximumWidth(RAIL_WIDTH)
        else:
            dock.setMaximumWidth(16777215)  # QWIDGETSIZE_MAX
            dock.setMinimumWidth(360)
            self.resizeDocks([dock], [self._hub_width], Qt.Orientation.Horizontal)

    def _show_key_points(self, *, catalog: bool) -> None:
        """Open the markers section on its types or on the placed points."""
        self._hub.show_section("points")
        if catalog:
            self._palette_panel.show_catalog()
        else:
            self._palette_panel.show_placed()

    def _on_mission_requested(self, key: str) -> None:
        """Take the user straight to whatever completes mission *key*."""
        tools = {
            "zone": ToolMode.DRAW_POLYGON,
            "keypoint": ToolMode.DRAW_KEYPOINT,
            "annotation": ToolMode.DRAW_TEXT,
        }
        if key in tools:
            self._activate_tool(tools[key])
        elif key == "keynote":
            self._show_key_points(catalog=False)
            self.statusBar().showMessage(t("Select a point and press Assign #."), 5000)
        elif key == "layers":
            self._on_layer_add_requested()
        elif key == "data":
            self._hub.show_section("data")
            self._cmd_explore_open_data()
        elif key == "form":
            self._cmd_extensions("forms")
        elif key == "viewer":
            self._cmd_extensions("extensions")
        elif key == "layout":
            self._cmd_print_export()
        self._update_hub()

    def _on_element_search_text_changed(self, query: str) -> None:
        query = query.strip().casefold()
        ranked_suggestions: list[tuple[int, int, str, object]] = []
        match_order = 0
        if not query:
            self._search_bar.set_element_search_suggestions([])
            return

        def add_suggestions(
            element_type: str,
            element_id: str,
            display_name: str,
            attributes: dict[str, Any],
            coordinates: list[tuple[float, float]],
            source_id: str = "",
            row_index: int = -1,
        ) -> None:
            nonlocal match_order
            if not coordinates:
                return
            for field, value in _flatten_search_attributes(attributes):
                folded_field = field.casefold()
                folded_value = value.casefold()
                if query not in folded_field and query not in folded_value:
                    continue
                label = f"{display_name} — {field}: {value[:100]}"
                target: dict[str, Any] = {
                    "type": element_type,
                    "id": element_id,
                }
                if element_type == "data_feature":
                    target["source_id"] = source_id
                    target["row_index"] = row_index
                if query == folded_value:
                    rank = 0
                elif folded_value.startswith(query):
                    rank = 1
                elif query == folded_field:
                    rank = 2
                elif folded_field.startswith(query):
                    rank = 3
                else:
                    rank = 4
                match_order += 1
                suggestion = (-rank, -match_order, label, target)
                if len(ranked_suggestions) < 50:
                    heapq.heappush(ranked_suggestions, suggestion)
                elif suggestion > ranked_suggestions[0]:
                    heapq.heapreplace(ranked_suggestions, suggestion)

        for zone in self._project.zones:
            if not self._project.is_shown(zone):
                continue
            attrs = zone.model_dump(
                mode="json",
                exclude={
                    "id", "coordinates", "data_binding", "metadata_bindings",
                    "metadata_hidden", "extension_html",
                },
            )
            coords = [(point.lat, point.lon) for point in zone.coordinates]
            add_suggestions("zone", str(zone.id), zone.name, attrs, coords)

        for point in self._project.keypoints:
            if not self._project.is_shown(point):
                continue
            attrs = point.model_dump(
                mode="json",
                exclude={
                    "id", "data_binding", "metadata_bindings", "metadata_hidden",
                    "extension_html",
                },
            )
            coordinates = [(point.lat, point.lon)]
            add_suggestions(
                "keypoint", str(point.id), point.info_card.title or t("Keypoint"),
                attrs, coordinates,
            )

        for annotation in self._project.annotations:
            if not self._project.is_shown(annotation):
                continue
            attrs = annotation.model_dump(
                mode="json",
                exclude={"id", "metadata_bindings", "metadata_hidden"},
            )
            coordinates = self._element_search_coordinates("annotation", annotation)
            add_suggestions(
                "annotation", str(annotation.id), annotation.content,
                attrs, coordinates,
            )

        visible_sources = {
            layer.source_id for layer in self._project.data_layers if layer.visible
        }
        source_names = {
            str(source.id): source.name for source in self._project.data_sources
        }
        for source_id, rows in self._canvas._data_layer_rows.items():
            if source_id not in visible_sources:
                continue
            for row_index, row in enumerate(rows):
                coordinates = self._data_feature_coordinates(row)
                attributes = {
                    key: value for key, value in row.items()
                    if not key.startswith("_")
                }
                display_name = next(
                    (
                        str(attributes[key]) for key in ("name", "Name", "title", "Title", "label")
                        if attributes.get(key) not in (None, "")
                    ),
                    f"{source_names.get(source_id, source_id)} · {t('Feature')} {row_index + 1}",
                )
                add_suggestions(
                    "data_feature", str(row_index), display_name, attributes,
                    coordinates, source_id, row_index,
                )

        suggestions = [
            (label, target)
            for _, _, label, target in sorted(ranked_suggestions, reverse=True)
        ]
        self._search_bar.set_element_search_suggestions(suggestions)

    def _element_search_coordinates(
        self, element_type: str, element: Any
    ) -> list[tuple[float, float]]:
        if element_type == "annotation":
            if element.anchor_lat is not None and element.anchor_lon is not None:
                return [(element.anchor_lat, element.anchor_lon)]
            if element.target_lat is not None and element.target_lon is not None:
                return [(element.target_lat, element.target_lon)]
            if (
                element.dimension_start_lat is not None
                and element.dimension_start_lon is not None
                and element.dimension_end_lat is not None
                and element.dimension_end_lon is not None
            ):
                return [
                    (element.dimension_start_lat, element.dimension_start_lon),
                    (element.dimension_end_lat, element.dimension_end_lon),
                ]
        return []

    def _data_feature_coordinates(self, row: dict[str, Any]) -> list[tuple[float, float]]:
        lat, lon = row.get("_lat"), row.get("_lon")
        if lat is not None and lon is not None:
            try:
                lat_value, lon_value = float(lat), float(lon)
                if (
                    math.isfinite(lat_value) and math.isfinite(lon_value)
                    and -90 <= lat_value <= 90 and -180 <= lon_value <= 180
                ):
                    return [(lat_value, lon_value)]
            except (TypeError, ValueError):
                pass

        coordinates = row.get("_coordinates")
        if not coordinates:
            return []
        try:
            raw_coordinates = json.loads(coordinates)
        except (json.JSONDecodeError, TypeError):
            return []

        pairs: list[tuple[float, float]] = []

        def collect(value: Any) -> None:
            if not isinstance(value, (list, tuple)):
                return
            if len(value) >= 2 and all(
                isinstance(part, (int, float)) for part in value[:2]
            ):
                lon_value, lat_value = float(value[0]), float(value[1])
                if (
                    math.isfinite(lat_value) and math.isfinite(lon_value)
                    and -90 <= lat_value <= 90 and -180 <= lon_value <= 180
                ):
                    pairs.append((lat_value, lon_value))
                return
            for child in value:
                collect(child)

        collect(raw_coordinates)
        return pairs

    def _on_element_search_requested(self, target: object) -> None:
        if not isinstance(target, dict):
            return
        element_type = target.get("type")
        if element_type == "data_feature":
            source_id = target.get("source_id")
            row_index = target.get("row_index")
            if not isinstance(source_id, str) or not isinstance(row_index, int):
                return
            rows = self._canvas._data_layer_rows.get(source_id, [])
            if row_index < 0 or row_index >= len(rows):
                return
            coordinates = self._data_feature_coordinates(rows[row_index])
            if not coordinates:
                return
            if len(coordinates) > 1:
                lats, lons = zip(*coordinates)
                self._canvas.fit_to_extent(
                    min(lats), min(lons), max(lats), max(lons), padding=0.2
                )
            else:
                self._canvas.set_viewport(
                    coordinates[0][0], coordinates[0][1], max(self._canvas.zoom, 15)
                )
            self._canvas.select_data_feature(source_id, row_index)
            return

        element_id = target.get("id")
        if not isinstance(element_type, str) or not isinstance(element_id, str):
            return
        element = self._find_element(element_type, element_id)
        if element is None:
            return

        if element_type == "zone":
            coordinates = [(point.lat, point.lon) for point in element.coordinates]
        elif element_type == "keypoint":
            coordinates = [(element.lat, element.lon)]
        else:
            coordinates = self._element_search_coordinates(element_type, element)
        if not coordinates:
            return
        center_lat = sum(lat for lat, _ in coordinates) / len(coordinates)
        center_lon = sum(lon for _, lon in coordinates) / len(coordinates)
        self._canvas.set_viewport(center_lat, center_lon, max(self._canvas.zoom, 15))
        self._on_element_selected(element_type, element_id)

    def _set_project(self, project: Project) -> None:
        self._close_ext_viewers()
        self._fetcher.stop_all()
        self._canvas._live_positions.clear()
        self._project = project
        self._live_configs = {l.id: l.model_dump() for l in project.live_layers}
        self._undo_stack.clear()
        # Ensure RECTANGLE zones have their width_m / height_m derived
        # (older projects may have been saved before dimension tracking was added).
        for _zone in project.zones:
            if getattr(_zone, "zone_type", None) == "rectangle":
                _update_zone_derived_attrs(_zone)
        self._canvas.set_project(project)
        self._props_panel.set_project(project)
        self._search_bar.set_tile_provider(project.map_state.tile_provider)
        self._refresh_all()
        self._rebuild_bookmarks_menu()
        self.setWindowTitle(f"{APP_NAME} — {project.name}")

    # ── Commands (menu / toolbar actions) ─────────────────────────────────────

    def _cmd_new(self) -> None:
        if not self._confirm_discard():
            return
        from bimap.engine.project_templates import build_project
        from bimap.ui.dialogs.new_project_wizard import NewProjectWizard

        ms = self._project.map_state
        wizard = NewProjectWizard((ms.center_lat, ms.center_lon, ms.zoom), self)
        if wizard.exec() != QDialog.DialogCode.Accepted:
            return
        project = build_project(wizard.template_id, wizard.options())
        project.form_designs.insert(0, _make_general_info_form())
        self._set_project(project)
        if project.symbol_palette:
            self._show_key_points(catalog=True)

    # ── Shared helper callbacks ──────────────────────────────────────────────

    def _notify_canvas(self) -> None:
        """Refresh canvas, layers panel, and properties panel — used as the
        notify callback in all undo commands so undo/redo keeps every view live."""
        self._canvas.update()
        self._refresh_layer_tree()
        self._keynotes_panel.refresh(self._project)
        self._on_element_search_text_changed(self._search_bar.element_search_text())
        if self.__dict__.get("_ext_viewers"):
            # Debounced: a spin box or form can fire many commands in a row.
            QTimer.singleShot(250, self._refresh_ext_viewers)
        # Defer the panel rebuild to the next event-loop tick.  If this is
        # called from inside a widget signal handler (e.g. QDoubleSpinBox
        # editingFinished), the C++ widget would otherwise be destroyed while
        # still on the call stack, causing a segfault that Python cannot catch.
        QTimer.singleShot(0, self._props_panel.refresh_current)

    def _load_file(self, path: str) -> None:
        """Load a project file, update recent list, and show errors in a dialog."""
        try:
            project = load_project(Path(path))
            self._set_project(project)
            self._add_recent(path)
        except (ProjectIOError, FileNotFoundError) as exc:
            QMessageBox.critical(self, t("Open Failed"), str(exc))

    def _open_ext_viewer(self, etype: str, eid: str) -> None:
        """Open (or bring forward) the Extension viewer for the given element."""
        element = self._find_element(etype, eid)
        if not element:
            return
        viewers = self.__dict__.setdefault("_ext_viewers", {})
        key = (etype, eid)
        dlg = viewers.get(key)
        if dlg is not None:
            dlg.refresh()
            dlg.show()
            dlg.raise_()
            dlg.activateWindow()
            return
        from bimap.ui.dialogs.extension_viewer_dialog import ExtensionViewerDialog
        dlg = ExtensionViewerDialog(
            element, etype, self, resolver=lambda: self._find_element(etype, eid))
        dlg.destroyed.connect(lambda *_: viewers.pop(key, None))
        viewers[key] = dlg
        dlg.show()

    def _refresh_ext_viewers(self) -> None:
        """Keep open viewers in step with the project (edits, undo/redo)."""
        for key, dlg in list(self.__dict__.get("_ext_viewers", {}).items()):
            if not dlg.refresh():
                dlg.close()

    def _close_ext_viewers(self) -> None:
        for dlg in list(self.__dict__.get("_ext_viewers", {}).values()):
            dlg.close()

    def _cmd_open(self) -> None:
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, t("Open Project"), "",
            f"MerekaiBIMAP Projects (*{PROJECT_FILE_EXTENSION});;All Files (*.*)"
        )
        if not path:
            return
        self._load_file(path)

    def _cmd_save(self) -> None:
        if self._project.file_path:
            self._save_to(Path(self._project.file_path))
        else:
            self._cmd_save_as()

    def _cmd_save_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, t("Save Project As"), self._project.name,
            f"MerekaiBIMAP Projects (*{PROJECT_FILE_EXTENSION})"
        )
        if path:
            self._save_to(Path(path))

    def _save_to(self, path: Path) -> None:
        # Sync canvas viewport back to project
        self._project.map_state.center_lat = self._canvas.center_lat
        self._project.map_state.center_lon = self._canvas.center_lon
        self._project.map_state.zoom = self._canvas.zoom
        try:
            save_project(self._project, path)
            self._add_recent(str(path))
            self.setWindowTitle(f"{APP_NAME} — {self._project.name}")
            self.statusBar().showMessage(f"Saved: {path}", 3000)
        except ProjectIOError as exc:
            QMessageBox.critical(self, t("Save Failed"), str(exc))

    def _autosave(self) -> None:
        if self._project.file_path and not self._undo_stack.isClean():
            self._save_to(Path(self._project.file_path))

    def _cmd_generate_map_book(self) -> None:
        """Guided wizard: choose area → paper & scale → generate the map book PDF."""
        from bimap.config import TILE_PROVIDERS
        from bimap.engine.map_book import (
            MapBookCancelled, TileProgress, count_cached_tiles, render_map_book,
            tile_progress_text,
        )
        from bimap.ui.dialogs.map_book_wizard import MapBookWizard

        self._map_book_pending = False
        self.statusBar().clearMessage()

        multi = getattr(self._canvas._interaction, "multi_selected", [])
        ids = {eid for et, eid in multi if et == "zone"}
        if not ids and self._selected and self._selected[0] == "zone":
            ids = {self._selected[1]}
        ms = self._project.map_state
        deli = (ms.delimitation_name or t("Delimitation"), ms.delimitation_polygon) \
            if ms.delimitation_polygon else None
        provider = TILE_PROVIDERS.get(ms.tile_provider, TILE_PROVIDERS["osm_standard"])

        wiz = MapBookWizard(
            list(self._project.zones), ids, deli, self._project.name,
            max_zoom=int(provider.get("max_zoom", 19)), parent=self,
            project=self._project)
        if wiz.exec() != QDialog.DialogCode.Accepted:
            if wiz.draw_request:
                self._start_map_book_drawing(wiz.draw_request)
            return
        plan = wiz.plan()
        if plan is None:
            return
        # Share the legend choices with the PDF composer (single source of truth).
        ls, lay = plan.settings, self._project.pdf_layout
        if (lay.legend_hidden_layers, lay.legend_custom_labels) != (
                ls.legend_hidden, ls.legend_labels):
            lay.legend_hidden_layers = list(ls.legend_hidden)
            lay.legend_custom_labels = dict(ls.legend_labels)
            self._project.mark_modified()
        place = wiz.place_to_apply
        if place is not None:
            poly = place.polygon if place.polygon else place.bbox_polygon()
            ms.delimitation_name = place.name
            ms.delimitation_polygon = poly
            self._project.mark_modified()
            self._canvas.update()

        out = plan.settings.output_path
        refresh_tiles = False
        try:
            stored, needed = count_cached_tiles(self._project, plan)
        except Exception:
            stored, needed = 0, 0
        if stored:
            ask = QMessageBox(self)
            ask.setWindowTitle(t("Generate Map Book"))
            ask.setIcon(QMessageBox.Icon.Question)
            ask.setText(
                f"{stored:,} {t('of')} {needed:,} {t('map tiles of this area are already stored from a previous export.')}\n\n"
                f"{t('Use the stored tiles (fast) or download them all again (up to date, slower)?')}")
            b_use = ask.addButton(t("Use stored tiles"), QMessageBox.ButtonRole.AcceptRole)
            b_new = ask.addButton(t("Download again"), QMessageBox.ButtonRole.ActionRole)
            ask.addButton(t("Cancel"), QMessageBox.ButtonRole.RejectRole)
            ask.setDefaultButton(b_use)
            ask.exec()
            if ask.clickedButton() is b_new:
                refresh_tiles = True
            elif ask.clickedButton() is not b_use:
                return
        progress = QProgressDialog(t("Downloading map tiles…"), t("Cancel"), 0, 0, self)
        progress.setWindowTitle(t("Generate Map Book"))
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setMinimumWidth(480)
        phase = {"pages": False}

        def _tiles(st: TileProgress) -> bool:
            if progress.maximum() != max(st.total, 1):
                progress.setRange(0, max(st.total, 1))
            progress.setValue(min(st.done, max(st.total, 1) - 1) if st.total else 0)
            extra = f"\n{t('Already stored')}: {st.cached:,}"
            if st.failed:
                extra += f" · {t('Failed')}: {st.failed:,}"
            progress.setLabelText(f"{t('Downloading map tiles…')}\n{tile_progress_text(st)}{extra}")
            QApplication.processEvents()
            return not progress.wasCanceled()

        def _tick(done: int, total: int, label: str) -> bool:
            if not phase["pages"]:                      # tiles are ready: switch to drawing pages
                phase["pages"] = True
                progress.setRange(0, plan.page_count)
            progress.setValue(done)
            progress.setLabelText(f"{t('Generating map book…')} {label} ({done}/{total})")
            QApplication.processEvents()
            return not progress.wasCanceled()

        try:
            provider = self._export_data_provider()
            extras = {"data_layer_rows": getattr(self._canvas, "_data_layer_rows", {}),
                      "live_positions": getattr(self._canvas, "_live_positions", {}),
                      "data_provider": provider}
            def _failures(st: TileProgress) -> str:
                progress.hide()
                bad = QMessageBox(self)
                bad.setWindowTitle(t("Generate Map Book"))
                bad.setIcon(QMessageBox.Icon.Warning)
                bad.setText(
                    f"{st.failed:,} {t('of')} {st.total:,} "
                    f"{t('map tiles could not be downloaded.')}\n\n"
                    f"{t('The map server refused or did not answer (free servers such as OpenStreetMap limit bulk downloads). Those areas would be blank or low detail.')}\n\n"
                    f"{t('Retry, or switch the map provider in the map settings and generate again.')}")
                b_retry = bad.addButton(t("Retry"), QMessageBox.ButtonRole.AcceptRole)
                b_go = bad.addButton(t("Continue anyway"), QMessageBox.ButtonRole.ActionRole)
                bad.addButton(t("Cancel"), QMessageBox.ButtonRole.RejectRole)
                bad.setDefaultButton(b_retry)
                bad.exec()
                progress.show()
                clicked = bad.clickedButton()
                return "retry" if clicked is b_retry else "continue" if clicked is b_go else "cancel"

            out = render_map_book(self._project, plan, out, _tick, _tiles, refresh_tiles, extras,
                                  _failures)
            progress.close()
            self._report_export_data_warnings(provider)
        except MapBookCancelled:
            progress.close()
            self.statusBar().showMessage(t("Map book cancelled."), 4000)
            return
        except Exception as exc:
            progress.close()
            QMessageBox.critical(self, t("Export Failed"), str(exc))
            return

        self.statusBar().showMessage(
            f"{t('Map book saved')} → {out} ({plan.page_count} {t('pages')})", 8000)
        box = QMessageBox(self)
        box.setWindowTitle(t("Generate Map Book"))
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"{t('Map book saved')}: {plan.page_count} {t('pages')}\n{out}")
        b_open = box.addButton(t("Open PDF"), QMessageBox.ButtonRole.AcceptRole)
        b_dir = box.addButton(t("Show in folder"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(t("Close"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        from bimap.engine.fileops import open_file, reveal_in_folder
        if box.clickedButton() is b_open and not open_file(out):
            QMessageBox.warning(self, t("Open PDF"), f"{t('Could not open the file:')}\n{out}")
        elif box.clickedButton() is b_dir and not reveal_in_folder(out):
            QMessageBox.warning(self, t("Show in folder"), f"{t('Could not open the folder of:')}\n{out}")

    def _start_map_book_drawing(self, kind: str) -> None:
        """User asked the wizard to draw an area first; reopen it when the zone is done."""
        mode = ToolMode.DRAW_RECTANGLE if kind == "rectangle" else ToolMode.DRAW_POLYGON
        self._map_book_pending = True
        self._toolbar.set_tool(mode)
        self._canvas.set_tool(mode)
        hint = (t("Drag on the map to draw the area.") if kind == "rectangle"
                else t("Click to add points, double-click to finish the area."))
        self.statusBar().showMessage(f"🗺 {hint} {t('The Map Book wizard reopens afterwards.')}")

    def _on_canvas_tool_changed(self, mode: str) -> None:
        self._toolbar.set_tool(ToolMode(mode))
        if mode != ToolMode.MOVE_LABEL.value:
            self.statusBar().clearMessage()
        if self._armed_preset is not None and mode != ToolMode.DRAW_KEYPOINT.value:
            self._armed_preset = None
            self._canvas.sticky_keypoint_tool = False
            self.statusBar().clearMessage()
        if getattr(self, "_map_book_pending", False) and mode not in (
                ToolMode.DRAW_POLYGON.value, ToolMode.DRAW_RECTANGLE.value):
            self._map_book_pending = False
            self.statusBar().clearMessage()

    def _cmd_print_export(self) -> None:
        """Open Map Composer — user can then choose Export PDF or Print."""
        layer_names = [z.name for z in self._project.zones]
        dlg = MapComposerDialog(
            layout=self._project.pdf_layout,
            current_zoom=self._project.map_state.zoom,
            layer_names=layer_names,
            parent=self,
            canvas_widget=self._canvas,
            project_layers=self._project.zones,
            project_name=getattr(self._project, "name", ""),
            project=self._project,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if dlg.accepted_as == "export":
            from bimap.engine.pdf_renderer import render_pdf
            try:
                provider = self._export_data_provider()
                with self._busy_cursor():
                    render_pdf(self._project, dlg.output_path, self._export_extras(provider))
                self.statusBar().showMessage(f"PDF exported → {dlg.output_path}", 6000)
                self._report_export_data_warnings(provider)
            except Exception as exc:
                QMessageBox.critical(self, t("Export Failed"), str(exc))
        else:
            try:
                preview = QPrintPreviewDialog(self)
                preview.resize(900, 700)
                preview.paintRequested.connect(self._print_map)
                preview.exec()
            except Exception as exc:
                QMessageBox.critical(self, t("Print Error"), str(exc))

    # ── Export data (area-limited sources are downloaded for the exported area) ──

    def _export_data_provider(self) -> "ExportDataProvider":
        from bimap.engine.export_data import ExportDataProvider
        return ExportDataProvider(
            list(self._project.data_sources),
            getattr(self._canvas, "_data_layer_rows", {}),
            pump=QApplication.processEvents,
            data_layers=list(self._project.data_layers),
        )

    def _export_extras(self, provider: "ExportDataProvider") -> dict:
        return {"data_layer_rows": getattr(self._canvas, "_data_layer_rows", {}),
                "live_positions": getattr(self._canvas, "_live_positions", {}),
                "data_provider": provider}

    @contextlib.contextmanager
    def _busy_cursor(self):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            yield
        finally:
            QApplication.restoreOverrideCursor()

    def _report_export_data_warnings(self, provider: "ExportDataProvider") -> None:
        if provider.warnings:
            QMessageBox.warning(
                self, t("Data layers"),
                t("Some data could not be included in the export:") + "\n\n• "
                + "\n• ".join(provider.warnings))

    def _print_map(self, printer: "QPrinter") -> None:
        from bimap.engine.pdf_renderer import _render_page
        pr = printer.pageRect(QPrinter.Unit.DevicePixel).toRect()
        painter = QPainter(printer)
        provider = self._export_data_provider()
        _render_page(painter, self._project, pr.width(), pr.height(), printer.resolution(),
                     self._export_extras(provider))
        painter.end()

    def _cmd_import_geojson(self, target_layer: str | None = None) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, t("Import GeoJSON"), "", "GeoJSON Files (*.geojson *.json);;All Files (*.*)"
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            features = data.get("features", []) if data.get("type") == "FeatureCollection" else []
            imported = 0
            for feat in features:
                geom = feat.get("geometry", {})
                props = feat.get("properties") or {}
                if target_layer:
                    props = dict(props)
                    props["layer"] = target_layer
                    props.pop("id", None)
                imported_id = _parse_geojson_uuid(props.get("id"))
                name = (props.get("name") or props.get("title")
                        or props.get("Name") or "Zone")
                coords_raw = geom.get("coordinates", [])
                gtype = geom.get("type", "")
                if gtype == "Polygon" and coords_raw:
                    ring = coords_raw[0]
                    coords = [LatLon(lat=c[1], lon=c[0]) for c in ring]
                    zone = Zone(id=imported_id or UUID(), name=name, zone_type=ZoneType.POLYGON, coordinates=coords)
                    zone.layer = str(props.get("layer", "Default"))
                    zone.group = str(props.get("group", ""))
                    zone.visible = bool(props.get("visible", True))
                    zone.metadata = {
                        str(k): v for k, v in props.items()
                        if k not in {"id", "name", "title", "Name", "layer", "group", "visible", "zone_type"}
                    }
                    zone.label.text = name
                    cmd = AddZoneCommand(self._project, zone, self._refresh_all)
                    self._undo_stack.push(cmd)
                    imported += 1
                elif gtype == "MultiPolygon" and coords_raw:
                    for poly in coords_raw:
                        ring = poly[0]
                        coords = [LatLon(lat=c[1], lon=c[0]) for c in ring]
                        zone = Zone(id=imported_id or UUID(), name=name, zone_type=ZoneType.POLYGON, coordinates=coords)
                        zone.layer = str(props.get("layer", "Default"))
                        zone.group = str(props.get("group", ""))
                        zone.visible = bool(props.get("visible", True))
                        zone.metadata = {
                            str(k): v for k, v in props.items()
                            if k not in {"id", "name", "title", "Name", "layer", "group", "visible", "zone_type"}
                        }
                        zone.label.text = name
                        cmd = AddZoneCommand(self._project, zone, self._refresh_all)
                        self._undo_stack.push(cmd)
                        imported += 1
                elif gtype == "Point" and len(coords_raw) >= 2:
                        if props.get("element_type") == "annotation":
                            try:
                                ann_type = AnnotationType(props.get("annotation_type", "text_box"))
                            except ValueError:
                                ann_type = AnnotationType.TEXT_BOX
                            annotation = Annotation(
                                id=imported_id or UUID(),
                                ann_type=ann_type,
                                anchor_lat=float(coords_raw[1]),
                                anchor_lon=float(coords_raw[0]),
                                content=str(props.get("content", name)),
                                layer=str(props.get("layer", "Default")),
                                visible=bool(props.get("visible", True)),
                            )
                            annotation.metadata = {
                                str(k): v for k, v in props.items()
                                if k not in {"id", "element_type", "annotation_type", "content", "name", "layer", "visible"}
                            }
                            self._undo_stack.push(
                                AddAnnotationCommand(self._project, annotation, self._refresh_all)
                            )
                            imported += 1
                            continue
                        keypoint = Keypoint(
                            id=imported_id or UUID(),
                            name=name,
                            lat=float(coords_raw[1]),
                            lon=float(coords_raw[0]),
                        )
                        keypoint.layer = str(props.get("layer", "Default"))
                        keypoint.group = str(props.get("group", ""))
                        keypoint.metadata = {
                            str(k): v for k, v in props.items()
                            if k not in {"id", "name", "title", "Name", "layer", "group", "visible", "type"}
                        }
                        self._undo_stack.push(
                            AddKeypointCommand(self._project, keypoint, self._refresh_all)
                        )
                        imported += 1
                elif gtype == "LineString" and len(coords_raw) >= 2:
                        if props.get("element_type") == "annotation":
                            annotation = Annotation(
                                id=imported_id or UUID(),
                                ann_type=AnnotationType(props.get("annotation_type", "text_box")),
                                anchor_lat=float(coords_raw[0][1]),
                                anchor_lon=float(coords_raw[0][0]),
                                content=str(props.get("content", name)),
                                layer=str(props.get("layer", "Default")),
                            )
                            self._undo_stack.push(
                                AddAnnotationCommand(self._project, annotation, self._refresh_all)
                            )
                            imported += 1
                            continue
                        line = Zone(
                            id=imported_id or UUID(),
                            name=name,
                            zone_type=ZoneType.LINE,
                            coordinates=[
                                LatLon(lat=float(coords_raw[0][1]), lon=float(coords_raw[0][0])),
                                LatLon(lat=float(coords_raw[-1][1]), lon=float(coords_raw[-1][0])),
                            ],
                        )
                        line.layer = str(props.get("layer", "Default"))
                        line.group = str(props.get("group", ""))
                        line.visible = bool(props.get("visible", True))
                        line.metadata = {
                            str(k): v for k, v in props.items()
                            if k not in {"id", "name", "title", "Name", "layer", "group", "visible", "zone_type"}
                        }
                        line.label.text = name
                        self._undo_stack.push(AddZoneCommand(self._project, line, self._refresh_all))
                        imported += 1
            self.statusBar().showMessage(f"GeoJSON: imported {imported} zone(s).", 4000)
        except Exception as exc:
            QMessageBox.critical(self, t("Import Failed"), str(exc))

    def _cmd_export_geojson(self) -> None:
        """Export all zones and keypoints as a GeoJSON FeatureCollection."""
        import math as _math
        import json as _json

        path, _ = QFileDialog.getSaveFileName(
            self, t("Export GeoJSON"), "", "GeoJSON Files (*.geojson);;JSON Files (*.json);;All Files (*.*)"
        )
        if not path:
            return
        if not (path.lower().endswith(".geojson") or path.lower().endswith(".json")):
            path += ".geojson"

        features: list[dict] = []

        # ── Zones ──────────────────────────────────────────────────────────── #
        for zone in self._project.zones:
            props: dict = {
                "id": str(zone.id),
                "name": zone.name,
                "zone_type": str(zone.zone_type).split(".")[-1],
                "group": zone.group,
                "layer": zone.layer,
                "visible": zone.visible,
            }
            # metadata (skip hidden keys)
            hidden = set(getattr(zone, "metadata_hidden", []))
            for k, v in (zone.metadata or {}).items():
                if k not in hidden:
                    props[k] = v

            zt = str(zone.zone_type)
            if zone.zone_type == ZoneType.LINE and len(zone.coordinates) >= 2:
                geometry = {
                    "type": "LineString",
                    "coordinates": [
                        [round(c.lon, 7), round(c.lat, 7)] for c in zone.coordinates
                    ],
                }
            elif "circle" in zt and zone.coordinates:
                # Approximate circle as 64-sided polygon
                c = zone.coordinates[0]
                props["radius_m"] = zone.radius_m
                R = 6_371_000.0
                n = 64
                ring = []
                for i in range(n + 1):
                    bearing = 2 * _math.pi * i / n
                    lat_r = _math.radians(c.lat)
                    dlat = zone.radius_m / R
                    dlon = zone.radius_m / (R * _math.cos(lat_r))
                    lat2 = c.lat + _math.degrees(dlat * _math.cos(bearing))
                    lon2 = c.lon + _math.degrees(dlon * _math.sin(bearing))
                    ring.append([round(lon2, 7), round(lat2, 7)])
                geometry = {"type": "Polygon", "coordinates": [ring]}
            elif zone.coordinates:
                ring = [[round(c.lon, 7), round(c.lat, 7)] for c in zone.coordinates]
                if ring and ring[0] != ring[-1]:
                    ring.append(ring[0])  # close ring
                geometry = {"type": "Polygon", "coordinates": [ring]}
            else:
                continue  # skip zones with no geometry

            features.append({"type": "Feature", "geometry": geometry, "properties": props})

        # ── Keypoints ─────────────────────────────────────────────────────── #
        for kp in self._project.keypoints:
            props = {
                "id": str(kp.id),
                "name": kp.name,
                "type": "keypoint",
                "group": getattr(kp, "group", ""),
                "layer": getattr(kp, "layer", "Default"),
            }
            hidden = set(getattr(kp, "metadata_hidden", []))
            for k, v in (kp.metadata or {}).items():
                if k not in hidden:
                    props[k] = v
            geometry = {"type": "Point", "coordinates": [round(kp.lon, 7), round(kp.lat, 7)]}
            features.append({"type": "Feature", "geometry": geometry, "properties": props})

        for ann in self._project.annotations:
            if ann.anchor_lat is None or ann.anchor_lon is None:
                continue
            props = {
                "id": str(ann.id),
                "element_type": "annotation",
                "annotation_type": ann.ann_type.value,
                "content": ann.content,
                "name": ann.content[:80],
                "layer": ann.layer,
                "visible": ann.visible,
            }
            for key, value in (ann.metadata or {}).items():
                if key not in set(getattr(ann, "metadata_hidden", [])):
                    props[key] = value
            if ann.ann_type == AnnotationType.DIMENSION and ann.dimension_end_lat is not None and ann.dimension_end_lon is not None:
                geometry = {
                    "type": "LineString",
                    "coordinates": [
                        [ann.anchor_lon, ann.anchor_lat],
                        [ann.dimension_end_lon, ann.dimension_end_lat],
                    ],
                }
            else:
                geometry = {"type": "Point", "coordinates": [ann.anchor_lon, ann.anchor_lat]}
            features.append({"type": "Feature", "geometry": geometry, "properties": props})

        collection = {
            "type": "FeatureCollection",
            "name": self._project.name,
            "features": features,
        }
        try:
            Path(path).write_text(
                _json.dumps(collection, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.statusBar().showMessage(
                f"GeoJSON exported: {len(features)} feature(s) → {path}", 5000
            )
        except Exception as exc:
            QMessageBox.critical(self, t("Export Failed"), str(exc))

    def _cmd_export_backup(self) -> None:
        """Export the current project as a portable ZIP backup file."""
        path, _ = QFileDialog.getSaveFileName(
            self, t("Export Data Backup"), "", "MerekaiBIMAP Backup (*.bimap.zip);;All Files (*.*)"
        )
        if not path:
            return
        if not path.lower().endswith(".zip"):
            path += ".zip"
        try:
            export_backup(self._project, Path(path))
            QMessageBox.information(
                self, t("Backup Exported"),
                t("Backup saved to:\n{path}\n\nCopy this file to transfer your project to another PC.").format(path=path)
            )
        except Exception as exc:
            QMessageBox.critical(self, t("Export Failed"), str(exc))

    def _cmd_export_elements_csv(self) -> None:
        """Export all zones and keypoints with every attribute to a CSV file."""
        path, _ = QFileDialog.getSaveFileName(
            self, t("Export Elements CSV"), "", "CSV Files (*.csv);;All Files (*.*)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            export_elements_csv(self._project, Path(path))
            n_zones = len(self._project.zones)
            n_kps = len(self._project.keypoints)
            QMessageBox.information(
                self,
                t("CSV Exported"),
                f"{t('Exported')} {n_zones} {t('zone(s)')} {t('and')} "
                f"{n_kps} {t('keypoint(s)')} {t('to')}:\n{path}",
            )
        except Exception as exc:
            QMessageBox.critical(self, t("Export Failed"), str(exc))

    def _choose_exchange_format(self, title: str) -> str | None:
        value, ok = QInputDialog.getItem(
            self, title, t("Format"),
            ["Backup (.bimap.zip)", "GeoJSON (.geojson)", "GeoPackage (.gpkg)", "CSV (.csv)", "Excel (.xlsx)"],
            0, False,
        )
        return value.split(" ")[0].lower() if ok else None

    def _cmd_export_elements_unified(self) -> None:
        fmt = self._choose_exchange_format(t("Export Elements"))
        if fmt == "geojson":
            self._cmd_export_geojson()
        elif fmt == "geopackage":
            self._cmd_export_elements_geopackage()
        elif fmt == "csv":
            self._cmd_export_elements_csv()
        elif fmt == "excel":
            self._cmd_export_elements_excel()
        elif fmt == "backup":
            self._cmd_export_backup()

    def _cmd_import_elements_unified(self) -> None:
        fmt = self._choose_exchange_format(t("Import Elements"))
        if fmt is None:
            return
        if fmt == "backup":
            self._cmd_import_backup()
            return
        target_layer = self._choose_new_import_layer()
        if target_layer is False:
            return
        if fmt == "geojson":
            self._cmd_import_geojson(target_layer)
        elif fmt == "csv":
            self._cmd_import_elements_csv(target_layer)
        elif fmt == "excel":
            self._cmd_import_elements_excel(target_layer)
        elif fmt == "geopackage":
            path, _ = QFileDialog.getOpenFileName(
                self, t("Import Elements GeoPackage"), "", "GeoPackage (*.gpkg)"
            )
            if not path:
                return
            policy = "duplicate" if target_layer else self._choose_import_conflict_policy()
            if policy is None:
                return
            try:
                count = import_elements_geopackage(self._project, Path(path), policy, target_layer or None)
                self._refresh_all()
                QMessageBox.information(self, t("GeoPackage Imported"), f"{count} element(s) imported.")
            except Exception as exc:
                QMessageBox.critical(self, t("Import Failed"), str(exc))

    def _cmd_import_elements_csv(self, target_layer: str | None = None) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("Import Elements CSV"), "", "CSV Files (*.csv)")
        if not path:
            return
        try:
            policy = "duplicate" if target_layer else self._choose_import_conflict_policy()
            if policy is None:
                return
            count = import_elements_csv(self._project, Path(path), policy, target_layer)
            self._refresh_all()
            QMessageBox.information(self, t("CSV Imported"), f"{count} element(s) imported.")
        except Exception as exc:
            QMessageBox.critical(self, t("Import Failed"), str(exc))

    def _cmd_export_elements_excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t("Export Elements Excel"), "", "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            export_elements_excel(self._project, Path(path))
            QMessageBox.information(self, t("Excel Exported"), t("Elements exported."))
        except Exception as exc:
            QMessageBox.critical(self, t("Export Failed"), str(exc))

    def _cmd_import_elements_excel(self, target_layer: str | None = None) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("Import Elements Excel"), "", "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            policy = "duplicate" if target_layer else self._choose_import_conflict_policy()
            if policy is None:
                return
            count = import_elements_excel(self._project, Path(path), policy, target_layer)
            self._refresh_all()
            QMessageBox.information(self, t("Excel Imported"), f"{count} element(s) imported.")
        except Exception as exc:
            QMessageBox.critical(self, t("Import Failed"), str(exc))

    def _choose_new_import_layer(self) -> str | None | bool:
        """Offer new-layer mode; return False on cancel and None for current-layer mode."""
        answer = QMessageBox.question(
            self, t("Import Layer"), t("Import into a new layer?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No |
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.No:
            return None
        existing = {layer.name.casefold() for layer in self._project.layers}
        from bimap.models.layer import Layer
        while True:
            name, ok = QInputDialog.getText(self, t("New Import Layer"), t("Unique layer name:"))
            name = name.strip()
            if not ok:
                return False
            if name and name.casefold() not in existing:
                self._project.layers.append(Layer(name=name))
                return name
            QMessageBox.warning(self, t("Invalid layer"), t("Layer name must be unique and non-empty."))

    def _choose_import_conflict_policy(self) -> str | None:
        dialog = QMessageBox(self)
        dialog.setWindowTitle(t("Import Conflict"))
        dialog.setText(t("An imported element has the same ID as an existing element."))
        update = dialog.addButton(t("Update attributes"), QMessageBox.ButtonRole.AcceptRole)
        overwrite = dialog.addButton(t("Overwrite element"), QMessageBox.ButtonRole.DestructiveRole)
        duplicate = dialog.addButton(t("Duplicate with suffix"), QMessageBox.ButtonRole.ActionRole)
        dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.exec()
        button = dialog.clickedButton()
        if button == update:
            return "update_attributes"
        if button == overwrite:
            return "overwrite"
        if button == duplicate:
            return "duplicate"
        return None

    def _cmd_export_elements_geopackage(self) -> None:
        """Export all zones and keypoints as a GeoPackage."""
        path, _ = QFileDialog.getSaveFileName(
            self, t("Export Elements GeoPackage"), "", "GeoPackage (*.gpkg);;All Files (*.*)"
        )
        if not path:
            return
        if not path.lower().endswith(".gpkg"):
            path += ".gpkg"
        try:
            export_elements_geopackage(self._project, Path(path))
            QMessageBox.information(self, t("GeoPackage Exported"), f"{t('Exported')}:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, t("Export Failed"), str(exc))

    def _cmd_import_backup(self) -> None:
        """Load a project from a ZIP backup or .bimap file, replacing the current project."""
        path, _ = QFileDialog.getOpenFileName(
            self, t("Import Data Backup"),
            "", "Backup / Project files (*.bimap.zip *.zip *.bimap);;All Files (*.*)"
        )
        if not path:
            return
        reply = ask_question(
            self, t("Replace Project?"),
            t("This will replace the current project with the backup.\nUnsaved changes will be lost. Continue?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            project = import_backup(Path(path))
            self._set_project(project)
            self.statusBar().showMessage(t("Backup imported successfully."), 4000)
        except Exception as exc:
            QMessageBox.critical(self, t("Import Failed"), str(exc))

    def _cmd_save_bookmark(self) -> None:
        name, ok = QInputDialog.getText(self, t("Save Bookmark"), t("Bookmark name:"))
        if ok and name.strip():
            bm = {
                "name": name.strip(),
                "lat": self._canvas.center_lat,
                "lon": self._canvas.center_lon,
                "zoom": self._canvas.zoom,
            }
            bookmarks = getattr(self._project.map_state, "bookmarks", [])
            bookmarks.append(bm)
            self._project.mark_modified()
            self._rebuild_bookmarks_menu()

    def _rebuild_bookmarks_menu(self) -> None:
        self._bookmarks_menu.clear()
        bookmarks = getattr(self._project.map_state, "bookmarks", [])
        if not bookmarks:
            no_action = QAction("(no bookmarks)", self)
            no_action.setEnabled(False)
            self._bookmarks_menu.addAction(no_action)
            return
        for bm in bookmarks:
            act = QAction(bm["name"], self)
            lat, lon, zoom = bm["lat"], bm["lon"], bm["zoom"]
            act.triggered.connect(lambda _=False, la=lat, lo=lon, z=zoom:
                                  self._canvas.set_viewport(la, lo, z))
            self._bookmarks_menu.addAction(act)

    def _rebuild_recent_menu(self) -> None:
        self._recent_menu.clear()
        paths = self._settings.value(_RECENT_FILES_KEY, []) or []
        if not paths:
            act = QAction("(no recent files)", self)
            act.setEnabled(False)
            self._recent_menu.addAction(act)
            return
        for p in paths:
            act = QAction(p, self)
            act.triggered.connect(lambda _=False, path=p: self._open_recent(path))
            self._recent_menu.addAction(act)
        self._recent_menu.addSeparator()
        clr = QAction("Clear Recent", self)
        clr.triggered.connect(self._clear_recent)
        self._recent_menu.addAction(clr)

    def _add_recent(self, path: str) -> None:
        paths = list(self._settings.value(_RECENT_FILES_KEY, []) or [])
        if path in paths:
            paths.remove(path)
        paths.insert(0, path)
        paths = paths[:_MAX_RECENT]
        self._settings.setValue(_RECENT_FILES_KEY, paths)
        self._rebuild_recent_menu()

    def _clear_recent(self) -> None:
        self._settings.remove(_RECENT_FILES_KEY)
        self._rebuild_recent_menu()

    def _open_recent(self, path: str) -> None:
        if not self._confirm_discard():
            return
        self._load_file(path)

    def _cmd_delete_selected(self) -> None:
        selected = getattr(self._canvas._interaction, "multi_selected", [])
        if len(selected) > 1:
            self._undo_stack.push(RemoveMultipleCommand(self._project, selected, self._refresh_all))
        elif self._selected:
            self._delete_element(*self._selected)

    def _cmd_fuse_selected_lines(self) -> None:
        """Join selected lines/polylines through their closest vertices."""
        selected = getattr(self._canvas._interaction, "multi_selected", [])
        lines = [
            z for etype, eid in selected if etype == "zone"
            for z in self._project.zones
            if str(z.id) == eid and z.zone_type == ZoneType.LINE and len(z.coordinates) >= 2
        ]
        if len(lines) < 2:
            QMessageBox.information(self, t("Fuse Selected Lines"), t("Select at least two lines first."))
            return
        chain = _join_line_coordinates([list(line.coordinates) for line in lines])
        if chain is None:
            QMessageBox.warning(self, t("Fuse Selected Lines"), t("Selected lines are too far apart to join."))
            return
        fused = lines[0].model_copy(deep=True)
        fused.id = uuid4()
        fused.name = "fusion-" + "-".join(line.name for line in lines)
        fused.coordinates = chain
        self._undo_stack.push(RemoveMultipleCommand(
            self._project, [("zone", str(z.id)) for z in lines], self._refresh_all
        ))
        self._undo_stack.push(AddZoneCommand(self._project, fused, self._refresh_all))
        self._on_element_selected("zone", str(fused.id))

    def _cmd_search_location(self) -> None:
        dlg = GeocodeDialog(self)
        if dlg.exec() == dlg.DialogCode.Accepted and dlg.result:
            r = dlg.result
            self._canvas.set_viewport(r.lat, r.lon, self._canvas.zoom)

    def _on_search_requested(self, query: str) -> None:
        """Run a geocode query from the toolbar search bar in a background thread."""
        from bimap.engine.geocoding import GeocoderWorker
        worker = GeocoderWorker(query)
        worker.signals.result.connect(
            lambda r: self._canvas.set_viewport(r.lat, r.lon, self._canvas.zoom)
        )
        worker.signals.error.connect(
            lambda msg: self.statusBar().showMessage(msg, 3000)
        )
        QThreadPool.globalInstance().start(worker)

    def _cmd_clear_measurement(self) -> None:
        """Clear the current measurement overlay without changing the active tool."""
        handler = self._canvas._interaction
        handler._measure_pts.clear()
        handler._measure_latlon.clear()
        handler.request_repaint.emit()

    def _cmd_zoom_in(self) -> None:
        self._canvas.set_viewport(
            self._canvas.center_lat,
            self._canvas.center_lon,
            self._canvas.zoom + 1,
        )

    def _cmd_zoom_out(self) -> None:
        self._canvas.set_viewport(
            self._canvas.center_lat,
            self._canvas.center_lon,
            self._canvas.zoom - 1,
        )

    # ── Live Feed commands ─────────────────────────────────────────────────────

    def _push_lists(self, changes: dict, description: str, notify=None) -> None:
        """Push one undoable replacement of project lists."""
        self._undo_stack.push(PanelEditCommand(
            self._project, changes, description, notify or self._refresh_all))

    def _sync_live_feeds(self) -> None:
        """Make panel and fetcher match ``project.live_layers`` (also after undo)."""
        previous = self._live_configs
        current = {layer.id: layer.model_dump() for layer in self._project.live_layers}
        self._live_configs = current
        for layer_id in previous.keys() - current.keys():
            self._fetcher.stop(layer_id)
            self._canvas.clear_live_positions(layer_id)
            self._live_trails.pop(layer_id, None)
            self._live_panel.clear_layer(layer_id)
        self._live_panel.load_layers(self._project.live_layers)
        for layer in self._project.live_layers:
            if previous.get(layer.id) == current[layer.id]:
                continue
            if layer.visible:
                self._fetcher.start(layer)   # restarts with the new config
                self._live_panel.set_status(layer.id, "polling")
            else:
                self._fetcher.stop(layer.id)
                self._canvas.clear_live_positions(layer.id)
                self._live_panel.set_status(layer.id, "paused")
        self._update_hub()

    def _cmd_add_live_feed(self) -> None:
        dlg = LiveLayerDialog(parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            layers = [*self._project.live_layers, dlg.result_layer()]
            self._hub.show_section("live")
            self._push_lists({"live_layers": layers}, t("Add live feed"), self._sync_live_feeds)

    def _cmd_edit_live_feed(self, layer_id: str) -> None:
        existing = next(
            (l for l in self._project.live_layers if l.id == layer_id), None
        )
        if not existing:
            return
        dlg = LiveLayerDialog(layer=existing, parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            updated = dlg.result_layer()
            layers = [updated if l.id == layer_id else l for l in self._project.live_layers]
            self._push_lists({"live_layers": layers}, t("Edit live feed"), self._sync_live_feeds)

    def _cmd_toggle_live_feed(self, layer_id: str) -> None:
        if self._fetcher.is_active(layer_id):
            self._fetcher.stop(layer_id)
            self._canvas.clear_live_positions(layer_id)
            self._live_panel.set_status(layer_id, "paused")
        else:
            layer = next(
                (l for l in self._project.live_layers if l.id == layer_id), None
            )
            if layer:
                self._fetcher.start(layer)
                self._live_panel.set_status(layer_id, "polling")

    def _cmd_remove_live_feed(self, layer_id: str) -> None:
        reply = ask_question(
            self,
            t("remove_live_feed"),
            t("confirm_remove_live_feed"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        layers = [l for l in self._project.live_layers if l.id != layer_id]
        self._push_lists({"live_layers": layers}, t("Remove live feed"), self._sync_live_feeds)

    def _cmd_manage_live_feeds(self) -> None:
        """Focus the live feeds dock panel."""
        self._hub.show_section("live")

    def _on_live_positions_updated(self, layer_id: str, positions: list) -> None:
        # Cap to live_max_markers (ordered by first arriving)
        max_m = self._prefs.live_max_markers
        if max_m > 0 and len(positions) > max_m:
            positions = positions[:max_m]

        # Accumulate trail history keyed by label (or index for unlabelled markers)
        layer = next(
            (l for l in self._project.live_layers if l.id == layer_id), None
        )
        trail_len = getattr(layer, "trail_length", 0) if layer else 0
        if trail_len > 0:
            layer_trails = self._live_trails.setdefault(layer_id, {})
            for i, pos in enumerate(positions):
                marker_key = pos.get("label") or str(i)
                dq = layer_trails.setdefault(
                    marker_key, collections.deque(maxlen=trail_len)
                )
                dq.append({"lat": pos["lat"], "lon": pos["lon"]})
                pos["_trail"] = list(dq)

        self._canvas.update_live_positions(layer_id, positions)
        self._live_panel.set_status(layer_id, "live")
        self._live_panel.set_count(layer_id, len(positions))

    def _on_live_fetch_error(self, layer_id: str, error_msg: str) -> None:
        self._live_panel.set_status(layer_id, "error")
        if self._prefs.live_show_error_badge:
            self._status_bar.showMessage(
                f"[Live Feed] {error_msg}", 6000
            )

    # ── Data source commands ───────────────────────────────────────────────────

    def _cmd_ogc_browser(self) -> None:
        from bimap.ui.dialogs.ogc_browser_dialog import OgcBrowserDialog
        from bimap.ui.dialogs.data_source_dialog import DataSourceDialog as _DSD
        from bimap.models.data_source import DataSource, SourceType

        def _on_add_wfs(url: str, type_name: str) -> None:
            """Pre-fill DataSourceDialog with the discovered WFS URL."""
            ds = DataSource(
                name=url.split("/")[-1] or "WFS Layer",
                source_type=SourceType.WFS,
                connection={"url": url, "type_name": type_name, "max_features": "500"},
            )
            dlg2 = _DSD(ds, parent=self)
            if dlg2.exec() == dlg2.DialogCode.Accepted:
                self._add_data_source_from_model(dlg2.source)

        dlg = OgcBrowserDialog(on_add_wfs=_on_add_wfs, parent=self)
        dlg.exec()

    # ── WMS image layers + Identify ─────────────────────────────────────────────

    def _on_identify(self, lat: float, lon: float) -> None:
        from bimap.engine.wms_image import is_image_source
        sources = {str(ds.id): ds for ds in self._project.data_sources if is_image_source(ds)}
        items = [
            (layer.name, dict(sources[layer.source_id].connection))
            for layer in self._project.data_layers
            if layer.visible and layer.source_id in sources
            and sources[layer.source_id].connection.get("identify")
        ]
        metres_per_pixel = 156543.03392 / 2 ** self._canvas.zoom     # Web Mercator units
        for _name, conn in items:
            if conn.get("identify_scale") == "view":
                conn["identify_half"] = f"{50 * metres_per_pixel:.2f}"
        if not items:
            self.statusBar().showMessage(
                t("Identify needs an active image layer with queries (e.g. Catastro or SIGPAC)."), 6000)
            return
        if getattr(self, "_identify_dlg", None) is None:
            from bimap.ui.dialogs.identify_dialog import IdentifyDialog
            self._identify_dlg = IdentifyDialog(self)
        self._identify_dlg.start(lat, lon, items)

    def _on_identify_feature(self, source_id: str, row_index: int) -> None:
        """Identify tool over a point of a data layer: show its attributes in the viewer."""
        from bimap.data.open_data_catalog import field_label
        rows = self._canvas._data_layer_rows.get(source_id, [])
        if not 0 <= row_index < len(rows):
            return
        row = rows[row_index]
        ds = next((s for s in self._project.data_sources if str(s.id) == source_id), None)
        pairs = [(field_label(k), str(v)) for k, v in row.items()
                 if not k.startswith("_") and v not in (None, "")]
        title = str(row.get("título") or row.get("nombre") or "") or (ds.name if ds else "")
        where = f"{ds.name} · " if ds and title != ds.name else ""
        if row.get("_lat") and row.get("_lon"):
            where += f"{row['_lat']}, {row['_lon']}"
        if getattr(self, "_identify_dlg", None) is None:
            from bimap.ui.dialogs.identify_dialog import IdentifyDialog
            self._identify_dlg = IdentifyDialog(self)
        self._identify_dlg.show_record(title, where, pairs)
        self._canvas.select_data_feature(source_id, row_index)

    def _on_image_layer_error(self, source_id: str, message: str) -> None:
        name = next((ds.name for ds in self._project.data_sources if str(ds.id) == source_id), "")
        self.statusBar().showMessage(f"{name}: {message}", 8000)

    def _cmd_explore_open_data(self) -> None:
        from bimap.ui.dialogs.explore_dialog import ExploreDialog
        dlg = ExploreDialog(added=self._added_catalog_ids(), parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        if dlg.own_data_requested:
            self._cmd_add_data_source()
        elif dlg.customise_requested:
            self._cmd_open_data_catalog()
        elif dlg.selected_entry is not None:
            self._add_catalog_entry(dlg.selected_entry)

    def _find_catalog_source(self, entry) -> "DataSource | None":
        wanted = entry.build_data_source()
        return next(
            (ds for ds in self._project.data_sources
             if ds.source_type == wanted.source_type and ds.connection == wanted.connection),
            None,
        )

    def _added_catalog_ids(self) -> set[str]:
        from bimap.data.open_data_catalog import build_catalog
        return {e.id for e in build_catalog().sources if self._find_catalog_source(e)}

    def _add_catalog_entry(self, entry) -> None:
        """Add a catalogue layer (once) and move the map to where it can be seen."""
        from bimap.data.open_data_catalog import target_view
        view = target_view(
            entry.id, self._canvas.center_lat, self._canvas.center_lon, self._canvas.zoom)
        self._canvas.set_viewport(*view)   # area-limited sources download what is on screen
        existing = self._find_catalog_source(entry)
        if existing is None:
            ds = entry.build_data_source()
            self._add_data_source_from_model(ds)
            self._canvas.set_viewport(*view)   # adding may have zoomed out to the whole extent
            if ds.last_error:
                self.statusBar().showMessage(f"{ds.name}: {ds.last_error}", 8000)
                return
        if entry.build_data_source().connection.get("identify"):
            self._canvas.set_tool(ToolMode.IDENTIFY)
            self.statusBar().showMessage(t("Click on the map to see the data of that spot."), 8000)
        elif existing is not None:
            self.statusBar().showMessage(
                t("This layer is already in your project. Check that it is visible in Layers."), 8000)

    @staticmethod
    def _catalog_id_of(ds) -> str:
        from bimap.data.open_data_catalog import build_catalog
        for entry in build_catalog().sources:
            wanted = entry.build_data_source()
            if wanted.source_type == ds.source_type and wanted.connection == ds.connection:
                return entry.id
        return ""

    def _style_catalog_layer(self, entry_id: str, source_id: str) -> None:
        """Opacity and stacking order for a freshly added catalogue layer."""
        from bimap.data.open_data_catalog import LAYER_OPACITY, LAYER_STYLE, is_backdrop
        layers = self._project.data_layers
        layer = next((dl for dl in layers if dl.source_id == source_id), None)
        if layer is None:
            return
        layer.opacity = LAYER_OPACITY.get(entry_id, 1.0)
        style = LAYER_STYLE.get(entry_id)
        if style:
            from bimap.models.data_layer import ColorRule
            layer.label_template = style["label_template"]
            layer.tooltip_template = style.get("tooltip_template", "")
            layer.icon = style["icon"]
            layer.icon_size = style["icon_size"]
            layer.icon_color = style["icon_color"]
            layer.color_column = style["color_column"]
            layer.color_rules = [ColorRule(threshold=th, color=c) for th, c in style["rules"]]
        if is_backdrop(entry_id):
            layers.remove(layer)
            layers.insert(0, layer)
        self._layers_panel.refresh(self._project)
        self._canvas.update()

    def _cmd_advanced_sources(self) -> None:
        from bimap.ui.dialogs.advanced_sources_dialog import AdvancedSourcesDialog
        dlg = AdvancedSourcesDialog(self._advanced_source_actions(), parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted and dlg.selected is not None:
            dlg.selected()

    def _advanced_source_actions(self):
        return [
            (t("Your own data"), [
                (t("Add Data Source…"),
                 t("Connect a file, database, API or OGC service (WFS) as a data source"),
                 self._cmd_add_data_source),
                (t("Browse OGC Catalog…"),
                 t("Search an OGC CSW catalogue (e.g. IDEE Spain) and add WFS layers as data sources"),
                 self._cmd_ogc_browser),
                (t("Open Data Catalog…"),
                 t("Add a catalogue layer after editing its parameters"),
                 self._cmd_open_data_catalog),
            ]),
            (t("Live Feeds"), [
                (t("Add Live Feed…"),
                 t("Follow moving positions in real time (vehicles, people, devices)"),
                 self._cmd_add_live_feed),
                (t("Manage Live Feeds…"),
                 t("Edit, pause or remove the live feeds of this project"),
                 self._cmd_manage_live_feeds),
            ]),
            (t("Source Packs"), [
                (t("Import Source Pack…"),
                 t("Open a .bsp source pack file and add its entries as data sources"),
                 self._cmd_import_source_pack),
                (t("Export Source Pack…"),
                 t("Bundle selected project data sources into a shareable .bsp pack file"),
                 self._cmd_export_source_pack),
            ]),
        ]

    def _cmd_open_data_catalog(self) -> None:
        from bimap.data.open_data_catalog import build_catalog
        from bimap.ui.dialogs.source_pack_dialog import SourcePackImportDialog
        dlg = SourcePackImportDialog(
            on_add_source=self._add_data_source_from_model,
            initial_pack=build_catalog(),
            parent=self,
        )
        dlg.setWindowTitle(t("Open Data Catalog"))
        dlg.exec()

    def _cmd_import_source_pack(self) -> None:
        from bimap.ui.dialogs.source_pack_dialog import SourcePackImportDialog
        dlg = SourcePackImportDialog(
            on_add_source=self._add_data_source_from_model,
            parent=self,
        )
        dlg.exec()

    def _cmd_export_source_pack(self) -> None:
        from bimap.ui.dialogs.source_pack_dialog import SourcePackExportDialog
        if not self._project.data_sources:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(
                self,
                t("No Sources"),
                t("Add at least one data source to the project before exporting a pack."),
            )
            return
        dlg = SourcePackExportDialog(list(self._project.data_sources), parent=self)
        dlg.exec()

    def _add_data_source_from_model(self, ds: "DataSource") -> None:
        """Shared helper used by _cmd_add_data_source and OGC browser."""
        try:
            connector = build_connector(ds)
        except (ValueError, NotImplementedError) as exc:
            ds.last_error = str(exc)
            connector = None
        cmd = AddDataSourceCommand(
            self._project, ds, self._refresh_manager, connector, self._refresh_data
        )
        self._undo_stack.push(cmd)
        entry_id = self._catalog_id_of(ds)
        if entry_id:                           # catalogue layers start with their own look
            self._style_catalog_layer(entry_id, str(ds.id))
        self._hub.show_section("data")
        # Fly to extent immediately (even before data is fetched)
        self._canvas.refresh_images()          # WMS image layers draw immediately
        if connector is None:
            return
        # The service is contacted in the background: the window stays usable even if
        # the server is slow or down.
        sid = str(ds.id)
        self.statusBar().showMessage(t("Connecting to {name}…").format(name=ds.name), 4000)
        self._refresh_manager.connect_async(
            connector, lambda ext, err: self._on_source_connected(sid, ext, err))

    def _on_source_connected(self, source_id: str, extent, error: str) -> None:
        """Finish adding a source once its (background) connect() has answered."""
        ds = self._find_source(source_id)
        if ds is None:                       # removed / undone while connecting
            return
        if error:
            self._on_refresh_error(source_id, error)
            return
        if extent:
            ds.extent = extent
        tracked = ds.connection.get("viewport_bbox") == "true"
        if ds.extent and not tracked:
            self._canvas.fit_to_extent(*ds.extent)
        if tracked:
            self._on_wfs_viewport_refresh()   # fetch only what is on screen
        else:
            self._refresh_manager.refresh_now(source_id)

    def _cmd_add_data_source(self) -> None:
        dlg = DataSourceDialog(parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            self._add_data_source_from_model(dlg.source)

    def _refresh_data(self) -> None:
        """Sync every view that shows data sources."""
        self._data_panel.refresh(self._project)
        self._layers_panel.refresh(self._project)
        self._source_label.set_value(str(len(self._project.data_sources)))
        self._canvas.refresh_images()
        self._canvas.update()
        self._update_hub()

    def _cmd_edit_data_source(self, source_id: str) -> None:
        ds = self._find_source(source_id)
        if not ds:
            return
        dlg = DataSourceDialog(copy.deepcopy(ds), parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        updated = dlg.source
        try:
            connector = build_connector(updated)
        except (ValueError, NotImplementedError) as exc:
            updated.last_error = str(exc)
            connector = None
        self._undo_stack.push(EditDataSourceCommand(
            self._project, updated, self._refresh_manager, connector, self._refresh_data))
        if connector is not None:
            # RefreshWorker connects in its own thread when the connector needs it.
            self._refresh_manager.refresh_now(source_id)

    def _cmd_remove_data_source(self, source_id: str) -> None:
        ds = self._find_source(source_id)
        if not ds or ask_question(
            self,
            t("Confirm Remove"),
            t("Remove '{name}'?").format(name=ds.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        ) != QMessageBox.StandardButton.Yes:
            return
        self._undo_stack.push(RemoveDataSourceCommand(
            self._project, source_id, self._refresh_manager, self._refresh_data))

    def _on_data_layer_action(self, action: str, source_id: str) -> None:
        match action:
            case "go_to":
                self._on_fit_data_source(source_id)
            case "refresh":
                self._refresh_manager.refresh_now(source_id)
            case "remove":
                self._cmd_remove_data_source(source_id)
            case "style":
                self._cmd_style_data_layer(source_id)
            case "inspect":
                self._cmd_inspect_data_source(source_id)

    def _cmd_style_data_layer(self, source_id: str) -> None:
        """Let the user choose label, icon, size and colour thresholds of a data layer."""
        self._cmd_inspect_data_source(source_id, style_tab=True)

    def _cmd_inspect_data_source(self, source_id: str, style_tab: bool = False) -> None:
        """Data Studio: browse rows, profile columns, style the layer in one place."""
        from bimap.ui.dialogs.data_studio_dialog import DataStudioDialog
        ds = self._find_source(source_id)
        if ds is None:
            return
        layer = next((dl for dl in self._project.data_layers if dl.source_id == source_id), None)
        rows = self._canvas._data_layer_rows.get(source_id, [])
        dlg = DataStudioDialog(ds, layer, rows, parent=self, open_style=style_tab)

        def current_rows() -> list:
            return self._canvas._data_layer_rows.get(source_id, [])

        def on_arrived(sid: str, _rows: list) -> None:
            if sid == source_id and (fresh := self._find_source(source_id)) is not None:
                dlg.reload(fresh, current_rows())

        def on_started(sid: str) -> None:
            if sid == source_id:
                dlg.set_busy(True)

        def on_failed(sid: str, _message: str) -> None:
            if sid == source_id:
                dlg.set_busy(False)

        def on_edit() -> None:
            self._cmd_edit_data_source(source_id)
            if (fresh := self._find_source(source_id)) is not None:
                dlg.reload(fresh, current_rows())

        manager = self._refresh_manager
        manager.data_refreshed.connect(on_arrived)
        manager.refresh_started.connect(on_started)
        manager.refresh_error.connect(on_failed)
        dlg.refresh_requested.connect(lambda: manager.refresh_now(source_id))
        dlg.edit_requested.connect(on_edit)
        try:
            accepted = dlg.exec() == dlg.DialogCode.Accepted
        finally:
            manager.data_refreshed.disconnect(on_arrived)
            manager.refresh_started.disconnect(on_started)
            manager.refresh_error.disconnect(on_failed)
        if not accepted or layer is None:
            return
        layer = next((dl for dl in self._project.data_layers if dl.source_id == source_id), layer)
        changes = [("data_layers", str(layer.id), attr, value)
                   for attr, value in dlg.values().items() if getattr(layer, attr) != value]
        if changes:
            self._undo_stack.push(SetViewStateCommand(
                self._project, changes, t("Change layer style"), self._after_data_layer_change))
        if dlg.requested_action == "fly":
            self._on_fit_data_source(source_id)

    def _cmd_refresh_all_sources(self) -> None:
        for ds in self._project.data_sources:
            if ds.enabled:
                self._refresh_manager.refresh_now(str(ds.id))

    def _cmd_extensions(self, page: str = "forms") -> None:
        """Open the Forms window or the Extension Manager."""
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog
        element, etype = None, ""
        if self._selected and self._selected[0] in ("zone", "keypoint"):
            etype = self._selected[0]
            element = self._find_element(*self._selected)
        target = None
        if element:
            name = getattr(element, "name", "") or getattr(
                getattr(element, "info_card", None), "title", "")
            target = (etype, name or str(element.id)[:8])
        dlg = ExtensionsDialog(
            library=self._project.extension_library,
            designs=self._project.form_designs,
            elements=[*self._project.zones, *self._project.keypoints],
            target=target,
            page=page,
            learning=self._hub.learning(),
            parent=self,
        )
        if not dlg.exec():
            return
        changes = {
            attr: new_value
            for attr, new_value in (("extension_library", dlg.library),
                                    ("form_designs", dlg.designs))
            if new_value != getattr(self._project, attr)
        }
        form = next((f for f in dlg.designs if str(f.id) == dlg.assigned_form_id), None)
        extension = dlg.assigned_extension
        if not (changes or form or extension):
            return
        self._undo_stack.beginMacro(t("Edit viewers"))
        if changes:
            self._undo_stack.push(SetProjectListsCommand(
                self._project, changes, t("Edit viewers"), self._refresh_all))
        if element and form:
            eid = str(element.id)
            self._on_property_changed(etype, eid, "form_design_id", str(form.id))
            for field in form.fields:
                if field.label not in self._find_element(etype, eid).metadata:
                    self._undo_stack.push(SetMetadataCommand(
                        self._project, etype, eid, field.label,
                        field.default_value, self._notify_canvas))
        if element and extension:
            eid = str(element.id)
            self._on_property_changed(etype, eid, "extension_html", extension.html)
            self._on_property_changed(etype, eid, "extension_name", extension.name)
        self._undo_stack.endMacro()
        # Pickers in the properties panel list the new forms and templates
        current = self._find_element(etype, str(element.id)) if element else None
        if current:
            self._props_panel.show_element(current, etype)
        else:
            self._props_panel.refresh_current()

    def _cmd_show_manual(self) -> None:
        from bimap.ui.dialogs.manual_dialog import ManualDialog
        dlg = getattr(self, "_manual_dialog", None)
        if dlg is None:
            dlg = self._manual_dialog = ManualDialog(self)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _cmd_about(self) -> None:
        self._about_click_count += 1
        self._about_click_timer.start()
        if self._about_click_count >= 3:
            self._about_click_count = 0
            self._about_click_timer.stop()
            from bimap.ui.dialogs.debug_log_dialog import DebugLogDialog
            DebugLogDialog(self).exec()
            return
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<h2>{APP_NAME} v{APP_VERSION}</h2>"
            "<p>Business Intelligence Map Designer</p>"
            "<p>Open Source Based: Python, PyQt6 and OpenStreetMap.</p>"
            "<p>Developed with love by OGRGijón for the community.</p>",
        )

    def _cmd_set_language(self, lang: str) -> None:
        if lang == get_language():
            return
        self._settings.setValue("language", lang)
        QMessageBox.information(
            self,
            t("Restart required"),
            t("Language changed. Please restart MerekaiBIMAP to apply."),
        )

    def _cmd_preferences(self) -> None:
        from bimap.ui.dialogs.preferences_dialog import PreferencesDialog
        dlg = PreferencesDialog(self._prefs, self)
        if dlg.exec():
            self._apply_settings(dlg.get_settings())

    def _apply_settings(self, new_prefs: Settings) -> None:
        """Live-apply changed preferences without requiring a restart."""
        old = self._prefs
        self._prefs = new_prefs
        new_prefs.learning_mode = self._prefs.learning_mode
        save_user_settings(new_prefs)
        set_icon_font_family(new_prefs.keypoint_icon_font_family)

        # Autosave interval
        self._autosave_timer.setInterval(new_prefs.autosave_interval_ms)

        # Undo stack limit
        self._undo_stack.setUndoLimit(new_prefs.undo_stack_limit)

        # Tile provider
        if new_prefs.tile_provider != old.tile_provider:
            self._canvas.set_tile_provider(new_prefs.tile_provider)
            self._project.map_state.tile_provider = new_prefs.tile_provider

        # Scale bar / north arrow (preserve current grid state when saving other prefs)
        self._canvas.set_overlay_flags(
            new_prefs.show_scale_bar, new_prefs.show_north_arrow,
            show_grid=self._canvas._show_grid,
        )
        self._canvas.set_grid_scale(new_prefs.grid_scale)

        # Live feed network timeout
        self._fetcher.set_timeout(new_prefs.live_network_timeout_s * 1000)

        # Language — requires restart
        if new_prefs.language != old.language:
            set_language(new_prefs.language)
            QMessageBox.information(
                self,
                t("Restart required"),
                t("Language changed. Please restart MerekaiBIMAP to apply."),
            )

    def _cmd_set_delimitation(self) -> None:
        current = getattr(self._project.map_state, "delimitation_name", "")
        dlg = DelimitationDialog(current_name=current, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        if dlg.clear_mode:
            self._cmd_clear_delimitation()
            return
        result = dlg.result_item
        if not result:
            return
        poly = result.polygon if result.polygon else result.bbox_polygon()
        self._project.map_state.delimitation_name = result.name
        self._project.map_state.delimitation_polygon = poly
        self._project.mark_modified()
        self._canvas.set_viewport(result.lat, result.lon, self._canvas.zoom)
        self._canvas.update()
        self.statusBar().showMessage(f"Delimitation set: {result.name}", 4000)

    def _cmd_clear_delimitation(self) -> None:
        self._project.map_state.delimitation_polygon = None
        self._project.map_state.delimitation_name = ""
        self._project.mark_modified()
        self._canvas.update()
        self.statusBar().showMessage(t("Delimitation cleared."), 3000)

    def _cmd_goto_coords(self) -> None:
        """Open the Place by Coordinates dialog and create a keypoint or polygon zone."""
        from bimap.ui.dialogs.goto_coords_dialog import GotoCoordsDialog
        dlg = GotoCoordsDialog(self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        mode = dlg.result_mode()
        coords = dlg.result_coords()
        if not coords:
            return

        if mode == "keypoint":
            lat, lon = coords[0]
            kp = Keypoint(lat=lat, lon=lon)
            self._add_new_element(AddKeypointCommand, kp, self._notify_canvas)
            self._project.mark_modified()
            self._canvas.set_viewport(lat, lon, self._canvas.zoom)
        else:
            zone = Zone(
                zone_type=ZoneType.POLYGON,
                coordinates=[LatLon(lat=lat, lon=lon) for lat, lon in coords],
            )
            self._add_new_element(AddZoneCommand, zone, self._notify_canvas)
            self._project.mark_modified()
            # Navigate to centroid
            clat = sum(c[0] for c in coords) / len(coords)
            clon = sum(c[1] for c in coords) / len(coords)
            self._canvas.set_viewport(clat, clon, self._canvas.zoom)

    def _cmd_work_offline(self) -> None:
        """Open the offline map tile downloader dialog."""
        from bimap.ui.dialogs.offline_map_dialog import OfflineMapDialog
        OfflineMapDialog(self._canvas, self).exec()

    # ── Event handlers ─────────────────────────────────────────────────────────

    def _on_tool_selected(self, mode: str) -> None:
        self._activate_tool(ToolMode(mode))

    def _activate_tool(self, mode: ToolMode) -> None:
        """Switch tool; markers ask for their type first."""
        if mode == ToolMode.DRAW_KEYPOINT:
            self._choose_key_point_type()
        else:
            self._canvas.set_tool(mode)

    def _choose_key_point_type(self) -> None:
        """Marker library: pick one (configuring it first if wanted), then place it."""
        current = self._armed_preset.id if self._armed_preset else ""
        while True:
            dlg = TypePickerDialog(self._project, current, self)
            if dlg.exec() != QDialog.DialogCode.Accepted or dlg.choice() is None:
                # The toolbar button is already checked; put the real tool back.
                self._toolbar.set_tool(self._canvas._interaction.tool)
                return
            if dlg.choice()[0] != "configure":
                break
            current = self._configure_marker(*dlg.choice()[1:]) or current
        kind, *args = dlg.choice()
        if kind == "project":
            self._on_marker_activated(args[0])
        elif kind == "new":
            preset = args[0]
            self._on_palette_change(
                {"symbol_palette": [*self._project.symbol_palette, preset]},
                t("Add marker type"))
            self._on_marker_activated(preset.id)
        elif kind == "pack":
            self._place_from_pack(*args)
        else:
            self._armed_preset = None
            self._canvas.sticky_keypoint_tool = False
            self._canvas.set_tool(ToolMode.DRAW_KEYPOINT)
            self._toolbar.set_tool(ToolMode.DRAW_KEYPOINT)
            self.statusBar().clearMessage()

    def _import_from_pack(self, template_id: str, icon: str):
        """Add one pack marker to the project (undoable) and return it."""
        lists = snapshot_lists(self._project)
        if merge_template_into(lists, template_id, only_icon=icon).total:
            self._on_palette_change(lists, t("Add marker type"))
        return next((p for p in self._project.symbol_palette if p.icon == icon), None)

    def _place_from_pack(self, template_id: str, icon: str) -> None:
        preset = self._import_from_pack(template_id, icon)
        if preset is not None:
            self._on_marker_activated(preset.id)

    def _configure_marker(self, source: str, *args) -> str:
        """Edit a library marker (form, viewer, look); return its id."""
        preset = (self._import_from_pack(*args) if source == "pack"
                  else self._find_marker_preset(args[0]))
        if preset is None:
            return ""
        dlg = MarkerPresetDialog(self._project, preset, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            edited = dlg.preset()
            self._on_palette_change(
                {"symbol_palette": [edited if p.id == preset.id else p
                                    for p in self._project.symbol_palette]},
                t("Edit marker type"))
        return preset.id

    def manage_library(self, page: str, parent: QWidget | None = None) -> str:
        """Open the Forms / Viewer window from a settings block.

        Returns the id of the form or viewer created there, or ``""``.
        """
        from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog
        attr = "form_designs" if page == "forms" else "extension_library"
        before = {str(item.id) for item in getattr(self._project, attr)}
        dlg = ExtensionsDialog(
            library=self._project.extension_library,
            designs=self._project.form_designs,
            elements=[*self._project.zones, *self._project.keypoints],
            page=page,
            learning=self._hub.learning(),
            parent=parent or self,
        )
        if not dlg.exec():
            return ""
        value = dlg.designs if page == "forms" else dlg.library
        if value != getattr(self._project, attr):
            self._on_palette_change({attr: value}, t("Edit viewers"))
        created = [str(item.id) for item in value if str(item.id) not in before]
        return created[-1] if created else ""

    def _on_provider_changed(self, key: str) -> None:
        self._canvas.set_tile_provider(key)
        self._project.map_state.tile_provider = key

    def _on_viewport_changed(self, lat: float, lon: float, zoom: int) -> None:
        self._project.map_state.center_lat = lat
        self._project.map_state.center_lon = lon
        self._project.map_state.zoom = zoom
        self._zoom_label.set_value(str(zoom))
        # Re-fetch viewport-tracked WFS sources after pan/zoom settles
        self._wfs_viewport_debounce.start()

    def _on_wfs_viewport_refresh(self) -> None:
        """Re-fetch WFS sources that have viewport_bbox=true with the current viewport as bbox."""
        from bimap.engine.export_data import make_viewport_connector
        from bimap.engine.tile_math import pixel_to_lat_lon
        from bimap.models.data_source import SourceType

        w, h = self._canvas.width(), self._canvas.height()
        if w <= 0 or h <= 0:
            return
        clat = self._canvas.center_lat
        clon = self._canvas.center_lon
        zoom = self._canvas.zoom
        lat_tl, lon_tl = pixel_to_lat_lon(0, 0, clat, clon, zoom, w, h)
        lat_br, lon_br = pixel_to_lat_lon(w, h, clat, clon, zoom, w, h)
        min_lat = min(lat_tl, lat_br)
        max_lat = max(lat_tl, lat_br)
        min_lon = min(lon_tl, lon_br)
        max_lon = max(lon_tl, lon_br)
        for ds in getattr(self._project, "data_sources", []):
            if ds.source_type != SourceType.WFS:
                continue
            if ds.connection.get("viewport_bbox") != "true":
                continue
            connector = make_viewport_connector(
                ds, (min_lat, min_lon, max_lat, max_lon))
            self._refresh_manager.update_connector(str(ds.id), connector)
            self._refresh_manager.refresh_now(str(ds.id))

    def _on_coords_changed(self, lat: float, lon: float) -> None:
        self._coord_label.set_value(f"{lat:.5f}, {lon:.5f}")

    def _on_draw_finished(self, element_type: str, element: Any) -> None:
        if element_type == "keypoint" and self._armed_preset is not None:
            apply_preset_to_keypoint(element, self._armed_preset)
        if element_type == "keypoint":
            apply_form_defaults(element, self._project.form_designs)
            element.metadata.setdefault("lat", str(round(element.lat, 6)))
            element.metadata.setdefault("lon", str(round(element.lon, 6)))

        # Always persist dimension fields as hidden attributes (zone only)
        if element_type == "zone":
            _update_dimensions_attr(element)
            _update_zone_derived_attrs(element)
        elif element_type == "annotation":
            _update_dimension_attrs(element)
        # Persist coordinates as a hidden "geo-space" attribute AFTER potential
        # coordinate rebuild so the JSON reflects the final positions.
        _update_geo_space_attr(element)

        command_class = {
            "zone": AddZoneCommand,
            "keypoint": AddKeypointCommand,
            "annotation": AddAnnotationCommand,
        }.get(element_type)
        if command_class is None:
            return
        self._add_new_element(command_class, element, self._refresh_all)
        # Auto-select newly created element
        self._on_element_selected(element_type, str(element.id))
        if element_type == "zone" and getattr(self, "_map_book_pending", False) \
                and element.zone_type != ZoneType.LINE:
            self._map_book_pending = False
            self._canvas.set_tool(ToolMode.SELECT)
            self._toolbar.set_tool(ToolMode.SELECT)
            QTimer.singleShot(250, self._cmd_generate_map_book)

    def _on_element_selected(self, element_type: str, element_id: str) -> None:
        if not element_type or not element_id:
            self._selected = None
            self._palette_panel.set_selected_keypoint(None)
            self._keynotes_panel.select_keypoint(None)
            self._props_panel.clear()
            self._canvas.select_element("", "")
            self._layers_panel.select_element("", "")
            return
        self._selected = (element_type, element_id)
        element = self._find_element(element_type, element_id)
        self._palette_panel.set_selected_keypoint(
            element if element is not None and element_type == "keypoint" else None)
        self._keynotes_panel.select_keypoint(
            element_id if element_type == "keypoint" else None)
        if element:
            self._props_panel.show_element(element, element_type)
            self._hub.show_section("inspector", expand=False)
        self._layers_panel.select_element(element_type, element_id)
        self._canvas.select_element(element_type, element_id)

    def _on_layers_multi_select(self, items: list[tuple[str, str]]) -> None:
        """Synchronize Ctrl-click selections from the layers panel with the map."""
        self._canvas.set_multi_selected(items)
        if not items:
            return
        # Keep the properties panel useful by showing the most recently
        # selected row, while the map retains the complete multi-selection.
        element_type, element_id = items[-1]
        self._selected = (element_type, element_id)
        element = self._find_element(element_type, element_id)
        if element:
            self._props_panel.show_element(element, element_type)
            self._hub.show_section("inspector", expand=False)
        if len(items) == 1:
            self._canvas.select_element(element_type, element_id)

    def _on_data_feature_selected(self, source_id: str, row_index: int) -> None:
        """Display attributes of a selected data feature (WFS/CSV/etc.)."""
        # Fetch the row data
        rows = self._canvas._data_layer_rows.get(source_id, [])
        if row_index < 0 or row_index >= len(rows):
            return
        row_data = dict(rows[row_index])

        # Find the data source name
        ds = next((s for s in self._project.data_sources if str(s.id) == source_id), None)
        if ds:
            row_data["_source_name"] = ds.name
        else:
            row_data["_source_name"] = source_id

        # Show in properties panel
        self._props_panel.show_element(row_data, "data_feature")
        self._hub.show_section("inspector", expand=False)

    # ── Palette (drag & drop presets) ─────────────────────────────────────────

    def _on_palette_change(self, changes: dict, description: str) -> None:
        """Apply a palette / pack edit as one undoable step."""
        self._undo_stack.push(
            SetProjectListsCommand(self._project, changes, description, self._refresh_all)
        )

    def _find_marker_preset(self, preset_id: str):
        return next((p for p in self._project.symbol_palette if p.id == preset_id), None)

    def _on_preset_dropped(self, kind: str, key: str, lat: float, lon: float,
                           px: float, py: float) -> None:
        """A palette item was dropped on the map."""
        if kind == "marker":
            preset = self._find_marker_preset(key)
            if preset is not None:
                self._on_draw_finished("keypoint", keypoint_from_preset(preset, lat, lon))
        elif kind == "style":
            hit_type, hit_id = self._canvas._hit_test(px, py)
            if hit_type == "zone" and hit_id:
                self._on_preset_applied("zone", hit_id, key)
            else:
                self.statusBar().showMessage(
                    t("Drop a style onto a zone or line to apply it."), 4000)

    def _on_marker_activated(self, preset_id: str) -> None:
        """Double-click in the palette: place that marker on each map click."""
        preset = self._find_marker_preset(preset_id)
        if preset is None:
            return
        self._armed_preset = preset
        self._canvas.sticky_keypoint_tool = True
        self._canvas.set_tool(ToolMode.DRAW_KEYPOINT)
        self._toolbar.set_tool(ToolMode.DRAW_KEYPOINT)
        self._canvas.setFocus()
        self.statusBar().showMessage(
            t("Click on the map to place '{name}'. Press Esc to stop.").format(name=preset.label))

    def _on_style_activated(self, name: str) -> None:
        """Double-click on a style: apply it to the selected zone."""
        if self._selected and self._selected[0] == "zone":
            self._on_preset_applied("zone", self._selected[1], name)
        else:
            self.statusBar().showMessage(
                t("Select a zone or line first, or drag the style onto one."), 4000)

    def _on_preset_applied(self, element_type: str, element_id: str, preset_name: str) -> None:
        """Apply a named style preset to the selected zone in one undoable step."""
        if element_type != "zone":
            return
        zone = self._find_element("zone", element_id)
        if not zone:
            return
        preset = next((p for p in self._project.style_presets if p.name == preset_name), None)
        if not preset:
            return
        old = copy.deepcopy(zone)
        zone.style = copy.deepcopy(preset.zone_style)
        zone.label.style = copy.deepcopy(preset.label_style)
        new = copy.deepcopy(zone)
        self._undo_stack.push(EditZoneCommand(self._project, old, new, self._notify_canvas))
        self._project.mark_modified()

    def _on_metadata_hidden_changed(self, element_type: str, element_id: str, hidden: list) -> None:
        element = self._find_element(element_type, element_id)
        if element and hasattr(element, "metadata_hidden"):
            element.metadata_hidden = hidden
            self._project.mark_modified()

    def _on_metadata_binding_changed(self, element_type: str, element_id: str,
                                      key: str, binding: object) -> None:
        element = self._find_element(element_type, element_id)
        if element and hasattr(element, "metadata_bindings"):
            if binding is None:
                element.metadata_bindings.pop(key, None)
            else:
                element.metadata_bindings[key] = binding
            self._project.mark_modified()

    def _on_metadata_changed(self, element_type: str, element_id: str,
                              key: str, value: object) -> None:
        """Push a SetMetadataCommand for any key-value edit from the properties panel."""
        cmd = SetMetadataCommand(
            self._project, element_type, element_id,
            key, value if value is not None else None, self._notify_canvas
        )
        self._undo_stack.push(cmd)

    def _on_visibility_changed(self, element_type: str, element_id: str, visible: bool) -> None:
        element = self._find_element(element_type, element_id)
        attr = {"zone": "zones", "keypoint": "keypoints",
                "annotation": "annotations"}.get(element_type)
        if element is None or not attr or element.visible == visible:
            return
        self._push_view_state(
            [(attr, element_id, "visible", visible)], t("Change visibility"))

    def _on_data_layer_visibility_changed(self, layer_id: str, visible: bool) -> None:
        """Toggle visibility of a data layer overlay."""
        self._set_data_layer(layer_id, "visible", visible, t("Change visibility"))

    def _on_data_layer_opacity_changed(self, layer_id: str, opacity: float) -> None:
        """Update opacity of a data layer overlay."""
        self._set_data_layer(
            layer_id, "opacity", opacity, t("Change opacity"), mergeable=True)

    def _set_data_layer(self, layer_id: str, attr: str, value: object,
                        description: str, mergeable: bool = False) -> None:
        layer = next((dl for dl in self._project.data_layers if dl.id == layer_id), None)
        if layer is None or getattr(layer, attr) == value:
            return
        # Sync in place: rebuilding the tree would destroy the slider being dragged.
        self._undo_stack.push(SetViewStateCommand(
            self._project, [("data_layers", str(layer_id), attr, value)], description,
            self._after_data_layer_change, mergeable))

    def _after_data_layer_change(self) -> None:
        self._layers_panel.sync_data_layers(self._project)
        self._canvas.update()
        self._canvas.refresh_images()
        self._on_element_search_text_changed(self._search_bar.element_search_text())

    def _on_layer_visibility_changed(self, layer_name: str, visible: bool) -> None:
        """Show or hide a layer; elements keep their own checkbox state."""
        changes = [("layers", layer.name, "visible", visible)
                   for layer in self._project.layers if layer.name == layer_name]
        if visible:
            # Older files hid a layer by unchecking every element in it.
            members = [(attr, elem)
                       for attr in ("zones", "keypoints", "annotations")
                       for elem in getattr(self._project, attr)
                       if elem.layer == layer_name]
            if members and not any(elem.visible for _, elem in members):
                changes += [(attr, str(elem.id), "visible", True) for attr, elem in members]
        self._push_view_state(changes, t("Change visibility"))

    def _push_view_state(self, changes: list, description: str) -> None:
        self._undo_stack.push(SetViewStateCommand(
            self._project, changes, description, self._after_visibility_change))

    def _after_visibility_change(self) -> None:
        self._canvas.update()
        # Deferred: this can run inside the tree's own itemChanged signal.
        QTimer.singleShot(0, self._refresh_layer_tree)
        self._on_element_search_text_changed(self._search_bar.element_search_text())

    def _refresh_layer_tree(self) -> None:
        self._project.ensure_layers()
        self._layers_panel.refresh(self._project)
        self._layer_label.set_value(self._project.current_layer)

    def _ask_layer_name(self, title: str, current: str = "") -> str:
        """Prompt for a new, unused layer name; empty string means cancelled."""
        name, ok = QInputDialog.getText(self, title, t("Layer name:"), text=current)
        name = name.strip()
        if not ok or not name or name == current:
            return ""
        if any(lyr.name == name for lyr in self._project.layers):
            QMessageBox.warning(self, t("Duplicate Layer"), t("A layer named '{name}' already exists.").format(name=name))
            return ""
        return name

    def _on_layer_add_requested(self) -> None:
        name = self._ask_layer_name(t("Add Layer"))
        if not name:
            return
        from bimap.models.layer import Layer
        self._push_lists(
            {"layers": [*self._project.layers, Layer(name=name)], "active_layer": name},
            t("Add layer"))

    def _on_layer_rename_requested(self, layer_name: str) -> None:
        if layer_name == DEFAULT_LAYER:
            return
        name = self._ask_layer_name(t("Rename Layer"), layer_name)
        if not name:
            return
        changes: dict = {}
        for attr in ("layers", "zones", "keypoints", "annotations", "symbol_palette"):
            items = copy.deepcopy(getattr(self._project, attr))
            key = "name" if attr == "layers" else "layer"
            for item in items:
                if getattr(item, key) == layer_name:
                    setattr(item, key, name)
            changes[attr] = items
        if self._project.active_layer == layer_name:
            changes["active_layer"] = name
        self._push_lists(changes, t("Rename layer"))

    def _on_layer_remove_requested(self, layer_name: str) -> None:
        """Move all elements from *layer_name* to Default, then remove the layer."""
        changes: dict = {
            "layers": [l for l in self._project.layers if l.name != layer_name]}
        for attr in ("zones", "keypoints", "annotations"):
            elements = copy.deepcopy(getattr(self._project, attr))
            for elem in elements:
                if elem.layer == layer_name:
                    elem.layer = DEFAULT_LAYER
            changes[attr] = elements
        if self._project.active_layer == layer_name:
            changes["active_layer"] = DEFAULT_LAYER
        self._push_lists(changes, t("Remove layer"))

    def _on_active_layer_requested(self, layer_name: str) -> None:
        """Make *layer_name* the one new elements are drawn on."""
        if not any(lyr.name == layer_name for lyr in self._project.layers):
            return
        self._project.active_layer = layer_name
        self._project.mark_modified()
        if not self._project.layer_visible(layer_name):
            self._on_layer_visibility_changed(layer_name, True)
        # Deferred: this runs inside the tree's own click signal.
        QTimer.singleShot(0, self._refresh_layer_tree)
        self.statusBar().showMessage(
            t("New elements will be added to layer '{layer}'.").format(layer=layer_name), 4000)

    def _add_new_element(self, command_class: type, element: Any, notify) -> None:
        """Push a user-created element onto its layer, showing that layer if hidden.

        An element that already names another existing layer (a marker type
        with its own layer) keeps it; anything else goes to the active layer.
        """
        if element.layer == DEFAULT_LAYER or not any(
                lyr.name == element.layer for lyr in self._project.layers):
            element.layer = self._project.current_layer
        command = command_class(self._project, element, notify)
        if self._project.layer_visible(element.layer):
            self._undo_stack.push(command)
            return
        self._undo_stack.beginMacro(command.text())
        self._on_layer_visibility_changed(element.layer, True)
        self._undo_stack.push(command)
        self._undo_stack.endMacro()

    def _on_property_changed(self, etype: str, eid: str, field: str, value: Any) -> None:
        """Apply a property edit to the element model."""
        try:
            self._apply_property_change(etype, eid, field, value)
        except Exception as exc:  # noqa: BLE001
            import logging as _logging
            _logging.getLogger(__name__).error(
                "Property change failed: %s.%s = %r — %s", etype, field, value, exc,
                exc_info=True,
            )

    def _apply_property_change(self, etype: str, eid: str, field: str, value: Any) -> None:
        """Internal: apply a validated property edit and push an undo command."""
        element = self._find_element(etype, eid)
        if not element:
            return
        old = copy.deepcopy(element)
        try:
            _set_nested_attr(element, field, value)
        except (AttributeError, ValueError):
            return
        # When svg_fill_url changes: sync to hidden metadata attribute "__svg_background"
        if field == "svg_fill_url" and etype == "zone":
            _sync_svg_background_attr(element, str(value))
        # When geometry fields change: refresh hidden width_m / height_m / rotation_deg / radius_m attrs
        if field in ("width_m", "height_m", "rotation_deg") and etype == "zone":
            _update_dimensions_attr(element)
        # Rebuild derived attrs (area, perimeter, vertices, centroid) for any
        # spatial or geometry change on a zone.
        if etype == "zone" and field in (
            "width_m", "height_m", "radius_m", "rotation_deg", "coordinates",
        ):
            _update_zone_derived_attrs(element)
        # Persist geo-space AFTER potential coordinate rebuild (keeps extension
        # HTML in sync with the final vertex positions).
        if field in ("radius_m", "width_m", "height_m", "lat", "lon", "rotation_deg", "coordinates"):
            _update_geo_space_attr(element)
        new = copy.deepcopy(element)
        # Push edit command
        if etype == "zone":
            cmd = EditZoneCommand(self._project, old, new, self._notify_canvas)
        elif etype == "keypoint":
            cmd = EditKeypointCommand(self._project, old, new, self._notify_canvas)
        elif etype == "annotation":
            cmd = EditAnnotationCommand(self._project, old, new, self._notify_canvas)
        else:
            return
        self._undo_stack.push(cmd)

    def _on_data_refreshed(self, source_id: str, rows: list) -> None:
        is_first_load = source_id not in self._canvas._data_layer_rows
        # Apply field mappings and update runtime state
        for ds in self._project.data_sources:
            if str(ds.id) == source_id:
                self._apply_mappings(ds, rows)
                ds.last_refresh = str(__import__("datetime").datetime.now().isoformat())
                ds.last_error = ""
                ds.connection_state = "ok"
                break
        # Apply metadata key bindings
        self._apply_metadata_bindings(source_id, rows)
        self._record_sensor_history(source_id, rows)
        self._data_panel.update_source_status(source_id, "")
        self._canvas.update_data_layer_rows(source_id, rows)
        self._on_element_search_text_changed(self._search_bar.element_search_text())
        # Auto-fly to data on first load if there are coordinates
        if is_first_load:
            self._fit_canvas_to_source(source_id, rows)

    # ── Sensors ────────────────────────────────────────────────────────────────

    def _record_sensor_history(self, source_id: str, rows: list) -> None:
        """Append the fresh readings to the local log (history mode "local")."""
        from bimap.engine.sensors import SensorHistoryStore, is_sensor_source, record_local_history
        ds = self._find_source(source_id)
        if ds is None or not is_sensor_source(ds) or ds.connection.get("history_mode") != "local":
            return
        ids = [b.match_value for kp in self._project.keypoints
               for b in kp.metadata_bindings.values() if b.source_id == source_id]
        try:
            record_local_history(ds, rows, SensorHistoryStore(), ids)
        except Exception as exc:  # noqa: BLE001 - history must never break a refresh
            self.statusBar().showMessage(f"Sensor history: {exc}", 6000)

    def _cmd_add_sensors(self) -> None:
        """Wizard: source → columns → markers → history; one undo step for everything."""
        from bimap.engine.sensors import apply_sensors, build_data_source
        from bimap.ui.dialogs.sensor_wizard import SensorWizard

        pre = {eid for et, eid in getattr(self._canvas._interaction, "multi_selected", [])
               if et == "keypoint"}
        if self._selected and self._selected[0] == "keypoint":
            pre.add(self._selected[1])
        wiz = SensorWizard(list(self._project.keypoints), pre, parent=self)
        if wiz.exec() != QDialog.DialogCode.Accepted:
            return
        spec = wiz.spec()
        try:
            ds = build_data_source(spec)
        except ValueError as exc:
            QMessageBox.warning(self, t("Add sensors"), str(exc))
            return
        from bimap.secrets import move_connection_secrets
        move_connection_secrets(ds)     # keep passwords and tokens out of the project file
        changes = apply_sensors(spec, str(ds.id), wiz.assignments(), self._project.keypoints)
        self._undo_stack.beginMacro(t("Add sensors"))
        try:
            self._add_data_source_from_model(ds)
            for old, new in changes:
                self._undo_stack.push(EditKeypointCommand(
                    self._project, old, new, self._notify_canvas))
        finally:
            self._undo_stack.endMacro()
        self.statusBar().showMessage(
            t("{n} markers connected to '{name}'.").format(n=len(changes), name=ds.name), 6000)

    def _open_sensor_history(self, keypoint_id: str) -> None:
        from bimap.engine.sensors import sensors_of
        from bimap.ui.dialogs.sensor_history_dialog import SensorHistoryDialog
        kp = self._find_element("keypoint", keypoint_id)
        refs = sensors_of(kp, self._project.data_sources) if kp else []
        if not refs:
            QMessageBox.information(
                self, t("Sensor history"),
                t("This marker has no sensor. Use External Data → Add sensors…"))
            return
        SensorHistoryDialog(kp.name or t("Marker"), refs, self).exec()

    def _fit_canvas_to_rows(self, rows: list) -> None:
        """Fit the canvas viewport to the bounding box of geo-coded rows."""
        lats, lons = [], []
        for r in rows:
            try:
                if r.get("_lat") and r.get("_lon"):
                    lats.append(float(r["_lat"]))
                    lons.append(float(r["_lon"]))
            except (ValueError, TypeError):
                pass
        if not lats:
            return
        self._canvas.fit_to_extent(
            min(lats), min(lons), max(lats), max(lons)
        )

    def _fit_canvas_to_source(self, source_id: str, rows: list) -> None:
        """Fit to stored extent first, then fall back to row coordinates."""
        for ds in self._project.data_sources:
            if str(ds.id) == source_id and ds.extent:
                self._canvas.fit_to_extent(*ds.extent)
                return
        self._fit_canvas_to_rows(rows)

    def _on_fit_data_source(self, source_id: str) -> None:
        """Fly to the data extent for a specific source."""
        # Update extent from rows if already loaded
        rows = self._canvas._data_layer_rows.get(source_id, [])
        if rows:
            self._fit_canvas_to_source(source_id, rows)
        else:
            # Try stored extent first (from GetCapabilities), else trigger refresh
            ds = next((d for d in self._project.data_sources if str(d.id) == source_id), None)
            if ds and ds.extent:
                self._canvas.fit_to_extent(*ds.extent)
            else:
                # No data yet — trigger a refresh first, fly will happen on arrival
                self._refresh_manager.refresh_now(source_id)

    def _on_refresh_started(self, source_id: str) -> None:
        """Called when a background refresh begins — update UI to 'connecting' state."""
        for ds in self._project.data_sources:
            if str(ds.id) == source_id:
                ds.connection_state = "connecting"
                break
        self._data_panel.set_connecting(source_id)
        self.statusBar().showMessage(
            t("Refreshing data source…"), 0
        )

    def _on_refresh_stats(self, source_id: str, row_count: int, ms: int) -> None:
        """Store performance stats and push to the data panel."""
        for ds in self._project.data_sources:
            if str(ds.id) == source_id:
                ds.row_count = row_count
                ds.last_refresh_ms = ms
                break
        self._data_panel.set_refreshed(source_id, row_count, ms)
        self.statusBar().showMessage(
            t("{n} rows loaded in {ms} ms").format(n=row_count, ms=ms), 4000
        )

    def _apply_metadata_bindings(self, source_id: str, rows: list) -> None:
        """Update bound metadata keys on all zones and keypoints for the refreshed source."""
        elements = [*self._project.zones, *self._project.keypoints]
        for element in elements:
            bindings = getattr(element, "metadata_bindings", {})
            if not bindings:
                continue
            for key, b in bindings.items():
                if getattr(b, "source_id", "") != source_id:
                    continue
                column = getattr(b, "column", "")
                match_field = getattr(b, "match_field", "")
                match_value = getattr(b, "match_value", "{{element.name}}")
                aggregate = getattr(b, "aggregate", "first")
                # Resolve template placeholders
                resolved = (
                    match_value
                    .replace("{{element.name}}", getattr(element, "name", ""))
                    .replace("{{element.id}}", str(element.id))
                )
                if match_field:
                    matching = [r for r in rows if str(r.get(match_field, "")) == resolved]
                else:
                    matching = rows
                if not matching:
                    continue
                try:
                    if aggregate == "first":
                        value = str(matching[0].get(column, ""))
                    elif aggregate == "last":
                        value = str(matching[-1].get(column, ""))
                    elif aggregate == "count":
                        value = str(len(matching))
                    elif aggregate in ("sum", "avg"):
                        vals = [float(r.get(column, 0)) for r in matching
                                if r.get(column) not in (None, "")]
                        if vals:
                            value = str(sum(vals) if aggregate == "sum"
                                        else sum(vals) / len(vals))
                        else:
                            continue
                    else:
                        value = str(matching[0].get(column, ""))
                    element.metadata[key] = value
                except (TypeError, ValueError):
                    pass
        if elements:
            self._project.mark_modified()

    def _on_refresh_error(self, source_id: str, message: str) -> None:
        for ds in self._project.data_sources:
            if str(ds.id) == source_id:
                ds.last_error = message
                ds.connection_state = "error"
                break
        self._data_panel.update_source_status(source_id, message)
        self.statusBar().showMessage(f"Data refresh error: {message}", 6000)

    def _on_context_action(self, action: str, etype: str, eid: str) -> None:
        """Handle right-click context menu actions from the map canvas."""
        match action:
            case "fuse":
                self._cmd_fuse_selected_lines()
            case "remove":
                name = eid[:8]
                element = self._find_element(etype, eid)
                if element and hasattr(element, "name"):
                    name = element.name
                elif etype == "annotation" and element:
                    name = next(
                        (line.strip() for line in element.content.splitlines() if line.strip()),
                        "Dimension" if element.ann_type.value == "dimension" else "Annotation",
                    )
                reply = QMessageBox.question(
                    self,
                    t("Confirm Remove"),
                    t("Remove '{name}'?").format(name=name),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self._delete_element(etype, eid)
            case "edit":
                self._on_element_selected(etype, eid)
                self._hub.show_section("inspector")
                if etype == "zone":
                    self._canvas.set_tool(ToolMode.EDIT_VERTICES)
                    self._canvas._interaction.set_vertex_edit_zone(eid)
                    self.statusBar().showMessage(
                        t("Drag vertices; double-click a segment to add one; select a vertex and press Delete to remove it."),
                        6000,
                    )
            case "move_label":
                zone = self._find_element("zone", eid)
                if zone:
                    self._on_element_selected(etype, eid)
                    self._props_panel.show_label_tab()
                    self._canvas.start_move_label(zone)
                    self.statusBar().showMessage(
                        t("Drag to move the label. Press Esc to finish."))
            case "move":
                self._canvas.set_tool(ToolMode.MOVE_ELEMENT)
                self._canvas._interaction.start_move_element(etype, eid)
            case "view_metadata":
                element = self._find_element(etype, eid)
                if element:
                    name = getattr(element, "name", None) or getattr(
                        element, "info_card", None
                    ) and element.info_card.title or eid[:8]
                    metadata = getattr(element, "metadata", {})
                    dlg = MetadataViewDialog(name, etype, metadata, self)
                    dlg.exec()
            case "open_extension":
                self._open_ext_viewer(etype, eid)
            case "sensor_history":
                self._open_sensor_history(eid)
            case "edit_info":
                element = self._find_element(etype, eid)
                if element and hasattr(self._project, "form_designs"):
                    applicable = [
                        fd for fd in self._project.form_designs
                        if fd.target in ("both", etype)
                    ]
                    if not applicable:
                        return
                    own = next((fd for fd in self._project.form_designs
                                if str(fd.id) == getattr(element, "form_design_id", "")), None)
                    chosen_form = own or applicable[0]
                    if own is None and len(applicable) > 1:
                        names = [fd.name for fd in applicable]
                        name, ok = QInputDialog.getItem(
                            self, t("Edit Info"), t("Select form:"), names, 0, False
                        )
                        if not ok:
                            return
                        chosen_form = next(fd for fd in applicable if fd.name == name)
                    from bimap.ui.dialogs.form_fill_dialog import FormFillDialog
                    def _live(el: Any, key: str, val: str, _etype=etype) -> None:
                        cmd = SetMetadataCommand(
                            self._project, _etype, str(el.id), key, val, self._notify_canvas
                        )
                        self._undo_stack.push(cmd)

                    dlg = FormFillDialog(chosen_form, element, etype, self, on_change=_live)
                    if dlg.exec():
                        self._project.mark_modified()
                        self._props_panel.refresh_current()

    def _on_open_extension(self, etype: str, eid: str) -> None:
        """Handle double-click open-extension from canvas."""
        self._open_ext_viewer(etype, eid)

    def _on_multi_select(self, items: list) -> None:
        """Handle magic-wand lasso — offer batch delete and/or polygon creation."""
        n = len(items)
        lasso_zone = getattr(self._canvas._interaction, "_lasso_zone", None)

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle(t("Dynamic Zone"))
        if n > 0:
            msg_box.setText(t("{n} element(s) inside the Dynamic Zone.").format(n=n))
        else:
            msg_box.setText(t("No elements found inside Dynamic Zone."))

        btn_delete = None
        if n > 0:
            btn_delete = msg_box.addButton(
                t("🗑  Delete {n} element(s)").format(n=n),
                QMessageBox.ButtonRole.DestructiveRole,
            )
        btn_zone = msg_box.addButton(t("⬠  Create Polygon Zone"), QMessageBox.ButtonRole.ActionRole)
        msg_box.addButton(QMessageBox.StandardButton.Cancel)
        msg_box.exec()

        clicked = msg_box.clickedButton()
        if clicked == btn_delete:
            cmd = RemoveMultipleCommand(self._project, items, self._refresh_all)
            self._undo_stack.push(cmd)
        elif clicked == btn_zone and lasso_zone is not None:
            self._add_new_element(AddZoneCommand, lasso_zone, self._refresh_all)
            self._on_element_selected("zone", str(lasso_zone.id))

    def _on_selection_box(self, items: list) -> None:
        """Apply a rectangular map selection without opening the lasso dialog."""
        self._canvas.set_multi_selected(items)
        self._layers_panel.select_elements(items)
        if items:
            self._on_layers_multi_select(items)
        else:
            self._on_element_selected("", "")

    def _on_network_status_changed(self, is_online: bool) -> None:
        self._net_label.set_online(is_online)
        self._refresh_tiles_btn.setVisible(not is_online)

    def _on_element_rotated(self, etype: str, eid: str, degrees: float) -> None:
        """Apply a rotation edit pushed by the Rotate tool (one degree at a time)."""
        if etype != "zone":
            return
        zone = self._find_element("zone", eid)
        if not zone:
            return
        selected = getattr(self._canvas._interaction, "multi_selected", [])
        zone_ids = [selected_id for selected_type, selected_id in selected if selected_type == "zone"]
        if len(zone_ids) > 1:
            self._undo_stack.beginMacro(t("Rotate Selected Elements"))
            for selected_id in zone_ids:
                selected_zone = self._find_element("zone", selected_id)
                if selected_zone is None:
                    continue
                old = copy.deepcopy(selected_zone)
                selected_zone.rotation_deg = degrees % 360.0
                _update_dimensions_attr(selected_zone)
                _update_zone_derived_attrs(selected_zone)
                self._undo_stack.push(EditZoneCommand(
                    self._project, old, copy.deepcopy(selected_zone), self._notify_canvas
                ))
            self._undo_stack.endMacro()
        else:
            old = copy.deepcopy(zone)
            zone.rotation_deg = degrees % 360.0
            _update_dimensions_attr(zone)
            _update_zone_derived_attrs(zone)
            self._undo_stack.push(EditZoneCommand(self._project, old, copy.deepcopy(zone), self._notify_canvas))
        # Sync the toolbar spinbox with the arrow-key driven angle
        self._toolbar.set_rotate_angle(degrees)

    def _on_label_moved(self, zone_id: str, offset_x: float, offset_y: float) -> None:
        """Record a label drag as one undoable zone edit."""
        zone = self._find_element("zone", zone_id)
        if not zone:
            return
        new = copy.deepcopy(zone)
        new.label.offset_x, new.label.offset_y = offset_x, offset_y
        self._undo_stack.push(EditZoneCommand(
            self._project, copy.deepcopy(zone), new, self._notify_canvas))

    def _on_zone_vertices_changed(self, zone_id: str, coordinates: list[LatLon]) -> None:
        zone = self._find_element("zone", zone_id)
        if zone is None or zone.locked or zone.coordinates == coordinates:
            return
        old = copy.deepcopy(zone)
        zone.coordinates = copy.deepcopy(coordinates)
        if zone.zone_type == ZoneType.RECTANGLE:
            zone.zone_type = ZoneType.POLYGON
            zone.width_m = 0.0
            zone.height_m = 0.0
            zone.rotation_deg = 0.0
        _update_geo_space_attr(zone)
        _update_zone_derived_attrs(zone)
        self._undo_stack.push(
            EditZoneCommand(self._project, old, copy.deepcopy(zone), self._notify_canvas)
        )

    def _on_rotate_degree_from_toolbar(self, degrees: float) -> None:
        """Handle direct degree entry from the toolbar spinbox (debounced undo)."""
        handler = self._canvas._interaction
        if handler._rotate_element_type and handler._rotate_element_id:
            handler._rotate_current_deg = degrees % 360.0
            handler.request_repaint.emit()          # update visor immediately
            self._rotate_spinbox_timer.start()      # restart debounce window

    def _commit_rotate_from_spinbox(self) -> None:
        """Called by debounce timer: push one undo command for the final spinbox angle."""
        handler = self._canvas._interaction
        if handler._rotate_element_type and handler._rotate_element_id:
            handler.element_rotated.emit(
                handler._rotate_element_type,
                handler._rotate_element_id,
                handler._rotate_current_deg,
            )

    def _on_toggle_grid(self, enabled: bool) -> None:
        """Toggle the coordinate grid (precision-move overlay) on the map canvas."""
        flags = {
            "show_scale_bar": self._canvas._show_scale_bar,
            "show_north_arrow": self._canvas._show_north_arrow,
            "show_grid": enabled,
        }
        self._canvas.set_overlay_flags(**flags)

    def _on_element_move_dropped(self, etype: str, eid: str, lat: float, lon: float) -> None:
        """Push a MoveElementCommand when the user drops an element at the new position."""
        selected = getattr(self._canvas._interaction, "multi_selected", [])
        if len(selected) <= 1:
            self._undo_stack.push(
                MoveElementCommand(self._project, etype, eid, lat, lon, self._refresh_all)
            )
            return
        dragged = self._find_element(etype, eid)
        if dragged is None:
            return
        origin = self._element_center(dragged, etype)
        if origin is None:
            return
        delta_lat, delta_lon = lat - origin[0], lon - origin[1]
        self._undo_stack.beginMacro(t("Move Selected Elements"))
        for selected_type, selected_id in selected:
            element = self._find_element(selected_type, selected_id)
            center = self._element_center(element, selected_type) if element else None
            if center is None:
                continue
            self._undo_stack.push(MoveElementCommand(
                self._project, selected_type, selected_id,
                center[0] + delta_lat, center[1] + delta_lon, self._refresh_all,
            ))
        self._undo_stack.endMacro()
        # Keep geo-space and derived attrs current after the move
        element = self._find_element(etype, eid)
        if element:
            _update_geo_space_attr(element)
            if etype == "zone":
                _update_zone_derived_attrs(element)
            elif etype == "annotation":
                _update_dimension_attrs(element)
            self._project.mark_modified()

    @staticmethod
    def _element_center(element: Any, element_type: str) -> tuple[float, float] | None:
        if element_type == "zone" and element.coordinates:
            return (
                sum(point.lat for point in element.coordinates) / len(element.coordinates),
                sum(point.lon for point in element.coordinates) / len(element.coordinates),
            )
        if element_type == "keypoint":
            return element.lat, element.lon
        if element_type == "annotation" and element.anchor_lat is not None and element.anchor_lon is not None:
            return element.anchor_lat, element.anchor_lon
        return None

    def _on_add_annotation_at(self, ann_type: str, lat: float, lon: float) -> None:
        """Create a text annotation at the right-clicked map position."""
        from bimap.models.annotation import Annotation, AnnotationType, CanvasPosition
        px = self._canvas.lat_lon_to_px(lat, lon)
        ann = Annotation(
            ann_type=AnnotationType.TEXT_BOX,
            anchor_lat=lat,
            anchor_lon=lon,
            content="Text",
        )
        ann.position = CanvasPosition(x=px.x(), y=px.y(), width=120, height=40)
        self._add_new_element(AddAnnotationCommand, ann, self._refresh_all)
        self._on_element_selected("annotation", str(ann.id))

    def _on_layer_element_action(self, action: str, etype: str, eid: str) -> None:
        """Handle element actions triggered from the layers panel context menu."""
        match action:
            case "go_to":
                element = self._find_element(etype, eid)
                if element is None:
                    return
                lat = getattr(element, "lat", None)
                lon = getattr(element, "lon", None)
                if lat is None and hasattr(element, "coordinates") and element.coordinates:
                    lat = element.coordinates[0].lat
                    lon = element.coordinates[0].lon
                if lat is not None and lon is not None:
                    self._canvas.set_viewport(lat, lon, self._canvas.zoom)
            case "edit" | "remove":
                self._on_context_action(action, etype, eid)
            case "update":
                element = self._find_element(etype, eid)
                if element and getattr(element, "data_binding", None):
                    self._refresh_manager.refresh_now(str(element.data_binding.source_id))

    def _on_elements_layer_changed(self, items: list, new_layer: str) -> None:
        """Move ``(type, id)`` elements to another layer in one undo step."""
        changes: dict = {}
        count = 0
        for etype, attr in (("zone", "zones"), ("keypoint", "keypoints"),
                            ("annotation", "annotations")):
            ids = {eid for kind, eid in items if kind == etype}
            if not ids:
                continue
            elements = copy.deepcopy(getattr(self._project, attr))
            moved = [e for e in elements if str(e.id) in ids and e.layer != new_layer]
            if not moved:
                continue
            for element in moved:
                element.layer = new_layer
            changes[attr] = elements
            count += len(moved)
        if not changes:
            return
        self._push_lists(changes, t("Move to layer"))
        self._layers_panel.expand_layer(new_layer)
        message = t("Moved {n} element(s) to layer '{layer}'.").format(n=count, layer=new_layer)
        if not self._project.layer_visible(new_layer):
            message += " " + t("That layer is hidden.")
        self.statusBar().showMessage(message, 5000)

    # ── Element helpers ────────────────────────────────────────────────────────

    def _find_element(self, element_type: str, element_id: str) -> Any | None:
        try:
            uid = UUID(element_id)
        except (ValueError, AttributeError):
            return None
        match element_type:
            case "zone":
                return next((z for z in self._project.zones if z.id == uid), None)
            case "keypoint":
                return next((k for k in self._project.keypoints if k.id == uid), None)
            case "annotation":
                return next((a for a in self._project.annotations if a.id == uid), None)
        return None

    def _find_source(self, source_id: str) -> DataSource | None:
        return next((s for s in self._project.data_sources if str(s.id) == source_id), None)

    def _delete_element(self, element_type: str, element_id: str) -> None:
        try:
            uid = UUID(element_id)
        except (ValueError, AttributeError):
            return
        notify = self._refresh_all
        match element_type:
            case "zone":
                cmd = RemoveZoneCommand(self._project, uid, notify)
            case "keypoint":
                cmd = RemoveKeypointCommand(self._project, uid, notify)
            case "annotation":
                cmd = RemoveAnnotationCommand(self._project, uid, notify)
            case _:
                return
        self._undo_stack.push(cmd)
        self._selected = None
        self._props_panel.clear()

    def _register_source(self, ds: DataSource) -> None:
        try:
            connector = build_connector(ds)
            connector.connect()
            self._refresh_manager.register(ds, connector)
            if ds.refresh_mode == RefreshMode.ON_OPEN:
                self._refresh_manager.refresh_now(str(ds.id))
        except ValueError as exc:
            ds.last_error = str(exc)

    def _apply_mappings(self, ds: DataSource, rows: list[dict]) -> None:
        """Apply field mappings from *rows* to project elements."""
        for mapping in ds.field_mappings:
            try:
                uid = UUID(mapping.target_element_id)
            except (ValueError, AttributeError):
                continue
            element = self._find_element(mapping.target_element_type, str(uid))
            if not element or not rows:
                continue
            raw_value = rows[0].get(mapping.source_column)
            if mapping.transform:
                try:
                    raw_value = _safe_eval_transform(mapping.transform, raw_value)
                except Exception:
                    pass
            try:
                _set_nested_attr(element, mapping.target_property, raw_value)
            except (AttributeError, ValueError):
                pass

    def _on_keynote_selected(self, kp_id: str) -> None:
        """A row was picked in the markers list: centre on it and select it."""
        self._on_layer_element_action("go_to", "keypoint", kp_id)
        element = self._find_element("keypoint", kp_id)
        if element is not None and self._selected != ("keypoint", kp_id):
            # Same as a map click, but without switching the dock away from
            # the markers list the user is working in.
            self._selected = ("keypoint", kp_id)
            self._palette_panel.set_selected_keypoint(element)
            self._props_panel.show_element(element, "keypoint")
            self._layers_panel.select_element("keypoint", kp_id)
            self._canvas.select_element("keypoint", kp_id)
        self.statusBar().showMessage(t("Double-click a point to edit it."), 4000)

    def _renumber_keynotes(self) -> None:
        """Number the already-numbered markers 1..n in their current order
        (closes gaps and fixes duplicates) as one undo step."""
        keypoints = copy.deepcopy(self._project.keypoints)
        numbered = sorted(
            (k for k in keypoints if k.keynote_number is not None),
            key=lambda k: k.keynote_number)  # sort is stable: ties keep map order
        changed = False
        for n, kp in enumerate(numbered, start=1):
            if kp.keynote_number != n:
                kp.keynote_number = n
                changed = True
        if changed:
            self._push_lists({"keypoints": keypoints}, t("Renumber markers"))

    def _set_keynote(self, kp_id: str, number: int | None) -> None:
        keypoints = copy.deepcopy(self._project.keypoints)
        kp = next((k for k in keypoints if str(k.id) == kp_id), None)
        if kp is None or kp.keynote_number == number:
            return
        kp.keynote_number = number
        self._push_lists({"keypoints": keypoints}, t("Number marker"))

    def _assign_keynote(self, kp_id: str) -> None:
        existing = {k.keynote_number for k in self._project.keypoints}
        next_num = 1
        while next_num in existing:
            next_num += 1
        self._set_keynote(kp_id, next_num)

    def _clear_keynote(self, kp_id: str) -> None:
        self._set_keynote(kp_id, None)

    def _confirm_discard(self) -> bool:
        if self._undo_stack.isClean():
            return True
        reply = ask_question(
            self,
            t("Unsaved Changes"),
            t("You have unsaved changes. Discard them?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return reply == QMessageBox.StandardButton.Yes

    def closeEvent(self, event) -> None:
        if not self._confirm_discard():
            event.ignore()
        else:
            self.shutdown()
            event.accept()

    def shutdown(self) -> None:
        """Stop background work before Python starts destroying Qt threads."""
        if self._shutting_down:
            return
        self._shutting_down = True
        self._autosave_timer.stop()
        self._wfs_viewport_debounce.stop()
        self._rotate_spinbox_timer.stop()
        self._about_click_timer.stop()
        self._fetcher.stop_all()
        self._refresh_manager.shutdown()
        from bimap.ui.map_canvas.tile_fetcher import stop_all_tile_fetches
        stop_all_tile_fetches()


# ── Utility ────────────────────────────────────────────────────────────────────

def _hav_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in metres between two WGS-84 coordinate pairs."""
    R = 6_371_000.0
    φ1 = math.radians(lat1)
    φ2 = math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    return 2 * R * math.asin(math.sqrt(min(1.0, a)))


def _sync_svg_background_attr(element: Any, path: str) -> None:
    """Keep the hidden ``__svg_background`` metadata key in sync with ``svg_fill_url``.

    The key is added to ``metadata_hidden`` so it is invisible in the extension
    viewer (MerekaiBIMAP_DATA.metadata) by default, but extension HTML can opt-in by
    un-hiding it if needed.
    """
    _KEY = "__svg_background"
    meta: dict = getattr(element, "metadata", {})
    hidden: list = list(getattr(element, "metadata_hidden", []))
    if path:
        meta[_KEY] = path
    else:
        meta.pop(_KEY, None)
    if _KEY not in hidden:
        hidden.append(_KEY)
    element.metadata = meta
    element.metadata_hidden = hidden


def _update_geo_space_attr(element: Any) -> None:
    """Persist element coordinates as a JSON string in the hidden ``geo-space`` attribute.

    Always keeps ``geo-space`` in ``metadata_hidden`` so it does not clutter
    the extension viewer, but extension HTML can access it via MerekaiBIMAP_DATA if needed.
    """
    _KEY = "geo-space"
    meta: dict = dict(getattr(element, "metadata", {}))
    hidden: list = list(getattr(element, "metadata_hidden", []))
    # Build geo payload
    if hasattr(element, "coordinates"):
        coords = element.coordinates
        if coords:
            geo = [{
                "lat": round(c.lat, 7),
                "lon": round(c.lon, 7),
            } for c in coords]
            meta[_KEY] = json.dumps(geo, separators=(",", ":"))
        else:
            meta.pop(_KEY, None)
    elif hasattr(element, "lat") and hasattr(element, "lon"):
        meta[_KEY] = json.dumps(
            {"lat": round(element.lat, 7), "lon": round(element.lon, 7)},
            separators=(",", ":"),
        )
    else:
        return
    if _KEY not in hidden:
        hidden.append(_KEY)
    element.metadata = meta
    element.metadata_hidden = hidden


def _update_dimension_attrs(element: Any) -> None:
    """Store visible endpoints and formatted distance for a dimension annotation."""
    if getattr(element, "ann_type", None).value != "dimension":
        return
    values = (
        element.dimension_start_lat,
        element.dimension_start_lon,
        element.dimension_end_lat,
        element.dimension_end_lon,
    )
    if any(value is None for value in values):
        return
    distance = _haversine_m(
        element.dimension_start_lat,
        element.dimension_start_lon,
        element.dimension_end_lat,
        element.dimension_end_lon,
    )
    from_point = f"({element.dimension_start_lat:.7f}, {element.dimension_start_lon:.7f})"
    to_point = f"({element.dimension_end_lat:.7f}, {element.dimension_end_lon:.7f})"
    distance_text = _format_distance_m(distance)
    element.metadata.update({
        "from_point": from_point,
        "to_point": to_point,
        "from_lat": f"{element.dimension_start_lat:.7f}",
        "from_lon": f"{element.dimension_start_lon:.7f}",
        "to_lat": f"{element.dimension_end_lat:.7f}",
        "to_lon": f"{element.dimension_end_lon:.7f}",
        "dimension": distance_text,
        "distance": distance_text,
    })


def _update_dimensions_attr(element: Any) -> None:
    """Keep hidden metadata attributes ``width_m``, ``height_m``, and
    ``rotation_deg`` in sync with the corresponding model fields on zones.

    These are stored individually (not as JSON) so extension HTML can easily
    read them as plain numbers.  All three keys are added to
    ``metadata_hidden`` so they don't clutter the extension viewer.
    """
    _KEYS = ("width_m", "height_m", "rotation_deg")
    meta: dict = dict(getattr(element, "metadata", {}))
    hidden: list = list(getattr(element, "metadata_hidden", []))
    changed = False
    for key in _KEYS:
        val = getattr(element, key, None)
        if val is not None:
            meta[key] = str(round(float(val), 6))
            if key not in hidden:
                hidden.append(key)
            changed = True
    if changed:
        element.metadata = meta
        element.metadata_hidden = hidden


def _update_zone_derived_attrs(element: Any) -> None:
    """Recompute all geometry-derived attributes of a Zone and persist them
    as hidden metadata so extension HTML and data bindings can read them.

    Derived attrs written (all hidden):
        area_m2, perimeter_m, vertex_count, centroid_lat, centroid_lon

    For RECTANGLE zones with explicit width_m / height_m set, the
    ``coordinates`` list is rebuilt from the centroid + dimensions + rotation
    so that rendered vertices always match the numeric fields.
    """
    zone_type_str = str(getattr(element, "zone_type", ""))
    coords = list(getattr(element, "coordinates", []) or [])
    width_m: float = float(getattr(element, "width_m", 0) or 0)
    height_m: float = float(getattr(element, "height_m", 0) or 0)
    radius_m: float = float(getattr(element, "radius_m", 0) or 0)
    rotation_deg: float = float(getattr(element, "rotation_deg", 0) or 0)

    # ── 0. For RECTANGLE with missing dimensions, derive from vertices ───── #
    if zone_type_str == str(ZoneType.RECTANGLE) and len(coords) >= 4 and (width_m == 0 or height_m == 0):
        _w = _hav_m(coords[0].lat, coords[0].lon, coords[1].lat, coords[1].lon)
        _h = _hav_m(coords[1].lat, coords[1].lon, coords[2].lat, coords[2].lon)
        if width_m == 0 and _w > 0:
            element.width_m = _w
            width_m = _w
        if height_m == 0 and _h > 0:
            element.height_m = _h
            height_m = _h

    # ── 1. Rebuild rectangle coordinates from dimensions ─────────────────── #
    if zone_type_str == str(ZoneType.RECTANGLE) and width_m > 0 and height_m > 0 and coords:
        # Centroid of existing vertices
        c_lat = sum(c.lat for c in coords) / len(coords)
        c_lon = sum(c.lon for c in coords) / len(coords)
        # Angular half-extents
        hl = height_m / 2.0 / 111_320.0                                # Δlat
        wl = width_m  / 2.0 / (111_320.0 * math.cos(math.radians(c_lat)) + 1e-12)  # Δlon
        # Unrotated corners in (Δlat, Δlon) relative to centroid
        offsets = [
            ( hl, -wl),  # NW
            ( hl,  wl),  # NE
            (-hl,  wl),  # SE
            (-hl, -wl),  # SW
        ]
        # Apply rotation around centroid
        if rotation_deg != 0.0:
            rad = math.radians(rotation_deg)
            cos_r, sin_r = math.cos(rad), math.sin(rad)
            # Convert to equal-scale metres, rotate, convert back
            cos_lat = math.cos(math.radians(c_lat)) + 1e-12
            rotated = []
            for dlat, dlon in offsets:
                mx = dlon * cos_lat * 111_320.0   # local east metres
                my = dlat * 111_320.0              # local north metres
                rx = mx * cos_r - my * sin_r
                ry = mx * sin_r + my * cos_r
                rotated.append(LatLon(lat=c_lat + ry / 111_320.0,
                                      lon=c_lon + rx / (cos_lat * 111_320.0)))
            element.coordinates = rotated
            coords = rotated
        else:
            new_coords = [LatLon(lat=c_lat + dlat, lon=c_lon + dlon) for dlat, dlon in offsets]
            element.coordinates = new_coords
            coords = new_coords

    # ── 2. Compute centroid ───────────────────────────────────────────────── #
    if zone_type_str == str(ZoneType.CIRCLE) and coords:
        c_lat, c_lon = coords[0].lat, coords[0].lon
    elif coords:
        c_lat = sum(c.lat for c in coords) / len(coords)
        c_lon = sum(c.lon for c in coords) / len(coords)
    else:
        return  # nothing to compute

    # ── 3. Compute area ───────────────────────────────────────────────────── #
    if zone_type_str == str(ZoneType.CIRCLE):
        area_m2 = math.pi * radius_m ** 2
    elif len(coords) >= 3:
        R = 6_371_000.0
        n = len(coords)
        total = 0.0
        for i in range(n):
            lat1 = math.radians(coords[i].lat)
            lat2 = math.radians(coords[(i + 1) % n].lat)
            dlon = math.radians(coords[(i + 1) % n].lon - coords[i].lon)
            total += dlon * (2 + math.sin(lat1) + math.sin(lat2))
        area_m2 = abs(total) * R * R / 2.0
    else:
        area_m2 = 0.0

    # ── 4. Compute perimeter ──────────────────────────────────────────────── #
    if zone_type_str == str(ZoneType.CIRCLE):
        perimeter_m = 2 * math.pi * radius_m
    elif len(coords) >= 2:
        R = 6_371_000.0
        perimeter_m = 0.0
        n = len(coords)
        for i in range(n):
            c1, c2 = coords[i], coords[(i + 1) % n]
            φ1, φ2 = math.radians(c1.lat), math.radians(c2.lat)
            Δφ = math.radians(c2.lat - c1.lat)
            Δλ = math.radians(c2.lon - c1.lon)
            a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
            perimeter_m += 2 * R * math.asin(math.sqrt(min(1.0, a)))
    else:
        perimeter_m = 0.0

    # ── 5. Write hidden metadata ──────────────────────────────────────────── #
    _DERIVED = {
        "shape_type":   zone_type_str.split(".")[-1],          # "circle", "rectangle", "polygon"
        "area_m2":      f"{area_m2:.2f}",
        "perimeter_m":  f"{perimeter_m:.2f}",
        "vertex_count": str(len(coords)),
        "centroid_lat": f"{c_lat:.7f}",
        "centroid_lon": f"{c_lon:.7f}",
        "layer":        str(getattr(element, "layer", "Default") or "Default"),
    }
    if zone_type_str == str(ZoneType.CIRCLE):
        _DERIVED["radius_m"] = f"{radius_m:.2f}"
    meta: dict = dict(getattr(element, "metadata", {}))
    hidden: list = list(getattr(element, "metadata_hidden", []))
    for key, val in _DERIVED.items():
        meta[key] = val
        if key not in hidden:
            hidden.append(key)
    element.metadata = meta
    element.metadata_hidden = hidden
    # Dimension fields may have been derived from the current vertices above;
    # sync them after that derivation so width_m/height_m are persisted too.
    _update_dimensions_attr(element)
