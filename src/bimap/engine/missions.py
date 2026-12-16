"""Learning mode steps (with XP), derived purely from project content.

Nothing is persisted: progress is recomputed from the project, so it follows
undo/redo and works with any existing ``.bimap`` file.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from bimap.models.pdf_layout import PDFLayout
from bimap.models.project import Project

XP_PER_MISSION = 100


@dataclass(frozen=True)
class Mission:
    key: str
    icon: str
    title: str  # English; translated by the UI
    is_done: Callable[[Project], bool]
    how: str = ""  # English; how to do it, shown by the learning guide


MISSIONS: tuple[Mission, ...] = (
    Mission("zone", "🟦", "Draw your first zone", lambda p: bool(p.zones),
            "Click each corner on the map, then double-click or press Enter to close it."),
    Mission("keypoint", "📍", "Place a marker", lambda p: bool(p.keypoints),
            "Click on the map where you want the point."),
    Mission("keynote", "🔢", "Number a marker",
            lambda p: any(k.keynote_number is not None for k in p.keypoints),
            "In the Points panel, select a point and press “Assign #”."),
    Mission("annotation", "💬", "Write a note on the map", lambda p: bool(p.annotations),
            "Click on the map and type the text of the note."),
    Mission("layers", "🗂️", "Organize with a second layer", lambda p: len(p.layers) > 1,
            "Name the new layer, then drag elements onto it in the Layers panel."),
    Mission("data", "📊", "Connect a data source",
            lambda p: bool(p.data_sources or p.live_layers),
            "Pick a ready-made open data layer, or connect your own file."),
    Mission("form", "📝", "Design a form", lambda p: bool(p.form_designs),
            "Open Forms from the Viewers menu and create a list of questions."),
    Mission("viewer", "🪟", "Create a viewer", lambda p: bool(p.extension_library),
            "Open Viewers and start from a template to show an element's data."),
    Mission("layout", "🖨️", "Compose your map sheet",
            lambda p: p.pdf_layout != PDFLayout(),
            "Open the Map Composer: set the paper, legend and title block, then export the PDF."),
)

# (missions needed, rank name), ascending
_RANKS: tuple[tuple[int, str], ...] = (
    (0, "Rookie"),
    (2, "Explorer"),
    (5, "Cartographer"),
    (9, "Map Master"),
)


@dataclass(frozen=True)
class Progress:
    done: frozenset[str]

    @property
    def xp(self) -> int:
        return len(self.done) * XP_PER_MISSION

    @property
    def max_xp(self) -> int:
        return len(MISSIONS) * XP_PER_MISSION

    @property
    def level(self) -> int:
        return sum(1 for needed, _ in _RANKS if len(self.done) >= needed)

    @property
    def rank(self) -> str:
        return _RANKS[self.level - 1][1]

    @property
    def next_mission(self) -> Mission | None:
        return next((m for m in MISSIONS if m.key not in self.done), None)


def evaluate(project: Project) -> Progress:
    return Progress(frozenset(m.key for m in MISSIONS if m.is_done(project)))
