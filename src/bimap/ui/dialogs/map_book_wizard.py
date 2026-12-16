"""Step-by-step wizard for the Map Book (libro maestro de mapa) generator.

Steps:  Welcome (mini tour)  →  Area  →  Paper & scale  →  Review & generate.

The wizard never touches the project itself.  The caller reads the results:

    wizard.plan()            → MapBookPlan to render (when accepted)
    wizard.draw_request      → "polygon" | "rectangle" | ""  (user wants to draw an area first)
    wizard.place_to_apply    → DelimitationResult | None     (a searched place to store as
                                                              the project delimitation)
"""

from __future__ import annotations

import math
import os
from dataclasses import replace
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QSettings, QSize, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from bimap.config import APP_NAME
from bimap.engine.delimitation import DelimitationResult
from bimap.engine.legend import (
    LegendEntry,
    apply_legend_config,
    build_legend_entries,
    draw_legend_box,
    entry_label,
    is_hidden,
    legend_swatch_pixmap,
)
from bimap.engine.map_book import (
    PAPER_MM,
    SCALE_PRESETS,
    BookEstimate,
    MapBookPlan,
    MapBookSettings,
    Outline,
    draw_north_arrow,
    estimate_book,
    default_output_path,
    normalize_output_path,
    unique_output_path,
    outline_from_lonlat,
    outlines_from_zones,
    plan_map_book,
    suggest_scale,
)
from bimap.i18n import t
from bimap.models.project import Project
from bimap.models.zone import Zone, ZoneType

_MUTED = "color:#8a8a8a;"
_ERR = "color:#C62828;font-weight:bold;"
_WARN = "color:#E65100;"
_OK = "color:#2E7D32;"

_PAGE_INTRO, _PAGE_AREA, _PAGE_FORMAT, _PAGE_LEGEND, _PAGE_REVIEW = range(5)


def _scale_hint(scale: int) -> str:
    if scale <= 1000:
        return t("Block / building detail — every house and small street.")
    if scale <= 2500:
        return t("Street-level detail — good for urban plots and utilities.")
    if scale <= 5000:
        return t("Neighbourhood — streets, buildings and points of interest.")
    if scale <= 10000:
        return t("District — main streets and blocks.")
    if scale <= 25000:
        return t("Town overview — roads and districts.")
    return t("Region overview — general layout only.")


def _muted(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet(_MUTED)
    return lab


# ══════════════════════════════════════════════════════════════════════════════
#  Live preview of the sector grid
# ══════════════════════════════════════════════════════════════════════════════

class _GridPreview(QWidget):
    """Draws the zone outline(s) and the numbered sheet grid."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(260, 230)
        self._plan: MapBookPlan | None = None
        self._outlines: list[Outline] = []

    def set_data(self, plan: MapBookPlan | None, outlines: list[Outline]) -> None:
        self._plan, self._outlines = plan, outlines
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#f4f6f8"))
        p.setPen(QPen(QColor("#c5cbd3")))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if not self._outlines:
            p.end()
            return
        sectors = self._plan.sectors if self._plan and not self._plan.too_large else []
        xs = [x for o in self._outlines for x, _ in o.pts] + [v for s in sectors for v in (s.x0, s.x1)]
        ys = [y for o in self._outlines for _, y in o.pts] + [v for s in sectors for v in (s.y0, s.y1)]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        pad = 14
        w, h = self.width() - 2 * pad, self.height() - 2 * pad
        sc = min(w / max(x1 - x0, 1e-6), h / max(y1 - y0, 1e-6))
        ox = pad + (w - (x1 - x0) * sc) / 2
        oy = pad + (h - (y1 - y0) * sc) / 2

        def pt(x: float, y: float) -> QPointF:
            return QPointF(ox + (x - x0) * sc, oy + (y1 - y) * sc)

        for s in sectors:
            a, b = pt(s.x0, s.y1), pt(s.x1, s.y0)
            r = QRectF(a, b)
            even = (s.row + s.col) % 2 == 0
            c = QColor("#E53935" if even else "#1E88E5")
            c.setAlpha(50)
            p.setBrush(QBrush(c))
            p.setPen(QPen(QColor("#B71C1C"), 1))
            p.drawRect(r)
            if r.width() > 16 and r.height() > 12:
                f = QFont()
                f.setBold(True)
                f.setPixelSize(int(max(8, min(r.width(), r.height()) * 0.33)))
                p.setFont(f)
                p.setPen(QColor("#7F0000"))
                p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), str(s.number))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#0D47A1"), 2))
        for o in self._outlines:
            poly = QPolygonF([pt(x, y) for x, y in o.pts])
            p.drawPolygon(poly) if o.closed else p.drawPolyline(poly)
        p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  Pages
# ══════════════════════════════════════════════════════════════════════════════

class _IntroPage(QWizardPage):
    def __init__(self) -> None:
        super().__init__()
        self.setTitle(t("Map Book Wizard"))
        self.setSubTitle(t("Turn an area of your map into a numbered set of printable sheets."))
        lay = QVBoxLayout(self)
        steps = (
            ("1", t("Choose the area"), t("Use a zone you drew, a searched city/province, or draw a new area.")),
            ("2", t("Pick paper size and scale"), t("You see instantly how many sheets you will get. Need fewer? Use “Suggest scale”.")),
            ("3", t("Set up the legend"), t("Choose what the legend lists, rename entries and pick its corner. It is drawn on every sheet, listing only what appears there.")),
            ("4", t("Review and generate"), t("You get one PDF: a master index page showing how the sheets are laid out, then one page per sector.")),
        )
        for num, head, body in steps:
            row = QHBoxLayout()
            badge = QLabel(num)
            badge.setFixedSize(34, 34)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet("background:#1E88E5;color:white;border-radius:17px;font-weight:bold;font-size:16px;")
            txt = QLabel(f"<b>{head}</b><br><span style='{_MUTED}'>{body}</span>")
            txt.setWordWrap(True)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(txt, 1)
            lay.addLayout(row)
            lay.addSpacing(6)
        lay.addStretch()
        self.skip = QCheckBox(t("Don't show this introduction again"))
        lay.addWidget(self.skip)
        lay.addWidget(_muted(t("Tip: press the Help button at any step for guidance.")))


class _AreaPage(QWizardPage):
    def __init__(self, wiz: "MapBookWizard") -> None:
        super().__init__()
        self._w = wiz
        self.setTitle(t("Step 1 · Choose the area"))
        self.setSubTitle(t("Which part of the map should the book cover?"))
        lay = QVBoxLayout(self)
        self._group = QButtonGroup(self)

        # A: project zones
        self.rb_zones = QRadioButton(t("Zone(s) of this project"))
        self.zone_list = QListWidget()
        self.zone_list.setMaximumHeight(110)
        self.zone_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for z in wiz.zones:
            it = QListWidgetItem(z.name)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if str(z.id) in wiz.selected_ids
                             else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, str(z.id))
            self.zone_list.addItem(it)
        lay.addWidget(self.rb_zones)
        lay.addWidget(self.zone_list)
        if not wiz.zones:
            self.rb_zones.setEnabled(False)
            self.zone_list.setEnabled(False)
            self.rb_zones.setText(t("Zone(s) of this project") + " — " + t("none yet"))

        # B: delimitation
        self.rb_deli = QRadioButton(
            t("Project delimitation") + (f": {wiz.delimitation[0]}" if wiz.delimitation else ""))
        self.rb_deli.setEnabled(wiz.delimitation is not None)
        if wiz.delimitation is None:
            self.rb_deli.setText(t("Project delimitation") + " — " + t("not set"))
        lay.addWidget(self.rb_deli)

        # C: search place
        self.rb_place = QRadioButton(t("Search a city, province or country"))
        row = QHBoxLayout()
        self.btn_search = QPushButton(t("Search…"))
        self.btn_search.clicked.connect(self._search)
        self.place_lbl = _muted(t("Outlines come from OpenStreetMap (Nominatim)."))
        row.addWidget(self.btn_search)
        row.addWidget(self.place_lbl, 1)
        self.chk_set_deli = QCheckBox(t("Also set it as the project delimitation"))
        self.chk_set_deli.setChecked(True)
        lay.addWidget(self.rb_place)
        lay.addLayout(row)
        lay.addWidget(self.chk_set_deli)

        # D: draw
        self.rb_draw = QRadioButton(t("Draw a new area on the map"))
        drow = QHBoxLayout()
        b1 = QPushButton(t("Polygon"))
        b2 = QPushButton(t("Rectangle"))
        b1.clicked.connect(lambda: self._draw("polygon"))
        b2.clicked.connect(lambda: self._draw("rectangle"))
        drow.addWidget(b1)
        drow.addWidget(b2)
        drow.addWidget(_muted(t("The wizard closes and reopens when you finish drawing.")), 1)
        lay.addWidget(self.rb_draw)
        lay.addLayout(drow)

        for rb in (self.rb_zones, self.rb_deli, self.rb_place, self.rb_draw):
            self._group.addButton(rb)
            rb.toggled.connect(self._changed)
        self.zone_list.itemChanged.connect(self._changed)

        lay.addStretch()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

        # Smart default
        if any(str(z.id) in wiz.selected_ids for z in wiz.zones):
            self.rb_zones.setChecked(True)
        elif wiz.delimitation:
            self.rb_deli.setChecked(True)
        elif wiz.zones:
            self.rb_zones.setChecked(True)
        else:
            self.rb_place.setChecked(True)
        self._changed()

    # -- helpers -----------------------------------------------------------------
    def _search(self) -> None:
        from bimap.ui.dialogs.delimitation_dialog import DelimitationDialog
        dlg = DelimitationDialog(current_name="", parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result_item is None:
            return
        self._w.place = dlg.result_item
        self.place_lbl.setText(f"✔ {dlg.result_item.name}")
        self.place_lbl.setStyleSheet(_OK)
        self.rb_place.setChecked(True)
        self._changed()

    def _draw(self, kind: str) -> None:
        self._w.draw_request = kind
        self._w.reject()

    def chosen(self) -> tuple[list[Outline], list[str]]:
        w = self._w
        if self.rb_zones.isChecked():
            ids = {self.zone_list.item(i).data(Qt.ItemDataRole.UserRole)
                   for i in range(self.zone_list.count())
                   if self.zone_list.item(i).checkState() == Qt.CheckState.Checked}
            zs = [z for z in w.zones if str(z.id) in ids]
            return outlines_from_zones(zs), [z.name for z in zs]
        if self.rb_deli.isChecked() and w.delimitation:
            o = outline_from_lonlat(w.delimitation[1])
            return ([o] if o else []), [w.delimitation[0]]
        if self.rb_place.isChecked() and w.place:
            poly = w.place.polygon or w.place.bbox_polygon()
            o = outline_from_lonlat(poly)
            return ([o] if o else []), [w.place.name]
        return [], []

    def _changed(self, *_a) -> None:
        self.zone_list.setEnabled(self.rb_zones.isChecked() and bool(self._w.zones))
        self.btn_search.setEnabled(True)
        self.chk_set_deli.setEnabled(self.rb_place.isChecked())
        outlines, names = self.chosen()
        if outlines:
            xs = [x for o in outlines for x, _ in o.pts]
            ys = [y for o in outlines for _, y in o.pts]
            from bimap.engine.map_book import from_merc
            lat, _ = from_merc((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
            k = math.cos(math.radians(lat))
            wk, hk = (max(xs) - min(xs)) * k / 1000, (max(ys) - min(ys)) * k / 1000
            self.summary.setText(f"<b>{t('Area')}:</b> {', '.join(names[:3])}"
                                 f"{' …' if len(names) > 3 else ''} · ≈ {wk:.1f} × {hk:.1f} km")
            self.summary.setStyleSheet(_OK)
        else:
            hint = (t("Tick at least one zone.") if self.rb_zones.isChecked()
                    else t("Choose a place with “Search…”.") if self.rb_place.isChecked()
                    else t("Use one of the drawing buttons.") if self.rb_draw.isChecked()
                    else t("No area selected."))
            self.summary.setText(hint)
            self.summary.setStyleSheet(_WARN)
        self.completeChanged.emit()

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self.chosen()[0])

    def validatePage(self) -> bool:  # noqa: N802
        self._w.area_outlines, self._w.area_names = self.chosen()
        self._w.apply_place = self.rb_place.isChecked() and self.chk_set_deli.isChecked()
        return True


class _FormatPage(QWizardPage):
    def __init__(self, wiz: "MapBookWizard") -> None:
        super().__init__()
        self._w = wiz
        self.setTitle(t("Step 2 · Paper size and scale"))
        self.setSubTitle(t("The preview shows how the area is split into numbered sheets."))
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        form = QFormLayout()

        self.paper = QComboBox()
        for name, (pw, ph) in PAPER_MM.items():
            self.paper.addItem(f"{name}  ({pw:.0f} × {ph:.0f} mm)", name)
        self.paper.setCurrentIndex(self.paper.findData("A4"))
        self.paper.setToolTip(t("Physical paper the sheets will be printed on."))
        form.addRow(t("Paper size"), self.paper)

        self.orient = QComboBox()
        for label, key in ((t("Automatic (fewest sheets)"), "auto"),
                           (t("Landscape"), "landscape"), (t("Portrait"), "portrait")):
            self.orient.addItem(label, key)
        self.orient.setToolTip(t("Automatic picks whichever orientation needs fewer sheets."))
        form.addRow(t("Orientation"), self.orient)

        self.scale = QComboBox()
        self.scale.setEditable(True)
        for sc in SCALE_PRESETS:
            self.scale.addItem(f"1:{sc}", sc)
        self.scale.setCurrentIndex(SCALE_PRESETS.index(5000))
        self.scale.setToolTip(t("1:5000 means 1 cm on paper = 50 m on the ground. You can type any value."))
        form.addRow(t("Output scale"), self.scale)
        left.addLayout(form)
        self.hint = _muted("")
        left.addWidget(self.hint)

        box = QGroupBox(t("Not sure which scale? Let me suggest one"))
        bl = QHBoxLayout(box)
        bl.addWidget(QLabel(t("About")))
        self.target = QSpinBox()
        self.target.setRange(1, 200)
        self.target.setValue(12)
        bl.addWidget(self.target)
        bl.addWidget(QLabel(t("sheets")))
        btn = QPushButton(t("Suggest scale"))
        btn.clicked.connect(self._suggest)
        bl.addWidget(btn)
        bl.addStretch()
        left.addWidget(box)

        left.addStretch()
        self.status = QLabel()
        self.status.setWordWrap(True)
        left.addWidget(self.status)
        root.addLayout(left, 1)

        self.preview = _GridPreview()
        root.addWidget(self.preview, 1)

        for c in (self.paper, self.orient):
            c.currentIndexChanged.connect(self.refresh)
        self.scale.editTextChanged.connect(self.refresh)

    # -- logic -------------------------------------------------------------------
    def scale_value(self) -> int | None:
        txt = self.scale.currentText().strip().replace(".", "").replace(",", "")
        if ":" in txt:
            txt = txt.split(":", 1)[1]
        return int(txt) if txt.isdigit() and int(txt) > 0 else None

    def _base_settings(self) -> MapBookSettings | None:
        sc = self.scale_value()
        if sc is None:
            return None
        return replace(self._w.settings_defaults(), paper=self.paper.currentData(),
                       orientation=self.orient.currentData(), scale=sc)

    def _suggest(self) -> None:
        base = self._base_settings() or self._w.settings_defaults()
        sc = suggest_scale(self._w.area_outlines, base, self.target.value(), self._w.max_zoom)
        if sc is None:
            QMessageBox.information(
                self, t("Suggest scale"),
                t("No standard scale fits that many sheets. Try a bigger paper size or more sheets."))
            return
        self.scale.setEditText(f"1:{sc}")

    def initializePage(self) -> None:  # noqa: N802
        self.refresh()

    def refresh(self, *_a) -> None:
        s = self._base_settings()
        if s is None:
            self.hint.setText("")
            self.status.setText(t("Enter a valid scale, e.g. 1:5000."))
            self.status.setStyleSheet(_ERR)
            self.preview.set_data(None, self._w.area_outlines)
            self._ok = False
            self.completeChanged.emit()
            return
        self.hint.setText(_scale_hint(s.scale))
        plan = plan_map_book(self._w.area_outlines, s)
        est = estimate_book(plan, self._w.max_zoom)
        self.preview.set_data(plan, self._w.area_outlines)
        self._ok = bool(plan.sectors) and not est.error
        if est.error:
            self.status.setText(f"⛔ {est.error}")
            self.status.setStyleSheet(_ERR)
        else:
            gw, gh = plan.ground_size_m
            txt = (f"<b>{len(plan.sectors)}</b> {t('sectors')} ({plan.cols} × {plan.rows}) · "
                   f"<b>{plan.page_count}</b> {t('pages')}<br>"
                   f"{t('Each sheet covers')} {gw:,.0f} × {gh:,.0f} m").replace(",", ".")
            for wmsg in est.warnings:
                txt += f"<br><span style='{_WARN}'>⚠ {wmsg}</span>"
            self.status.setText(txt)
            self.status.setStyleSheet("")
        self.completeChanged.emit()

    def isComplete(self) -> bool:  # noqa: N802
        return getattr(self, "_ok", False)


class _LegendPreview(QWidget):
    """WYSIWYG mock of one sheet: map frame, info strip and the legend box."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(300, 240)
        self.page_mm = (297.0, 210.0)
        self.margin_mm, self.strip_mm = 10.0, 22.0
        self.entries: list[LegendEntry] = []
        self.title = "Legend"
        self.corner = "tr"
        self.enabled = True
        self.north = True
        self.north_corner = "tl"

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#e9edf1"))
        pw, ph = self.page_mm
        avail_w, avail_h = self.width() - 16, self.height() - 16
        k = min(avail_w / pw, avail_h / ph)                      # px per mm
        x0, y0 = (self.width() - pw * k) / 2, (self.height() - ph * k) / 2
        p.setPen(QPen(QColor("#9aa5b1")))
        p.setBrush(QColor("#ffffff"))
        p.drawRect(QRectF(x0, y0, pw * k, ph * k))
        m, strip = self.margin_mm * k, self.strip_mm * k
        frame = QRectF(x0 + m, y0 + m, pw * k - 2 * m, ph * k - 2 * m - strip)
        p.setBrush(QColor("#cfe3cf"))
        p.setPen(QPen(QColor("#000000"), 1.4))
        p.drawRect(frame)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#000000")))
        p.drawRect(QRectF(frame.left(), frame.bottom(), frame.width(), strip))
        p.setPen(QPen(QColor("#b9c8b9"), 1))
        for i in range(1, 5):                                    # fake map texture
            p.drawLine(QPointF(frame.left() + frame.width() * i / 5, frame.top()),
                       QPointF(frame.left() + frame.width() * i / 5 + 30, frame.bottom()))
        box = None
        if self.enabled and self.entries:
            box = draw_legend_box(p, self.entries, self.title, k * 25.4, frame, self.corner,
                                  font_mm=2.2, max_w_mm=70.0, max_h_mm=self.page_mm[1] * 0.45)
        if self.north:
            draw_north_arrow(p, frame, self.north_corner, k * 25.4, avoid=box)
        p.end()


class _LegendPage(QWizardPage):
    """Legend setup — its own step so it can't be missed."""

    def __init__(self, wiz: "MapBookWizard") -> None:
        super().__init__()
        self._w = wiz
        self._entries: list[LegendEntry] = []
        self.setTitle(t("Step 3 · Legend and north arrow"))
        self.setSubTitle(t("The legend is built from your map and drawn on every sheet. "
                           "Pick what it lists, and where the legend and the north symbol go."))
        st = wiz.qsettings
        root = QHBoxLayout(self)
        left = QVBoxLayout()

        self.enable = QCheckBox(t("Add a legend to the map book"))
        f = self.enable.font()
        f.setBold(True)
        self.enable.setFont(f)
        self.enable.setChecked(True)
        left.addWidget(self.enable)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        # One title for the whole book: the legend heading is the book title, so the two
        # can never disagree.  It is edited in the last step; shown here for reference.
        self.title_note = _muted("")
        form.addRow(t("Legend title"), self.title_note)

        grid = QGridLayout()
        self.corners = QButtonGroup(self)
        saved = str(st.value("map_book/legend_corner", "tr"))
        for idx, (key, arrow, tip) in enumerate((
                ("tl", "↖", t("Top left")), ("tr", "↗", t("Top right")),
                ("bl", "↙", t("Bottom left")), ("br", "↘", t("Bottom right")))):
            rb = QRadioButton(f"{arrow}  {tip}")
            rb.setProperty("corner", key)
            rb.setChecked(key == saved or (saved not in ("tl", "tr", "bl", "br") and key == "tr"))
            self.corners.addButton(rb)
            grid.addWidget(rb, idx // 2, idx % 2)
        form.addRow(t("Position on the map"), grid)
        body.addLayout(form)

        self.only_sheet = QCheckBox(t("On each sheet, list only what appears on that sheet"))
        self.only_sheet.setChecked(st.value("map_book/legend_only_sheet", True, type=bool))
        self.only_sheet.setToolTip(t("Keeps the legend short. The master index always shows everything."))
        self.page_chk = QCheckBox(t("Also add a full legend page at the end"))
        self.page_chk.setChecked(st.value("map_book/legend_page", False, type=bool))
        body.addWidget(self.only_sheet)
        body.addWidget(self.page_chk)

        body.addWidget(QLabel(t("Entries — untick to leave one out, edit a label to rename it:")))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([t("Show"), t("Display Label"), t("Items")])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setIconSize(QSize(34, 20))
        self.table.setMinimumHeight(150)
        body.addWidget(self.table, 1)
        row = QHBoxLayout()
        b_all, b_none = QPushButton(t("Select all")), QPushButton(t("Select none"))
        b_all.clicked.connect(lambda: self._set_all(True))
        b_none.clicked.connect(lambda: self._set_all(False))
        row.addWidget(b_all)
        row.addWidget(b_none)
        row.addStretch()
        body.addLayout(row)
        left.addWidget(self.body, 1)

        # North arrow — independent of the legend, so it sits outside ``self.body``
        self.north_chk = QCheckBox(t("Show a true-north symbol on every sheet"))
        f2 = self.north_chk.font()
        f2.setBold(True)
        self.north_chk.setFont(f2)
        self.north_chk.setChecked(st.value("map_book/north_arrow", True, type=bool))
        left.addWidget(self.north_chk)
        self.north_box = QWidget()
        nrow = QHBoxLayout(self.north_box)
        nrow.setContentsMargins(0, 0, 0, 0)
        nrow.addWidget(QLabel(t("Position on the map")))
        self.north_corners = QButtonGroup(self)
        saved_n = str(st.value("map_book/north_corner", "tl"))
        if saved_n not in ("tl", "tr", "bl", "br"):
            saved_n = "tl"
        for key, arrow, tip in (("tl", "↖", t("Top left")), ("tr", "↗", t("Top right")),
                                ("bl", "↙", t("Bottom left")), ("br", "↘", t("Bottom right"))):
            rb = QRadioButton(f"{arrow} {tip}")
            rb.setProperty("corner", key)
            rb.setChecked(key == saved_n)
            self.north_corners.addButton(rb)
            nrow.addWidget(rb)
        nrow.addStretch()
        left.addWidget(self.north_box)

        self.empty = QLabel(t("Nothing to show yet — your project has no zones or markers. "
                              "Add some, or continue without a legend."))
        self.empty.setWordWrap(True)
        self.empty.setStyleSheet(_WARN)
        left.addWidget(self.empty)
        root.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel(f"<b>{t('Preview of one sheet')}</b>"))
        self.preview = _LegendPreview()
        right.addWidget(self.preview, 1)
        self.note = _muted("")
        right.addWidget(self.note)
        root.addLayout(right, 1)

        self.enable.toggled.connect(self._changed)
        self.corners.buttonClicked.connect(self._changed)
        self.only_sheet.toggled.connect(self._changed)
        self.page_chk.toggled.connect(self._changed)
        self.table.itemChanged.connect(self._changed)
        self.north_chk.toggled.connect(self._changed)
        self.north_corners.buttonClicked.connect(self._changed)

    def north_corner(self) -> str:
        btn = self.north_corners.checkedButton()
        return str(btn.property("corner")) if btn else "tl"

    # -- data ------------------------------------------------------------------
    def _populate(self) -> None:
        project = self._w.legend_project
        self._entries = build_legend_entries(project) if project is not None else []
        layout = project.pdf_layout if project is not None else None
        hidden = layout.legend_hidden_layers if layout else []
        labels = layout.legend_custom_labels if layout else {}
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._entries))
        for i, e in enumerate(self._entries):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Unchecked if is_hidden(e, hidden)
                              else Qt.CheckState.Checked)
            chk.setIcon(QIcon(legend_swatch_pixmap(e, 34, 20)))
            chk.setData(Qt.ItemDataRole.UserRole, e.key)
            lbl = QTableWidgetItem(entry_label(e, labels))
            lbl.setData(Qt.ItemDataRole.UserRole + 1, e.label)
            cnt = QTableWidgetItem(f"×{e.count}")
            cnt.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(i, 0, chk)
            self.table.setItem(i, 1, lbl)
            self.table.setItem(i, 2, cnt)
        self.table.blockSignals(False)

    def _collect(self) -> tuple[list[str], dict[str, str]]:
        hidden, labels = [], {}
        for i in range(self.table.rowCount()):
            chk, lbl = self.table.item(i, 0), self.table.item(i, 1)
            key = chk.data(Qt.ItemDataRole.UserRole)
            if chk.checkState() == Qt.CheckState.Unchecked:
                hidden.append(key)
            text = lbl.text().strip()
            if text and text != lbl.data(Qt.ItemDataRole.UserRole + 1):
                labels[key] = text
        return hidden, labels

    def corner(self) -> str:
        btn = self.corners.checkedButton()
        return str(btn.property("corner")) if btn else "tr"

    def values(self) -> dict:
        hidden, labels = self._collect()
        return dict(
            legend=self.enable.isChecked(),
            legend_title=self._w.book_title(),
            legend_corner=self.corner(),
            legend_only_on_sheet=self.only_sheet.isChecked(),
            legend_page=self.page_chk.isChecked(),
            legend_hidden=hidden, legend_labels=labels,
            north_arrow=self.north_chk.isChecked(),
            north_corner=self.north_corner(),
        )

    def north_summary(self) -> str:
        if not self.north_chk.isChecked():
            return t("none")
        return {"tl": t("top left"), "tr": t("top right"),
                "bl": t("bottom left"), "br": t("bottom right")}[self.north_corner()]

    def summary(self) -> str:
        v = self.values()
        if not v["legend"]:
            return t("none")
        shown = sum(1 for i in range(self.table.rowCount())
                    if self.table.item(i, 0).checkState() == Qt.CheckState.Checked)
        pos = {"tl": t("top left"), "tr": t("top right"),
               "bl": t("bottom left"), "br": t("bottom right")}[v["legend_corner"]]
        extra = f" · {t('plus a legend page')}" if v["legend_page"] else ""
        return f"{shown} {t('entries')} · {pos}{extra}"

    def save_preferences(self) -> None:
        st = self._w.qsettings
        st.setValue("map_book/legend_corner", self.corner())
        st.setValue("map_book/legend_only_sheet", self.only_sheet.isChecked())
        st.setValue("map_book/legend_page", self.page_chk.isChecked())
        st.setValue("map_book/north_arrow", self.north_chk.isChecked())
        st.setValue("map_book/north_corner", self.north_corner())

    # -- ui ----------------------------------------------------------------------
    def _set_all(self, on: bool) -> None:
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            self.table.item(i, 0).setCheckState(
                Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.table.blockSignals(False)
        self._changed()

    def initializePage(self) -> None:  # noqa: N802
        self._populate()
        self.title_note.setText(f"“{self._w.book_title()}” — {t('the book title; change it in the last step')}")
        s = self._w.format_page._base_settings()
        if s is not None and self._w.area_outlines:
            plan = plan_map_book(self._w.area_outlines, s)
            self.preview.page_mm = plan.page_mm
            self.preview.margin_mm, self.preview.strip_mm = s.margin_mm, s.strip_mm
        self._changed()

    def _changed(self, *_a) -> None:
        has = bool(self._entries)
        self.empty.setVisible(not has)
        # Inputs are never disabled: the user can always type a title, pick a corner or
        # rename entries; the checkboxes only decide whether things are drawn.
        on = self.enable.isChecked() and has
        v = self.values()
        self.preview.north = self.north_chk.isChecked()
        self.preview.north_corner = self.north_corner()
        self.preview.enabled = on
        self.preview.title = v["legend_title"]
        self.preview.corner = v["legend_corner"]
        self.preview.entries = apply_legend_config(self._entries, v["legend_hidden"], v["legend_labels"])
        self.preview.update()
        if on and not self.preview.entries:
            self.note.setText(t("Every entry is unticked — the legend will not be drawn."))
            self.note.setStyleSheet(_WARN)
        else:
            self.note.setText(t("The preview shows the whole legend; with “only what appears on that sheet” each sheet may list fewer entries.")
                              if v["legend_only_on_sheet"] else "")
            self.note.setStyleSheet(_MUTED)


class _ReviewPage(QWizardPage):
    def __init__(self, wiz: "MapBookWizard") -> None:
        super().__init__()
        self._w = wiz
        self._est: BookEstimate | None = None
        self.setTitle(t("Step 4 · Review and generate"))
        self.setSubTitle(t("Check the summary, choose where to save the PDF and press Generate."))
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.title_edit = QLineEdit(f"{wiz.project_name or 'BIMAP'} — {t('Map Book')}")
        self.title_edit.setToolTip(t("Title of the book. It is also the heading of the legend."))
        form.addRow(t("Title (book and legend)"), self.title_edit)
        self.index_title_edit = QLineEdit(str(
            wiz.qsettings.value("map_book/index_title", "") or ""))
        self.index_title_edit.setPlaceholderText(t("Master index"))
        self.index_title_edit.setToolTip(t(
            "Name shown on the index page (and in its info strip). Leave empty for the default."))
        form.addRow(t("Index page name"), self.index_title_edit)
        row = QHBoxLayout()
        self.out = QLineEdit(str(Path.home() / "map_book.pdf"))
        self._out_edited = False                 # True once the user chose / typed a path
        self.out.textEdited.connect(lambda *_: setattr(self, "_out_edited", True))
        btn = QPushButton("…")
        btn.setFixedWidth(32)
        btn.clicked.connect(self._browse)
        row.addWidget(self.out)
        row.addWidget(btn)
        form.addRow(t("Output file"), row)
        lay.addLayout(form)

        self.adv = QGroupBox(t("Advanced options"))
        self.adv.setCheckable(True)
        self.adv.setChecked(False)
        af = QFormLayout(self.adv)
        self.overlap = QDoubleSpinBox()
        self.overlap.setRange(0, 40)
        self.overlap.setValue(5)
        self.overlap.setSuffix(" %")
        self.overlap.setToolTip(t("How much neighbouring sheets repeat, so nothing is cut at the edges."))
        af.addRow(t("Sheet overlap"), self.overlap)
        self.margin = QDoubleSpinBox()
        self.margin.setRange(0, 40)
        self.margin.setValue(10)
        self.margin.setSuffix(" mm")
        af.addRow(t("Margin"), self.margin)
        self.dpi = QComboBox()
        for d, lab in ((100, t("Draft")), (150, t("Standard")), (200, t("High")), (300, t("Print"))):
            self.dpi.addItem(f"{lab} — {d} dpi", d)
        self.dpi.setCurrentIndex(1)
        self.dpi.setToolTip(t("Higher quality downloads more map tiles and creates a larger file."))
        af.addRow(t("Quality"), self.dpi)
        self.detail = QComboBox()
        for lvl, lab in ((0, t("Automatic")), (1, t("High — sharper, 4× more tiles")),
                         (2, t("Maximum — finest detail, 16× more tiles"))):
            self.detail.addItem(lab, lvl)
        self.detail.setToolTip(t("Uses a more detailed map level so small features such as "
                                 "houses show clearly. Downloads more tiles."))
        af.addRow(t("Map detail"), self.detail)
        self.only_hit = QCheckBox(t("Skip sheets that do not touch the zone"))
        self.only_hit.setChecked(True)
        af.addRow("", self.only_hit)
        self.index = QCheckBox(t("Include master index page"))
        self.index.setChecked(True)
        af.addRow("", self.index)
        for w in (self.overlap, self.margin):
            w.valueChanged.connect(self.refresh)
        self.dpi.currentIndexChanged.connect(self.refresh)
        self.detail.currentIndexChanged.connect(self.refresh)
        self.only_hit.toggled.connect(self.refresh)
        self.index.toggled.connect(self.refresh)
        # collapse contents when unchecked
        self.adv.toggled.connect(lambda on: [c.setVisible(on) for c in self.adv.findChildren(QWidget)])
        lay.addWidget(self.adv)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.summary)
        lay.addStretch()
        self.out.textChanged.connect(lambda *_: self.completeChanged.emit())

    def initializePage(self) -> None:  # noqa: N802
        if not self.title_edit.text():
            self.title_edit.setText(f"{self._w.project_name or 'BIMAP'} — {t('Map Book')}")
        for c in self.adv.findChildren(QWidget):
            c.setVisible(self.adv.isChecked())
        self.suggest_output()
        self.refresh()

    def settings(self) -> MapBookSettings | None:
        s = self._w.format_page._base_settings()
        if s is None:
            return None
        return replace(
            s, **self._w.legend_page_obj.values(),
            title=self._w.book_title(),
            overlap_pct=self.overlap.value(), margin_mm=self.margin.value(),
            dpi=self.dpi.currentData(), detail=int(self.detail.currentData() or 0),
            only_intersecting=self.only_hit.isChecked(),
            include_index=self.index.isChecked(),
            index_title=self.index_title_edit.text().strip(),
            output_path=normalize_output_path(self.out.text()))

    def refresh(self, *_a) -> None:
        s = self.settings()
        if s is None:
            return
        plan = plan_map_book(self._w.area_outlines, s)
        self._w._plan = plan
        est = estimate_book(plan, self._w.max_zoom)
        self._est = est
        if est.error:
            self.summary.setText(f"<span style='{_ERR}'>⛔ {est.error}</span>")
        else:
            orient = t("landscape") if plan.landscape else t("portrait")
            html = (f"<b>{t('Summary')}</b><br>"
                    f"• {t('Area')}: {', '.join(self._w.area_names[:3])}<br>"
                    f"• {t('Paper')}: {s.paper} {orient} · {t('Scale')} 1:{s.scale}<br>"
                    f"• <b>{plan.page_count}</b> {t('pages')} "
                    f"({'1 ' + t('index') + ' + ' if s.include_index else ''}{len(plan.sectors)} {t('sectors')}"
                    f"{' + 1 ' + t('legend') if s.legend and s.legend_page else ''})<br>"
                    f"• {t('Legend')}: {self._w.legend_page_obj.summary()}<br>"
                    f"• {t('North arrow')}: {self._w.legend_page_obj.north_summary()}")
            for wmsg in est.warnings:
                html += f"<br><span style='{_WARN}'>⚠ {wmsg}</span>"
            self.summary.setText(html)
        self.completeChanged.emit()

    def _browse(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t("Save Map Book"), self.out.text(), "PDF (*.pdf)")
        if path:
            self._out_edited = True
            self.out.setText(path if path.lower().endswith(".pdf") else path + ".pdf")

    def suggest_output(self) -> None:
        """Default file: free name in the last used folder, else the project's, else home."""
        if self._out_edited:
            return
        w = self._w
        folder = str(w.qsettings.value("map_book/last_dir", "") or "")
        if not folder or not os.path.isdir(folder):
            fp = getattr(w.legend_project, "file_path", "") if w.legend_project else ""
            folder = os.path.dirname(str(fp)) if fp else ""
        if not folder or not os.path.isdir(folder):
            folder = str(Path.home())
        name = f"{w.project_name} map book" if w.project_name else "map_book"
        self.out.setText(default_output_path(folder, name))

    def isComplete(self) -> bool:  # noqa: N802
        return bool(self._est and not self._est.error and self._w._plan
                    and self._w._plan.sectors and self.out.text().strip())

    def validatePage(self) -> bool:  # noqa: N802
        path = normalize_output_path(self.out.text())
        self.out.setText(path)                      # show the exact file that will be written
        folder = os.path.dirname(path)
        if not os.path.isdir(folder) or not os.access(folder, os.W_OK):
            QMessageBox.warning(self, t("Generate Map Book"),
                                f"{t('Cannot write to this folder:')}\n{folder}")
            return False
        if os.path.exists(path):
            fresh = unique_output_path(path)
            box = QMessageBox(self)
            box.setWindowTitle(t("Generate Map Book"))
            box.setIcon(QMessageBox.Icon.Question)
            box.setText(f"{t('The file already exists.')}\n{path}")
            b_new = box.addButton(f"{t('Save as a new file')}: {os.path.basename(fresh)}",
                                  QMessageBox.ButtonRole.AcceptRole)
            b_over = box.addButton(t("Overwrite"), QMessageBox.ButtonRole.DestructiveRole)
            box.addButton(t("Cancel"), QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(b_new)
            box.exec()
            clicked = box.clickedButton()
            if clicked is b_new:
                self.out.setText(fresh)
            elif clicked is not b_over:
                return False
        self.refresh()                              # rebuild the plan with the final path
        if self._est and self._est.warnings:
            msg = "\n".join(f"• {w}" for w in self._est.warnings)
            if QMessageBox.question(
                    self, t("Generate Map Book"),
                    f"{msg}\n\n{t('Continue anyway?')}") != QMessageBox.StandardButton.Yes:
                return False
        return True


# ══════════════════════════════════════════════════════════════════════════════
#  Wizard
# ══════════════════════════════════════════════════════════════════════════════

class MapBookWizard(QWizard):
    def __init__(
        self,
        zones: list[Zone],
        selected_ids: set[str],
        delimitation: tuple[str, list[list[float]]] | None,
        project_name: str,
        max_zoom: int = 19,
        parent: QWidget | None = None,
        project: Project | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Generate Map Book"))
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.HaveHelpButton, True)
        self.setOption(QWizard.WizardOption.NoCancelButtonOnLastPage, False)
        self.setMinimumSize(780, 560)
        self.setButtonText(QWizard.WizardButton.NextButton, t("Next >"))
        self.setButtonText(QWizard.WizardButton.BackButton, t("< Back"))
        self.setButtonText(QWizard.WizardButton.CancelButton, t("Cancel"))
        self.setButtonText(QWizard.WizardButton.HelpButton, t("Help"))
        self.setButtonText(QWizard.WizardButton.FinishButton, t("Generate"))

        self.zones = [z for z in zones if z.zone_type != ZoneType.LINE or z.coordinates]
        self.selected_ids = selected_ids
        self.delimitation = delimitation
        self.project_name = project_name
        self.max_zoom = max_zoom
        self.place: DelimitationResult | None = None
        self.draw_request: str = ""
        self.apply_place = False
        self.area_outlines: list[Outline] = []
        self.area_names: list[str] = []
        self._plan: MapBookPlan | None = None
        self.legend_project = project
        self.qsettings = QSettings(APP_NAME, APP_NAME)

        self.intro = _IntroPage()
        self.area_page = _AreaPage(self)
        self.format_page = _FormatPage(self)
        self.legend_page_obj = _LegendPage(self)
        self.review_page = _ReviewPage(self)
        self.setPage(_PAGE_INTRO, self.intro)
        self.setPage(_PAGE_AREA, self.area_page)
        self.setPage(_PAGE_FORMAT, self.format_page)
        self.setPage(_PAGE_LEGEND, self.legend_page_obj)
        self.setPage(_PAGE_REVIEW, self.review_page)

        self._settings = QSettings(APP_NAME, APP_NAME)
        if self._settings.value("map_book/skip_intro", False, type=bool):
            self.setStartId(_PAGE_AREA)
        self.helpRequested.connect(self._show_help)

    def book_title(self) -> str:
        """The single title: names the book and heads the legend."""
        page = getattr(self, "review_page", None)
        txt = page.title_edit.text().strip() if page is not None else ""
        return txt or f"{self.project_name or 'BIMAP'} — {t('Map Book')}"

    def settings_defaults(self) -> MapBookSettings:
        return MapBookSettings()

    def plan(self) -> MapBookPlan | None:
        """The plan, always carrying the path currently shown in the Output file box.

        The plan is only rebuilt on some page events, so the path typed or picked
        afterwards must be copied in here or the PDF goes to a stale location.
        """
        if self._plan is not None:
            self._plan.settings.output_path = normalize_output_path(self.review_page.out.text())
        return self._plan

    @property
    def place_to_apply(self) -> DelimitationResult | None:
        return self.place if self.apply_place else None

    def done(self, result: int) -> None:  # noqa: N802
        if self.intro.skip.isChecked():
            self._settings.setValue("map_book/skip_intro", True)
        if result == QDialog.DialogCode.Accepted:
            self.legend_page_obj.save_preferences()
            self._settings.setValue("map_book/index_title",
                                    self.review_page.index_title_edit.text().strip())
            folder = os.path.dirname(normalize_output_path(self.review_page.out.text()))
            if folder:                                  # next book starts in the same folder
                self._settings.setValue("map_book/last_dir", folder)
        super().done(result)

    def _show_help(self) -> None:
        texts = {
            _PAGE_INTRO: t("This wizard splits an area into printable sheets and builds a PDF map book."),
            _PAGE_AREA: t("Pick what the book covers. If you drew a zone, tick it in the list. "
                          "Searching a city downloads its official outline. "
                          "‘Draw’ lets you sketch a new area on the map first."),
            _PAGE_FORMAT: t("Scale 1:5000 means 1 cm on paper = 50 m on the ground. A smaller scale "
                            "(bigger number) needs fewer sheets but shows less detail. "
                            "Use ‘Suggest scale’ to aim for a number of sheets."),
            _PAGE_LEGEND: t("The legend is generated from your map: zones and lines grouped by style, "
                            "markers grouped by symbol. Untick entries to hide them, edit a label to "
                            "rename it, and choose a corner. With ‘only what appears on that sheet’ every "
                            "sheet lists just its own entries; the master index shows everything."),
            _PAGE_REVIEW: t("Sheets overlap slightly so nothing is cut at the edges. The PDF starts with "
                            "a master index whose numbers are the page numbers of each sector."),
        }
        QMessageBox.information(self, t("Help"), texts.get(self.currentId(), ""))
