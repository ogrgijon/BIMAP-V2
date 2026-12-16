"""The "Form and viewer" block shared by marker types, markers and zones.

A form says what data is asked for; a viewer says how it is shown.  The same
block is used everywhere so that both are configured in exactly one way.
"""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from uuid import uuid4

from PyQt6 import sip
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.extensions_studio import sample_metadata
from bimap.engine.panel_spec import canonical, is_unsupported, new_panel
from bimap.i18n import t
from bimap.models.project import Project
from bimap.ui.dialogs.extensions_widgets_page import LOOKS

_CUSTOM = "__custom__"


def _find_manager(widget: QWidget | None) -> Callable[[str, QWidget], str] | None:
    """The main window's ``manage_library``, looked up through the parents."""
    while widget is not None:
        manage = getattr(widget, "manage_library", None)
        if manage is not None:
            return manage
        widget = widget.parentWidget()
    return None


class BehaviourSection(QGroupBox):
    """Choose the form and the viewer of a marker type or element.

    The block never mutates the project: choices are reported through
    ``on_form(form_id)`` and ``on_viewer(html, name)``.
    """

    def __init__(
        self,
        project: Project | None,
        target: str,
        form_id: str = "",
        viewer_html: str = "",
        viewer_name: str = "",
        on_form: Callable[[str], None] | None = None,
        on_viewer: Callable[[str, str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(t("Form and viewer"), parent)
        self._project = project
        self._target = target
        self._form_id = form_id
        self._html = viewer_html
        self._name = viewer_name
        self._on_form = on_form
        self._on_viewer = on_viewer
        self._preview: QWidget | None = None

        self.form_combo = QComboBox()
        self.form_combo.setToolTip(t("The questions asked about this element"))
        self.viewer_combo = QComboBox()
        self.viewer_combo.setToolTip(t("How the element's data is shown"))
        for combo in (self.form_combo, self.viewer_combo):
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(10)

        self._btn_new_form = QPushButton(t("New…"))
        self._btn_new_form.setToolTip(t("New form…"))
        self._btn_new_form.clicked.connect(lambda _c=False: self._create("forms"))
        self._btn_new_viewer = QPushButton(t("New…"))
        self._btn_new_viewer.setToolTip(t("New viewer…"))
        self._btn_new_viewer.clicked.connect(lambda _c=False: self._create("extensions"))
        self.btn_preview = QPushButton(t("Preview viewer"))
        self.btn_preview.clicked.connect(lambda _c=False: self._show_preview())
        for button in (self._btn_new_form, self._btn_new_viewer, self.btn_preview):
            button.setAutoDefault(False)

        rows = QFormLayout()
        for label, combo, button in (
            (t("Form"), self.form_combo, self._btn_new_form),
            (t("Viewer"), self.viewer_combo, self._btn_new_viewer),
        ):
            row = QHBoxLayout()
            row.addWidget(combo, 1)
            row.addWidget(button)
            rows.addRow(label, row)

        self.buttons = QVBoxLayout()
        self.buttons.addWidget(self.btn_preview)
        root = QVBoxLayout(self)
        root.addLayout(rows)
        root.addLayout(self.buttons)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        self._fill_forms()
        self._fill_viewers()
        self.form_combo.currentIndexChanged.connect(self._form_picked)
        self.viewer_combo.currentIndexChanged.connect(self._viewer_picked)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # The parent chain is only complete once the block is on screen.
        can_create = _find_manager(self) is not None
        self._btn_new_form.setVisible(can_create)
        self._btn_new_viewer.setVisible(can_create)

    # ── Current values ──────────────────────────────────────────────────── #
    def form_id(self) -> str:
        return self._form_id

    def viewer(self) -> tuple[str, str]:
        """``(html, name)`` of the chosen viewer; both empty for none."""
        return self._html, self._name

    # ── Contents ────────────────────────────────────────────────────────── #
    def _forms(self) -> list:
        forms = self._project.form_designs if self._project else []
        return [f for f in forms
                if f.target in ("both", self._target) or str(f.id) == self._form_id]

    def _fill_forms(self) -> None:
        combo = self.form_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(t("(none)"), "")
        for form in self._forms():
            combo.addItem(form.name, str(form.id))
        combo.setCurrentIndex(max(combo.findData(self._form_id), 0))
        combo.blockSignals(False)

    def _viewer_options(self) -> list[tuple[str, str, str]]:
        """``(label, html, name)``: the project's viewers, then the ready looks."""
        library = self._project.extension_library if self._project else []
        options = [(v.name, v.html, v.name) for v in library]
        taken = {canonical(v.html) for v in library}
        for key, _drawing, name, _description in LOOKS:
            html = new_panel(key)
            if canonical(html) not in taken:
                label = t("Ready-made: {name}").format(name=t(name))
                options.append((label, html, t(name)))
        return options

    def _fill_viewers(self) -> None:
        combo = self.viewer_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(t("(none)"), None)
        options = self._viewer_options()
        for label, html, name in options:
            combo.addItem(label, (html, name))
        index = 0
        if self._html.strip():
            index = next(
                (i for i, (_label, html, _name) in enumerate(options, start=1)
                 if canonical(html) == canonical(self._html)), 0)
            if not index:       # removed from the library, or old custom HTML
                name = self._name or t("Custom Viewer")
                if is_unsupported(self._html):
                    name = t("{name} (unsupported)").format(name=name)
                combo.addItem(name, _CUSTOM)
                index = combo.count() - 1
        combo.setCurrentIndex(index)
        combo.blockSignals(False)
        self.btn_preview.setEnabled(bool(self._html.strip()))

    # ── Choices ─────────────────────────────────────────────────────────── #
    def _form_picked(self, index: int) -> None:
        self._form_id = self.form_combo.itemData(index) or ""
        if self._on_form:
            self._on_form(self._form_id)

    def _viewer_picked(self, index: int) -> None:
        data = self.viewer_combo.itemData(index)
        if data == _CUSTOM:
            return
        self._set_viewer(*(data or ("", "")))

    def _set_viewer(self, html: str, name: str) -> None:
        self._html, self._name = html, name
        self.btn_preview.setEnabled(bool(html.strip()))
        if self._on_viewer:
            self._on_viewer(html, name)

    def _create(self, page: str) -> None:
        """Open the Forms / Viewer window and choose whatever was just created."""
        manage = _find_manager(self)
        if manage is None:
            return
        created = manage(page, self.window())
        if sip.isdeleted(self):
            return
        if page == "forms":
            if created:
                self._form_id = created
            self._fill_forms()
            if created and self._on_form:
                self._on_form(created)
        else:
            library = self._project.extension_library if self._project else []
            viewer = next((v for v in library if str(v.id) == created), None)
            if viewer:
                self._set_viewer(viewer.html, viewer.name)
            self._fill_viewers()

    def _show_preview(self) -> None:
        from bimap.ui.dialogs.extension_viewer_dialog import ExtensionViewerDialog

        form = next((f for f in self._forms() if str(f.id) == self._form_id), None)
        sample = SimpleNamespace(
            id=uuid4(), name=t("Sample Element"), group=t("Sample Group"),
            layer=t("Sample Layer"), metadata=sample_metadata(form),
            metadata_hidden=[], extension_html=self._html,
        )
        self._preview = ExtensionViewerDialog(sample, self._target, self)
        self._preview.setWindowTitle(f"{t('Preview')} — {self._name}")
        self._preview.show()
