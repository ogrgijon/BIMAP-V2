"""Extensions page of the Extensions window: pick a look, preview, assign."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QDoubleSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.extensions_studio import extension_usage, sample_metadata
from bimap.engine.panel_spec import PanelSpec, dump_panel, is_unsupported, look_of, new_panel, parse_panel
from bimap.i18n import t
from bimap.models.extension_template import ExtensionTemplate
from bimap.models.form_design import FormDesign
from bimap.ui._utils import create_empty_state
from bimap.ui.dialogs.extensions_common import (
    EXTENSION_COLOR,
    fill_gallery,
    make_button,
    muted_label,
    title_label,
)

# (look, drawing, English name, English description)
LOOKS: tuple[tuple[str, str, str, str], ...] = (
    ("card", "card", "Card", "Name and data on one card."),
    ("table", "table", "Table", "Every piece of data, row by row."),
    ("bars", "bars", "Bars", "Compare numbers side by side."),
    ("gauge", "gauge", "Gauge", "One number as a dial."),
    ("line", "line", "Lines", "Numbers as a trend line."),
    ("donut", "donut", "Donut", "Share of each number."),
    ("radar", "radar", "Radar", "Several scores at once."),
)


def _thumbnail(kind: str) -> QIcon:
    """Small drawing of what a look produces."""
    pixmap = QPixmap(64, 44)
    pixmap.fill(QColor("#1e1e2e"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    accent, soft = QColor(EXTENSION_COLOR), QColor("#4FC1FF")
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    if kind == "card":
        painter.setBrush(QColor("#313244"))
        painter.drawRoundedRect(QRectF(10, 6, 44, 32), 5, 5)
        painter.setBrush(accent)
        painter.drawRoundedRect(QRectF(18, 13, 28, 6), 3, 3)
        painter.setBrush(soft)
        painter.drawRoundedRect(QRectF(22, 25, 20, 4), 2, 2)
    elif kind == "table":
        for row in range(4):
            painter.setBrush(accent if row == 0 else QColor("#45475a"))
            painter.drawRect(QRectF(10, 7 + row * 8, 18, 6))
            painter.drawRect(QRectF(30, 7 + row * 8, 24, 6))
    elif kind == "bars":
        for index, height in enumerate((16, 30, 22, 34)):
            painter.setBrush(accent if index % 2 else soft)
            painter.drawRoundedRect(QRectF(10 + index * 12, 40 - height, 8, height), 2, 2)
    elif kind in ("gauge", "donut"):
        painter.setBrush(Qt.BrushStyle.NoBrush)
        rect = QRectF(16, 6, 32, 32)
        for color, start, span in ((QColor("#45475a"), 0, 360 if kind == "donut" else 180),
                                   (accent, 180, -125), (soft, 55, -70)):
            if kind == "gauge" and color == soft:
                continue
            painter.setPen(QPen(color, 7))
            painter.drawArc(rect, start * 16, span * 16)
    elif kind == "line":
        painter.setPen(QPen(accent, 3))
        painter.drawPolyline(QPolygonF(
            [QPointF(8, 34), QPointF(20, 20), QPointF(32, 27), QPointF(44, 11), QPointF(56, 16)]))
    else:  # radar
        painter.setPen(QPen(QColor("#45475a"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF(
            [QPointF(32, 4), QPointF(52, 18), QPointF(45, 40), QPointF(19, 40), QPointF(12, 18)]))
        painter.setPen(QPen(accent, 2))
        painter.drawPolygon(QPolygonF(
            [QPointF(32, 12), QPointF(44, 20), QPointF(38, 30), QPointF(22, 36), QPointF(20, 20)]))
    painter.end()
    return QIcon(pixmap)


class ExtensionsPage(QWidget):
    """Gallery of extensions with a visual look picker.

    Works on copies; read ``library`` and ``assigned`` after the dialog is
    accepted.
    """

    changed = pyqtSignal()

    def __init__(
        self,
        library: list[ExtensionTemplate],
        elements: list[Any],
        forms_provider,
        target: tuple[str, str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """*forms_provider* returns the forms used to fill previews with data."""
        super().__init__(parent)
        self.library: list[ExtensionTemplate] = copy.deepcopy(library)
        self.assigned: ExtensionTemplate | None = None
        self._elements = elements
        self._forms_provider = forms_provider
        self._target = target
        self._current = 0 if self.library else -1
        self._visible: list[int] = []
        self._preview_dialog = None
        self._setup_ui()
        self._reload()

    # ── UI ──────────────────────────────────────────────────────────────── #

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        left = QVBoxLayout()
        left.addWidget(title_label(t("My viewers")))
        self._filter = QLineEdit()
        self._filter.setPlaceholderText(t("Filter viewers…"))
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(lambda _text: self._reload())
        left.addWidget(self._filter)
        self._gallery = QListWidget()
        self._gallery.setObjectName("gallery")
        self._gallery.currentRowChanged.connect(self._select_row)
        left.addWidget(self._gallery, 1)
        left.addWidget(make_button("➕ " + t("New Viewer"), self.add_extension))
        self._duplicate = make_button(t("Duplicate"), self.duplicate_extension)
        self._delete = make_button(t("Delete"), self.delete_extension)
        row = QHBoxLayout()
        row.addWidget(self._duplicate)
        row.addWidget(self._delete)
        left.addLayout(row)
        side = QWidget()
        side.setFixedWidth(230)
        side.setLayout(left)
        root.addWidget(side)

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)
        self._stack.addWidget(create_empty_state(
            "🧩", t("No viewers yet"),
            t("A viewer is a visual card or chart that shows an element's data."),
            [("✨  " + t("Create my first viewer"), self.add_extension)],
        ))

        editor = QWidget()
        layout = QVBoxLayout(editor)
        layout.setContentsMargins(0, 0, 0, 0)
        self._stack.addWidget(editor)

        self._name = QLineEdit()
        self._name.setPlaceholderText(t("Viewer name"))
        self._name.setStyleSheet("font-size: 15px; font-weight: bold;")
        self._name.textEdited.connect(self._rename)
        layout.addWidget(self._name)
        self._desc = QLineEdit()
        self._desc.setPlaceholderText(t("Viewer description"))
        self._desc.textEdited.connect(self._describe)
        layout.addWidget(self._desc)

        layout.addWidget(title_label(t("1. Pick how the data looks")))
        grid = QGridLayout()
        grid.setSpacing(6)
        self._look_buttons: dict[str, QToolButton] = {}
        for index, (key, drawing, name, hint) in enumerate(LOOKS):
            button = QToolButton()
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIcon(_thumbnail(drawing))
            button.setIconSize(QSize(64, 44))
            button.setText(t(name))
            button.setToolTip(t(hint))
            button.setMinimumSize(104, 78)
            button.setStyleSheet(
                "QToolButton { border-radius: 10px; border: 1px solid #3C3C3C; background: #252526; }"
                f"QToolButton:hover {{ border-color: {EXTENSION_COLOR}; }}"
                f"QToolButton:checked {{ border: 2px solid {EXTENSION_COLOR};"
                " background: #3A2A3D; font-weight: bold; }")
            button.clicked.connect(lambda _checked=False, k=key: self.apply_look(k))
            grid.addWidget(button, index // 4, index % 4)
            self._look_buttons[key] = button
        layout.addLayout(grid)
        self._look_note = muted_label()
        layout.addWidget(self._look_note)

        layout.addWidget(title_label(t("2. Try it")))
        try_row = QHBoxLayout()
        try_row.addWidget(QLabel(t("Sample data from")))
        self._sample = QComboBox()
        try_row.addWidget(self._sample, 1)
        try_row.addWidget(make_button("👁 " + t("Preview"), self.preview))
        layout.addLayout(try_row)

        layout.addWidget(title_label(t("3. Put it on the map")))
        self._usage = muted_label()
        layout.addWidget(self._usage)
        self._use = make_button("", self.toggle_assign)
        layout.addWidget(self._use)

        layout.addWidget(title_label(t("Options")))
        options = QGridLayout()
        self._title = QLineEdit()
        self._title.setPlaceholderText(t("Title (empty = the element's name)"))
        self._title.textEdited.connect(self._options_changed)
        self._keys = QLineEdit()
        self._keys.setPlaceholderText(t("Only these values, comma separated (empty = all)"))
        self._keys.textEdited.connect(self._options_changed)
        self._min, self._max = QDoubleSpinBox(), QDoubleSpinBox()
        for box in (self._min, self._max):
            box.setRange(-1e9, 1e9)
            box.setDecimals(2)
            box.valueChanged.connect(self._options_changed)
        options.addWidget(QLabel(t("Title")), 0, 0)
        options.addWidget(self._title, 0, 1, 1, 3)
        options.addWidget(QLabel(t("Values")), 1, 0)
        options.addWidget(self._keys, 1, 1, 1, 3)
        options.addWidget(QLabel(t("Gauge from")), 2, 0)
        options.addWidget(self._min, 2, 1)
        options.addWidget(QLabel(t("up to")), 2, 2)
        options.addWidget(self._max, 2, 3)
        layout.addLayout(options)
        self._spacer = QWidget()
        layout.addWidget(self._spacer, 1)

    # ── State → widgets ─────────────────────────────────────────────────── #

    @property
    def current(self) -> ExtensionTemplate | None:
        if 0 <= self._current < len(self.library):
            return self.library[self._current]
        return None

    def _card_text(self, template: ExtensionTemplate) -> str:
        return "🧩 {name}\n{info}".format(
            name=template.name,
            info=t("used on {count}").format(
                count=extension_usage(template, self._elements)))

    def _refresh_gallery(self) -> None:
        query = self._filter.text().strip().casefold()
        self._visible = [
            index for index, item in enumerate(self.library)
            if not query or query in item.name.casefold()
            or query in item.description.casefold()
        ]
        row = self._visible.index(self._current) if self._current in self._visible else -1
        fill_gallery(self._gallery, [self._card_text(self.library[i]) for i in self._visible], row)

    def _reload(self) -> None:
        self._refresh_gallery()
        if self._current not in self._visible:
            self._current = self._visible[0] if self._visible else -1
            self._refresh_gallery()
        template = self.current
        self._duplicate.setEnabled(template is not None)
        self._delete.setEnabled(template is not None)
        self._stack.setCurrentIndex(0 if template is None else 1)
        if template is None:
            return
        self._name.setText(template.name)
        self._desc.setText(template.description)
        self._load_options()
        self.refresh_samples()
        self._update_looks()
        self._update_use_button()

    def refresh_samples(self) -> None:
        """Reload the sample-data choices (forms may have changed)."""
        selected = self._sample.currentData()
        self._sample.clear()
        self._sample.addItem(t("Example values"), "")
        for design in self._forms_provider():
            self._sample.addItem(design.name, str(design.id))
        self._sample.setCurrentIndex(max(0, self._sample.findData(selected)))

    def _update_looks(self) -> None:
        template = self.current
        active = look_of(template.html) if template else ""
        for key, button in self._look_buttons.items():
            button.setChecked(key == active)
        self._look_note.setText(
            t("⚠ This viewer used custom HTML/JavaScript, which is no longer supported. "
              "Pick a look above to replace it.")
            if template and is_unsupported(template.html) else "")

    def _update_use_button(self) -> None:
        template = self.current
        if template is None:
            return
        self._usage.setText(t("Each element gets its own copy, filled with its own data."))
        if self._target is None:
            self._use.setEnabled(False)
            self._use.setText("📌 " + t("Select an element on the map to use it"))
            return
        self._use.setEnabled(True)
        chosen = self.assigned is not None and self.assigned.id == template.id
        text = t("✓ Will be used on “{name}”") if chosen else t("📌 Use on “{name}”")
        self._use.setText(text.format(name=self._target[1]))

    # ── Actions ─────────────────────────────────────────────────────────── #

    def _select_row(self, row: int) -> None:
        if 0 <= row < len(self._visible):
            self._current = self._visible[row]
            self._reload()

    def add_extension(self) -> None:
        self.library.append(ExtensionTemplate(
            name=t("New Viewer"), html=new_panel(LOOKS[0][0])))
        self._current = len(self.library) - 1
        self._filter.clear()
        self._reload()
        self._name.setFocus()
        self._name.selectAll()
        self.changed.emit()

    def duplicate_extension(self) -> None:
        source = self.current
        if source is None:
            return
        clone = source.model_copy(deep=True)
        clone.id = uuid4()
        clone.name = f"{source.name} (copy)"
        self.library.insert(self._current + 1, clone)
        self._current += 1
        self._reload()
        self.changed.emit()

    def delete_extension(self) -> None:
        template = self.current
        if template is None:
            return
        reply = QMessageBox.question(
            self, t("Confirm Delete"),
            t("Delete viewer '{name}'? This cannot be undone.").replace("{name}", template.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if self.assigned is not None and self.assigned.id == template.id:
            self.assigned = None
        del self.library[self._current]
        self._current = min(self._current, len(self.library) - 1)
        self._reload()
        self.changed.emit()

    def _spec(self) -> PanelSpec:
        template = self.current
        return (parse_panel(template.html) if template else None) or PanelSpec()

    def _load_options(self) -> None:
        spec = self._spec()
        for widget, value in ((self._title, spec.title), (self._keys, ", ".join(spec.keys))):
            widget.setText(value)
        for box, value in ((self._min, spec.min_value), (self._max, spec.max_value)):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)

    def _options_changed(self, *_args: object) -> None:
        template = self.current
        if template is None or is_unsupported(template.html):
            return
        spec = self._spec()
        spec.title = self._title.text().strip()
        spec.keys = [k.strip() for k in self._keys.text().split(",") if k.strip()]
        spec.min_value, spec.max_value = self._min.value(), self._max.value()
        template.html = dump_panel(spec)
        self.changed.emit()

    def apply_look(self, key: str) -> None:
        template = self.current
        if template is None:
            return
        if is_unsupported(template.html):
            reply = QMessageBox.question(
                self, t("Load Template"),
                t("Replace the old custom code with this look?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                self._update_looks()
                return
        spec = self._spec()
        spec.look = key          # type: ignore[assignment]
        template.html = dump_panel(spec)
        self._update_looks()
        self.changed.emit()

    def preview(self) -> None:
        template = self.current
        if template is None:
            return
        if parse_panel(template.html) is None:
            QMessageBox.information(self, t("Preview"), t("Pick a look first."))
            return
        from bimap.ui.dialogs.extension_viewer_dialog import ExtensionViewerDialog

        form_id = self._sample.currentData()
        design: FormDesign | None = next(
            (d for d in self._forms_provider() if str(d.id) == form_id), None)
        sample = SimpleNamespace(
            id=uuid4(),
            name=t("Sample Element"),
            group=t("Sample Group"),
            layer=t("Sample Layer"),
            metadata=sample_metadata(design),
            metadata_hidden=[],
            extension_html=template.html,
        )
        self._preview_dialog = ExtensionViewerDialog(sample, "zone", self)
        self._preview_dialog.setWindowTitle(f"{t('Preview')} — {template.name}")
        self._preview_dialog.show()

    def toggle_assign(self) -> None:
        template = self.current
        if template is None:
            return
        chosen = self.assigned is not None and self.assigned.id == template.id
        self.assigned = None if chosen else template
        self._update_use_button()
        self.changed.emit()

    def _rename(self, text: str) -> None:
        if self.current:
            self.current.name = text
            self._refresh_gallery()

    def _describe(self, text: str) -> None:
        if self.current:
            self.current.description = text
