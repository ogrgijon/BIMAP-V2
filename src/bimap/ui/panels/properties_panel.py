"""Properties panel — edit properties of the currently selected element."""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PyQt6 import sip
from PyQt6.QtCore import QPointF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bimap.data.symbol_library import symbol_entry
from bimap.i18n import t
from bimap.models.annotation import Annotation
from bimap.models.keypoint import Keypoint
from bimap.models.zone import Zone, ZoneType
from bimap.models.style import BorderStyle
from bimap.ui.dialogs.behaviour_section import BehaviourSection
from bimap.ui.dialogs.preset_dialogs import style_pixmap
from bimap.ui.map_canvas.overlay_renderer import draw_marker_icon
from bimap.ui.panels.inspector_widgets import (
    INSPECTOR_STYLE,
    CollapsibleSection,
    WheelGuard,
    opacity_row,
    spin_box,
)
from bimap.ui.widgets import ColorButton
from bimap.ui._utils import (
    create_empty_state,
    create_help_button,
    show_help_dialog,
)


def _hav_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in metres between two WGS-84 coordinate pairs."""
    R = 6_371_000.0
    φ1 = math.radians(lat1)
    φ2 = math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    return 2 * R * math.asin(math.sqrt(min(1.0, a)))


# Attributes the application writes itself (always hidden from the viewer).
_AUTOMATIC_KEYS = frozenset({
    "geo-space", "__svg_background", "width_m", "height_m", "rotation_deg",
    "radius_m", "area_m2", "perimeter_m", "vertex_count", "centroid_lat",
    "centroid_lon",
})

_ZONE_KINDS = {
    ZoneType.POLYGON: "Polygon", ZoneType.LINE: "Line",
    ZoneType.RECTANGLE: "Rectangle", ZoneType.CIRCLE: "Circle",
}


_BADGE = 36
# Height and vertical centre of each shape, in icon sizes above the anchor point.
_SHAPES = {"circle": (1.0, -0.5), "square": (1.0, -0.5), "diamond": (1.0, -0.5),
           "star": (1.0, -1.0), "pin": (1.5, -0.75)}


def _marker_badge(kp: "Keypoint", ratio: float) -> QPixmap:
    """The marker's own icon, as the map draws it, centred in the header badge."""
    pixmap = QPixmap(round(_BADGE * ratio), round(_BADGE * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    icon = kp.icon or "pin"
    if icon in _SHAPES:
        extent, centre = _SHAPES[icon]
    elif symbol_entry(icon) or icon.startswith("fa:") or Path(icon).is_file():
        extent, centre = 2.0, -1.0
    else:                               # unknown values are drawn as a pin
        extent, centre = _SHAPES["pin"]
    # Symbols bring their own round background and can use the whole badge.
    size = (_BADGE if symbol_entry(icon) else 24) / extent
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    draw_marker_icon(painter, kp, QPointF(_BADGE / 2, _BADGE / 2 - centre * size), size)
    painter.end()
    return pixmap


class PropertiesPanel(QWidget):
    """
    Dynamic panel showing editable properties for the selected element.

    Signals
    -------
    element_changed(element_type, element_id, field, value) — a field was edited
    """

    element_changed = pyqtSignal(str, str, str, object)
    # Emitted when user applies a style preset: (element_type, element_id, preset_name)
    preset_applied = pyqtSignal(str, str, str)
    # Emitted when a metadata key-value pair changes: (element_type, element_id, key, value|None)
    metadata_changed = pyqtSignal(str, str, str, object)
    # Emitted when visibility of a metadata key changes: (element_type, element_id, hidden_keys_list)
    metadata_hidden_changed = pyqtSignal(str, str, list)
    # Emitted when a metadata binding changes: (element_type, element_id, key, binding|None)
    metadata_binding_changed = pyqtSignal(str, str, str, object)
    # Emitted when the user clicks "Open Form Designer" from the properties panel
    open_form_designer_requested = pyqtSignal()
    # Emitted from the empty state: ToolMode value to activate
    tool_requested = pyqtSignal(str)
    # go_to / remove the shown element: (action, element_type, element_id)
    action_requested = pyqtSignal(str, str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._element: Any = None
        self._etype: str = ""
        self._project: Any = None
        self._rebuilding: bool = False  # True while form is being torn down/rebuilt
        # Set by the main window: adds a DataSource with undo, layer and refresh.
        self.add_source_handler: Any = None
        # Which sections the user left open, remembered across selections.
        self._expanded: dict[str, bool] = {}
        self._wheel_guard = WheelGuard(self)
        self._setup_ui()

    def set_project(self, project: Any) -> None:
        """Supply the current project so presets can be listed."""
        self._project = project

    def _setup_ui(self) -> None:
        self.setStyleSheet(INSPECTOR_STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 0)
        outer.setSpacing(6)
        self._header = self._build_header()
        outer.addWidget(self._header)

        self._tabs = QTabWidget()
        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_empty_page())
        self._pages.addWidget(self._tabs)
        outer.addWidget(self._pages, 1)

        general, self._content, self._form = self._scroll_page(QVBoxLayout)
        self._form.setSpacing(2)
        self._tabs.addTab(general, t("General"))
        # Zone label settings live in their own tab so neither one has to scroll.
        self._label_tab, _inner, self._label_form = self._scroll_page(QFormLayout)
        self._label_form.setVerticalSpacing(8)
        self._tabs.addTab(self._label_tab, t("Label"))
        self._meta_tab, _inner, self._meta_layout = self._scroll_page(QVBoxLayout)
        self._meta_layout.setSpacing(6)
        self._tabs.addTab(self._meta_tab, t("Attributes"))
        self._header.setVisible(False)

    @staticmethod
    def _scroll_page(layout_type: type) -> tuple[QScrollArea, QWidget, Any]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        layout = layout_type(inner)
        layout.setContentsMargins(2, 6, 6, 4)
        scroll.setWidget(inner)
        return scroll, inner, layout

    def _build_header(self) -> QFrame:
        """What is selected, and what can be done with it as a whole."""
        card = QFrame()
        card.setObjectName("inspectorHeader")
        root = QVBoxLayout(card)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        self._badge = QLabel()
        self._badge.setFixedSize(_BADGE, _BADGE)
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        names = QVBoxLayout()
        names.setSpacing(0)
        self._title = QLabel(t("Properties"))
        self._title.setObjectName("inspectorName")
        self._kind = QLabel()
        self._kind.setObjectName("inspectorKind")
        for label in (self._title, self._kind):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            names.addWidget(label)
        self._help_button = create_help_button(self, self._show_help)
        top.addWidget(self._badge)
        top.addLayout(names, 1)
        top.addWidget(self._help_button, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(top)

        self._actions = QWidget()
        self._actions.setStyleSheet("background: transparent;")
        row = QHBoxLayout(self._actions)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        go_to = QPushButton(t("🎯  Go to"))
        go_to.setToolTip(t("Centre the map on this element"))
        go_to.clicked.connect(lambda _checked=False: self._request("go_to"))
        self._visible_button = QPushButton()
        self._visible_button.setCheckable(True)
        self._visible_button.setToolTip(t("Show or hide this element on the map"))
        self._visible_button.clicked.connect(lambda checked: self._emit("visible", checked))
        remove = QPushButton(t("🗑  Remove…"))
        remove.setToolTip(t("Delete this element"))
        remove.clicked.connect(lambda _checked=False: self._request("remove"))
        for button in (go_to, self._visible_button, remove):
            row.addWidget(button, 1)
        root.addWidget(self._actions)
        return card

    def _update_header(self) -> None:
        """Refresh badge, name and summary from the stored element."""
        element = self._element
        if element is None:
            return
        picture: QPixmap | None = None     # what stands for the element on the map
        if self._etype == "data_feature":
            icon, color = "📊", "#10B981"
            name = str(element.get("_source_name", t("Data Feature")))
            kind = str(element.get("_geom_type", ""))
        else:
            element = self._find_in_project(self._etype, element.id) or element
            if self._etype == "zone":
                icon = ""
                swatch = element.style
                if element.zone_type == ZoneType.LINE:
                    swatch = swatch.model_copy(update={"fill_alpha": 0})
                picture = style_pixmap(swatch, 28, 22)
                color = (element.style.border_color if element.zone_type == ZoneType.LINE
                         else element.style.fill_color)
                name = element.name or t("Zone")
                kind = self._zone_summary(element)
            elif self._etype == "keypoint":
                icon, color = "", element.icon_color
                picture = _marker_badge(element, self.devicePixelRatioF())
                name = element.info_card.title or t("Untitled marker")
                kind = t("Marker")
            else:
                icon, color = "💬", element.style.background_color
                lines = element.content.strip().splitlines()
                name = lines[0] if lines else t("Annotation")
                kind = t("Annotation")
            if element.layer and element.layer != "Default":
                kind = f"{kind} · {element.layer}"
            self._visible_button.setChecked(element.visible)
            self._visible_button.setText(
                t("👁  Visible") if element.visible else t("🚫  Hidden"))
        tint = QColor(color)
        background = f"rgba({tint.red()}, {tint.green()}, {tint.blue()}, 60)"
        border = f"2px solid {tint.name()}"
        if self._etype == "keypoint":
            # A light disc, like the map underneath, keeps any colour visible.
            background, border = "#E8E8E8", f"2px solid {tint.name()}"
            if symbol_entry(element.icon):
                background, border = "transparent", "none"
        if picture is None:
            self._badge.setText(icon)
        else:
            self._badge.setPixmap(picture)
        self._badge.setStyleSheet(
            f"font-size: 18px; border-radius: {_BADGE // 2}px; border: {border};"
            f"background: {background};")
        for label, text in ((self._title, name), (self._kind, kind)):
            label.setText(text)
            label.setToolTip(text)

    @staticmethod
    def _zone_summary(zone: "Zone") -> str:
        kind = t(_ZONE_KINDS.get(zone.zone_type, "Zone"))
        if zone.zone_type == ZoneType.CIRCLE:
            return f"{kind} · r {zone.radius_m:,.0f} m"
        if zone.zone_type == ZoneType.RECTANGLE and zone.width_m > 0 and zone.height_m > 0:
            return f"{kind} · {zone.width_m:,.0f} × {zone.height_m:,.0f} m"
        return kind

    def _build_empty_page(self) -> QWidget:
        """Call to action shown while nothing is selected."""
        return create_empty_state(
            "🗺️", t("Nothing selected"),
            t("Click something on the map or in Layers, or create it now:"),
            [(text, lambda m=mode: self.tool_requested.emit(m)) for text, mode in (
                (t("🟦  Draw a zone"), "draw_polygon"),
                (t("📍  Place a marker"), "draw_keypoint"),
                (t("💬  Write a note"), "draw_text"),
            )],
        )

    def _request(self, action: str) -> None:
        if getattr(self._element, "id", None) is not None:
            self.action_requested.emit(action, self._etype, str(self._element.id))

    def show_element(self, element: Any, etype: str) -> None:
        self._rebuilding = True
        # Re-rendering the same element keeps the tab the user was on.
        new_id = getattr(element, "id", None)
        same = (new_id is not None and etype == self._etype
                and new_id == getattr(self._element, "id", None))
        tab = self._tabs.currentIndex() if same else 0
        self._element = element
        self._etype = etype
        self._clear_form()
        if etype == "zone":
            self._populate_zone(element)
        elif etype == "keypoint":
            self._populate_keypoint(element)
        elif etype == "annotation":
            self._populate_annotation(element)
        elif etype == "data_feature":
            self._populate_data_feature(element)
        self._form.addStretch(1)    # sections keep their height, stacked on top
        has_metadata = etype != "data_feature" and hasattr(element, "metadata")
        self._tabs.setTabVisible(self._tabs.indexOf(self._label_tab), etype == "zone")
        self._tabs.setTabVisible(self._tabs.indexOf(self._meta_tab), has_metadata)
        self._tabs.setCurrentIndex(tab if self._tabs.isTabVisible(tab) else 0)
        self._update_header()
        self._wheel_guard.protect(self._tabs)
        self._pages.setCurrentWidget(self._tabs)
        self._header.setVisible(True)
        self._actions.setVisible(etype != "data_feature")
        self._rebuilding = False

    def show_label_tab(self) -> None:
        if self._etype == "zone":
            self._tabs.setCurrentWidget(self._label_tab)

    def show_label_offset(self, offset_x: float, offset_y: float) -> None:
        """Mirror a label drag in the offset fields."""
        if self._etype == "zone" and self._offset_edits:
            for edit, value in zip(self._offset_edits, (offset_x, offset_y)):
                edit.blockSignals(True)
                edit.setValue(value)
                edit.blockSignals(False)

    def refresh_current(self) -> None:
        """Re-render the panel for the currently displayed element (e.g. after undo/redo).

        Always looks up the **fresh** copy of the element from the project so
        that the panel reflects the actual model state even after undo commands
        replace the project's zone/keypoint list entries with deep-copies.
        """
        if self._element is None:
            return
        # Data features (a plain dict of a row) are not project objects: there is
        # no fresher copy to look up, and nothing changes under undo/redo.
        if self._etype not in ("zone", "keypoint", "annotation") or not hasattr(self._element, "id"):
            return
        # Don't rebuild while the user is actively editing a field inside this
        # panel — a continuous signal (e.g. slider valueChanged) could otherwise
        # tear down and recreate the form mid-keystroke, resetting the value.
        focused = QApplication.focusWidget()
        if focused is not None and self.isAncestorOf(focused):
            return
        element = self._element
        if self._project is not None:
            element = self._find_in_project(self._etype, self._element.id) or element
        self.show_element(element, self._etype)

    def _find_in_project(self, etype: str, element_id: object) -> Any:
        """Return the live project object matching *etype* and *element_id*, or None."""
        if self._project is None:
            return None
        if etype == "zone":
            return next((z for z in self._project.zones if z.id == element_id), None)
        if etype == "keypoint":
            return next((k for k in self._project.keypoints if k.id == element_id), None)
        if etype == "annotation":
            return next((a for a in self._project.annotations if a.id == element_id), None)
        return None

    def clear(self) -> None:
        self._element = None
        self._etype = ""
        self._clear_form()
        self._title.setText(t("Properties"))
        self._pages.setCurrentIndex(0)
        self._header.setVisible(False)
        self._actions.setVisible(False)

    def _show_help(self) -> None:
        """Show a guide for the currently selected element type."""
        help_key = {
            "zone": "Properties help for zones",
            "keypoint": "Properties help for markers",
            "annotation": "Properties help for annotations",
            "data_feature": "Properties help for data features",
        }.get(self._etype, "Properties help with no selection")
        show_help_dialog(self, t("Properties Help"), t(help_key))

    # ── Form builders ──────────────────────────────────────────────────────────

    def _clear_form(self) -> None:
        self._offset_edits: tuple = ()
        # Block signals on every field before removing it, so that nothing fires
        # during teardown and overwrites the value the user just committed.
        for page in (self._content, self._label_tab, self._meta_tab):
            for child in page.findChildren(QWidget):
                child.blockSignals(True)
        while self._label_form.rowCount() > 0:
            self._label_form.removeRow(0)
        for layout in (self._form, self._meta_layout):
            while layout.count() > 0:
                widget = layout.takeAt(0).widget()
                if widget:
                    widget.setParent(None)
                    widget.deleteLater()

    def _section(self, key: str, title: str, expanded: bool = True) -> CollapsibleSection:
        """Add a foldable block to the General tab."""
        section = CollapsibleSection(title, self._expanded.get(key, expanded))
        section.toggled.connect(lambda state, k=key: self._expanded.__setitem__(k, state))
        self._form.addWidget(section)
        return section

    def _text_field(self, form: QFormLayout, label: str, value: str,
                    on_commit: Callable[[str], None], placeholder: str = "",
                    tooltip: str = "") -> QLineEdit:
        """Line edit that reports only real changes."""
        edit = QLineEdit(value)
        edit.setPlaceholderText(placeholder)
        edit.setToolTip(tooltip)
        last = [value]

        def _commit() -> None:
            text = edit.text()
            if text != last[0]:
                last[0] = text
                on_commit(text)

        edit.editingFinished.connect(_commit)
        form.addRow(label, edit)
        return edit

    def _color_field(self, form: QFormLayout, label: str, color: str,
                     field: str, tooltip: str) -> None:
        button = ColorButton(color)
        button.setToolTip(tooltip)
        button.color_changed.connect(lambda c: self._emit(field, c))
        form.addRow(label, button)

    def _number_field(self, form: QFormLayout, label: str, value: float,
                      field: str, minimum: float, maximum: float, suffix: str = "",
                      decimals: int = 0, tooltip: str = "") -> Any:
        box = spin_box(value, minimum, maximum, suffix, decimals,
                       lambda v: self._emit(field, v))
        box.setToolTip(tooltip)
        form.addRow(label, box)
        return box

    def _add_layer_row(self, form: QFormLayout, element: Any) -> None:
        names = [lyr.name for lyr in getattr(self._project, "layers", [])]
        if element.layer not in names:
            names.insert(0, element.layer)
        if len(names) < 2:
            return
        combo = QComboBox()
        combo.addItems(names)
        combo.setCurrentText(element.layer)
        combo.setToolTip(t("Layer this element belongs to"))
        combo.currentTextChanged.connect(lambda name: self._emit("layer", name))
        form.addRow(t("Layer"), combo)

    def _populate_zone(self, zone: "Zone") -> None:
        # Determine display width/height (may need to compute from coords for new zones)
        _coords = list(zone.coordinates or [])
        _w = zone.width_m
        _h = zone.height_m
        if zone.zone_type == ZoneType.RECTANGLE and len(_coords) >= 4:
            if _w == 0:
                _w = _hav_m(_coords[0].lat, _coords[0].lon, _coords[1].lat, _coords[1].lon)
            if _h == 0:
                _h = _hav_m(_coords[1].lat, _coords[1].lon, _coords[2].lat, _coords[2].lon)
        is_line = zone.zone_type == ZoneType.LINE

        def _current() -> Any:
            return self._find_in_project("zone", zone.id) or zone

        # ── Identity ──
        identity = self._section("zone.identity", t("Identity")).form

        def _name_changed(value: str) -> None:
            # Name and label stay together for as long as they are equal.
            current = _current()
            linked = current.label.text == current.name
            self._emit("name", value)
            if linked:
                self._emit("label.text", value)
                lbl_edit.setText(value)

        name_edit = self._text_field(
            identity, t("Name"), zone.name, _name_changed,
            tooltip=t("Element name; the label follows it while both are equal"))
        self._text_field(identity, t("Group"), zone.group,
                         lambda v: self._emit("group", v))
        self._add_layer_row(identity, zone)
        presets = getattr(self._project, "style_presets", []) if self._project else []
        if presets:
            preset_combo = QComboBox()
            preset_combo.addItem(t("— Apply Preset —"))
            preset_combo.setToolTip(t("Apply a saved style to this zone"))
            for p in presets:
                preset_combo.addItem(p.name)

            def _apply_preset(idx: int) -> None:
                if idx > 0 and getattr(self._element, "id", None) is not None:
                    self.preset_applied.emit(self._etype, str(zone.id), presets[idx - 1].name)
                    self._reload_later("zone", zone.id)

            preset_combo.currentIndexChanged.connect(_apply_preset)
            identity.addRow(t("Preset"), preset_combo)

        # ── Appearance ──
        if not is_line:
            fill = self._section("zone.fill", t("Fill"), expanded=False).form
            self._color_field(fill, t("Color"), zone.style.fill_color, "style.fill_color",
                              t("Fill color used inside the zone"))
            row, slider = opacity_row(
                zone.style.fill_alpha, lambda v: self._emit("style.fill_alpha", v))
            slider.setToolTip(t("Fill opacity from transparent to opaque"))
            fill.addRow(t("Opacity"), row)
            self._add_svg_fill_row(fill, zone)

        border = self._section("zone.border", t("Line") if is_line else t("Border"),
                               expanded=False).form
        self._color_field(border, t("Color"), zone.style.border_color, "style.border_color",
                          t("Color of the zone border"))
        self._number_field(border, t("Thickness"), zone.style.border_width,
                           "style.border_width", 0, 20, " px",
                           tooltip=t("Border width in pixels (0 to 20)"))
        style_combo = QComboBox()
        for style in BorderStyle:
            style_combo.addItem(t(style.value.title()), style)
        style_index = style_combo.findData(zone.style.border_style)
        if style_index >= 0:
            style_combo.setCurrentIndex(style_index)
        style_combo.setToolTip(t("Line pattern"))
        style_combo.currentIndexChanged.connect(
            lambda: self._emit("style.border_style", style_combo.currentData()))
        border.addRow(t("Pattern"), style_combo)

        # ── Size ──
        size = self._section("zone.size", t("Size and rotation")).form
        if zone.zone_type == ZoneType.CIRCLE:
            self._number_field(size, t("Radius"), zone.radius_m, "radius_m",
                               1.0, 500_000.0, " m", 1, t("Circle radius in metres"))
        elif zone.zone_type == ZoneType.RECTANGLE:
            self._number_field(size, t("Width"), max(_w, 1.0), "width_m",
                               1.0, 500_000.0, " m", 1, t("Rectangle width in metres"))
            self._number_field(size, t("Height"), max(_h, 1.0), "height_m",
                               1.0, 500_000.0, " m", 1, t("Rectangle height in metres"))
        if zone.zone_type != ZoneType.CIRCLE:
            self._number_field(size, t("Rotation"), zone.rotation_deg, "rotation_deg",
                               -360.0, 360.0, " °", 1,
                               t("Rotate the zone in degrees clockwise"))

        self._add_behaviour(zone, "zone")

        # ── Label tab ──
        label_layout = self._label_form

        def _label_changed(value: str) -> None:
            current = _current()
            linked = current.label.text == current.name
            self._emit("label.text", value)
            if linked and value:
                self._emit("name", value)
                name_edit.setText(value)
            use_name.setVisible(value != _current().name)

        lbl_edit = self._text_field(
            label_layout, t("Text"), zone.label.text, _label_changed,
            placeholder=t("No label"),
            tooltip=t("Visible label text; the name follows it while both are equal"))
        use_name = QPushButton(t("Use the zone name"))

        def _use_name() -> None:
            name = _current().name
            lbl_edit.setText(name)
            self._emit("label.text", name)
            use_name.setVisible(False)

        use_name.clicked.connect(lambda _checked=False: _use_name())
        label_layout.addRow(use_name)
        use_name.setVisible(zone.label.text != zone.name)

        font_combo = QFontComboBox()
        font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        font_combo.setMinimumContentsLength(6)
        font_combo.setToolTip(t("Choose the font family used by the label"))
        font_combo.setCurrentFont(QFont(zone.label.style.font_family))
        font_combo.currentFontChanged.connect(
            lambda f: self._emit("label.style.font_family", f.family())
        )
        label_layout.addRow(t("Font"), font_combo)
        self._number_field(label_layout, t("Size"), zone.label.style.font_size,
                           "label.style.font_size", 6, 72, " pt",
                           tooltip=t("Label font size in points (6 to 72)"))

        style_row_widget = QWidget()
        style_row = QHBoxLayout(style_row_widget)
        style_row.setContentsMargins(0, 0, 0, 0)
        for text, field, checked, tip in (
            (t("Bold"), "label.style.bold", zone.label.style.bold,
             t("Make the label text bold")),
            (t("Italic"), "label.style.italic", zone.label.style.italic,
             t("Make the label text italic")),
        ):
            toggle = QCheckBox(text)
            toggle.setChecked(checked)
            toggle.setToolTip(tip)
            toggle.toggled.connect(lambda v, f=field: self._emit(f, v))
            style_row.addWidget(toggle)
        label_layout.addRow(t("Style"), style_row_widget)

        self._color_field(label_layout, t("Color"), zone.label.style.color,
                          "label.style.color", t("Label text color"))
        self._color_field(label_layout, t("Background"),
                          zone.label.style.background_color or "#FFFFFF",
                          "label.style.background_color",
                          t("Background color behind the label text"))

        hint = QLabel(t("Tip: you can also drag the label on the map."))
        hint.setObjectName("inspectorHint")
        hint.setWordWrap(True)
        label_layout.addRow(hint)
        ox_edit = self._number_field(
            label_layout, t("Offset X"), zone.label.offset_x, "label.offset_x",
            -5000.0, 5000.0, " px", 1,
            t("Horizontal label offset in pixels; positive values move right"))
        oy_edit = self._number_field(
            label_layout, t("Offset Y"), zone.label.offset_y, "label.offset_y",
            -5000.0, 5000.0, " px", 1,
            t("Vertical label offset in pixels; positive values move down"))
        self._offset_edits = (ox_edit, oy_edit)

        self._setup_metadata_tab(zone.metadata, zone)

    def _add_svg_fill_row(self, layout: QFormLayout, zone: "Zone") -> None:
        def _caption(path: str) -> str:
            return Path(path).name if path else t("Browse\u2026")

        browse_btn = QPushButton(_caption(zone.svg_fill_url))
        browse_btn.setToolTip(
            zone.svg_fill_url or t("Choose an SVG file to use as the zone fill"))
        clear_btn = QPushButton("\u2715")
        clear_btn.setFixedWidth(32)
        clear_btn.setToolTip(t("Remove the SVG fill from the zone"))

        def _set(path: str) -> None:
            browse_btn.setText(_caption(path))
            browse_btn.setToolTip(path or t("Choose an SVG file to use as the zone fill"))
            self._emit("svg_fill_url", path)

        def _browse() -> None:
            path, _ = QFileDialog.getOpenFileName(
                self, t("SVG Fill"), "", "SVG Files (*.svg);;All Files (*)")
            if path:
                _set(path)

        browse_btn.clicked.connect(_browse)
        clear_btn.clicked.connect(lambda _checked=False: _set(""))
        row = QHBoxLayout()
        row.addWidget(browse_btn, 1)
        row.addWidget(clear_btn)
        layout.addRow(t("SVG Fill"), row)

    def _setup_metadata_tab(self, metadata: dict, element: Any) -> None:
        """Populate the Attributes tab: a row to add, then one card per key."""
        etype, eid = self._etype, str(element.id)
        hidden: list = list(getattr(element, "metadata_hidden", []))
        bindings: dict = dict(getattr(element, "metadata_bindings", {}))
        automatic = [k for k in metadata if k in _AUTOMATIC_KEYS and k in hidden]
        own = [k for k in metadata if k not in automatic]
        self._tabs.setTabText(
            self._tabs.indexOf(self._meta_tab),
            f"{t('Attributes')} ({len(own)})" if own else t("Attributes"))

        # ── New attribute ──
        add_box = QWidget()
        add_layout = QVBoxLayout(add_box)
        add_layout.setContentsMargins(0, 0, 0, 4)
        key_combo = QComboBox()
        key_combo.setEditable(True)
        key_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        key_combo.setMinimumContentsLength(6)
        layer_name = getattr(element, "layer", "Default")
        for lyr in getattr(self._project, "layers", []):
            if lyr.name == layer_name:
                key_combo.addItems(
                    [k for k in dict.fromkeys(lyr.key_library) if k not in metadata])
                break
        key_combo.setCurrentIndex(-1)
        key_combo.lineEdit().setPlaceholderText(t("Name, e.g. Owner"))
        key_combo.setToolTip(t("Metadata attribute name"))
        val_edit = QLineEdit()
        val_edit.setPlaceholderText(t("Value"))
        val_edit.setToolTip(t("Metadata attribute value"))
        btn_add = QPushButton(t("+ Add attribute"))
        btn_add.setToolTip(t("Add this metadata attribute"))
        btn_add.setEnabled(False)
        key_combo.currentTextChanged.connect(
            lambda text: btn_add.setEnabled(bool(text.strip())))

        def _add() -> None:
            key = key_combo.currentText().strip()
            if not key:
                return
            self.metadata_changed.emit(etype, eid, key, val_edit.text())
            self._reload_later(etype, element.id)

        btn_add.clicked.connect(lambda _checked=False: _add())
        val_edit.returnPressed.connect(_add)
        add_layout.addWidget(key_combo)
        add_layout.addWidget(val_edit)
        add_layout.addWidget(btn_add)
        self._meta_layout.addWidget(add_box)

        if not own:
            empty = QLabel(t("No attributes yet. Use them to record any data about "
                             "this element."))
            empty.setObjectName("inspectorHint")
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._meta_layout.addWidget(empty)
        for key in own:
            self._meta_layout.addWidget(self._attribute_card(
                element, key, str(metadata[key]), hidden, bindings.get(key)))

        if automatic:
            section = CollapsibleSection(
                t("Calculated automatically"), self._expanded.get("auto", False))
            section.toggled.connect(
                lambda state: self._expanded.__setitem__("auto", state))
            for key in automatic:
                value = QLineEdit(str(metadata[key]))
                value.setReadOnly(True)
                value.setCursorPosition(0)
                section.form.addRow(key, value)
            self._meta_layout.addWidget(section)
        self._meta_layout.addStretch(1)

    def _attribute_card(self, element: Any, key: str, value: str,
                        hidden: list, binding: Any) -> QFrame:
        etype, eid = self._etype, str(element.id)
        card = QFrame()
        card.setObjectName("attributeCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        name = QLabel(key)
        name.setObjectName("attributeKey")
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        name.setToolTip(key)
        remove = QToolButton()
        remove.setText("✕")
        remove.setAutoRaise(True)
        remove.setToolTip(t("Delete this attribute"))

        def _remove() -> None:
            self.metadata_changed.emit(etype, eid, key, None)
            self._reload_later(etype, element.id)

        remove.clicked.connect(lambda _checked=False: _remove())
        top.addWidget(name, 1)
        top.addWidget(remove)
        layout.addLayout(top)

        edit = QLineEdit(value)
        edit.setPlaceholderText(t("Value"))
        last = [value]

        def _commit() -> None:
            if edit.text() != last[0]:
                last[0] = edit.text()
                self.metadata_changed.emit(etype, eid, key, edit.text())

        edit.editingFinished.connect(_commit)
        layout.addWidget(edit)

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        visible = QPushButton()
        visible.setCheckable(True)
        visible.setChecked(key not in hidden)
        visible.setToolTip(t("Show or hide this attribute in the data viewer"))

        def _caption(shown: bool) -> None:
            visible.setText(t("👁  Visible") if shown else t("🚫  Hidden"))

        def _toggle(shown: bool) -> None:
            _caption(shown)
            if shown and key in hidden:
                hidden.remove(key)
            elif not shown and key not in hidden:
                hidden.append(key)
            self.metadata_hidden_changed.emit(etype, eid, list(hidden))

        _caption(visible.isChecked())
        visible.toggled.connect(_toggle)
        link = QPushButton(t("🔗  Linked") if binding else t("🔗  Link data…"))
        link.setToolTip(t("Take this value from a data source"))
        link.clicked.connect(
            lambda _checked=False: self._edit_binding(element, key, binding))
        buttons.addWidget(visible, 1)
        buttons.addWidget(link, 1)
        layout.addLayout(buttons)

        if binding:
            source = QLabel(self._binding_label(binding))
            source.setObjectName("inspectorHint")
            source.setTextFormat(Qt.TextFormat.PlainText)
            source.setWordWrap(True)
            layout.addWidget(source)
            edit.setToolTip(t("This value is updated from the linked data source"))
        return card

    def _binding_label(self, binding: Any) -> str:
        sid = getattr(binding, "source_id", "")
        column = getattr(binding, "column", "")
        for ds in getattr(self._project, "data_sources", []):
            if str(ds.id) == sid:
                return f"{ds.name} › {column}"
        return f"{sid[:8]}… › {column}"

    def _edit_binding(self, element: Any, key: str, cur_binding: Any) -> None:
        """Dialog that links one attribute to a column of a data source."""
        etype, eid = self._etype, str(element.id)
        sources = getattr(self._project, "data_sources", []) if self._project else []
        dlg = QDialog(self)
        dlg.setWindowTitle(t("Bind Metadata Key") + f" — {key}")
        dlg.resize(400, 280)
        main_v = QVBoxLayout(dlg)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Data source combo
        _NEW_DS_SENTINEL = "__new__"
        src_combo = QComboBox()
        src_combo.setToolTip(t("Choose the data source that provides values for this metadata key"))
        src_combo.addItem(t("— none —"), "")
        for ds in sources:
            src_combo.addItem(ds.name, str(ds.id))
        src_combo.addItem(t("➕ New Data Source…"), _NEW_DS_SENTINEL)
        cur_sid = getattr(cur_binding, "source_id", "") if cur_binding else ""
        idx = src_combo.findData(cur_sid)
        src_combo.setCurrentIndex(max(0, idx))

        def _on_src_combo_changed(index: int) -> None:
            if src_combo.itemData(index) != _NEW_DS_SENTINEL:
                return
            # Open new data source wizard; if accepted, add to project and select it
            from bimap.ui.dialogs.data_source_dialog import DataSourceDialog

            new_dlg = DataSourceDialog(parent=dlg)
            if new_dlg.exec() and self.add_source_handler is not None:
                new_ds = new_dlg.source
                self.add_source_handler(new_ds)
                src_combo.insertItem(src_combo.count() - 1, new_ds.name, str(new_ds.id))
                src_combo.setCurrentIndex(src_combo.count() - 2)
            else:
                src_combo.setCurrentIndex(0)

        src_combo.currentIndexChanged.connect(_on_src_combo_changed)
        form.addRow(t("Data Source"), src_combo)

        col_edit = QLineEdit()
        col_edit.setPlaceholderText("e.g. temperature")
        col_edit.setToolTip(t("Column whose value will be displayed or aggregated"))
        col_edit.setText(getattr(cur_binding, "column", "") if cur_binding else "")
        form.addRow(t("Column"), col_edit)

        match_field_edit = QLineEdit()
        match_field_edit.setPlaceholderText(t("(optional) e.g. zone_name"))
        match_field_edit.setText(getattr(cur_binding, "match_field", "") if cur_binding else "")
        match_field_edit.setToolTip(t("Optional source field used to match this element"))
        form.addRow(t("Filter Field"), match_field_edit)

        match_val_edit = QLineEdit()
        match_val_edit.setPlaceholderText("{{element.name}}")
        match_val_edit.setText(
            getattr(cur_binding, "match_value", "{{element.name}}") if cur_binding
            else "{{element.name}}"
        )
        match_val_edit.setToolTip(t("Value to match; supports {{element.name}} and {{element.id}}"))
        form.addRow(t("Filter Value"), match_val_edit)

        agg_combo = QComboBox()
        for agg in ("first", "last", "sum", "avg", "count"):
            agg_combo.addItem(agg)
        agg_combo.setCurrentText(getattr(cur_binding, "aggregate", "first") if cur_binding else "first")
        agg_combo.setToolTip(t("How multiple matching source values are combined"))
        form.addRow(t("Aggregate"), agg_combo)

        main_v.addLayout(form)
        main_v.addWidget(QLabel(
            "<small>" + t("Use {{element.name}} or {{element.id}} as dynamic filter values.") + "</small>"
        ))

        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btn_clear = QPushButton(t("Clear Binding"))
        btn_clear.setToolTip(t("Remove the data-source binding from this metadata key"))
        btn_box.addButton(btn_clear, QDialogButtonBox.ButtonRole.ResetRole)
        btn_box.accepted.connect(dlg.accept)
        btn_box.rejected.connect(dlg.reject)
        btn_clear.clicked.connect(lambda: (dlg.done(2)))
        main_v.addWidget(btn_box)

        result = dlg.exec()
        if result == 2:
            self.metadata_binding_changed.emit(etype, eid, key, None)
        elif result == 1:  # Accepted
            sid = src_combo.currentData()
            col = col_edit.text().strip()
            # Guard: sentinel value means no real source was selected
            if not (sid and col and sid != _NEW_DS_SENTINEL):
                return
            from bimap.models.zone import MetadataKeyBinding
            self.metadata_binding_changed.emit(etype, eid, key, MetadataKeyBinding(
                source_id=sid,
                column=col,
                match_field=match_field_edit.text().strip(),
                match_value=match_val_edit.text().strip() or "{{element.name}}",
                aggregate=agg_combo.currentText(),
            ))
        else:
            return
        self._reload_later(etype, element.id)

    def _populate_keypoint(self, kp: "Keypoint") -> None:
        info = self._section("kp.info", t("Information")).form
        self._text_field(info, t("Title"), kp.info_card.title,
                         lambda v: self._emit("info_card.title", v),
                         t("Name of this place"),
                         t("Main title shown in the marker information card"))
        self._text_field(info, t("Subtitle"), kp.info_card.subtitle,
                         lambda v: self._emit("info_card.subtitle", v),
                         tooltip=t("Secondary text shown below the marker title"))
        notes = QTextEdit()
        notes.setAcceptRichText(False)
        notes.setPlainText(kp.info_card.notes)
        notes.setFixedHeight(64)
        notes.setTabChangesFocus(True)
        notes.setToolTip(t("Additional information shown in the marker information card"))
        notes.textChanged.connect(lambda: self._emit("info_card.notes", notes.toPlainText()))
        info.addRow(t("Notes"), notes)
        self._text_field(info, t("Link"), kp.info_card.link_url,
                         lambda v: self._emit("info_card.link_url", v),
                         "https://…", t("Optional web link associated with this marker"))
        self._add_layer_row(info, kp)

        look = self._section("kp.look", t("Appearance"), expanded=False).form
        current_icon = getattr(kp, "icon", "pin")
        icon_combo = QComboBox()
        _builtin_icons = [("pin", t("Pin")), ("circle", t("Circle")),
                          ("square", t("Square")), ("diamond", t("Diamond")),
                          ("star", t("Star"))]
        for val, label in _builtin_icons:
            icon_combo.addItem(label, val)
        idx = icon_combo.findData(current_icon)
        if idx < 0:
            icon_combo.addItem(t("Custom…"), current_icon)
            idx = icon_combo.count() - 1
        icon_combo.setCurrentIndex(idx)
        icon_combo.setToolTip(t("Choose the marker shape or a custom icon"))
        icon_combo.currentIndexChanged.connect(
            lambda _: self._emit("icon", icon_combo.currentData()))
        look.addRow(t("Icon"), icon_combo)

        def _choose_font_icon() -> None:
            from bimap.ui.dialogs.icon_font_dialog import IconFontDialog
            dlg = IconFontDialog(current_icon, self)
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_value:
                self._emit("icon", dlg.selected_value)
                self._reload_later("keypoint", kp.id)

        def _choose_symbol() -> None:
            from bimap.ui.dialogs.symbol_picker_dialog import SymbolPickerDialog
            dlg = SymbolPickerDialog(self._project, current_icon, kp.icon_color, self)
            if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.selected:
                return
            sel = dlg.selected
            self._emit("icon", sel["icon"])
            # Palette presets also carry colour, layer and form.
            if sel.get("color"):
                self._emit("icon_color", sel["color"])
            if sel.get("layer") and any(
                lyr.name == sel["layer"] for lyr in getattr(self._project, "layers", [])
            ):
                self._emit("layer", sel["layer"])
                self._emit("group", sel.get("group") or sel["layer"])
            if sel.get("form_design_id") and any(
                str(f.id) == sel["form_design_id"]
                for f in getattr(self._project, "form_designs", [])
            ):
                self._emit("form_design_id", sel["form_design_id"])
            self._reload_later("keypoint", kp.id)

        def _browse_icon() -> None:
            path, _ = QFileDialog.getOpenFileName(
                self, t("Choose Icon"), "",
                "Image files (*.svg *.png *.jpg *.jpeg *.bmp *.ico)"
            )
            if path:
                self._emit("icon", path)
                self._reload_later("keypoint", kp.id)

        pickers = QHBoxLayout()
        pickers.setSpacing(4)
        for text, tip, slot in (
            (t("Symbols…"), t("Technical symbols and the project's symbol palette"),
             _choose_symbol),
            (t("Icons…"), t("Choose from all available font icons"), _choose_font_icon),
            (t("Image…"), t("Choose an image file for a custom marker icon"), _browse_icon),
        ):
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setStyleSheet("padding: 3px 2px; font-size: 11px;")
            button.clicked.connect(lambda _checked=False, f=slot: f())
            pickers.addWidget(button, 1)
        look.addRow(pickers)

        self._color_field(look, t("Color"), kp.icon_color, "icon_color",
                          t("Color used for the marker"))
        self._number_field(look, t("Size"), kp.icon_size, "icon_size", 8, 40, " px",
                           tooltip=t("Marker size in pixels (8 to 40)"))

        place = self._section("kp.place", t("Location"), expanded=False).form
        self._number_field(place, t("Latitude"), kp.lat, "lat", -90.0, 90.0, " °", 6,
                           t("Latitude in decimal degrees (-90 to 90)"))
        self._number_field(place, t("Longitude"), kp.lon, "lon", -180.0, 180.0, " °", 6,
                           t("Longitude in decimal degrees (-180 to 180)"))

        self._add_behaviour(kp, "keypoint")
        self._setup_metadata_tab(kp.metadata, kp)

    def _populate_annotation(self, ann: "Annotation") -> None:
        text = self._section("ann.text", t("Text")).form
        content = QTextEdit()
        content.setAcceptRichText(False)
        content.setPlainText(ann.content)
        content.setFixedHeight(110)
        content.setTabChangesFocus(True)
        content.setToolTip(t("Text displayed inside the annotation"))
        content.textChanged.connect(lambda: self._emit("content", content.toPlainText()))
        text.addRow(content)
        self._add_layer_row(text, ann)

        look = self._section("ann.look", t("Appearance"), expanded=False).form
        self._number_field(look, t("Size"), ann.style.font_size, "style.font_size",
                           6, 72, " pt",
                           tooltip=t("Annotation font size in points (6 to 72)"))
        self._color_field(look, t("Text Color"), ann.style.color, "style.color",
                          t("Color used for annotation text"))
        self._color_field(look, t("Background"), ann.style.background_color,
                          "style.background_color",
                          t("Background color of the annotation box"))

        if hasattr(ann, "metadata"):
            self._setup_metadata_tab(ann.metadata, ann)

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _add_behaviour(self, element: Any, etype: str) -> None:
        """Form and viewer of a marker or zone, plus the actions that use them."""
        eid = element.id

        def _current() -> Any:
            return self._find_in_project(etype, eid) or element

        def _form_chosen(form_id: str) -> None:
            self.element_changed.emit(etype, str(eid), "form_design_id", form_id)
            forms = getattr(self._project, "form_designs", [])
            form = next((f for f in forms if str(f.id) == form_id), None)
            for item in form.fields if form else ():
                if item.label not in _current().metadata:
                    self.metadata_changed.emit(
                        etype, str(eid), item.label, item.default_value)
            self._reload_later(etype, eid)

        def _viewer_chosen(html: str, name: str) -> None:
            self.element_changed.emit(etype, str(eid), "extension_html", html)
            self.element_changed.emit(etype, str(eid), "extension_name", name)
            self._reload_later(etype, eid)

        section = BehaviourSection(
            self._project, etype, element.form_design_id,
            element.extension_html, element.extension_name,
            on_form=_form_chosen, on_viewer=_viewer_chosen)

        def _fill() -> None:
            forms = getattr(self._project, "form_designs", [])
            form = next((f for f in forms if str(f.id) == section.form_id()), None)
            if form is None:
                return
            from bimap.ui.dialogs.form_fill_dialog import FormFillDialog

            def _live(_el: Any, key: str, val: str) -> None:
                self.metadata_changed.emit(etype, str(eid), key, val)

            if FormFillDialog(form, _current(), etype, self, on_change=_live).exec():
                if self._project:
                    self._project.mark_modified()
                self._reload_later(etype, eid)

        def _open() -> None:
            from bimap.ui.dialogs.extension_viewer_dialog import ExtensionViewerDialog
            ExtensionViewerDialog(_current(), etype, self).show()

        def _edit_code() -> None:
            from bimap.ui.dialogs.extension_editor_dialog import ExtensionEditorDialog
            editor = ExtensionEditorDialog(_current(), etype, self)
            if editor.exec():
                _viewer_chosen(editor.html_result, t("Custom Viewer"))

        section.btn_preview.setVisible(False)   # real data: "Open Data Viewer"
        # Only offer what can be used with the current choices.
        for text, slot, offered in (
            (t("Fill Form..."), _fill, bool(element.form_design_id)),
            (t("Open Data Viewer"), _open, bool(element.extension_html)),
            (t("Edit viewer…"), _edit_code, True),
        ):
            if not offered:
                continue
            button = QPushButton(text)
            button.clicked.connect(lambda _checked=False, f=slot: f())
            section.buttons.addWidget(button)
        section.setTitle("")    # the foldable header already names the block
        section.setStyleSheet("QGroupBox { border: none; margin: 0; padding: 0; }")
        section.layout().setContentsMargins(0, 0, 0, 0)
        assigned = bool(element.form_design_id or element.extension_html)
        self._section(f"{etype}.behaviour", t("Form and viewer"), assigned).form.addRow(section)

    def _reload_later(self, etype: str, element_id: object) -> None:
        """Re-render once the current signal is done, with the stored element."""
        def _reload() -> None:
            if sip.isdeleted(self) or self._etype != etype or getattr(self._element, "id", None) != element_id:
                return
            element = self._find_in_project(etype, element_id)
            if element is not None:
                self.show_element(element, etype)

        QTimer.singleShot(0, _reload)

    def _emit(self, field: str, value: Any) -> None:
        element_id = getattr(self._element, "id", None)
        if element_id is not None and not self._rebuilding:
            self.element_changed.emit(self._etype, str(element_id), field, value)
            self._update_header()

    # ── Data Feature Display ───────────────────────────────────────────────────

    def _populate_data_feature(self, data: dict[str, Any]) -> None:
        """Display attributes of a selected WFS/CSV/REST API data feature."""
        source_name = data.get("_source_name", "Data Feature")
        feature_type = data.get("_geom_type", "Unknown")

        # Show layer info
        info_layout = self._section("data.info", t("Feature Info")).form

        # Source info
        src_label = QLabel(source_name)
        src_label.setStyleSheet("font-weight: normal;")
        info_layout.addRow(t("Source:"), src_label)

        # Geometry type
        geom_label = QLabel(feature_type or "—")
        geom_label.setStyleSheet("font-weight: normal;")
        info_layout.addRow(t("Type:"), geom_label)

        # Coordinates (if available)
        lat_s = data.get("_lat")
        lon_s = data.get("_lon")
        if lat_s and lon_s:
            coord_label = QLabel(f"{lat_s}, {lon_s}")
            coord_label.setStyleSheet("font-weight: normal;")
            coord_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info_layout.addRow(t("Coordinates:"), coord_label)

        # Show all attributes in a table
        attrs_layout = self._section("data.attrs", t("Attributes")).form

        table = QTableWidget()
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels([t("Field"), t("Value")])
        table.horizontalHeader().setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setToolTip(t("Read-only attributes received from the selected data source"))

        # Filter out internal fields (starting with _) and show user attributes
        user_attrs = {k: v for k, v in data.items() if not k.startswith("_")}
        table.setRowCount(len(user_attrs))

        for row_idx, (key, value) in enumerate(user_attrs.items()):
            key_item = QTableWidgetItem(str(key))
            val_item = QTableWidgetItem(str(value))
            key_item.setFlags(key_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            val_item.setFlags(val_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(row_idx, 0, key_item)
            table.setItem(row_idx, 1, val_item)

        table.resizeColumnsToContents()
        table.verticalHeader().setVisible(False)
        table.setMinimumHeight(260)
        attrs_layout.addRow(table)
