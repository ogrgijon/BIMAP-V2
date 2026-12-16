"""Native viewer editor: pick a look and its options for one element.

After ``exec()`` returns ``Accepted``, read ``html_result`` (the stored panel
text; the name is kept for compatibility with older callers).
"""

from __future__ import annotations

from typing import Any

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.panel_spec import (
    LOOK_NAMES,
    PanelSpec,
    build_data_payload,
    dump_panel,
    parse_panel,
)
from bimap.i18n import t
from bimap.ui.dialogs.extension_viewer_dialog import PanelView

_LOOK_LABELS = {
    "card": "Card", "table": "Table", "bars": "Bars", "gauge": "Gauge",
    "line": "Lines", "donut": "Donut", "radar": "Radar",
}


class ExtensionEditorDialog(QDialog):
    """Choose how one element's data is drawn, with a live preview."""

    def __init__(self, element: Any, etype: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Edit viewer"))
        self.resize(640, 560)
        self._payload = build_data_payload(element, etype)
        stored = getattr(element, "extension_html", "")
        self._spec = parse_panel(stored) or PanelSpec()
        self.html_result: str = stored

        self._look = QComboBox()
        for look in LOOK_NAMES:
            self._look.addItem(t(_LOOK_LABELS[look]), look)
        self._look.setCurrentIndex(max(self._look.findData(self._spec.look), 0))
        self._title = QLineEdit(self._spec.title)
        self._title.setPlaceholderText(t("Title (empty = the element's name)"))
        self._keys = QLineEdit(", ".join(self._spec.keys))
        self._keys.setPlaceholderText(t("Only these values, comma separated (empty = all)"))
        self._min, self._max = QDoubleSpinBox(), QDoubleSpinBox()
        for box, value in ((self._min, self._spec.min_value), (self._max, self._spec.max_value)):
            box.setRange(-1e9, 1e9)
            box.setValue(value)

        form = QFormLayout()
        form.addRow(t("Look"), self._look)
        form.addRow(t("Title"), self._title)
        form.addRow(t("Values"), self._keys)
        form.addRow(t("Gauge from"), self._min)
        form.addRow(t("up to"), self._max)

        self._view = PanelView(self._payload, self._spec)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._view, 1)
        layout.addWidget(buttons)

        for signal in (self._look.currentIndexChanged, self._title.textChanged,
                       self._keys.textChanged, self._min.valueChanged, self._max.valueChanged):
            signal.connect(self._refresh)

    def _current_spec(self) -> PanelSpec:
        return PanelSpec(
            look=self._look.currentData(),
            title=self._title.text().strip(),
            keys=[k.strip() for k in self._keys.text().split(",") if k.strip()],
            min_value=self._min.value(),
            max_value=self._max.value(),
        )

    def _refresh(self, *_args: object) -> None:
        self._view.set_data(self._payload, self._current_spec())

    def _accept(self) -> None:
        self.html_result = dump_panel(self._current_spec())
        self.accept()
