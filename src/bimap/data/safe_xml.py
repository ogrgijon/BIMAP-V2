"""XML parsing for data that comes from the network or from shared files.

The standard parser never reads external files or URLs, but it expands entities
declared inside the document, so a hostile file can make a few bytes blow up into
gigabytes ("billion laughs"). Real OGC services and packs never declare entities,
so any document that does is refused. A plain ``<!DOCTYPE ... SYSTEM "x.dtd">``
line (WMS 1.1.1 uses one) stays allowed because the parser does not fetch the DTD.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

_ENTITY = re.compile(rb"<!ENTITY", re.IGNORECASE)
_MAX_BYTES = 50 * 1024 * 1024


class UnsafeXmlError(ValueError):
    """The document declares entities or is unreasonably large."""


def _check(raw: bytes) -> None:
    if len(raw) > _MAX_BYTES:
        raise UnsafeXmlError("XML document is too large.")
    if _ENTITY.search(raw):
        raise UnsafeXmlError("XML documents that declare entities are not accepted.")


def safe_fromstring(text: str | bytes) -> ET.Element:
    _check(text.encode("utf-8") if isinstance(text, str) else text)
    return ET.fromstring(text)      # same input as before, so accents keep their encoding


def safe_parse(path: str | Path) -> ET.ElementTree:
    raw = Path(path).read_bytes()
    _check(raw)
    return ET.ElementTree(ET.fromstring(raw))
