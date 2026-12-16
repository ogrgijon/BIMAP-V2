"""Shared look of the Extensions window (same palette as the game hub)."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QPushButton

FORM_COLOR = "#4FC1FF"
EXTENSION_COLOR = "#C586C0"

STUDIO_STYLE = """
#studio QPushButton { border-radius: 8px; padding: 5px 12px; min-height: 22px; }
#studio QLineEdit, #studio QComboBox { padding: 4px 8px; min-height: 22px; border-radius: 6px; }

#missionCard { background: #26233A; border: 1px solid #4C3F77; border-radius: 10px; }
#missionCard QLabel { background: transparent; }
#missionCard QProgressBar { background: #16141F; border: none; border-radius: 4px; max-height: 6px; }
#missionCard QProgressBar::chunk { background: #FFD666; border-radius: 4px; }
#studioRank { font-size: 14px; font-weight: bold; color: #FFD666; }
#studioNext { color: #C9C4E0; }

#gallery { background: #1F1F22; border: 1px solid #3C3C3C; border-radius: 10px; padding: 4px; }
#gallery::item { background: #2A2A2E; border: 1px solid #3C3C3C; border-radius: 8px;
                 padding: 8px; margin: 3px; }
#gallery::item:hover { border-color: #FFD666; }
#gallery::item:selected { background: #094771; border-color: #4FC1FF; color: #FFFFFF; }

#questionCard { background: #2A2A2E; border: 1px solid #3C3C3C; border-radius: 10px; }
#questionCard QLabel { background: transparent; }
#previewCard { background: #1F2A36; border: 1px dashed #4FC1FF; border-radius: 10px; }
#previewCard QLabel { background: transparent; }
#sectionTitle { font-size: 13px; font-weight: bold; }
#muted { color: #9D9D9D; font-size: 11px; }
"""


def title_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


def muted_label(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    return label


def make_button(text: str, callback: Callable[[], None], tooltip: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setAutoDefault(False)
    button.setToolTip(tooltip)
    button.clicked.connect(lambda _checked=False: callback())
    return button


def fill_gallery(gallery: QListWidget, texts: list[str], current: int) -> None:
    """Replace the cards of *gallery* without emitting selection signals."""
    gallery.blockSignals(True)
    gallery.clear()
    for text in texts:
        gallery.addItem(QListWidgetItem(text))
    if 0 <= current < len(texts):
        gallery.setCurrentRow(current)
    gallery.blockSignals(False)
