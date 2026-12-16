"""In-app user manual (Help → User manual).

Renders ``manual/<lang>/manual.md`` (falls back to English) with its screenshots
(``manual/<lang>/img/``). Screenshots are produced by
``dev/generate_manual_screenshots.py``.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QImage, QKeySequence, QShortcut, QTextCursor, QTextDocument
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QSplitter,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bimap.i18n import get_language, t
from bimap.ui.dialogs.manual_render import render

_MAX_IMG_WIDTH = 820

_SCROLLBAR_QSS = (
    "QScrollBar:vertical { background:#1E1E1E; width:12px; margin:0; }"
    "QScrollBar::handle:vertical { background:#424242; min-height:40px; border-radius:5px; margin:2px; }"
    "QScrollBar::handle:vertical:hover { background:#686868; }"
    "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }"
    "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:none; }"
)


def _root() -> Path:
    if getattr(sys, "frozen", False):                       # PyInstaller bundle
        return Path(getattr(sys, "_MEIPASS", ".")) / "manual"
    return Path(__file__).resolve().parents[4] / "manual"   # <repo>/manual


MANUAL_DIR = _root()


def manual_dir(lang: str) -> Path:
    """Folder of the manual for *lang*, falling back to English."""
    d = MANUAL_DIR / lang
    return d if (d / "manual.md").exists() else MANUAL_DIR / "en"


class _ManualBrowser(QTextBrowser):
    """Loads ``img/x.png`` from the manual folder and caps image width."""

    def __init__(self, folder: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._folder = folder
        self.setOpenLinks(False)
        self.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.anchorClicked.connect(self._on_link)

    def loadResource(self, rtype: int, name: QUrl):  # noqa: N802 - Qt override
        if rtype == QTextDocument.ResourceType.ImageResource.value:
            img = QImage(str(self._folder / (name.path() or name.toString()).lstrip("/")))
            limit = min(_MAX_IMG_WIDTH, max(300, self.viewport().width() - 90))
            if not img.isNull() and img.width() > limit:
                img = img.scaledToWidth(limit, Qt.TransformationMode.SmoothTransformation)
            return img
        return super().loadResource(rtype, name)

    @staticmethod
    def _on_link(url: QUrl) -> None:
        if url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)


class ManualDialog(QDialog):
    """Non-modal, searchable user manual with screenshots."""

    def __init__(self, parent: QWidget | None = None, lang: str | None = None) -> None:
        super().__init__(parent)
        self._lang = lang or get_language()
        folder = manual_dir(self._lang)
        self.setWindowTitle(t("User manual"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1240, 800)

        self._search = QLineEdit()
        self._search.setPlaceholderText(t("Search…"))
        self._search.setClearButtonEnabled(True)
        self._search.returnPressed.connect(self._find_next)

        self._toc = QTreeWidget()
        self._toc.setHeaderHidden(True)
        self._toc.setMinimumWidth(220)
        self._toc.setIndentation(14)
        self._toc.setStyleSheet(
            "QTreeWidget { background:#252526; border:0; font-size:13px; padding:4px; }"
            "QTreeWidget::item { padding:4px 2px; }"
            "QTreeWidget::item:selected { background:#094771; color:#FFFFFF; }" + _SCROLLBAR_QSS)
        self._toc.itemClicked.connect(self._on_toc_click)

        self._browser = _ManualBrowser(folder)
        self._browser.setStyleSheet("QTextBrowser { background:#1E1E1E; padding:8px 28px; }" + _SCROLLBAR_QSS)
        html, heads = render((folder / "manual.md").read_text(encoding="utf-8"))
        self._browser.setHtml(html)

        parent_item: QTreeWidgetItem | None = None
        for h in heads:
            if h.level == 1:
                continue
            item = QTreeWidgetItem([h.text])
            item.setData(0, Qt.ItemDataRole.UserRole, h.anchor)
            if h.level == 2 or parent_item is None:
                self._toc.addTopLevelItem(item)
                parent_item = item
            else:
                parent_item.addChild(item)

        left = QWidget()
        lay = QVBoxLayout(left)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._search)
        lay.addWidget(self._toc, 1)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(left)
        split.addWidget(self._browser)
        split.setStretchFactor(1, 1)
        split.setSizes([270, 970])
        root = QHBoxLayout(self)
        root.addWidget(split)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._search.setFocus)

    def _on_toc_click(self, item: QTreeWidgetItem, _col: int) -> None:
        self._browser.scrollToAnchor(str(item.data(0, Qt.ItemDataRole.UserRole)))

    def _find_next(self) -> None:
        text = self._search.text().strip()
        if text and not self._browser.find(text):
            self._browser.moveCursor(QTextCursor.MoveOperation.Start)   # wrap around
            self._browser.find(text)
