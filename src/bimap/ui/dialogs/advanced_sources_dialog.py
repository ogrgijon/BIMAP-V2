"""“Advanced” external-data dialog: every technical data action in one place."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bimap.i18n import t
from bimap.ui._utils import add_dialog_help_button

# (group title, [(button label, one-line description, action)])
ActionGroups = list[tuple[str, list[tuple[str, str, Callable[[], None]]]]]


class AdvancedSourcesDialog(QDialog):
    """Lists the actions; the chosen one is left in ``selected`` for the caller to run.

    Running it after ``exec()`` returns keeps the action's own dialogs from
    stacking on top of this one.
    """

    def __init__(self, groups: ActionGroups, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Advanced"))
        self.setMinimumWidth(560)
        self.selected: Callable[[], None] | None = None
        self.buttons: dict[str, QPushButton] = {}

        root = QVBoxLayout(self)
        for title, actions in groups:
            box = QGroupBox(title)
            grid = QGridLayout(box)
            grid.setColumnStretch(1, 1)
            for row, (label, description, action) in enumerate(actions):
                button = QPushButton(label)
                button.setMinimumWidth(210)
                button.setAutoDefault(False)
                button.clicked.connect(lambda _=False, a=action: self._choose(a))
                hint = QLabel(description)
                hint.setWordWrap(True)
                hint.setStyleSheet("color:#B0B0B0; font-size:11px;")
                grid.addWidget(button, row, 0)
                grid.addWidget(hint, row, 1)
                self.buttons[label] = button
            root.addWidget(box)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText(t("Close"))
        close.rejected.connect(self.reject)
        add_dialog_help_button(close, self, "Advanced sources window help")
        root.addWidget(close)

    def _choose(self, action: Callable[[], None]) -> None:
        self.selected = action
        self.accept()
