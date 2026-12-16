"""Forms page of the Extensions window: a block-based form builder."""

from __future__ import annotations

import copy
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.extensions_studio import (
    FIELD_KINDS,
    FORM_PRESETS,
    field_kind,
    form_usage,
    make_form,
)
from bimap.i18n import t
from bimap.models.form_design import FieldType, FormDesign, FormField
from bimap.ui._utils import create_empty_state
from bimap.ui.dialogs.extensions_common import (
    fill_gallery,
    make_button,
    muted_label,
    title_label,
)
from bimap.ui.dialogs.form_fill_dialog import make_field_widget


class FormsPage(QWidget):
    """Gallery of forms, question builder and live preview.

    Works on copies; read ``designs`` and ``assigned_id`` after the dialog is
    accepted.
    """

    changed = pyqtSignal()

    def __init__(
        self,
        designs: list[FormDesign],
        elements: list[Any],
        target: tuple[str, str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """*target* is ``(element type, name)`` of the element selected on the map."""
        super().__init__(parent)
        self.designs: list[FormDesign] = copy.deepcopy(designs)
        self.assigned_id = ""
        self._elements = elements
        self._target = target
        self._current = 0 if self.designs else -1
        self._setup_ui()
        self._reload()

    # ── UI ──────────────────────────────────────────────────────────────── #

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # Gallery
        left = QVBoxLayout()
        left.addWidget(title_label(t("My forms")))
        self._gallery = QListWidget()
        self._gallery.setObjectName("gallery")
        self._gallery.currentRowChanged.connect(self._select)
        left.addWidget(self._gallery, 1)
        new_button = QPushButton("➕ " + t("New Form"))
        new_button.setAutoDefault(False)
        menu = QMenu(new_button)
        menu.addAction("📄 " + t("Empty form"), lambda: self.add_form(None))
        for key, (icon, name, *_rest) in FORM_PRESETS.items():
            menu.addAction(f"{icon} {t(name)}", lambda _c=False, k=key: self.add_form(k))
        new_button.setMenu(menu)
        left.addWidget(new_button)
        self._duplicate = make_button(t("Duplicate"), self.duplicate_form)
        self._delete = make_button(t("Delete"), self.delete_form)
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
            "📝", t("No forms yet"),
            t("A form is a list of questions you answer for each zone or marker."),
            [(f"{FORM_PRESETS['general'][0]}  " + t("Start from General Information"),
              lambda: self.add_form("general")),
             ("📄  " + t("Start from scratch"), lambda: self.add_form(None))],
        ))

        editor = QWidget()
        columns = QHBoxLayout(editor)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(10)
        self._stack.addWidget(editor)

        # Builder
        build = QVBoxLayout()
        self._name = QLineEdit()
        self._name.setPlaceholderText(t("Form name"))
        self._name.setStyleSheet("font-size: 15px; font-weight: bold;")
        self._name.textEdited.connect(self._rename)
        build.addWidget(self._name)
        self._desc = QLineEdit()
        self._desc.setPlaceholderText(t("What is this form for? (optional)"))
        self._desc.textEdited.connect(self._describe)
        build.addWidget(self._desc)
        target_row = QHBoxLayout()
        target_row.addWidget(QLabel(t("Use it on")))
        self._target_combo = QComboBox()
        for value, label in (("both", t("Zone & Keypoint")), ("zone", t("Zone")),
                             ("keypoint", t("Keypoint"))):
            self._target_combo.addItem(label, value)
        self._target_combo.currentIndexChanged.connect(self._set_target)
        target_row.addWidget(self._target_combo, 1)
        build.addLayout(target_row)

        build.addWidget(title_label(t("Add a question")))
        palette = QGridLayout()
        palette.setSpacing(4)
        for index, (kind, icon, name) in enumerate(FIELD_KINDS):
            palette.addWidget(
                make_button(f"{icon} {t(name)}", lambda k=kind: self.add_field(k)),
                index // 3, index % 3)
        build.addLayout(palette)

        self._cards = QScrollArea()
        self._cards.setWidgetResizable(True)
        self._cards.setFrameShape(QFrame.Shape.NoFrame)
        build.addWidget(self._cards, 1)
        columns.addLayout(build, 3)

        # Preview
        side_preview = QVBoxLayout()
        side_preview.addWidget(title_label("👁 " + t("This is what people will fill in")))
        self._preview = QScrollArea()
        self._preview.setObjectName("previewCard")
        self._preview.setWidgetResizable(True)
        side_preview.addWidget(self._preview, 1)
        self._usage = muted_label()
        side_preview.addWidget(self._usage)
        self._use = make_button("", self.toggle_assign)
        side_preview.addWidget(self._use)
        columns.addLayout(side_preview, 2)

    # ── State → widgets ─────────────────────────────────────────────────── #

    @property
    def current(self) -> FormDesign | None:
        if 0 <= self._current < len(self.designs):
            return self.designs[self._current]
        return None

    def _card_text(self, design: FormDesign) -> str:
        return "📝 {name}\n{info}".format(
            name=design.name,
            info=t("{questions} questions · used on {count}").format(
                questions=len(design.fields), count=self._usage_count(design)))

    def _usage_count(self, design: FormDesign) -> int:
        return form_usage(design, self._elements)

    def _refresh_gallery(self) -> None:
        fill_gallery(self._gallery, [self._card_text(d) for d in self.designs], self._current)

    def _reload(self) -> None:
        design = self.current
        self._refresh_gallery()
        self._duplicate.setEnabled(design is not None)
        self._delete.setEnabled(design is not None)
        self._stack.setCurrentIndex(0 if design is None else 1)
        if design is None:
            return
        self._name.setText(design.name)
        self._desc.setText(design.description)
        self._target_combo.blockSignals(True)
        self._target_combo.setCurrentIndex(
            max(0, self._target_combo.findData(design.target)))
        self._target_combo.blockSignals(False)
        self._reload_cards()
        self._reload_preview()

    def _reload_cards(self) -> None:
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        design = self.current
        for index, field in enumerate(design.fields if design else []):
            layout.addWidget(self._question_card(index, field))
        if design and not design.fields:
            layout.addWidget(muted_label(t("Press one of the buttons above to add your first question.")))
        layout.addStretch()
        self._cards.setWidget(holder)

    def _question_card(self, index: int, field: FormField) -> QFrame:
        icon, kind_name = field_kind(field.field_type)
        card = QFrame()
        card.setObjectName("questionCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)

        head = QHBoxLayout()
        head.addWidget(QLabel(f"<b>{index + 1}.</b> {icon} {t(kind_name)}"), 1)
        required = QCheckBox(t("Required"))
        required.setChecked(field.required)
        required.toggled.connect(lambda on, f=field: self._set_field(f, "required", on))
        head.addWidget(required)
        for symbol, step, tip in (("▲", -1, "Move field up"), ("▼", 1, "Move field down")):
            button = make_button(symbol, lambda i=index, s=step: self.move_field(i, s), t(tip))
            button.setFixedWidth(34)
            head.addWidget(button)
        remove = make_button("✕", lambda i=index: self.remove_field(i), t("Remove the selected field"))
        remove.setFixedWidth(34)
        head.addWidget(remove)
        layout.addLayout(head)

        label = QLineEdit(field.label)
        label.setPlaceholderText(t("Question"))
        label.textEdited.connect(lambda text, f=field: self._set_field(f, "label", text))
        layout.addWidget(label)

        if field.field_type == FieldType.DROPDOWN:
            options = QPlainTextEdit("\n".join(field.options))
            options.setPlaceholderText(t("One choice per line"))
            options.setFixedHeight(72)
            options.textChanged.connect(
                lambda f=field, w=options: self._set_field(
                    f, "options",
                    [line.strip() for line in w.toPlainText().splitlines() if line.strip()]))
            layout.addWidget(options)
        if field.field_type != FieldType.CHECKBOX:
            default = QLineEdit(field.default_value)
            default.setPlaceholderText(t("Answer filled in beforehand (optional)"))
            default.textEdited.connect(
                lambda text, f=field: self._set_field(f, "default_value", text))
            layout.addWidget(default)
        return card

    def _reload_preview(self) -> None:
        design = self.current
        if design is None:
            return
        holder = QWidget()
        layout = QVBoxLayout(holder)
        heading = QLabel(f"<b>{design.name}</b>")
        heading.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(heading)
        if design.description:
            layout.addWidget(muted_label(design.description))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        for field in design.fields:
            form.addRow(field.label + (" *" if field.required else ""),
                        make_field_widget(field, field.default_value))
        layout.addLayout(form)
        layout.addStretch()
        self._preview.setWidget(holder)
        self._usage.setText(t(
            "Answers are saved in the element's data, so a viewer can show them."))
        self._update_use_button()

    def _update_use_button(self) -> None:
        design = self.current
        if self._target is None:
            self._use.setEnabled(False)
            self._use.setText("📌 " + t("Select an element on the map to use it"))
            return
        etype, name = self._target
        fits = design is not None and design.target in ("both", etype)
        self._use.setEnabled(fits)
        chosen = design is not None and self.assigned_id == str(design.id)
        text = t("✓ Will be used on “{name}”") if chosen else t("📌 Use on “{name}”")
        self._use.setText(text.format(name=name))

    # ── Actions ─────────────────────────────────────────────────────────── #

    def _select(self, row: int) -> None:
        self._current = row
        self._reload()

    def add_form(self, preset: str | None) -> None:
        self.designs.append(make_form(preset))
        self._current = len(self.designs) - 1
        self._reload()
        self._name.setFocus()
        self._name.selectAll()
        self.changed.emit()

    def duplicate_form(self) -> None:
        source = self.current
        if source is None:
            return
        clone = FormDesign.model_validate(
            {**source.model_dump(exclude={"id"}), "name": f"{source.name} (copy)"})
        self.designs.insert(self._current + 1, clone)
        self._current += 1
        self._reload()
        self.changed.emit()

    def delete_form(self) -> None:
        design = self.current
        if design is None:
            return
        reply = QMessageBox.question(
            self, t("Confirm Delete"),
            t("Delete form '{name}'? This cannot be undone.").replace("{name}", design.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if self.assigned_id == str(design.id):
            self.assigned_id = ""
        del self.designs[self._current]
        self._current = min(self._current, len(self.designs) - 1)
        self._reload()
        self.changed.emit()

    def add_field(self, kind: FieldType) -> None:
        design = self.current
        if design is None:
            return
        options = [t("Option A"), t("Option B")] if kind == FieldType.DROPDOWN else []
        design.fields.append(
            FormField(label=t("New Field"), field_type=kind, options=options))
        self._fields_changed()
        bar = self._cards.verticalScrollBar()
        bar.setValue(bar.maximum())

    def remove_field(self, index: int) -> None:
        design = self.current
        if design and 0 <= index < len(design.fields):
            del design.fields[index]
            self._fields_changed()

    def move_field(self, index: int, step: int) -> None:
        design = self.current
        other = index + step
        if design and 0 <= index < len(design.fields) and 0 <= other < len(design.fields):
            design.fields[index], design.fields[other] = design.fields[other], design.fields[index]
            self._fields_changed()

    def toggle_assign(self) -> None:
        design = self.current
        if design is None:
            return
        self.assigned_id = "" if self.assigned_id == str(design.id) else str(design.id)
        self._update_use_button()
        self.changed.emit()

    def _fields_changed(self) -> None:
        self._reload_cards()
        self._reload_preview()
        self._refresh_gallery()
        self.changed.emit()

    def _set_field(self, field: FormField, attribute: str, value: Any) -> None:
        # Cards are not rebuilt here, so typing keeps the focus.
        setattr(field, attribute, value)
        self._reload_preview()

    def _rename(self, text: str) -> None:
        if self.current:
            self.current.name = text
            self._refresh_gallery()
            self._reload_preview()

    def _describe(self, text: str) -> None:
        if self.current:
            self.current.description = text
            self._reload_preview()

    def _set_target(self) -> None:
        if self.current:
            self.current.target = self._target_combo.currentData()
            self._update_use_button()
