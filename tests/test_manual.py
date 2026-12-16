"""In-app user manual: files, screenshots, renderer and dialog."""

from __future__ import annotations

import re

import pytest

from bimap.ui.dialogs.manual_dialog import MANUAL_DIR, ManualDialog, manual_dir
from bimap.ui.dialogs.manual_render import render


@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_screenshot_referenced_exists(lang: str) -> None:
    folder = MANUAL_DIR / lang
    names = re.findall(r"!\[[^\]]*\]\((img/[^)]+)\)", (folder / "manual.md").read_text(encoding="utf-8"))
    assert names
    for n in names:
        assert (folder / n).exists(), n


def test_both_languages_have_same_chapters_and_images() -> None:
    def read(lang: str) -> str:
        return (MANUAL_DIR / lang / "manual.md").read_text(encoding="utf-8")

    assert re.findall(r"^## (\d+)\.", read("en"), re.M) == re.findall(r"^## (\d+)\.", read("es"), re.M)
    assert re.findall(r"\((img/[^)]+)\)", read("en")) == re.findall(r"\((img/[^)]+)\)", read("es"))


def test_render_covers_the_markdown_used() -> None:
    html, heads = render("# T\n\n## 1. A\n\ntext **b** `c` [l](http://x)\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
                         "- x\n- y\n\n> note\n\n![cap](img/a.png)\n")
    assert [(h.level, h.text) for h in heads] == [(1, "T"), (2, "1. A")]
    for frag in ("<table", "<th", "<ul>", "<b>b</b>", "<code>", 'href="http://x"', "<img", "border-left"):
        assert frag in html, frag


def test_dialog_builds_toc_and_search(qapp) -> None:
    dlg = ManualDialog(lang="en")
    assert dlg._toc.topLevelItemCount() >= 15
    dlg._search.setText("Preferences")
    dlg._find_next()
    assert dlg._browser.textCursor().hasSelection()
    dlg._on_toc_click(dlg._toc.topLevelItem(3), 0)


def test_unknown_language_falls_back_to_english() -> None:
    assert manual_dir("fr") == MANUAL_DIR / "en"
