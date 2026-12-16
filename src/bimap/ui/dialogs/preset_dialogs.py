"""Dialogs to create / edit palette presets and to import preset packs."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bimap.data.symbol_library import symbol_entry, symbol_pixmap
from bimap.engine.project_templates import (
    TEMPLATES,
    template_description,
    template_name,
)
from bimap.i18n import t
from bimap.models.project import Project
from bimap.models.style import (
    BorderStyle,
    HatchPattern,
    LabelStyle,
    StylePreset,
    ZoneStyle,
)
from bimap.models.symbol_palette import PaletteSymbol
from bimap.ui.dialogs.behaviour_section import BehaviourSection
from bimap.ui.widgets import ColorButton


# ── Pixmap helpers (shared with the palette panel) ────────────────────────────

def preset_pixmap(preset: PaletteSymbol, size: int = 40) -> QPixmap:
    """Pixmap for a marker preset: its symbol, or a coloured dot for legacy icons."""
    sym = symbol_entry(preset.icon)
    if sym:
        return symbol_pixmap(sym.id, preset.color, size)
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(QColor(preset.color)))
    p.setPen(QPen(QColor("#ffffff"), 1.5))
    p.drawEllipse(3, 3, size - 6, size - 6)
    p.end()
    return pix


_HATCH = {
    HatchPattern.HORIZONTAL: Qt.BrushStyle.HorPattern,
    HatchPattern.VERTICAL: Qt.BrushStyle.VerPattern,
    HatchPattern.DIAGONAL: Qt.BrushStyle.BDiagPattern,
    HatchPattern.CROSSHATCH: Qt.BrushStyle.DiagCrossPattern,
}
_DASH = {
    BorderStyle.SOLID: Qt.PenStyle.SolidLine,
    BorderStyle.DASHED: Qt.PenStyle.DashLine,
    BorderStyle.DOTTED: Qt.PenStyle.DotLine,
}


def style_pixmap(style: ZoneStyle, w: int = 56, h: int = 28) -> QPixmap:
    """Swatch showing how a line (no fill) or area style will look."""
    pix = QPixmap(w, h)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(style.border_color), min(max(style.border_width, 1), 6))
    pen.setStyle(_DASH.get(style.border_style, Qt.PenStyle.SolidLine))
    p.setPen(pen)
    if style.fill_alpha > 0:
        fill = QColor(style.fill_color)
        fill.setAlpha(max(style.fill_alpha, 90))
        brush = QBrush(fill, _HATCH.get(style.hatch, Qt.BrushStyle.SolidPattern))
        p.setBrush(brush)
        p.drawRect(4, 4, w - 8, h - 8)
    else:
        p.drawLine(4, h // 2, w - 4, h // 2)
    p.end()
    return pix


# ══════════════════════════════════════════════════════════════════════════════
#  Marker preset editor
# ══════════════════════════════════════════════════════════════════════════════

class MarkerPresetDialog(QDialog):
    """Create or edit one marker preset.  ``preset()`` returns the result."""

    def __init__(self, project: Project, preset: PaletteSymbol | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Edit Marker Type") if preset else t("New Marker Type"))
        self.setMinimumWidth(460)
        self._project = project
        self._base = preset.model_copy(deep=True) if preset else PaletteSymbol(
            layer=project.layers[0].name if project.layers else "Default",
            group="", color="#2C3E50",
        )
        self._icon = self._base.icon

        self._label = QLineEdit(self._base.label)
        self._label.setPlaceholderText(t("e.g. Fire hydrant"))

        self._preview = QLabel()
        self._preview.setFixedSize(52, 52)
        self._btn_symbol = QPushButton(t("Choose symbol…"))
        self._btn_symbol.clicked.connect(self._choose_symbol)
        sym_row = QHBoxLayout()
        sym_row.addWidget(self._preview)
        sym_row.addWidget(self._btn_symbol, 1)

        self._color = ColorButton(self._base.color)
        self._color.color_changed.connect(lambda _c: self._refresh_preview())

        self._size = QSpinBox()
        self._size.setRange(8, 40)
        self._size.setValue(self._base.icon_size)
        self._size.setSuffix(" px")

        self._layer = QComboBox()
        for lyr in project.layers:
            self._layer.addItem(lyr.name, lyr.name)
        if self._layer.findData(self._base.layer) < 0:
            self._layer.addItem(self._base.layer, self._base.layer)
        self._layer.setCurrentIndex(self._layer.findData(self._base.layer))

        self._group = QLineEdit(self._base.group)
        self._group.setPlaceholderText(t("Section in the palette (default: the layer)"))

        self.behaviour = BehaviourSection(
            project, "keypoint", self._base.form_design_id,
            self._base.extension_html, self._base.extension_name)

        form = QFormLayout()
        form.addRow(t("Name"), self._label)
        form.addRow(t("Symbol"), sym_row)
        form.addRow(t("Color"), self._color)
        form.addRow(t("Size"), self._size)
        form.addRow(t("Layer"), self._layer)
        form.addRow(t("Palette section"), self._group)

        self._attrs = QTableWidget(0, 2)
        self._attrs.setHorizontalHeaderLabels([t("Attribute"), t("Default value")])
        self._attrs.horizontalHeader().setStretchLastSection(True)
        self._attrs.setMinimumHeight(110)
        for key, value in self._base.metadata.items():
            self._add_attr_row(key, value)
        btn_add = QPushButton(t("Add attribute"))
        btn_add.clicked.connect(lambda: self._add_attr_row("", ""))
        btn_del = QPushButton(t("Remove attribute"))
        btn_del.clicked.connect(self._remove_attr_row)
        attr_btns = QHBoxLayout()
        attr_btns.addWidget(btn_add)
        attr_btns.addWidget(btn_del)
        attr_btns.addStretch(1)

        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._buttons.accepted.connect(self._on_accept)
        self._buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(self.behaviour)
        root.addWidget(QLabel(t("Attributes pre-filled on every marker of this type")))
        root.addWidget(self._attrs)
        root.addLayout(attr_btns)
        root.addWidget(self._buttons)
        self._refresh_preview()

    # -- helpers ------------------------------------------------------------ #
    def _add_attr_row(self, key: str, value: str) -> None:
        row = self._attrs.rowCount()
        self._attrs.insertRow(row)
        self._attrs.setItem(row, 0, QTableWidgetItem(key))
        self._attrs.setItem(row, 1, QTableWidgetItem(value))

    def _remove_attr_row(self) -> None:
        row = self._attrs.currentRow()
        if row >= 0:
            self._attrs.removeRow(row)

    def _refresh_preview(self) -> None:
        tmp = PaletteSymbol(icon=self._icon, color=self._color.color())
        self._preview.setPixmap(preset_pixmap(tmp, 48))
        sym = symbol_entry(self._icon)
        self._btn_symbol.setText(sym.label if sym else t("Choose symbol…"))

    def _choose_symbol(self) -> None:
        from bimap.ui.dialogs.symbol_picker_dialog import SymbolPickerDialog
        dlg = SymbolPickerDialog(None, self._icon, self._color.color(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected:
            self._icon = dlg.selected["icon"]
            if not self._label.text().strip():
                sym = symbol_entry(self._icon)
                if sym:
                    self._label.setText(sym.label)
            self._refresh_preview()

    def _on_accept(self) -> None:
        if not self._label.text().strip():
            QMessageBox.warning(self, self.windowTitle(), t("Please enter a name."))
            return
        self.accept()

    def preset(self) -> PaletteSymbol:
        layer = self._layer.currentData() or "Default"
        meta = {}
        for row in range(self._attrs.rowCount()):
            k_item, v_item = self._attrs.item(row, 0), self._attrs.item(row, 1)
            key = k_item.text().strip() if k_item else ""
            if key:
                meta[key] = v_item.text() if v_item else ""
        return self._base.model_copy(update={
            "icon": self._icon,
            "label": self._label.text().strip(),
            "color": self._color.color(),
            "icon_size": self._size.value(),
            "layer": layer,
            "group": self._group.text().strip() or layer,
            "form_design_id": self.behaviour.form_id(),
            "extension_html": self.behaviour.viewer()[0],
            "extension_name": self.behaviour.viewer()[1],
            "metadata": meta,
        })


# ══════════════════════════════════════════════════════════════════════════════
#  Line / area style preset editor
# ══════════════════════════════════════════════════════════════════════════════

class StylePresetDialog(QDialog):
    """Create or edit one line / area style preset."""

    def __init__(self, preset: StylePreset | None = None,
                 taken_names: set[str] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Edit Style Preset") if preset else t("New Style Preset"))
        self._original = preset.name if preset else ""
        self._taken = taken_names or set()
        zs = preset.zone_style if preset else ZoneStyle(
            fill_color="#2C3E50", border_color="#2C3E50", fill_alpha=0, border_width=3)
        self._label_style = preset.label_style.model_copy(deep=True) if preset else LabelStyle()

        self._name = QLineEdit(preset.name if preset else "")
        self._color = ColorButton(zs.border_color)
        self._width = QSpinBox()
        self._width.setRange(0, 20)
        self._width.setValue(zs.border_width)
        self._border = QComboBox()
        for st in BorderStyle:
            self._border.addItem(st.value.capitalize(), st)
        self._border.setCurrentIndex(self._border.findData(zs.border_style))
        self._fill = QSpinBox()
        self._fill.setRange(0, 255)
        self._fill.setValue(zs.fill_alpha)
        self._fill.setToolTip(t("0 = line style (no fill); above 0 = area style"))
        self._hatch = QComboBox()
        for hp in HatchPattern:
            self._hatch.addItem(hp.value.capitalize(), hp)
        self._hatch.setCurrentIndex(self._hatch.findData(zs.hatch))
        self._preview = QLabel()

        form = QFormLayout()
        form.addRow(t("Name"), self._name)
        form.addRow(t("Color"), self._color)
        form.addRow(t("Line width"), self._width)
        form.addRow(t("Line style"), self._border)
        form.addRow(t("Fill opacity"), self._fill)
        form.addRow(t("Hatch"), self._hatch)
        form.addRow(t("Preview"), self._preview)
        for w in (self._width, self._fill):
            w.valueChanged.connect(self._refresh)
        self._color.color_changed.connect(lambda _c: self._refresh())
        self._border.currentIndexChanged.connect(self._refresh)
        self._hatch.currentIndexChanged.connect(self._refresh)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(buttons)
        self._refresh()

    def _zone_style(self) -> ZoneStyle:
        c = self._color.color()
        return ZoneStyle(
            fill_color=c, fill_alpha=self._fill.value(), border_color=c,
            border_width=self._width.value(), border_style=self._border.currentData(),
            hatch=self._hatch.currentData(),
        )

    def _refresh(self, *_a) -> None:
        self._preview.setPixmap(style_pixmap(self._zone_style(), 120, 36))

    def _on_accept(self) -> None:
        name = self._name.text().strip()
        if not name:
            QMessageBox.warning(self, self.windowTitle(), t("Please enter a name."))
            return
        if name != self._original and name in self._taken:
            QMessageBox.warning(self, self.windowTitle(),
                                t("A style preset with that name already exists."))
            return
        self.accept()

    def preset(self) -> StylePreset:
        return StylePreset(name=self._name.text().strip(),
                           zone_style=self._zone_style(),
                           label_style=self._label_style)


# ══════════════════════════════════════════════════════════════════════════════
#  Preset pack browser ("marketplace")
# ══════════════════════════════════════════════════════════════════════════════

class PresetPackDialog(QDialog):
    """Pick project-type packs whose layers, markers, styles and forms are added
    to the open project.  ``selected_ids()`` returns the chosen template ids."""

    def __init__(self, project: Project, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Get Preset Packs"))
        self.setMinimumSize(560, 460)
        self.resize(760, 860)   # every pack visible on a 1080p screen
        installed = {p.icon for p in project.symbol_palette}

        self._list = QListWidget()
        self._list.setIconSize(QSize(36, 36))
        self._list.setWordWrap(True)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for tpl in TEMPLATES:
            have = sum(1 for s in tpl.symbols if f"sym:{s.symbol}" in installed)
            text = f"{template_name(tpl)}\n{template_description(tpl)}"
            item = QListWidgetItem(
                QIcon(symbol_pixmap(tpl.icon, tpl.color, 36)), text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, tpl.id)
            item.setToolTip(t("{n} of {total} marker types already in this project").format(
                n=have, total=len(tpl.symbols)))
            self._list.addItem(item)

        hint = QLabel(t("Packs only add what is missing — nothing in your project is replaced."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#8a8a8a;")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("Add selected packs"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addWidget(self._list, 1)
        root.addWidget(hint)
        root.addWidget(buttons)

    def selected_ids(self) -> list[str]:
        return [
            str(self._list.item(i).data(Qt.ItemDataRole.UserRole))
            for i in range(self._list.count())
            if self._list.item(i).checkState() == Qt.CheckState.Checked
        ]
