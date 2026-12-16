"""Right-hand sidebar: icon rail, one section at a time, optional learning guide."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.missions import MISSIONS, Progress
from bimap.i18n import t
from bimap.ui._utils import create_help_button

_STYLE = """
#gameHub QPushButton { border-radius: 6px; padding: 4px 12px; min-height: 22px; font-size: 12px; }
#gameHub QLineEdit, #gameHub QComboBox, #gameHub QSpinBox { padding: 3px 6px; min-height: 20px; }
#gameHub QGroupBox { margin-top: 10px; padding-top: 2px; }
#gameHub QListWidget { border-radius: 8px; padding: 2px; }
#gameHub QListWidget::item { border-radius: 6px; padding: 3px; }
#gameHub QListWidget::item:selected { background: #094771; }
#gameHub QTabWidget::pane { border: none; }
#gameHub QTabBar::tab { border-radius: 8px; margin: 2px; padding: 4px 14px; border: none; }
#gameHub QTabBar::tab:selected { background: #094771; color: #FFFFFF; }

#missionCard { background: #26233A; border: 1px solid #4C3F77; border-radius: 8px; }
#missionCard QLabel { background: transparent; }
#stepTitle { font-weight: bold; }
#stepHow { color: #C9C4E0; font-size: 11px; }
#rankLabel { font-size: 12px; font-weight: bold; color: #FFD666; }
#xpLabel { font-size: 10px; color: #B8AEE0; }
#missionCard QProgressBar { background: #16141F; border: none; border-radius: 4px; max-height: 4px; }
#missionCard QProgressBar::chunk { background: #FFD666; border-radius: 4px; }
#gameHub #missionCard QPushButton { min-height: 20px; padding: 3px 10px; text-align: left; background: #332E4F; border: 1px solid #4C3F77; }
#gameHub #missionCard QPushButton:hover { border-color: #FFD666; }
#gameHub #missionCard QPushButton:disabled { color: #7FD99A; background: transparent; border: none; }
#missionCard QToolButton { background: transparent; border: none; color: #B8AEE0; }

#hubRail { background: #18181B; border-left: 1px solid #3C3C3C; }
#sectionTitle { font-size: 14px; font-weight: bold; }
#sectionHint { font-size: 11px; color: #9D9D9D; }
"""


RAIL_WIDTH = 72


@dataclass
class _Section:
    button: QToolButton
    widget: QWidget
    icon: str
    label: str
    title: str
    hint: str
    color: str
    help: Callable[[], None] | None


class GameHub(QWidget):
    """Sidebar showing one tool section at a time, picked from a big icon rail."""

    mission_requested = pyqtSignal(str)  # step key
    learning_closed = pyqtSignal()       # ✕ on the guide card
    collapsed_changed = pyqtSignal(bool)  # panel folded down to the rail

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gameHub")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(_STYLE)
        self._sections: dict[str, _Section] = {}
        self._current = ""
        self._next_key = ""
        self._collapsed = False

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._body = QWidget()
        body = QVBoxLayout(self._body)
        body.setContentsMargins(8, 8, 8, 6)
        body.setSpacing(6)
        self._card = self._build_mission_card()
        self._card.setVisible(False)
        body.addWidget(self._card)

        self._title = QLabel()
        self._title.setObjectName("sectionTitle")
        self._hint = QLabel()
        self._hint.setObjectName("sectionHint")
        self._hint.setWordWrap(True)
        self._accent = QFrame()
        self._accent.setFixedHeight(2)
        self._help = create_help_button(self, self._show_help)
        title_row = QHBoxLayout()
        title_row.addWidget(self._title, 1)
        title_row.addWidget(self._help)
        body.addLayout(title_row)
        body.addWidget(self._hint)
        body.addWidget(self._accent)

        self._stack = QStackedWidget()
        body.addWidget(self._stack, 1)
        root.addWidget(self._body, 1)

        rail = QFrame()
        rail.setObjectName("hubRail")
        rail.setFixedWidth(RAIL_WIDTH)
        self._rail = QVBoxLayout(rail)
        self._rail.setContentsMargins(4, 6, 4, 6)
        self._rail.setSpacing(4)
        self._rail.addStretch()
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        root.addWidget(rail)

    # ── Mission card ──────────────────────────────────────────────────────── #
    def _build_mission_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("missionCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 5, 8, 6)
        layout.setSpacing(3)

        top = QHBoxLayout()
        self._rank = QLabel()
        self._rank.setObjectName("rankLabel")
        self._xp = QLabel()
        self._xp.setObjectName("xpLabel")
        self._expand = QToolButton()
        self._expand.setCheckable(True)
        self._expand.setText("▸")
        self._expand.setToolTip(t("Show all steps"))
        self._expand.toggled.connect(self._on_expand)
        top.addWidget(self._rank, 1)
        top.addWidget(self._xp)
        top.addWidget(self._expand)
        close = QToolButton()
        close.setText("✕")
        close.setToolTip(t("Leave learning mode"))
        close.clicked.connect(lambda _checked=False: self.learning_closed.emit())
        top.addWidget(close)
        layout.addLayout(top)

        self._bar = QProgressBar()
        self._bar.setTextVisible(False)
        layout.addWidget(self._bar)

        self._step = QLabel()
        self._step.setObjectName("stepTitle")
        self._step.setWordWrap(True)
        self._how = QLabel()
        self._how.setObjectName("stepHow")
        self._how.setWordWrap(True)
        layout.addWidget(self._step)
        layout.addWidget(self._how)

        self._next = QPushButton()
        self._next.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next.clicked.connect(lambda: self.mission_requested.emit(self._next_key))
        layout.addWidget(self._next)

        self._all = QWidget()
        self._all.setStyleSheet("background: transparent;")
        all_layout = QVBoxLayout(self._all)
        all_layout.setContentsMargins(0, 0, 0, 0)
        all_layout.setSpacing(2)
        self._mission_buttons: dict[str, QPushButton] = {}
        for mission in MISSIONS:
            button = QPushButton()
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, key=mission.key: self.mission_requested.emit(key))
            all_layout.addWidget(button)
            self._mission_buttons[mission.key] = button
        self._all.setVisible(False)
        layout.addWidget(self._all)
        return card

    def _on_expand(self, expanded: bool) -> None:
        self._expand.setText("▾" if expanded else "▸")
        self._all.setVisible(expanded)
        for widget in (self._how, self._next):
            widget.setVisible(not expanded and bool(self._next_key))

    def set_learning(self, enabled: bool) -> None:
        self._card.setVisible(enabled)

    def learning(self) -> bool:
        return not self._card.isHidden()

    def set_progress(self, progress: Progress) -> None:
        self._rank.setText(t("⭐ Level {level} · {rank}").format(
            level=progress.level, rank=t(progress.rank)))
        self._xp.setText(f"{progress.xp}/{progress.max_xp} XP")
        self._bar.setRange(0, progress.max_xp)
        self._bar.setValue(progress.xp)
        nxt = progress.next_mission
        self._next_key = nxt.key if nxt else ""
        if nxt:
            position = 1 + next(i for i, m in enumerate(MISSIONS) if m is nxt)
            self._step.setText(t("Step {n} of {total}: {title}").format(
                n=position, total=len(MISSIONS), title=f"{nxt.icon} {t(nxt.title)}"))
            self._how.setText(t(nxt.how))
            self._next.setText(t("Show me  ▶"))
        else:
            self._step.setText(t("✅ All steps completed. You know the basics."))
        for widget in (self._how, self._next):
            widget.setVisible(bool(nxt) and not self._expand.isChecked())
        for mission in MISSIONS:
            done = mission.key in progress.done
            button = self._mission_buttons[mission.key]
            button.setText(f"{'✅' if done else mission.icon}  {t(mission.title)}")
            button.setEnabled(not done)

    # ── Sections ──────────────────────────────────────────────────────────── #
    def add_section(
        self, key: str, widget: QWidget, *,
        icon: str, label: str, title: str, hint: str, color: str,
        help: Callable[[], None] | None = None,
    ) -> None:
        button = QToolButton()
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(QSize(62, 56))
        button.setToolTip(f"{title}\n{hint}")
        rgb = QColor(color)
        tint = f"rgba({rgb.red()}, {rgb.green()}, {rgb.blue()}, 60)"
        button.setStyleSheet(
            "QToolButton { border-radius: 8px; border: 1px solid transparent;"
            " background: #252526; font-size: 11px; padding: 0; }"
            f"QToolButton:hover {{ border-color: {color}; }}"
            f"QToolButton:checked {{ background: {tint}; border-color: {color};"
            " color: #FFFFFF; font-weight: bold; }"
        )
        button.clicked.connect(lambda _checked=False: self._on_rail_clicked(key))
        self._group.addButton(button)
        self._rail.insertWidget(self._rail.count() - 1, button)
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        page.setWidget(widget)
        self._stack.addWidget(page)
        self._sections[key] = _Section(button, page, icon, label, title, hint, color, help)
        self.set_badge(key, 0)
        if not self._current:
            self.show_section(key)

    def _on_rail_clicked(self, key: str) -> None:
        """Open the section; clicking the one already open folds the panel."""
        if key == self._current and not self._collapsed:
            self.set_collapsed(True)
        else:
            self.show_section(key)

    def set_collapsed(self, collapsed: bool) -> None:
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        self._body.setVisible(not collapsed)
        self._mark_button()
        self.collapsed_changed.emit(collapsed)

    def _mark_button(self) -> None:
        """Highlight the open section's icon; none while the panel is folded."""
        self._group.setExclusive(False)  # an exclusive group cannot be all off
        for key, section in self._sections.items():
            section.button.setChecked(key == self._current and not self._collapsed)
        self._group.setExclusive(True)

    def collapsed(self) -> bool:
        return self._collapsed

    def show_section(self, key: str, *, expand: bool = True) -> None:
        """Switch to *key*; with ``expand=False`` a folded panel stays folded."""
        if expand:
            self.set_collapsed(False)
        section = self._sections[key]
        self._current = key
        self._mark_button()
        self._stack.setCurrentWidget(section.widget)
        self._title.setText(f"{section.icon}  {section.title}")
        self._hint.setText(section.hint)
        self._accent.setStyleSheet(f"background: {section.color}; border-radius: 1px;")
        self._help.setVisible(section.help is not None)

    def _show_help(self) -> None:
        section = self._sections.get(self._current)
        if section and section.help:
            section.help()

    def current_section(self) -> str:
        return self._current

    def set_badge(self, key: str, count: int) -> None:
        """Show *count* under the section icon (hidden when zero)."""
        section = self._sections[key]
        suffix = f" ·{count}" if count else ""
        section.button.setText(f"{section.icon}\n{section.label}{suffix}")
