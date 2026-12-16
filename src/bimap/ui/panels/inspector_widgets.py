"""Building blocks of the inspector: collapsible sections and value editors."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QEvent, QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

INSPECTOR_STYLE = """
#inspectorHeader { background: #252526; border: 1px solid #3C3C3C; border-radius: 10px; }
#inspectorHeader QLabel { background: transparent; }
#inspectorName { font-size: 14px; font-weight: bold; }
#inspectorKind { font-size: 11px; color: #9D9D9D; }
#gameHub #inspectorHeader QPushButton { padding: 3px 4px; font-size: 11px; }
#inspectorSection { border-bottom: 1px solid #333338; }
QToolButton#sectionToggle {
    background: transparent; border: none; padding: 6px 2px;
    font-weight: bold; font-size: 12px; color: #9CDCFE; text-align: left;
}
QToolButton#sectionToggle:hover { color: #FFFFFF; }
QLabel#inspectorHint { color: #9D9D9D; font-size: 11px; }
#attributeCard { background: #252526; border: 1px solid #3C3C3C; border-radius: 8px; }
#attributeCard QLabel { background: transparent; }
#attributeKey { font-weight: bold; }
#gameHub #attributeCard QPushButton { padding: 2px 6px; font-size: 11px; }
#gameHub #attributeCard QPushButton:checked { color: #9CDCFE; }
"""


class CollapsibleSection(QWidget):
    """A titled block that folds away; ``form`` holds its label/field rows."""

    toggled = pyqtSignal(bool)

    def __init__(self, title: str, expanded: bool = True,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("inspectorSection")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.header = QToolButton()
        self.header.setObjectName("sectionToggle")
        self.header.setText(title)
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.body = QWidget()
        self.form = QFormLayout(self.body)
        self.form.setContentsMargins(4, 0, 2, 8)
        self.form.setVerticalSpacing(6)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(self.body)
        self._apply(expanded)
        self.header.toggled.connect(self._apply)

    def is_expanded(self) -> bool:
        return self.header.isChecked()

    def _apply(self, expanded: bool) -> None:
        self.header.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.body.setVisible(expanded)
        self.toggled.emit(expanded)


def spin_box(value: float, minimum: float, maximum: float, suffix: str = "",
             decimals: int = 0,
             on_change: Callable[[float], None] | None = None) -> QSpinBox | QDoubleSpinBox:
    """Number field with arrows and unit; reports once the value is committed."""
    box: QSpinBox | QDoubleSpinBox
    if decimals:
        box = QDoubleSpinBox()
        box.setDecimals(decimals)
        box.setRange(minimum, maximum)
        box.setValue(value)
    else:
        box = QSpinBox()
        box.setRange(int(minimum), int(maximum))
        box.setValue(int(value))
    box.setSuffix(suffix)
    box.setKeyboardTracking(False)
    box.setAccelerated(True)
    if on_change:
        box.valueChanged.connect(on_change)
    return box


def opacity_row(alpha: int, on_change: Callable[[int], None]) -> tuple[QWidget, QSlider]:
    """Slider from 0 to 100 % reporting a 0-255 alpha when the user lets go."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(round(alpha * 100 / 255))
    slider.setTracking(False)
    value = QLabel(f"{slider.value()} %")
    value.setMinimumWidth(38)
    value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    slider.sliderMoved.connect(lambda v: value.setText(f"{v} %"))

    def _commit(percent: int) -> None:
        value.setText(f"{percent} %")
        on_change(round(percent * 255 / 100))

    slider.valueChanged.connect(_commit)
    layout.addWidget(slider, 1)
    layout.addWidget(value)
    return row, slider


class WheelGuard(QObject):
    """Scrolling the panel must not change the value of a field passed over."""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Wheel and not obj.hasFocus():
            event.ignore()
            return True
        return False

    def protect(self, root: QWidget) -> None:
        for kind in (QComboBox, QAbstractSpinBox, QSlider):
            for widget in root.findChildren(kind):
                widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                widget.installEventFilter(self)
