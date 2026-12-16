"""Extension Manager and Forms windows: forms collect data, extensions display it."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.extensions_studio import studio_progress
from bimap.engine.missions import XP_PER_MISSION
from bimap.i18n import t
from bimap.models.extension_template import ExtensionTemplate
from bimap.models.form_design import FormDesign
from bimap.ui._utils import add_dialog_help_button
from bimap.ui.dialogs.extensions_common import STUDIO_STYLE, muted_label
from bimap.ui.dialogs.extensions_forms_page import FormsPage
from bimap.ui.dialogs.extensions_widgets_page import ExtensionsPage

_STEPS = ("Create a form", "Use it on an element",
          "Create a viewer", "Show it on an element")


class ExtensionsDialog(QDialog):
    """One window, showing either the forms or the extension manager.

    *page* is ``"forms"`` or ``"extensions"``; the other list is only read.
    XP and steps appear only when *learning* mode is on.

    After ``exec()`` returns ``Accepted`` read ``designs``, ``library``,
    ``assigned_form_id`` and ``assigned_extension``.
    """

    def __init__(
        self,
        library: list[ExtensionTemplate],
        designs: list[FormDesign],
        elements: list[Any],
        target: tuple[str, str] | None = None,
        page: str = "forms",
        learning: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("studio")
        self.setStyleSheet(STUDIO_STYLE)
        self.resize(1100, 720)
        self._library = library
        self._designs = designs
        self._elements = elements
        self._learning = learning
        self.forms_page: FormsPage | None = None
        self.extensions_page: ExtensionsPage | None = None

        if page == "extensions":
            self.setWindowTitle(t("Viewer Manager"))
            self.extensions_page = ExtensionsPage(
                library, elements, lambda: self._designs, target)
            content, help_key = self.extensions_page, "Viewer Manager window help"
            flow = "🧩 " + t("Viewers show the data of a zone or marker as cards and charts.")
        else:
            self.setWindowTitle(t("Forms"))
            self.forms_page = FormsPage(designs, elements, target)
            content, help_key = self.forms_page, "Forms window help"
            flow = "📝 " + t("Forms collect data about a zone or marker.")

        root = QVBoxLayout(self)
        root.setSpacing(8)
        if learning:
            root.addWidget(self._build_card())
        root.addWidget(muted_label(flow))
        root.addWidget(content, 1)

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.Save).setText(t("Save"))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(t("Cancel"))
        for button in box.buttons():
            button.setAutoDefault(False)  # Enter in a text field must not close
        add_dialog_help_button(box, self, help_key)
        root.addWidget(box)

        content.changed.connect(self._update_progress)
        self._update_progress()

    # ── Results ─────────────────────────────────────────────────────────── #

    @property
    def designs(self) -> list[FormDesign]:
        return self.forms_page.designs if self.forms_page else self._designs

    @property
    def library(self) -> list[ExtensionTemplate]:
        return self.extensions_page.library if self.extensions_page else self._library

    @property
    def assigned_form_id(self) -> str:
        return self.forms_page.assigned_id if self.forms_page else ""

    @property
    def assigned_extension(self) -> ExtensionTemplate | None:
        return self.extensions_page.assigned if self.extensions_page else None

    # ── Learning mode card ──────────────────────────────────────────────── #

    def _build_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("missionCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 10)

        flow = QLabel("📝 <b>{}</b> &nbsp;➜&nbsp; 📍 <b>{}</b> &nbsp;➜&nbsp; 🧩 <b>{}</b>".format(
            t("A form asks"), t("The element stores"), t("A viewer shows")))
        flow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        flow.setStyleSheet("font-size: 14px;")
        layout.addWidget(flow)

        top = QHBoxLayout()
        self._xp = QLabel()
        self._xp.setObjectName("studioRank")
        top.addWidget(self._xp)
        self._bar = QProgressBar()
        self._bar.setTextVisible(False)
        self._bar.setRange(0, len(_STEPS) * XP_PER_MISSION)
        top.addWidget(self._bar, 1)
        layout.addLayout(top)

        steps = QHBoxLayout()
        self._step_labels = [QLabel() for _ in _STEPS]
        for label in self._step_labels:
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            steps.addWidget(label, 1)
        layout.addLayout(steps)
        return card

    def _update_progress(self) -> None:
        if not self._learning:
            return
        progress = studio_progress(
            self.designs, self.library, self._elements,
            pending_form=bool(self.assigned_form_id),
            pending_extension=self.assigned_extension is not None)
        self._bar.setValue(progress.done * XP_PER_MISSION)
        self._xp.setText(f"⭐ {progress.done * XP_PER_MISSION}/{self._bar.maximum()} XP")
        pending = True
        for number, (label, title, done) in enumerate(
                zip(self._step_labels, _STEPS, progress.steps), start=1):
            if done:
                label.setText(f"✅ {t(title)}")
                label.setStyleSheet("color: #7FD99A;")
            else:
                label.setText(f"{'👉' if pending else number} {t(title)}")
                label.setStyleSheet(
                    "color: #FFD666; font-weight: bold;" if pending else "color: #9D9D9D;")
                pending = False
