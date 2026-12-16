"""PDF export must survive a project that uses every kind of element."""
from __future__ import annotations

import itertools

import pytest

from bimap.models.annotation import Annotation, AnnotationType, CanvasPosition
from bimap.models.keypoint import Keypoint
from bimap.models.pdf_layout import LayoutItem, LayoutItemType
from bimap.models.project import Project
from bimap.models.zone import LatLon, Zone, ZoneType


def _rich_project() -> Project:
    project = Project(name="Rich")
    base = (40.4, -3.7)
    for i, zone_type in enumerate(ZoneType):
        coords = [LatLon(lat=base[0] + 0.01 * i + d[0], lon=base[1] + d[1])
                  for d in ((0, 0), (0.005, 0), (0.005, 0.006), (0, 0.006))]
        zone = Zone(name=f"Z{zone_type}", zone_type=zone_type, coordinates=coords,
                    metadata={"a": "3", "b": "9"})
        project.zones.append(zone)
    for i in range(5):
        kp = Keypoint(lat=base[0] + 0.002 * i, lon=base[1] + 0.002 * i,
                      metadata={"a": str(i)})
        kp.info_card.title = f"K{i}"
        project.keypoints.append(kp)
    for i, kind in enumerate(AnnotationType):
        ann = Annotation(ann_type=kind, content=f"{kind}")
        if hasattr(ann, "position"):
            ann.position = CanvasPosition(x=40 + 20 * i, y=40 + 20 * i)
        project.annotations.append(ann)
    for item_type in LayoutItemType:
        project.pdf_layout.items.append(LayoutItem(item_type=item_type))
    return project


@pytest.mark.parametrize("dpi,orient", list(itertools.product((72, 150), (None,))))
def test_rich_project_exports(qapp, monkeypatch, tmp_path, dpi, orient):
    from bimap.engine import pdf_renderer as pdf

    monkeypatch.setattr(pdf, "_render_map_frame", lambda *a, **k: None)
    project = _rich_project()
    project.pdf_layout.dpi = dpi
    out = tmp_path / "rich.pdf"
    pdf.render_pdf(project, str(out))
    assert out.stat().st_size > 1000
