from __future__ import annotations

import pytest

from bimap.data.safe_xml import UnsafeXmlError, safe_fromstring, safe_parse

BOMB = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">'
        '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><l>&b;&b;&b;</l>')


def test_entity_declarations_are_refused():
    with pytest.raises(UnsafeXmlError):
        safe_fromstring(BOMB)
    with pytest.raises(UnsafeXmlError):
        safe_fromstring(BOMB.encode())
    with pytest.raises(ValueError):          # also a ValueError for existing handlers
        safe_fromstring(BOMB.lower())


def test_wms_style_doctype_and_accents_still_parse():
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<!DOCTYPE WMT_MS_Capabilities SYSTEM "http://x/WMS_MS_Capabilities.dtd">'
           '<Title>Gijón — Capa</Title>')
    assert safe_fromstring(xml).text == "Gijón — Capa"
    assert safe_fromstring(xml.encode("utf-8")).text == "Gijón — Capa"


def test_parse_file_and_bundled_pack(tmp_path):
    f = tmp_path / "p.xml"
    f.write_text("<a><b>1</b></a>", encoding="utf-8")
    assert safe_parse(f).getroot().find("b").text == "1"
    bad = tmp_path / "bad.bsp"
    bad.write_text(BOMB, encoding="utf-8")
    from bimap.data.source_pack import SourcePack
    with pytest.raises(ValueError):
        SourcePack.load(bad)
