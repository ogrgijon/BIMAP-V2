"""Tiny Markdown → HTML converter for the in-app manual.

Covers exactly what ``manual/<lang>/manual.md`` uses: headings, paragraphs,
bullet / numbered lists, pipe tables, blockquotes (callouts), horizontal rules,
standalone images (shown as figures) and inline bold / italic / code / links.
The output only uses the HTML subset Qt's rich-text engine understands.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

# Palette matches ui/dark_theme.qss
BG, FG, MUTED = "#1E1E1E", "#D4D4D4", "#9DA5B4"
ACCENT, ACCENT2, LINE, PANEL = "#4FB3E8", "#9CDCFE", "#3C3C3C", "#252526"

STYLE = f"""
body {{ color:{FG}; font-size:14px; }}
h1 {{ color:#FFFFFF; font-size:30px; font-weight:600; margin-top:6px; margin-bottom:4px; }}
h2 {{ color:{ACCENT}; font-size:22px; font-weight:600; margin-top:30px; margin-bottom:6px; }}
h3 {{ color:{ACCENT2}; font-size:16px; font-weight:600; margin-top:20px; margin-bottom:2px; }}
p  {{ margin-top:6px; margin-bottom:6px; line-height:150%; }}
li {{ margin-bottom:4px; line-height:140%; }}
a  {{ color:{ACCENT}; }}
code {{ color:#CE9178; background-color:#2D2D30; font-family:Consolas,monospace; }}
th {{ color:#FFFFFF; background-color:#2D2D30; font-weight:600; }}
td {{ color:{FG}; }}
.cap {{ color:{MUTED}; font-size:12px; line-height:100%; }}
"""


@dataclass
class Heading:
    level: int
    text: str
    anchor: str


def _inline(text: str) -> str:
    """Escape, then apply inline Markdown."""
    spans: list[str] = []

    def stash(m: re.Match[str]) -> str:
        spans.append(f"<code>&nbsp;{html.escape(m.group(1))}&nbsp;</code>")
        return f"\x00{len(spans) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], text)


def _figure(alt: str, src: str) -> str:
    cap = f'<br><span class="cap">{html.escape(alt)}</span>' if alt else ""
    # No <p> wrapper and line-height 100%: the paragraph's 150 % would scale with the image height.
    return (
        '<table align="center" cellspacing="0" cellpadding="8" style="margin-top:10px;margin-bottom:10px;" '
        f'bgcolor="{PANEL}"><tr><td align="center" style="line-height:100%;border:1px solid {LINE};">'
        f'<img src="{html.escape(src)}">{cap}</td></tr></table>'
    )


def _table(lines: list[str]) -> str:
    def cells(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    head = cells(lines[0])
    out = [f'<table width="100%" cellspacing="0" cellpadding="8" style="margin-top:8px;margin-bottom:10px;">',
           "<tr>" + "".join(f'<th align="left" bgcolor="#2D2D30">{_inline(c)}</th>' for c in head) + "</tr>"]
    for n, line in enumerate(lines[2:]):
        bg = "#202022" if n % 2 else BG
        out.append("<tr>" + "".join(
            f'<td bgcolor="{bg}" style="border-bottom:1px solid {LINE};">{_inline(c)}</td>'
            for c in cells(line)) + "</tr>")
    out.append("</table>")
    return "".join(out)


def _callout(text: str) -> str:
    return (f'<table width="100%" cellspacing="0" cellpadding="10" style="margin-top:8px;margin-bottom:8px;">'
            f'<tr><td bgcolor="#2A2417" style="border-left:4px solid #F0A000;">{_inline(text)}</td></tr></table>')


def render(markdown: str) -> tuple[str, list[Heading]]:
    """Return (html, headings) for *markdown*."""
    lines = markdown.splitlines()
    out: list[str] = []
    heads: list[Heading] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
        elif m := re.match(r"^(#{1,3})\s+(.*)$", s):
            level, text = len(m.group(1)), m.group(2)
            anchor = f"h{len(heads)}"
            heads.append(Heading(level, text, anchor))
            out.append(f'<a name="{anchor}"></a><h{level}>{_inline(text)}</h{level}>')
            i += 1
        elif re.fullmatch(r"-{3,}", s):
            out.append(f'<table width="100%" cellspacing="0" cellpadding="0" style="margin-top:14px;">'
                       f'<tr><td style="border-bottom:1px solid {LINE};font-size:2px;">&nbsp;</td></tr></table>')
            i += 1
        elif m := re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", s):
            out.append(_figure(m.group(1), m.group(2)))
            i += 1
        elif s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            out.append(_table(lines[i:j]))
            i = j
        elif s.startswith(">"):
            j, buf = i, []
            while j < len(lines) and lines[j].strip().startswith(">"):
                buf.append(lines[j].strip().lstrip(">").strip())
                j += 1
            out.append(_callout(" ".join(buf)))
            i = j
        elif re.match(r"^([-*]|\d+\.)\s+", s):
            ordered = s[0].isdigit()
            j, items = i, []
            while j < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[j]):
                items.append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[j]))
                j += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            i = j
        else:
            j, buf = i, []
            while j < len(lines) and lines[j].strip() and not re.match(r"^(#|\||>|!\[|([-*]|\d+\.)\s)", lines[j].strip()):
                buf.append(lines[j].strip())
                j += 1
            out.append(f"<p>{_inline(' '.join(buf))}</p>")
            i = max(j, i + 1)
    return f"<html><head><style>{STYLE}</style></head><body>{''.join(out)}</body></html>", heads
