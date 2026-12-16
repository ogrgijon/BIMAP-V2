"""Generate the screenshots used by the in-app user manual.

Run from the repo root (needs a real display so emoji/fonts render; do NOT set
QT_QPA_PLATFORM=offscreen):

    $env:PYTHONPATH="src"; .venv\\Scripts\\python dev/generate_manual_screenshots.py [en|es ...]

Output: manual/<lang>/img/<name>.png (next to manual/<lang>/manual.md)
A throw-away settings file is used, so the user's real preferences are untouched.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import PyQt6.QtCore as _qtcore

_SETTINGS = str(Path(tempfile.mkdtemp(prefix="bimap-shots-")) / "s.ini")


class _IsolatedSettings(_qtcore.QSettings):
    def __init__(self, *a, **k) -> None:
        super().__init__(_SETTINGS, _qtcore.QSettings.Format.IniFormat)


_qtcore.QSettings = _IsolatedSettings

from PyQt6.QtCore import QCoreApplication, QPoint  # noqa: E402
from PyQt6.QtWidgets import QApplication, QDialog, QMenu, QWidget  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "manual"
CENTER = (43.5360, -5.6500, 14)


def pump(seconds: float = 0.4) -> None:
    end = time.time() + seconds
    while time.time() < end:
        QCoreApplication.processEvents()
        time.sleep(0.01)


def wait_for_tiles(canvas, timeout: float = 45.0) -> None:
    """Pump events until the visible tiles are downloaded (no request pending) and stay so."""
    end, quiet = time.time() + timeout, 0
    while time.time() < end:
        canvas.update()
        pump(0.25)
        busy = bool(getattr(canvas, "_pending", None)) or not getattr(canvas, "_tiles", None)
        quiet = 0 if busy else quiet + 1
        if quiet >= 8:          # ~2 s with nothing pending
            return
    print("WARNING: tiles still loading after timeout", flush=True)


# Real outlines (OpenStreetMap, simplified) as [lat, lon] pairs.
_BEACH = [[43.54483,-5.66164],[43.54432,-5.66155],[43.54377,-5.66143],[43.54335,-5.66097],[43.54241,-5.65926],[43.54239,-5.65914],[43.54182,-5.65787],[43.54153,-5.6569],[43.54127,-5.65597],[43.54103,-5.65488],[43.54094,-5.65427],[43.54086,-5.65312],[43.54076,-5.65177],[43.54066,-5.65048],[43.54055,-5.64918],[43.54048,-5.64782],[43.54037,-5.64661],[43.54024,-5.64499],[43.54093,-5.64411],[43.54124,-5.64446],[43.54156,-5.64484],[43.54243,-5.64821],[43.54347,-5.65974],[43.54512,-5.66147]]
_PARK = [[43.53785,-5.64621],[43.53751,-5.64545],[43.53673,-5.64367],[43.53667,-5.64355],[43.5361,-5.64224],[43.53606,-5.64214],[43.53573,-5.64039],[43.5361,-5.64037],[43.53616,-5.63959],[43.53614,-5.63953],[43.5356,-5.63928],[43.53622,-5.63891],[43.53703,-5.63866],[43.53735,-5.63876],[43.53746,-5.63854],[43.53758,-5.63858],[43.53812,-5.64007],[43.53827,-5.64037],[43.53874,-5.64122],[43.54039,-5.64414],[43.54027,-5.64428],[43.54018,-5.6443],[43.54005,-5.64421],[43.53993,-5.64423],[43.53982,-5.64431],[43.53973,-5.64453],[43.53937,-5.64493],[43.5393,-5.64504],[43.53885,-5.64542],[43.53876,-5.64547],[43.53873,-5.64552]]
_CIMAVILLA = [[43.5465,-5.67034],[43.54624,-5.66935],[43.54747,-5.66766],[43.54652,-5.66677],[43.54609,-5.66655],[43.54545,-5.66444],[43.54434,-5.66451],[43.54441,-5.66351],[43.54512,-5.66147],[43.54588,-5.66007],[43.5461,-5.66008],[43.54618,-5.65994],[43.54627,-5.65989],[43.54652,-5.65983],[43.54695,-5.65966],[43.54739,-5.6597],[43.54771,-5.6597],[43.54799,-5.66018],[43.54871,-5.66052],[43.54901,-5.66103],[43.54949,-5.66292],[43.54969,-5.66438],[43.54964,-5.66508],[43.54865,-5.66588],[43.54794,-5.66675],[43.5467,-5.6695]]


# (name, lat, lon, kind, place) — real coordinates (OpenStreetMap / Nominatim).
_PLACES = [
    ("Ayuntamiento de Gijón", 43.5450372, -5.6622608, "Edificio histórico", "Plaza Mayor, Cimavilla"),
    ("Iglesia de San Pedro", 43.5457995, -5.6605494, "Patrimonio", "Cimavilla"),
    ("Elogio del Horizonte", 43.5490742, -5.6629849, "Escultura", "Cerro de Santa Catalina"),
    ("Acuario de Gijón", 43.5421035, -5.6769879, "Museo y ocio", "Poniente"),
    ("Museo del Ferrocarril", 43.5405624, -5.6740417, "Museo", "Antigua estación del Norte"),
    ("Estadio El Molinón", 43.5362711, -5.6374766, "Deporte", "Calle Enrique Castro «Quini»"),
    ("Universidad Laboral", 43.5245051, -5.6166549, "Patrimonio", "Cabueñes"),
    ("Jardín Botánico Atlántico", 43.5199228, -5.6215515, "Naturaleza", "Cefontes"),
]


def build_demo(project) -> dict:
    """A real use case: a tourism and air-quality map of Gijón (Asturias, Spain).

    Places and outlines are real (OpenStreetMap); the data sources are the city's open-data
    portal and other free services, loaded live by the caller (see ``demo_sources``).
    """
    from bimap.models.annotation import Annotation, AnnotationType
    from bimap.models.extension_template import ExtensionTemplate
    from bimap.models.form_design import FieldType, FormDesign, FormField
    from bimap.models.keypoint import InfoCard, InfoCardField, Keypoint
    from bimap.models.layer import Layer
    from bimap.models.live_layer import LiveLayer
    from bimap.models.zone import LatLon, Zone, ZoneType

    project.name = "Gijón — Turismo y calidad del aire"
    project.layers += [Layer(name="Turismo", color="#ef4444"), Layer(name="Zonas", color="#3b82f6")]

    def zone(name: str, ring: list, color: str, kind: str) -> Zone:
        z = Zone(name=name, zone_type=ZoneType.POLYGON, layer="Zonas",
                 coordinates=[LatLon(lat=a, lon=b) for a, b in ring],
                 metadata={"Tipo": kind, "Municipio": "Gijón / Xixón", "Fuente": "OpenStreetMap"})
        z.style.fill_color = color
        return z

    beach = zone("Playa de San Lorenzo", _BEACH, "#38bdf8", "Playa urbana")
    park = zone("Parque de Isabel la Católica", _PARK, "#22c55e", "Parque urbano")
    old = zone("Cimavilla", _CIMAVILLA, "#f59e0b", "Barrio histórico")
    project.zones += [beach, park, old]

    kps = []
    for n, (name, lat, lon, kind, place) in enumerate(_PLACES, 1):
        kps.append(Keypoint(
            lat=lat, lon=lon, keynote_number=n, layer="Turismo",
            info_card=InfoCard(title=name, subtitle=kind,
                               fields=[InfoCardField(label="Lugar", value=place)])))
    project.keypoints += kps

    project.annotations.append(Annotation(
        ann_type=AnnotationType.TEXT_BOX, content="Gijón · Turismo y calidad del aire",
        anchor_lat=43.5565, anchor_lon=-5.700))

    # Live: aircraft over the Cantabrian coast (the app's own "Gijón/Asturias" preset, OpenSky).
    project.live_layers.append(LiveLayer(
        name="Vuelos · Costa Cantábrica",
        feed_url="https://opensky-network.org/api/states/all?lamin=43.0&lomin=-7.0&lamax=44.5&lomax=-4.0",
        lat_field="lat", lon_field="lon", label_field="callsign", poll_interval_ms=12000,
        icon="✈", icon_color="#22d3ee"))
    project.form_designs.append(FormDesign(name="Inspección de playa", description="Visita de campo", fields=[
        FormField(label="Inspector", field_type=FieldType.TEXT),
        FormField(label="Estado del arenal", field_type=FieldType.DROPDOWN, options=["Bueno", "Aceptable", "Malo"]),
        FormField(label="Observaciones", field_type=FieldType.TEXT),
    ]))
    project.extension_library.append(ExtensionTemplate(
        name="Ficha de lugar", description="Muestra los datos del elemento",
        html="<html><body><h3>Ficha de lugar</h3></body></html>"))
    return {"zone": beach, "kp": kps[0]}


def demo_sources() -> list:
    """Real, free, key-less sources added through the normal 'add source' flow."""
    from bimap.data.open_data_catalog import build_catalog
    from bimap.models.data_source import DataSource, RefreshMode, SourceType

    catalog = {e.id: e for e in build_catalog().sources}
    weather = DataSource(
        name="Tiempo en Gijón · Open-Meteo", source_type=SourceType.REST_API,
        connection={"url": "https://api.open-meteo.com/v1/forecast?latitude=43.5453&longitude=-5.6615"
                           "&current=temperature_2m,wind_speed_10m"},
        refresh_mode=RefreshMode.INTERVAL, refresh_interval_sec=600)
    return [catalog["es-gijon-aire"].build_data_source(), catalog["es-gijon-alojamientos"].build_data_source(),
            weather]


def _silence_message_boxes() -> None:
    """Wizards warn modally on invalid pages (e.g. "a connection string is required");
    that would block an unattended run, so every static QMessageBox returns at once."""
    from PyQt6.QtWidgets import QMessageBox

    for fn in ("warning", "information", "critical", "question", "about"):
        setattr(QMessageBox, fn, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))


def main(langs: list[str]) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    _silence_message_boxes()
    from bimap import i18n

    for lang in langs:
        i18n.set_language(lang)
        _qtcore.QSettings().setValue("language", lang)   # MainWindow takes the language from here
        out = OUT / lang / "img"
        out.mkdir(parents=True, exist_ok=True)
        done: list[str] = []
        failed: list[str] = []

        def shot(name: str, w: QWidget | None) -> None:
            if w is None:
                failed.append(name)
                return
            print(f'[{lang}] {name}', flush=True)
            pump(0.2)
            w.grab().save(str(out / f"{name}.png"), "PNG")
            done.append(name)

        def dialog(name: str, factory, size: tuple[int, int] | None = None) -> None:
            try:
                d = factory()
                if size:
                    d.resize(*size)
                d.show()
                pump(0.5)
                shot(name, d)
                _extra_pages(name, d, shot)
                d.close()
                d.deleteLater()
            except Exception as exc:  # noqa: BLE001 - keep going, report at the end
                failed.append(f"{name} ({type(exc).__name__}: {exc})")

        from bimap.ui.main_window import MainWindow
        from bimap.models.project import Project

        w = MainWindow()
        w._confirm_discard = lambda: True  # type: ignore[method-assign]
        w.resize(1600, 960)
        w.show()
        project = Project()
        sel = build_demo(project)
        w._set_project(project)
        for ds in demo_sources():
            w._add_data_source_from_model(ds)
        pump(8.0)                                  # the sources download in the background
        w._canvas.set_viewport(*CENTER)            # adding a source may have moved the view
        wait_for_tiles(w._canvas)

        shot("main_window", w)
        shot("toolbar", w._toolbar)
        shot("map_canvas", w._canvas)
        shot("layers_panel", w._layers_panel)
        for key in ("points", "data", "live"):
            try:
                w._hub.show_section(key)
                pump(0.5)
                shot(f"hub_{key}", w._hub)
            except Exception as exc:  # noqa: BLE001
                failed.append(f"hub_{key} ({exc})")
        try:
            w._on_element_selected("zone", str(sel["zone"].id))
            pump(0.6)
            shot("hub_inspector", w._hub)
            shot("main_selected", w)
            tabs = w._props_panel._tabs
            for i, nm in enumerate(("general", "label", "attributes")):
                tabs.setCurrentIndex(i)
                pump(0.3)
                shot(f"inspector_zone_{nm}", w._hub)
            tabs.setCurrentIndex(0)
        except Exception as exc:  # noqa: BLE001
            failed.append(f"hub_inspector ({exc})")

        try:
            w._on_element_selected("keypoint", str(sel["kp"].id))
            pump(0.6)
            for i, nm in enumerate(("general", "attributes")):
                w._props_panel._tabs.setCurrentIndex(i if i == 0 else 2)
                pump(0.3)
                shot(f"inspector_marker_{nm}", w._hub)
            w._props_panel._tabs.setCurrentIndex(0)
        except Exception as exc:  # noqa: BLE001
            failed.append(f"inspector_marker ({exc})")

        # Menus: rendered off-screen (no popup), so a stray mouse click cannot close them
        for i, act in enumerate(w.menuBar().actions()):
            m = act.menu()
            if isinstance(m, QMenu):
                m.ensurePolished()
                m.adjustSize()
                shot(f"menu_{i}", m)

        from bimap.ui.dialogs.data_source_dialog import DataSourceDialog
        from bimap.ui.dialogs.delimitation_dialog import DelimitationDialog
        from bimap.ui.dialogs.explore_dialog import ExploreDialog
        from bimap.ui.dialogs.export_dialog import ExportDialog
        from bimap.ui.dialogs.live_layer_dialog import LiveLayerDialog
        from bimap.ui.dialogs.map_composer_dialog import MapComposerDialog
        from bimap.ui.dialogs.map_book_wizard import MapBookWizard
        from bimap.ui.dialogs.new_project_wizard import NewProjectWizard
        from bimap.ui.dialogs.offline_map_dialog import OfflineMapDialog
        from bimap.ui.dialogs.preferences_dialog import PreferencesDialog
        from bimap.ui.dialogs.sensor_wizard import SensorWizard

        dialog("dlg_new_project", lambda: NewProjectWizard(CENTER, w))
        dialog("dlg_preferences", lambda: PreferencesDialog(w._prefs, w))
        dialog("dlg_data_source", lambda: DataSourceDialog(None, w))
        dialog("dlg_live_layer", lambda: LiveLayerDialog(None, w))
        dialog("dlg_explore", lambda: ExploreDialog(set(), w))
        dialog("dlg_delimitation", lambda: DelimitationDialog("", w))
        dialog("dlg_offline", lambda: OfflineMapDialog(w._canvas, w))
        dialog("dlg_export_pdf", lambda: ExportDialog(project.pdf_layout, w))
        dialog("dlg_composer", lambda: MapComposerDialog(
            project.pdf_layout, CENTER[2], [l.name for l in project.layers], w,
            canvas_widget=w._canvas, project_layers=project.layers, project_name=project.name,
            project=project))
        dialog("dlg_sensors", lambda: _sensor_wizard(project, w))
        dialog("dlg_map_book", lambda: MapBookWizard(project.zones, {str(sel["zone"].id)}, None, project.name, parent=w))
        dialog("dlg_forms", lambda: _extensions_dialog(w, project, "forms"))
        dialog("dlg_viewers", lambda: _extensions_dialog(w, project, "extensions"))

        from bimap.ui.dialogs.extension_editor_dialog import ExtensionEditorDialog
        from bimap.ui.dialogs.form_fill_dialog import FormFillDialog
        from bimap.ui.dialogs.geocode_dialog import GeocodeDialog
        from bimap.ui.dialogs.goto_coords_dialog import GotoCoordsDialog
        from bimap.ui.dialogs.icon_font_dialog import IconFontDialog
        from bimap.ui.dialogs.metadata_view_dialog import MetadataViewDialog
        from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog, PresetPackDialog, StylePresetDialog
        from bimap.ui.dialogs.source_pack_dialog import SourcePackImportDialog
        from bimap.ui.dialogs.symbol_picker_dialog import SymbolPickerDialog
        from bimap.ui.dialogs.type_picker_dialog import TypePickerDialog

        zone, kp = sel["zone"], sel["kp"]
        dialog("dlg_goto", lambda: GotoCoordsDialog(w))
        dialog("dlg_geocode", lambda: GeocodeDialog(w))
        dialog("dlg_source_pack", lambda: SourcePackImportDialog(lambda _ds: None, None, w))
        dialog("dlg_symbol_picker", lambda: SymbolPickerDialog(project, "", "#2C3E50", w))
        dialog("dlg_type_picker", lambda: TypePickerDialog(project, "", w))
        dialog("dlg_marker_preset", lambda: MarkerPresetDialog(project, None, w))
        dialog("dlg_style_preset", lambda: StylePresetDialog(None, set(), w))
        dialog("dlg_preset_pack", lambda: PresetPackDialog(project, w))
        dialog("dlg_icon_font", lambda: IconFontDialog("", w))
        dialog("dlg_metadata_view", lambda: MetadataViewDialog(zone.name, "zone", dict(zone.metadata), w))
        dialog("dlg_form_fill", lambda: FormFillDialog(project.form_designs[0], zone, "zone", w))
        dialog("dlg_ext_editor", lambda: ExtensionEditorDialog(zone, "zone", w), (1000, 700))

        try:   # learning mode adds the mission hub
            w._act_learning.setChecked(True)
            pump(0.8)
            shot("hub_learning", w._hub)
            shot("main_learning", w)
            w._act_learning.setChecked(False)
        except Exception as exc:  # noqa: BLE001
            failed.append(f"hub_learning ({exc})")

        w._undo_stack.clear()
        w.close()
        app.processEvents()
        print(f"[{lang}] saved {len(done)} screenshots to {out}")
        for f in failed:
            print(f"[{lang}] FAILED: {f}")
    return 0


def _sensor_wizard(project, parent):
    """Sensor wizard pre-filled with a small local SQLite table of readings (no server needed)."""
    import sqlite3
    from bimap.ui.dialogs.sensor_wizard import SensorWizard

    db = Path(tempfile.mkdtemp(prefix="bimap-sensors-")) / "iot.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE latest_readings (sensor_id TEXT, temperature REAL, humidity REAL, ts TEXT)")
    con.executemany("INSERT INTO latest_readings VALUES (?,?,?,?)", [
        (k.name, t, h, "2026-12-16 09:00:00")
        for k, t, h in zip(project.keypoints, (11.8, 12.4, 10.9), (78.0, 74.5, 81.2), strict=False)])
    con.commit()
    con.close()
    wiz = SensorWizard(project.keypoints, None, parent)
    page = wiz.page_source
    page.name.setText("Weather stations")
    page.conn.setEchoMode(page.conn.EchoMode.Normal)
    page.conn.setText(f"sqlite:///{db.as_posix()}")
    page.query.setPlainText("SELECT sensor_id, temperature, humidity, ts FROM latest_readings")
    wiz.show()
    page.test_btn.click()
    for _ in range(100):
        pump(0.1)
        if page.isComplete():
            break
    return wiz


def _extra_pages(name: str, d, shot) -> None:
    """Capture every tab of a QTabWidget and every page of a QWizard."""
    from PyQt6.QtWidgets import QTabWidget, QWizard

    if isinstance(d, QWizard):
        seen = {d.currentId()}
        for _ in range(6):
            d.next()
            pump(0.4)
            if d.currentId() in seen:
                break
            seen.add(d.currentId())
            shot(f"{name}_p{len(seen)}", d)
        return
    for tw in d.findChildren(QTabWidget):
        if tw.count() < 2 or not tw.isVisible():
            continue
        for i in range(tw.count()):
            tw.setCurrentIndex(i)
            pump(0.3)
            shot(f"{name}_tab{i + 1}", d)
        tw.setCurrentIndex(0)
        break


def _extensions_dialog(w, project, page: str = "forms"):
    from bimap.ui.dialogs.extensions_dialog import ExtensionsDialog
    return ExtensionsDialog(project.extension_library, project.form_designs, [], None, page, False, w)


if __name__ == "__main__":
    langs = sys.argv[1:] or ["en", "es"]
    if len(langs) > 1:
        # One process per language: closing a window sets a process-wide "stop downloading tiles"
        # flag, so a second window in the same process would never receive its map.
        import subprocess

        code = 0
        for lang in langs:
            code |= subprocess.run([sys.executable, __file__, lang]).returncode
        sys.exit(code)
    sys.exit(main(langs))
