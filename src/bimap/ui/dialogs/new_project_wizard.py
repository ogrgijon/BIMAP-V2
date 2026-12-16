"""New Project wizard: pick a project type and start from a ready-made pack.

Steps:  Project type  →  Details (name, start view, what to include)  →  Review.

The wizard never touches the open project.  The caller reads:

    wizard.template_id   → id of the chosen ProjectTemplate
    wizard.options()     → TemplateOptions for ``build_project``
"""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from bimap.data.symbol_library import SYMBOLS, symbol_pixmap
from bimap.engine.project_templates import (
    TEMPLATES,
    ProjectTemplate,
    TemplateOptions,
    get_template,
    template_description,
    template_name,
)
from bimap.i18n import get_language, t
from bimap.ui._utils import show_help_dialog

_MUTED = "color:#8a8a8a;"
_PAGE_TYPE, _PAGE_DETAILS, _PAGE_REVIEW = range(3)


def _icon(symbol_id: str, color: str, size: int) -> QIcon:
    return QIcon(symbol_pixmap(symbol_id, color, size))


def _lang_pick(pair: tuple[str, str]) -> str:
    return pair[1] if get_language() == "es" else pair[0]


def _counts(tpl: ProjectTemplate) -> str:
    return t("{layers} layers · {symbols} symbols · {styles} line/area styles · {forms} forms").format(
        layers=len(tpl.layers), symbols=len(tpl.symbols),
        styles=len(tpl.styles), forms=len(tpl.forms),
    )


# ══════════════════════════════════════════════════════════════════════════════
#  Page 1 — project type
# ══════════════════════════════════════════════════════════════════════════════

class _TypePage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle(t("What kind of project are you starting?"))
        self.setSubTitle(t(
            "Each type installs layers, technical symbols, line styles and data forms "
            "so you can start mapping straight away."
        ))
        root = QHBoxLayout(self)

        self._list = QListWidget()
        self._list.setIconSize(QSize(32, 32))
        self._list.setSpacing(1)
        self._list.setMinimumWidth(250)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        for tpl in TEMPLATES:
            item = QListWidgetItem(_icon(tpl.icon, tpl.color, 32), template_name(tpl))
            item.setData(Qt.ItemDataRole.UserRole, tpl.id)
            self._list.addItem(item)
        root.addWidget(self._list, 0)

        right = QVBoxLayout()
        self._title = QLabel()
        self._title.setStyleSheet("font-size:16px;font-weight:bold;")
        self._desc = QLabel()
        self._desc.setWordWrap(True)
        self._stats = QLabel()
        self._stats.setStyleSheet(_MUTED)
        self._stats.setWordWrap(True)
        self._layers = QLabel()
        self._layers.setWordWrap(True)
        self._layers.setTextFormat(Qt.TextFormat.RichText)
        right.addWidget(self._title)
        right.addWidget(self._desc)
        right.addWidget(self._stats)
        right.addWidget(self._layers)
        right.addWidget(QLabel(t("Symbol pack")))

        self._symbols = QListWidget()
        self._symbols.setViewMode(QListView.ViewMode.IconMode)
        self._symbols.setResizeMode(QListView.ResizeMode.Adjust)
        self._symbols.setMovement(QListView.Movement.Static)
        self._symbols.setIconSize(QSize(36, 36))
        self._symbols.setGridSize(QSize(92, 74))
        self._symbols.setWordWrap(True)
        self._symbols.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._symbols.setMinimumHeight(170)
        right.addWidget(self._symbols, 1)
        root.addLayout(right, 1)

        self._list.currentItemChanged.connect(self._on_changed)
        self._list.setCurrentRow(0)

    def template_id(self) -> str:
        item = self._list.currentItem()
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else TEMPLATES[0].id

    def _on_changed(self, *_args) -> None:
        tpl = get_template(self.template_id())
        self._title.setText(template_name(tpl))
        self._desc.setText(template_description(tpl))
        self._stats.setText(_counts(tpl))
        if tpl.layers:
            chips = "  ".join(
                f'<span style="color:{lyr.color};">●</span>&nbsp;{_lang_pick(lyr.name)}'
                for lyr in tpl.layers
            )
            self._layers.setText(chips)
        else:
            self._layers.setText("")
        self._symbols.clear()
        color_of = {lyr.key: lyr.color for lyr in tpl.layers}
        for spec in tpl.symbols:
            sym = SYMBOLS[spec.symbol]
            color = color_of.get(spec.layer, tpl.color)
            item = QListWidgetItem(_icon(sym.id, color, 36), sym.label)
            item.setToolTip(sym.label)
            self._symbols.addItem(item)
        self.completeChanged.emit()


# ══════════════════════════════════════════════════════════════════════════════
#  Page 2 — details
# ══════════════════════════════════════════════════════════════════════════════

class _DetailsPage(QWizardPage):
    def __init__(self, view: tuple[float, float, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle(t("Project details"))
        self.setSubTitle(t("Name the project, choose where the map opens and what to install."))
        self._view = view
        self._name_edited = False
        self._zoom_edited = False

        self.name_edit = QLineEdit()
        self.name_edit.textEdited.connect(lambda _t: setattr(self, "_name_edited", True))
        self.lat = QDoubleSpinBox()
        self.lat.setRange(-85.0, 85.0)
        self.lat.setDecimals(6)
        self.lon = QDoubleSpinBox()
        self.lon.setRange(-180.0, 180.0)
        self.lon.setDecimals(6)
        self.zoom = QSpinBox()
        self.zoom.setRange(1, 21)
        self._load_view()
        self.zoom.valueChanged.connect(self._on_zoom_changed)

        btn_view = QPushButton(t("Use current map view"))
        btn_view.clicked.connect(self._load_view)

        form = QFormLayout()
        form.addRow(t("Project name"), self.name_edit)

        loc = QGroupBox(t("Starting view"))
        loc_form = QFormLayout(loc)
        loc_form.addRow(t("Latitude"), self.lat)
        loc_form.addRow(t("Longitude"), self.lon)
        loc_form.addRow(t("Zoom"), self.zoom)
        loc_form.addRow(btn_view)

        inc = QGroupBox(t("Install in the new project"))
        inc_l = QVBoxLayout(inc)
        self.chk_layers = QCheckBox(t("Layers (colour-coded by network / theme)"))
        self.chk_symbols = QCheckBox(t("Technical symbol palette"))
        self.chk_styles = QCheckBox(t("Line and area style presets"))
        self.chk_forms = QCheckBox(t("Data-collection forms"))
        for chk in (self.chk_layers, self.chk_symbols, self.chk_styles, self.chk_forms):
            chk.setChecked(True)
            inc_l.addWidget(chk)
        hint = QLabel(t("Symbols link to forms and layers, so keep all of them for the best result."))
        hint.setWordWrap(True)
        hint.setStyleSheet(_MUTED)
        inc_l.addWidget(hint)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(loc)
        root.addWidget(inc)
        root.addStretch(1)

    def _load_view(self) -> None:
        lat, lon, zoom = self._view
        self.lat.setValue(lat)
        self.lon.setValue(lon)
        self.zoom.setValue(zoom)

    def _on_zoom_changed(self, _value: int) -> None:
        # Programmatic changes happen while the page is being initialised.
        if self.isVisible():
            self._zoom_edited = True

    def initializePage(self) -> None:  # noqa: N802
        """Pre-fill the name and zoom from the chosen type unless the user edited them."""
        wiz = self.wizard()
        if not isinstance(wiz, NewProjectWizard):
            return
        tpl = get_template(wiz.template_id)
        if not self._name_edited:
            self.name_edit.setText(template_name(tpl))
        if not self._zoom_edited:
            self.zoom.setValue(tpl.zoom)


# ══════════════════════════════════════════════════════════════════════════════
#  Page 3 — review
# ══════════════════════════════════════════════════════════════════════════════

class _ReviewPage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle(t("Ready to create"))
        self.setSubTitle(t("Review what will be created, then press Create."))
        self._text = QLabel()
        self._text.setWordWrap(True)
        self._text.setTextFormat(Qt.TextFormat.RichText)
        self._text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        root = QVBoxLayout(self)
        root.addWidget(self._text, 1)

    def initializePage(self) -> None:  # noqa: N802
        wiz = self.wizard()
        if not isinstance(wiz, NewProjectWizard):
            return
        tpl = get_template(wiz.template_id)
        o = wiz.options()
        rows = [
            f"<h3>{o.name or template_name(tpl)}</h3>",
            f"<p><b>{t('Type')}:</b> {template_name(tpl)}<br>"
            f"<b>{t('Start view')}:</b> {o.lat:.5f}, {o.lon:.5f} (zoom {o.zoom})</p>",
            "<ul>",
        ]
        if o.include_layers and tpl.layers:
            rows.append(f"<li>{t('Layers')}: {len(tpl.layers)}</li>")
        if o.include_symbols:
            rows.append(f"<li>{t('Symbols')}: {len(tpl.symbols)}</li>")
        if o.include_styles:
            rows.append(f"<li>{t('Style presets')}: {len(tpl.styles)}</li>")
        if o.include_forms:
            rows.append(f"<li>{t('Forms')}: {len(tpl.forms)}</li>")
        rows.append("</ul>")
        rows.append(
            f"<p style='{_MUTED}'>"
            + t("Find the symbols in a marker's Properties → Icon → Symbols…, and the "
                "line/area styles in the style-preset menu.")
            + "</p>"
        )
        self._text.setText("".join(rows))


# ══════════════════════════════════════════════════════════════════════════════
#  Wizard
# ══════════════════════════════════════════════════════════════════════════════

class NewProjectWizard(QWizard):
    def __init__(self, current_view: tuple[float, float, int] = (43.5453, -5.6615, 12),
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("New Project"))
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setMinimumSize(900, 660)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setButtonText(QWizard.WizardButton.FinishButton, t("Create"))
        self.setOption(QWizard.WizardOption.HaveHelpButton, True)
        self.setButtonText(QWizard.WizardButton.HelpButton, t("Help"))
        self.helpRequested.connect(
            lambda: show_help_dialog(self, t("Application Help"), t("New Project window help")))

        self._type_page = _TypePage()
        self._details = _DetailsPage(current_view)
        self._review = _ReviewPage()
        self.setPage(_PAGE_TYPE, self._type_page)
        self.setPage(_PAGE_DETAILS, self._details)
        self.setPage(_PAGE_REVIEW, self._review)

    @property
    def template_id(self) -> str:
        return self._type_page.template_id()

    def options(self) -> TemplateOptions:
        d = self._details
        return TemplateOptions(
            name=d.name_edit.text().strip(),
            lat=d.lat.value(),
            lon=d.lon.value(),
            zoom=d.zoom.value(),
            include_layers=d.chk_layers.isChecked(),
            include_symbols=d.chk_symbols.isChecked(),
            include_styles=d.chk_styles.isChecked(),
            include_forms=d.chk_forms.isChecked(),
        )
