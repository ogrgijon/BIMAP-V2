"""
Tests for engine/project_io.py — serialisation round-trip.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bimap.models.project import Project
from bimap.models.zone import Zone, ZoneType, LatLon
from bimap.models.keypoint import Keypoint
from bimap.models.annotation import Annotation, AnnotationType
from bimap.engine.project_io import save_project, load_project, ProjectIOError


@pytest.fixture
def tmp_bimap(tmp_path) -> Path:
    return tmp_path / "test.bimap"


class TestSaveLoad:
    def test_rectangle_dimensions_are_saved_as_attributes(self, tmp_bimap):
        from bimap.ui.main_window import _update_zone_derived_attrs

        p = Project(name="Rectangle Test")
        z = Zone(
            name="Measured rectangle",
            zone_type=ZoneType.RECTANGLE,
            coordinates=[
                LatLon(lat=40.4000, lon=-3.7010),
                LatLon(lat=40.4000, lon=-3.7000),
                LatLon(lat=40.3990, lon=-3.7000),
                LatLon(lat=40.3990, lon=-3.7010),
            ],
        )
        p.zones.append(z)

        _update_zone_derived_attrs(z)
        save_project(p, tmp_bimap)
        loaded = load_project(tmp_bimap).zones[0]

        assert float(loaded.metadata["width_m"]) > 0
        assert float(loaded.metadata["height_m"]) > 0

    def test_roundtrip_empty_project(self, tmp_bimap):
        p = Project()
        save_project(p, tmp_bimap)
        p2 = load_project(tmp_bimap)
        assert str(p2.id) == str(p.id)
        assert p2.name == p.name

    def test_roundtrip_with_zone(self, tmp_bimap):
        p = Project(name="Zone Test")
        z = Zone(name="District A", zone_type=ZoneType.POLYGON,
                 coordinates=[LatLon(lat=40.4, lon=-3.7),
                               LatLon(lat=40.5, lon=-3.6)])
        p.zones.append(z)
        save_project(p, tmp_bimap)
        p2 = load_project(tmp_bimap)
        assert len(p2.zones) == 1
        assert p2.zones[0].name == "District A"
        assert len(p2.zones[0].coordinates) == 2

    def test_roundtrip_with_keypoint(self, tmp_bimap):
        p = Project()
        kp = Keypoint(lat=40.41, lon=-3.70)
        kp.info_card.title = "HQ"
        kp.keynote_number = 1
        p.keypoints.append(kp)
        save_project(p, tmp_bimap)
        p2 = load_project(tmp_bimap)
        assert p2.keypoints[0].info_card.title == "HQ"
        assert p2.keypoints[0].keynote_number == 1

    def test_save_stamps_schema_version(self, tmp_bimap):
        import json

        from bimap.models.project import CURRENT_SCHEMA_VERSION
        save_project(Project(), tmp_bimap)
        assert json.loads(tmp_bimap.read_text(encoding="utf-8"))["schema_version"] \
            == CURRENT_SCHEMA_VERSION

    def test_legacy_file_without_version_still_loads(self, tmp_bimap):
        import json

        p = Project(name="Old")
        kp = Keypoint(lat=1.0, lon=2.0)
        kp.keynote_number = 3
        p.keypoints.append(kp)
        save_project(p, tmp_bimap)
        data = json.loads(tmp_bimap.read_text(encoding="utf-8"))
        del data["schema_version"]              # what an old file looks like
        data["keypoints"][0]["group"] = ""      # and its un-normalised group
        tmp_bimap.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(tmp_bimap)
        assert loaded.schema_version == 0
        assert loaded.keypoints[0].keynote_number == 3
        assert loaded.keypoints[0].group == "Default"

    def test_keypoint_section_prefers_group_then_layer(self):
        kp = Keypoint(layer="Water")
        assert kp.section == "Water"
        kp.group = ""
        assert kp.section == "Water"
        kp.group = "Pumps"
        assert kp.section == "Pumps"

    def test_roundtrip_with_dimension_annotation(self, tmp_bimap):
        p = Project()
        dimension = Annotation(
            ann_type=AnnotationType.DIMENSION,
            content="125 m",
            dimension_start_lat=40.41,
            dimension_start_lon=-3.70,
            dimension_end_lat=40.42,
            dimension_end_lon=-3.69,
        )
        p.annotations.append(dimension)

        save_project(p, tmp_bimap)
        loaded = load_project(tmp_bimap).annotations[0]

        assert loaded.ann_type == AnnotationType.DIMENSION
        assert loaded.content == "125 m"
        assert loaded.dimension_start_lat == 40.41
        assert loaded.dimension_end_lon == -3.69

    def test_roundtrip_preserves_map_state(self, tmp_bimap):
        p = Project()
        p.map_state.zoom = 15
        p.map_state.center_lat = 51.5
        p.map_state.center_lon = -0.1
        p.map_state.tile_provider = "esri_street"
        save_project(p, tmp_bimap)
        p2 = load_project(tmp_bimap)
        assert p2.map_state.zoom == 15
        assert abs(p2.map_state.center_lat - 51.5) < 1e-9
        assert p2.map_state.tile_provider == "esri_street"

    def test_file_is_valid_json(self, tmp_bimap):
        p = Project(name="JSON Test")
        save_project(p, tmp_bimap)
        data = json.loads(tmp_bimap.read_text(encoding="utf-8"))
        assert "name" in data
        assert data["name"] == "JSON Test"


class TestProjectIOErrors:
    def test_load_nonexistent_raises(self, tmp_path):
        with pytest.raises(ProjectIOError):
            load_project(tmp_path / "missing.bimap")

    def test_load_corrupted_json_raises(self, tmp_bimap):
        tmp_bimap.write_text("{ this is not json", encoding="utf-8")
        with pytest.raises(ProjectIOError):
            load_project(tmp_bimap)

    def test_save_to_bad_path_raises(self):
        p = Project()
        with pytest.raises(ProjectIOError):
            save_project(p, Path("/no_such_dir/no_such_file.bimap"))


def test_keypoint_repairs_bad_color_and_size_instead_of_failing():
    bad = Keypoint.model_validate({"icon_color": "#12", "icon_size": 9999})
    assert bad.icon_color == "#E74C3C" and bad.icon_size == 128
    tiny = Keypoint.model_validate({"icon_color": "#abc", "icon_size": -3})
    assert tiny.icon_color == "#abc" and tiny.icon_size == 4
    assert Keypoint.model_validate({"icon_size": "oops"}).icon_size == 14


def test_connection_secrets_leave_the_project(monkeypatch):
    from bimap import secrets
    from bimap.models.data_source import DataSource, SourceType

    store: dict[str, str] = {}
    monkeypatch.setattr(secrets, "set_secret", lambda k, v: store.__setitem__(k, v) or True)
    monkeypatch.setattr(secrets, "get_secret", lambda k: store.get(k, ""))
    ds = DataSource(name="x", source_type=SourceType.REST_API,
                    connection={"url": "https://a", "auth_token": "TOP-SECRET"})
    secrets.move_connection_secrets(ds)
    assert "auth_token" not in ds.connection and "TOP-SECRET" not in ds.model_dump_json()
    assert secrets.connection_secret(ds, "auth_token") == "TOP-SECRET"


def test_loading_old_project_moves_clear_tokens_to_keychain(tmp_path, monkeypatch):
    from bimap import secrets
    from bimap.engine.project_io import load_project, save_project
    from bimap.models.data_source import DataSource, SourceType
    from bimap.models.project import Project

    store: dict[str, str] = {}
    monkeypatch.setattr(secrets, "set_secret", lambda k, v: store.__setitem__(k, v) or True)
    monkeypatch.setattr(secrets, "get_secret", lambda k: store.get(k, ""))
    project = Project()
    project.data_sources.append(DataSource(
        name="api", source_type=SourceType.REST_API,
        connection={"url": "https://a", "auth_token": "TOP-SECRET"}))
    path = tmp_path / "old.bimap"
    save_project(project, path)
    assert "TOP-SECRET" in path.read_text(encoding="utf-8")      # as an old version wrote it
    loaded = load_project(path)
    save_project(loaded, path)
    assert "TOP-SECRET" not in path.read_text(encoding="utf-8")
    assert secrets.connection_secret(loaded.data_sources[0], "auth_token") == "TOP-SECRET"


def test_secret_stays_in_project_without_keychain(monkeypatch):
    from bimap import secrets
    from bimap.models.data_source import DataSource, SourceType

    monkeypatch.setattr(secrets, "set_secret", lambda k, v: False)   # no keychain
    ds = DataSource(name="x", source_type=SourceType.REST_API,
                    connection={"auth_token": "T"})
    secrets.move_connection_secrets(ds)
    assert ds.connection["auth_token"] == "T"       # not silently lost
