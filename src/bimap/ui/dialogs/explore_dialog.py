"""Visual gallery of the built-in open-data catalogue: one card per layer, one click to add."""

from __future__ import annotations

from math import cos, radians, sin

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from bimap.data.open_data_catalog import build_catalog
from bimap.data.source_pack import PackSourceEntry
from bimap.i18n import t
from bimap.ui._utils import create_help_button, show_help_dialog

_COLUMNS = 3
_ART_W, _ART_H = 250, 90

# theme key -> (entry id prefixes, gradient start, gradient end)
_THEMES: dict[str, tuple[tuple[str, ...], str, str]] = {
    "asturias": (("es-ast-",), "#0B4F9C", "#4FB3E8"),
    "gijon": (("es-gijon-",), "#A3262A", "#F08A5D"),
    "cadastre": (("es-cat-",), "#8E5B2A", "#D9A066"),
    "farm": (("es-sigpac-",), "#2F6B34", "#9BC45A"),
    "imagery": (("es-img-",), "#3B3F63", "#8C7BC4"),
    "territory": (("es-ter-",), "#5A4A32", "#B59B63"),
    "nature": (("es-nat-",), "#0F5A3A", "#3E9BC9"),
    "europe": (("eu-", "fr-"), "#1F3F8B", "#4F8FE0"),
    "quakes": (("usgs-",), "#7A1F2B", "#E0623F"),
    "world": (("ne-",), "#155E63", "#3FB6A8"),
}


def theme_of(entry_id: str) -> str:
    for key, (prefixes, _start, _end) in _THEMES.items():
        if entry_id.startswith(prefixes):
            return key
    return "world"


def _theme_labels() -> dict[str, str]:
    return {
        "asturias": "Asturias",
        "gijon": "Gijón",
        "cadastre": t("My plot"),
        "farm": t("Countryside"),
        "imagery": t("Photos and maps"),
        "territory": t("Territory"),
        "nature": t("Nature and risks"),
        "europe": t("Europe"),
        "quakes": t("Earthquakes"),
        "world": t("World"),
    }


def _card_art(theme: str) -> QPixmap:
    """Small illustration painted on the fly (no image files, no network)."""
    _prefixes, start, end = _THEMES[theme]
    pix = QPixmap(_ART_W, _ART_H)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, _ART_W, _ART_H)
    grad.setColorAt(0, QColor(start))
    grad.setColorAt(1, QColor(end))
    painter.fillRect(pix.rect(), grad)
    painter.setPen(QPen(QColor(255, 255, 255, 170), 2))
    cx, cy = _ART_W / 2, _ART_H / 2

    if theme == "asturias":            # mountains by the sea
        painter.drawPolyline(QPointF(30, 62), QPointF(75, 22), QPointF(105, 45),
                             QPointF(140, 12), QPointF(200, 62))
        for y in (70, 80):
            for x in range(20, 230, 30):
                painter.drawArc(QRectF(x, y - 5, 30, 10), 180 * 16, 180 * 16)
    elif theme == "cadastre":            # parcel blocks
        for x, y, w, h in ((30, 15, 60, 35), (96, 15, 40, 35), (142, 15, 75, 35),
                           (30, 56, 45, 22), (81, 56, 80, 22), (167, 56, 50, 22)):
            painter.drawRect(QRectF(x, y, w, h))
    elif theme == "farm":              # furrows
        for i in range(-4, 12):
            painter.drawLine(QPointF(i * 26, _ART_H), QPointF(i * 26 + 70, 30))
        painter.drawEllipse(QPointF(205, 22), 11, 11)
    elif theme == "imagery":           # framed photo with a mountain
        painter.drawRect(QRectF(cx - 55, 15, 110, 60))
        painter.drawPolyline(QPointF(cx - 50, 70), QPointF(cx - 15, 35), QPointF(cx + 5, 55),
                             QPointF(cx + 22, 42), QPointF(cx + 50, 70))
        painter.drawEllipse(QPointF(cx + 32, 28), 6, 6)
    elif theme == "territory":         # contour lines
        for i in range(4):
            painter.drawEllipse(QRectF(cx - 90 + i * 24, 8 + i * 9, 170 - i * 44, 74 - i * 18))
    elif theme == "nature":            # trees over water
        for x in (cx - 50, cx, cx + 50):
            painter.drawPolygon(QPointF(x, 14), QPointF(x - 18, 52), QPointF(x + 18, 52))
            painter.drawLine(QPointF(x, 52), QPointF(x, 60))
        for y in (68, 78):
            for x in range(30, 210, 30):
                painter.drawArc(QRectF(x, y - 5, 30, 10), 180 * 16, 180 * 16)
    elif theme == "europe":            # ring of stars
        painter.setBrush(QColor("#FFD54A"))
        painter.setPen(Qt.PenStyle.NoPen)
        for k in range(12):
            angle = radians(k * 30)
            painter.drawEllipse(QPointF(cx + 30 * sin(angle), cy - 30 * cos(angle)), 3.5, 3.5)
    elif theme == "quakes":            # concentric waves
        for radius in (8, 20, 32, 44):
            painter.drawEllipse(QPointF(cx, cy), radius, radius)
    else:                              # globe
        painter.drawEllipse(QPointF(cx, cy), 36, 36)
        painter.drawEllipse(QPointF(cx, cy), 16, 36)
        painter.drawLine(QPointF(cx - 36, cy), QPointF(cx + 36, cy))
    painter.end()
    return pix


class _Card(QFrame):
    def __init__(self, entry: PackSourceEntry, added: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.theme = theme_of(entry.id)
        self.setObjectName("card")
        self.setFixedWidth(_ART_W + 2)
        self.setStyleSheet("#card { border:1px solid #505050; border-radius:6px; background:#2D2D2D; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 8)
        art = QLabel()
        art.setPixmap(_card_art(self.theme))
        layout.addWidget(art)

        title = QLabel(entry.name)
        title.setWordWrap(True)
        title.setStyleSheet("font-weight:bold; font-size:13px; padding:0 8px;")
        layout.addWidget(title)

        description = QLabel(entry.description)
        description.setWordWrap(True)
        description.setStyleSheet("color:#B0B0B0; font-size:11px; padding:0 8px;")
        description.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(description, 1)

        self.button = QPushButton("✓ " + t("Show on map") if added else "＋ " + t("Add to map"))
        row = QHBoxLayout()
        row.setContentsMargins(8, 0, 8, 0)
        row.addWidget(self.button)
        layout.addLayout(row)

    def matches(self, theme: str, query: str) -> bool:
        if theme and theme != self.theme:
            return False
        haystack = " ".join([self.entry.name, self.entry.description, *self.entry.tags]).lower()
        return all(word in haystack for word in query.lower().split())


class ExploreDialog(QDialog):
    """Pick a layer by sight. After ``exec()``:

    * ``selected_entry`` is the chosen catalogue entry, or ``None``;
    * ``customise_requested`` is True if the user asked for the editable catalogue.
    """

    def __init__(self, added: set[str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Explore open data"))
        self.resize(940, 680)
        self.selected_entry: PackSourceEntry | None = None
        self.customise_requested = False
        self.own_data_requested = False
        self._theme = ""

        root = QVBoxLayout(self)
        heading = QLabel(t("What do you want to see on your map?"))
        heading.setStyleSheet("font-size:18px; font-weight:bold;")
        top = QHBoxLayout()
        top.addWidget(heading)
        top.addStretch()
        root.addLayout(top)
        help_button = create_help_button(
            self, lambda: show_help_dialog(self, t("Application Help"), t("Explore window help")),
            "Open help for this window")
        top.addWidget(help_button)

        chips = QHBoxLayout()
        self._chips = QButtonGroup(self)
        self.theme_buttons: dict[str, QPushButton] = {}
        for key, label in {"": t("All"), **_theme_labels()}.items():
            chip = QPushButton(label)
            chip.setCheckable(True)
            chip.setAutoDefault(False)
            chip.setStyleSheet("QPushButton:checked { background:#007ACC; color:#FFFFFF; }")
            chip.clicked.connect(lambda _=False, k=key: self._set_theme(k))
            self._chips.addButton(chip)
            self.theme_buttons[key] = chip
            chips.addWidget(chip)
        self.theme_buttons[""].setChecked(True)
        chips.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("Search…"))
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(220)
        self.search.textChanged.connect(self._relayout)
        top.addWidget(self.search)
        root.addLayout(chips)

        body = QWidget()
        self._grid = QGridLayout(body)
        self._grid.setSpacing(10)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        added = added or set()
        self.cards: list[_Card] = []
        for entry in build_catalog().sources:
            card = _Card(entry, entry.id in added, body)
            card.button.setAutoDefault(False)
            card.button.clicked.connect(lambda _=False, e=entry: self._pick(e))
            self.cards.append(card)

        self.empty_label = QLabel(t("Nothing matches your search."))
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.empty_label)

        footer = QHBoxLayout()
        note = QLabel(t("Open data — check the terms of reuse of each provider"))
        note.setStyleSheet("color:#909090; font-size:11px;")
        footer.addWidget(note)
        footer.addStretch()
        own = QPushButton(t("📂 Use my own data…"))
        own.setToolTip(t("Connect a file, database, API or OGC service (WFS) as a data source"))
        own.setAutoDefault(False)
        own.clicked.connect(self._own_data)
        footer.addWidget(own)
        customise = QPushButton(t("Customise a layer…"))
        customise.setAutoDefault(False)
        customise.clicked.connect(self._customise)
        footer.addWidget(customise)
        close = QPushButton(t("Close"))
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        footer.addWidget(close)
        root.addLayout(footer)

        self._relayout()

    def visible_entry_ids(self) -> list[str]:
        query = self.search.text()
        return [c.entry.id for c in self.cards if c.matches(self._theme, query)]

    def _set_theme(self, theme: str) -> None:
        self._theme = theme
        self._relayout()

    def _relayout(self, *_args) -> None:
        while self._grid.count():
            self._grid.takeAt(0)
        shown = set(self.visible_entry_ids())
        position = 0
        for card in self.cards:
            visible = card.entry.id in shown
            card.setVisible(visible)
            if visible:
                self._grid.addWidget(card, position // _COLUMNS, position % _COLUMNS)
                position += 1
        self.empty_label.setVisible(position == 0)

    def _pick(self, entry: PackSourceEntry) -> None:
        self.selected_entry = entry
        self.accept()

    def _own_data(self) -> None:
        self.own_data_requested = True
        self.accept()

    def _customise(self) -> None:
        self.customise_requested = True
        self.accept()
