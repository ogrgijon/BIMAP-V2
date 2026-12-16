"""Toolbar components: tools toolbar (MapToolbar) + status-bar search controls."""

from __future__ import annotations

from PyQt6.QtCore import QModelIndex, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QIcon, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
    QCompleter,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QToolBar,
    QToolButton,
    QWidget,
)

from bimap.config import TILE_PROVIDERS
from bimap.i18n import t
from bimap.ui._utils import create_help_button, show_help_dialog
from bimap.ui.map_canvas.interaction import ToolMode

# ── Stylesheets ──────────────────────────────────────────────────────────────

_TOOLBAR_QSS = """
QToolBar {
    background: #3A3A3C;
    border: none;
    border-bottom: 1px solid #505050;
    spacing: 2px;
    padding: 2px 6px;
}
QToolBar::separator {
    width: 1px;
    background: #505050;
    margin: 4px 3px;
}
QToolButton {
    background: transparent;
    border: none;
    border-bottom: 3px solid transparent;
    color: #C8C8C8;
    font-size: 18px;
    min-width: 36px;
    max-width: 36px;
    min-height: 36px;
    max-height: 36px;
    padding: 0px;
    margin: 0px;
    text-align: center;
}
QToolButton:hover {
    color: #FFFFFF;
    background: #4A4A4E;
}
QToolButton:checked {
    color: #FFFFFF;
    border-bottom: 3px solid #007ACC;
    background: rgba(0, 122, 204, 0.20);
}
QToolButton:pressed {
    background: #094771;
    color: #FFFFFF;
}
"""

# Controls embedded in the blue status bar: translucent white on the bar colour,
# turning solid white while the user is typing.
_SEARCH_BAR_QSS = """
QLineEdit, QComboBox, QToolButton {
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 4px;
    color: #FFFFFF;
    font-size: 11px;
    min-height: 18px;
    max-height: 18px;
    padding: 0px 8px;
}
QLineEdit { placeholder-text-color: rgba(255, 255, 255, 0.80); }
QLineEdit:hover, QComboBox:hover, QToolButton:hover {
    background: rgba(255, 255, 255, 0.28);
    border-color: #FFFFFF;
}
QToolButton { padding: 0px 12px; }
QToolButton:pressed { background: #005A9E; }
QComboBox QAbstractItemView {
    background: #2D2D2D;
    color: #D4D4D4;
    selection-background-color: #007ACC;
}
"""


# Set on the widget itself while focused: a ``:focus`` rule in the parent sheet
# does not update the placeholder colour.
_FOCUSED_INPUT_QSS = """
QLineEdit {
    background: #FFFFFF;
    border-color: #FFFFFF;
    color: #1E1E1E;
    placeholder-text-color: #6A6A6A;
    selection-background-color: #007ACC;
    selection-color: #FFFFFF;
}
"""


class _ExpandingLineEdit(QLineEdit):
    """Line edit that grows slightly while it has the keyboard focus."""

    COLLAPSED_WIDTH = 200
    EXPANDED_WIDTH = 300

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFixedWidth(self.COLLAPSED_WIDTH)
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(140)
        self._animation.valueChanged.connect(lambda width: self.setFixedWidth(int(width)))

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.setStyleSheet(_FOCUSED_INPUT_QSS)
        self._resize_to(self.EXPANDED_WIDTH)

    def focusOutEvent(self, event) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self.setStyleSheet("")
        self._resize_to(self.COLLAPSED_WIDTH)

    def _resize_to(self, width: int) -> None:
        self._animation.stop()
        self._animation.setStartValue(self.width())
        self._animation.setEndValue(width)
        self._animation.start()


# ── Status-bar building blocks ───────────────────────────────────────────────


def status_separator() -> QFrame:
    """Thin vertical rule between status-bar groups."""
    line = QFrame()
    line.setObjectName("statusSeparator")
    line.setFixedSize(1, 14)
    return line


class StatusField(QLabel):
    """Status-bar read-out: a muted caption followed by its value."""

    def __init__(self, caption: str, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._caption = caption
        self.setContentsMargins(4, 0, 4, 0)
        self.set_value(value)

    def set_value(self, value: str) -> None:
        text = f"<span style='color:#BFE0F7'>{self._caption}</span>"
        if value:
            text += f"&nbsp;&nbsp;{value}"
        self.setText(text)


class NetworkIndicator(QLabel):
    """Coloured dot plus the current connectivity state."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setContentsMargins(4, 0, 4, 0)
        self.set_online(True)

    def set_online(self, is_online: bool) -> None:
        color = "#8CF5A0" if is_online else "#FFC266"
        text = t("Online") if is_online else t("Offline")
        self.setText(f"<span style='color:{color}'>●</span>&nbsp;&nbsp;{text}")


# ── SearchBar ────────────────────────────────────────────────────────────────


class SearchBar(QWidget):
    """
    Status-bar controls:
      • Geocoder search input + Search button
      • Tile provider selector

    It also owns the map element attribute search (autocomplete), whose input is
    hosted by MapToolbar.

    Signals
    -------
    search_requested(str)
    element_search_text_changed(str)
    element_search_requested(object)
    tile_provider_changed(str)
    """

    search_requested = pyqtSignal(str)
    element_search_text_changed = pyqtSignal(str)
    element_search_requested = pyqtSignal(object)
    tile_provider_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet(_SEARCH_BAR_QSS)
        # Keep the natural width: on wide windows the spare room must not open
        # gaps between a caption and its control.
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # ── Geocoder ──────────────────────────────────────────────────────── #
        self._search_edit = _ExpandingLineEdit()
        self._search_edit.setPlaceholderText("🔍  " + t("Search location…"))
        self._search_edit.returnPressed.connect(self._emit_search)
        layout.addWidget(self._search_edit)

        btn_search = QToolButton(self)
        btn_search.setText(t("Search"))
        btn_search.setToolTip(t("Search location (Enter)"))
        btn_search.clicked.connect(self._emit_search)
        layout.addWidget(btn_search)

        # ── Tile provider ─────────────────────────────────────────────────── #
        layout.addSpacing(6)
        layout.addWidget(status_separator())
        layout.addSpacing(6)
        layout.addWidget(StatusField(t("Map")))
        self._provider_combo = QComboBox()
        self._provider_combo.setToolTip(t("Tile provider"))
        for key, info in TILE_PROVIDERS.items():
            self._provider_combo.addItem(info["label"], key)
        self._provider_combo.currentIndexChanged.connect(
            lambda: self.tile_provider_changed.emit(self._provider_combo.currentData())
        )
        layout.addWidget(self._provider_combo)

        # ── Map element search (displayed by MapToolbar.add_right_widget) ─── #
        self._element_search_edit = QLineEdit()
        self._element_search_edit.setPlaceholderText(t("Search map attributes…"))
        self._element_search_edit.setToolTip(t("Search map attributes and element values"))
        self._element_search_edit.setMinimumWidth(220)
        self._element_search_edit.setMaximumWidth(320)
        self._element_search_edit.setStyleSheet(
            "font-size: 12px; padding: 4px 8px;"
            "background:#3C3C3C; color:#D4D4D4;"
            "border:1px solid #555; border-radius:3px;"
        )
        self._element_suggestion_model = QStandardItemModel(self)
        self._element_completer = QCompleter(self._element_suggestion_model, self)
        self._element_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._element_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._element_completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._element_search_edit.setCompleter(self._element_completer)
        self._element_search_edit.textEdited.connect(self.element_search_text_changed)
        self._element_completer.activated[QModelIndex].connect(
            self._on_element_suggestion_activated
        )

    @property
    def element_search_widget(self) -> QLineEdit:
        return self._element_search_edit

    def set_tile_provider(self, key: str) -> None:
        idx = self._provider_combo.findData(key)
        if idx >= 0:
            self._provider_combo.blockSignals(True)
            self._provider_combo.setCurrentIndex(idx)
            self._provider_combo.blockSignals(False)

    def _emit_search(self) -> None:
        query = self._search_edit.text().strip()
        if query:
            self.search_requested.emit(query)

    def element_search_text(self) -> str:
        return self._element_search_edit.text()

    def set_element_search_suggestions(self, suggestions: list[tuple[str, object]]) -> None:
        self._element_suggestion_model.clear()
        for label, target in suggestions:
            item = QStandardItem(label)
            item.setData(target, Qt.ItemDataRole.UserRole)
            self._element_suggestion_model.appendRow(item)

        query = self._element_search_edit.text()
        if query and suggestions:
            self._element_completer.setCompletionPrefix(query)
            self._element_completer.complete()
        else:
            self._element_completer.popup().hide()

    def _on_element_suggestion_activated(self, index: QModelIndex) -> None:
        target = index.data(Qt.ItemDataRole.UserRole)
        if target is not None:
            self.element_search_requested.emit(target)


# ── MapToolbar (VS Code Activity Bar) ────────────────────────────────────────


class MapToolbar(QToolBar):
    """
    VS Code-style narrow vertical activity bar (left side).

    Sections:
      • Navigate  — Select / Pan / Lasso
      • Create    — polygon, rectangle, circle, pin, text
      • (bottom)  — Import, Print/PDF

    Signals
    -------
    tool_selected(str)  — ToolMode value emitted on tool activation
    import_requested()
    print_requested()
    """

    tool_selected = pyqtSignal(str)
    import_requested = pyqtSignal()
    print_requested = pyqtSignal()
    zoom_in_requested = pyqtSignal()
    zoom_out_requested = pyqtSignal()
    toggle_grid_requested = pyqtSignal(bool)
    # Emitted when the user types a degree value into the rotate spinbox
    rotate_degree_changed = pyqtSignal(float)

    # Navigate: selection and pan.
    _NAVIGATE_TOOLS_PRIMARY: list[tuple[str, str, ToolMode]] = [
        ("⬡", "Select / move elements", ToolMode.SELECT),
        ("✋", "Pan the map", ToolMode.PAN),
        ("ⓘ", "Identify: click a marker to open its viewer, double-click to open its form; "
              "click a parcel / feature on an active image layer to see its data", ToolMode.IDENTIFY),
    ]
    _ROTATE_MOVE_TOOLS: list[tuple[str, str, ToolMode]] = [
        ("↻", "Rotate zone (click zone, then ↑/↓ to rotate 1° at a time)", ToolMode.ROTATE_ELEMENT),
        ("✥", "Move element (click to pick, click to drop)", ToolMode.MOVE_ELEMENT),
    ]
    _LASSO_TOOL: tuple[str, str, ToolMode] = (
        "✦", "Dynamic Selector", ToolMode.MAGIC_WAND
    )
    _MEASURE_TOOL: tuple[str, str, ToolMode] = (
        "\U0001f4cf", "Measure distance on map (click points, Esc to clear)", ToolMode.MEASURE
    )
    _DIMENSION_TOOL: tuple[str, str, ToolMode] = (
        "↔", "Place a persistent dimension (click two points)", ToolMode.DIMENSION
    )
    _CREATE_TOOLS: list[tuple[str, str, ToolMode]] = [
        ("⬠", "Draw polygon zone", ToolMode.DRAW_POLYGON),
        ("╱", "Draw line (click start, click end)", ToolMode.DRAW_LINE),
        ("⤢", "Draw polyline (click points, double-click to finish)", ToolMode.DRAW_POLYLINE),
        ("▭", "Draw rectangle zone", ToolMode.DRAW_RECTANGLE),
        ("◯", "Draw circle zone", ToolMode.DRAW_CIRCLE),
        ("📍", "Place marker", ToolMode.DRAW_KEYPOINT),
        ("T", "Place text annotation", ToolMode.DRAW_TEXT),
    ]
    _TOOL_SHORTCUTS: dict[ToolMode, str] = {
        ToolMode.SELECT: "C",
        ToolMode.PAN: "H",
        ToolMode.ROTATE_ELEMENT: "R",
        ToolMode.MOVE_ELEMENT: "G",
        ToolMode.EDIT_VERTICES: "V",
        ToolMode.MAGIC_WAND: "L",
        ToolMode.MEASURE: "M",
        ToolMode.IDENTIFY: "I",
        ToolMode.DIMENSION: "D",
        ToolMode.DRAW_POLYGON: "P",
        ToolMode.DRAW_LINE: "L",
        ToolMode.DRAW_POLYLINE: "Ctrl+L",
        ToolMode.DRAW_RECTANGLE: "B",
        ToolMode.DRAW_CIRCLE: "O",
        ToolMode.DRAW_KEYPOINT: "K",
        ToolMode.DRAW_TEXT: "T",
    }

    # Tooltips are translated at widget-creation time via t().

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Activity", parent)
        self.setMovable(False)
        self.setFloatable(False)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.setStyleSheet(_TOOLBAR_QSS)

        self._tool_actions: dict[ToolMode, QAction] = {}
        self._group = QActionGroup(self)
        self._group.setExclusive(True)

        # ── Navigate: primary (Select / Pan) ──────────────────────────────── #
        for symbol, tooltip, mode in self._NAVIGATE_TOOLS_PRIMARY:
            act = QAction(symbol, self)
            act.setToolTip(self._tool_tooltip(tooltip, mode))
            act.setCheckable(True)
            act.setData(mode)
            act.triggered.connect(
                lambda checked, m=mode: (
                    self.tool_selected.emit(m),
                    self._rotate_container.setVisible(False),
                )
            )
            self._group.addAction(act)
            self.addAction(act)
            self._tool_actions[mode] = act

        # ── Navigate: Rotate + Move (no separator from primary) ───────────── #
        for symbol, tooltip, mode in self._ROTATE_MOVE_TOOLS:
            act = QAction(symbol, self)
            act.setToolTip(self._tool_tooltip(tooltip, mode))
            act.setCheckable(True)
            act.setData(mode)
            act.triggered.connect(
                lambda checked, m=mode: (
                    self.tool_selected.emit(m),
                    self._rotate_container.setVisible(m == ToolMode.ROTATE_ELEMENT),
                )
            )
            self._group.addAction(act)
            self.addAction(act)
            self._tool_actions[mode] = act

        # ── Rotate degree spinbox (hidden unless ROTATE_ELEMENT is active) ─── #
        self._rotate_container = QWidget(self)
        _rot_hbox_layout = QHBoxLayout(self._rotate_container)
        _rot_hbox_layout.setContentsMargins(2, 0, 2, 0)
        _rot_hbox_layout.setSpacing(2)
        self._rotate_spinbox = QDoubleSpinBox()
        self._rotate_spinbox.setRange(0.0, 359.9)
        self._rotate_spinbox.setDecimals(1)
        self._rotate_spinbox.setSuffix("°")
        self._rotate_spinbox.setWrapping(True)
        self._rotate_spinbox.setMinimumWidth(78)
        self._rotate_spinbox.setMaximumWidth(78)
        self._rotate_spinbox.setToolTip(t("Rotation angle — type a value or use ↑/↓ on the map"))
        self._rotate_spinbox.setStyleSheet(
            "QDoubleSpinBox { background:#3C3C3C; color:#D4D4D4;"
            " border:1px solid #555; border-radius:3px; padding:2px 4px; font-size:11px; }"
        )
        self._rotate_spinbox.valueChanged.connect(
            lambda v: self.rotate_degree_changed.emit(v)
        )
        _rot_hbox_layout.addWidget(self._rotate_spinbox)
        self._rotate_container.setVisible(False)
        self.addWidget(self._rotate_container)

        # ── Separator before Dynamic Selector (lasso) ─────────────────────── #
        self.addSeparator()

        # ── Lasso (Dynamic Selector) ──────────────────────────────────────── #
        symbol, tooltip, mode = self._LASSO_TOOL
        act = QAction(symbol, self)
        act.setToolTip(self._tool_tooltip(tooltip, mode))
        act.setCheckable(True)
        act.setData(mode)
        act.triggered.connect(
            lambda checked, m=mode: (
                self.tool_selected.emit(m),
                self._rotate_container.setVisible(False),
            )
        )
        self._group.addAction(act)
        self.addAction(act)
        self._tool_actions[mode] = act

        # ── Measure tool ──────────────────────────────────────────────────── #
        symbol, tooltip, mode = self._MEASURE_TOOL
        act = QAction(symbol, self)
        act.setToolTip(self._tool_tooltip(tooltip, mode))
        act.setCheckable(True)
        act.setData(mode)
        act.triggered.connect(
            lambda checked, m=mode: (
                self.tool_selected.emit(m),
                self._rotate_container.setVisible(False),
            )
        )
        self._group.addAction(act)
        self.addAction(act)
        self._tool_actions[mode] = act

        # ── Persistent dimension tool ───────────────────────────────────────
        symbol, tooltip, mode = self._DIMENSION_TOOL
        act = QAction(symbol, self)
        act.setToolTip(self._tool_tooltip(tooltip, mode))
        act.setCheckable(True)
        act.setData(mode)
        act.triggered.connect(
            lambda checked, m=mode: (
                self.tool_selected.emit(m),
                self._rotate_container.setVisible(False),
            )
        )
        self._group.addAction(act)
        self.addAction(act)
        self._tool_actions[mode] = act

        self.addSeparator()

        # ── Create ────────────────────────────────────────────────────────── #
        for symbol, tooltip, mode in self._CREATE_TOOLS:
            act = QAction(symbol, self)
            act.setToolTip(self._tool_tooltip(tooltip, mode))
            act.setCheckable(True)
            act.setData(mode)
            act.triggered.connect(
                lambda checked, m=mode: (
                    self.tool_selected.emit(m),
                    self._rotate_container.setVisible(False),
                )
            )
            self._group.addAction(act)
            self.addAction(act)
            self._tool_actions[mode] = act

        self.addSeparator()

        # ── Grid precision-move toggle ────────────────────────────────────── #
        act_grid = QAction("⊞", self)
        act_grid.setToolTip(t("Toggle coordinate grid (precision move)"))
        act_grid.setCheckable(True)
        act_grid.toggled.connect(self.toggle_grid_requested)
        self.addAction(act_grid)

        # ── Utility actions ────────────────────────────────────────────────── #
        act_import = QAction("⤓", self)
        act_import.setToolTip(t("Import GeoJSON…"))
        act_import.triggered.connect(self.import_requested)
        self.addAction(act_import)

        act_print = QAction("⎙", self)
        act_print.setToolTip(t("Print / Export PDF…"))
        act_print.triggered.connect(self.print_requested)
        self.addAction(act_print)

        help_button = create_help_button(self, self._show_help)
        help_button.setIcon(QIcon())  # text glyph, styled like the other tools
        help_button.setText("?")
        self.addWidget(help_button)

        # ── Spacer — pushes right-side items to the right ────────────────── #
        spacer = QWidget()
        spacer.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.addWidget(spacer)
        # Right-side widgets are inserted before this action.
        self._right_anchor = self.addSeparator()
        self._right_anchor.setVisible(False)

        # ── Zoom ──────────────────────────────────────────────────────────── #
        for symbol, tooltip, signal in (
            ("＋", "Zoom in  [ + ]", self.zoom_in_requested),
            ("－", "Zoom out  [ - ]", self.zoom_out_requested),
        ):
            act = QAction(symbol, self)
            act.setToolTip(t(tooltip))
            act.triggered.connect(signal)
            self.addAction(act)

        # Default tool
        self._tool_actions[ToolMode.PAN].setChecked(True)

    def add_right_widget(self, widget: QWidget) -> None:
        """Place *widget* at the start of the right-hand group."""
        self.insertWidget(self._right_anchor, widget)

    def _show_help(self) -> None:
        show_help_dialog(self, t("Application Help"), t("Map tools help"))

    @classmethod
    def _tool_tooltip(cls, text: str, mode: ToolMode) -> str:
        shortcut = cls._TOOL_SHORTCUTS.get(mode)
        return f"{t(text)} [{shortcut}]" if shortcut else t(text)

    def set_tool(self, mode: ToolMode) -> None:
        action = self._tool_actions.get(mode)
        if action:
            action.setChecked(True)
        else:
            self._group.setExclusive(False)
            for tool_action in self._tool_actions.values():
                tool_action.setChecked(False)
            self._group.setExclusive(True)
        self._rotate_container.setVisible(mode == ToolMode.ROTATE_ELEMENT)

    def set_rotate_angle(self, degrees: float) -> None:
        """Update the rotate spinbox without re-emitting rotate_degree_changed."""
        self._rotate_spinbox.blockSignals(True)
        self._rotate_spinbox.setValue(degrees % 360.0)
        self._rotate_spinbox.blockSignals(False)
