"""End-to-end flows that unit tests missed: real window, real dialogs."""
from __future__ import annotations

import pytest

from bimap.engine.panel_spec import LOOK_NAMES, new_panel


@pytest.mark.parametrize("look", LOOK_NAMES)
def test_open_every_viewer_look_from_window(qapp, look):
    from bimap.models.keypoint import Keypoint
    from bimap.models.zone import Zone
    from bimap.ui.main_window import MainWindow

    win = MainWindow()
    kp = Keypoint(lat=40.0, lon=-3.0, metadata={"a": "3", "b": "5", "c": "8"},
                  extension_html=new_panel(look))
    zone = Zone(name="Z", metadata={"a": "3", "b": "5", "c": "8"},
                extension_html=new_panel(look))
    win._project.keypoints.append(kp)
    win._project.zones.append(zone)
    for kind, element in (("keypoint", kp), ("zone", zone)):
        win._on_element_selected(kind, str(element.id))
        win._open_ext_viewer(kind, str(element.id))
        viewer = win._ext_viewers[(kind, str(element.id))]
        assert viewer._view is not None
        assert not viewer._view.grab().isNull()
        win._undo_stack.undo()
        win._undo_stack.redo()
        win._refresh_ext_viewers()
    for viewer in list(win._ext_viewers.values()):
        viewer.close()               # leftover windows disturb later hover tests
    win.close()


def test_rest_source_dialog_keeps_token_out_of_project(qapp, monkeypatch):
    from bimap import secrets
    from bimap.models.data_source import DataSource, SourceType
    from bimap.ui.dialogs.data_source_dialog import DataSourceDialog
    from PyQt6.QtWidgets import QLineEdit

    store: dict[str, str] = {}
    monkeypatch.setattr(secrets, "set_secret", lambda k, v: store.__setitem__(k, v) or True)
    monkeypatch.setattr(secrets, "get_secret", lambda k: store.get(k, ""))

    dlg = DataSourceDialog(DataSource(name="api", source_type=SourceType.REST_API))
    page = dlg._pages["rest_api"]
    page.findChild(QLineEdit, "url").setText("https://example.org/data.json")
    page.findChild(QLineEdit, "auth_token").setText("TOP-SECRET")
    dlg._on_accept() if hasattr(dlg, "_on_accept") else dlg.accept()
    source = dlg.source
    assert "TOP-SECRET" not in source.model_dump_json()
    assert "TOP-SECRET" in store.values()

    # Re-opening the dialog gets the token back from the keychain for editing.
    again = DataSourceDialog(source)
    assert again._pages["rest_api"].findChild(QLineEdit, "auth_token").text() == "TOP-SECRET"


def test_viewers_survive_save_and_load(tmp_path):
    from bimap.engine.panel_spec import PanelSpec, dump_panel, look_of
    from bimap.engine.project_io import load_project, save_project
    from bimap.models.extension_template import ExtensionTemplate
    from bimap.models.keypoint import Keypoint
    from bimap.models.project import Project

    spec = dump_panel(PanelSpec(look="gauge", keys=["t"], max_value=50))
    project = Project()
    project.extension_library.append(ExtensionTemplate(name="G", html=spec))
    project.keypoints.append(Keypoint(lat=1.0, lon=2.0, extension_html=spec,
                                      metadata={"t": "21"}))
    path = tmp_path / "p.bimap"
    save_project(project, path)
    loaded = load_project(path)
    assert look_of(loaded.keypoints[0].extension_html) == "gauge"
    assert loaded.extension_library[0].html == spec


def test_every_module_imports():
    import importlib
    import pkgutil

    import bimap

    for info in pkgutil.walk_packages(bimap.__path__, "bimap."):
        importlib.import_module(info.name)


def test_bind_metadata_key_dialog_opens_and_applies(qapp):
    """The dialog had misspelled variable names and crashed as soon as it opened."""
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication, QComboBox, QLineEdit

    from bimap.models.data_source import DataSource
    from bimap.models.project import Project
    from bimap.models.zone import Zone
    from bimap.ui.panels.properties_panel import PropertiesPanel

    project = Project()
    source = DataSource(name="S")
    project.data_sources.append(source)
    zone = Zone(name="Z")
    project.zones.append(zone)
    panel = PropertiesPanel()
    panel._project = project
    panel.show_element(zone, "zone")
    emitted = []
    panel.metadata_binding_changed.connect(lambda *a: emitted.append(a))

    def _fill_and_accept() -> None:
        dlg = QApplication.activeModalWidget()
        dlg.findChildren(QLineEdit)[0].setText("temp")
        combo = dlg.findChild(QComboBox)
        combo.setCurrentIndex(combo.findData(str(source.id)))
        dlg.accept()

    QTimer.singleShot(50, _fill_and_accept)
    panel._edit_binding(zone, "temperature", None)
    assert emitted and emitted[0][3].column == "temp"


def test_viewer_studio_full_flow(qapp):
    """Create a viewer, change look and options, preview it, assign it, accept."""
    from bimap.engine.panel_spec import look_of, parse_panel
    from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog

    dlg = ExtensionsDialog([], [], [], page="extensions", target=("zone", "Z"))
    page = dlg.extensions_page
    page.add_extension()
    for look in LOOK_NAMES:
        page.apply_look(look)
        assert look_of(page.current.html) == look
        page._title.setText("T")
        page._keys.setText("a, b")
        page._min.setValue(5)
        page._max.setValue(80)
        page._options_changed()
        spec = parse_panel(page.current.html)
        assert (spec.look, spec.title, spec.keys, spec.min_value, spec.max_value) == (
            look, "T", ["a", "b"], 5, 80)
        page.preview()
        page._preview_dialog.close()
    page.toggle_assign()
    assert page.assigned is page.current
    page.duplicate_extension()
    dlg.accept()
    assert dlg.assigned_extension is not None
    assert len(dlg.library) == 2
