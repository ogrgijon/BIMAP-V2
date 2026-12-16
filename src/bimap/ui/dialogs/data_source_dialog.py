"""Add / Edit data source dialog."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QMessageBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bimap.models.data_source import DataSource, RefreshMode, SourceType
from bimap.i18n import t
from bimap.ui._utils import add_dialog_help_button


# Source types that have a configuration page, with user-facing labels.
_TYPE_LABELS: dict[SourceType, str] = {
    SourceType.CSV: "CSV file",
    SourceType.EXCEL: "Excel file",
    SourceType.GEOJSON: "GeoJSON (file or URL)",
    SourceType.GEOPACKAGE: "GeoPackage file",
    SourceType.SQL: "SQL database",
    SourceType.REST_API: "REST API (JSON)",
    SourceType.WFS: "WFS service (OGC)",
    SourceType.WMS: "WMS image layer (maps, parcels…)",
}

_REFRESH_LABELS: dict[RefreshMode, str] = {
    RefreshMode.MANUAL: "Manual",
    RefreshMode.ON_OPEN: "On project open",
    RefreshMode.INTERVAL: "Every interval",
}

# Connection field (objectName) that must be filled for each type.
_REQUIRED_FIELD: dict[SourceType, list[tuple[str, str]]] = {
    SourceType.CSV: [("file_path", "File Path")],
    SourceType.EXCEL: [("file_path", "File Path")],
    SourceType.GEOPACKAGE: [("file_path", "File Path")],
    SourceType.GEOJSON: [("path_or_url", "Source")],
    SourceType.SQL: [("connection_string", "Connection")],
    SourceType.REST_API: [("url", "URL")],
    SourceType.WFS: [("url", "WFS URL")],
    SourceType.WMS: [("url", "WMS URL"), ("layers", "Layers")],
}


class DataSourceDialog(QDialog):
    """Dialog to create or edit a DataSource model."""

    def __init__(self, source: DataSource | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._source: DataSource = source or DataSource()
        self.setWindowTitle(t("Data Source") if source else t("Add Data Source"))
        self.setMinimumWidth(460)
        # Refs for OGC discover buttons (set during _build_page)
        self._wfs_url_edit: QLineEdit | None = None
        self._wfs_type_edit: QLineEdit | None = None
        self._wfs_track_viewport: QCheckBox | None = None
        self._wfs_adv_toggle: QToolButton | None = None
        self._setup_ui()
        if source:
            self._load(source)

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)

        form = QFormLayout()
        self._name_edit = QLineEdit()
        form.addRow(t("Name"), self._name_edit)

        self._type_combo = QComboBox()
        for st, label in _TYPE_LABELS.items():
            self._type_combo.addItem(t(label), st)
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        form.addRow(t("Type"), self._type_combo)
        root.addLayout(form)

        # Stacked pages per source type
        self._stack = QStackedWidget()
        self._pages: dict[str, QWidget] = {}
        for st in SourceType:
            page = self._build_page(st)
            self._pages[st.value] = page
            self._stack.addWidget(page)
        root.addWidget(self._stack)

        # Refresh settings
        refresh_grp = QGroupBox(t("Refresh"))
        refresh_form = QFormLayout(refresh_grp)
        self._refresh_combo = QComboBox()
        for rm in RefreshMode:
            self._refresh_combo.addItem(t(_REFRESH_LABELS[rm]), rm)
        self._refresh_combo.currentIndexChanged.connect(self._on_refresh_mode_changed)
        refresh_form.addRow(t("Mode"), self._refresh_combo)
        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(30, 86400)
        self._interval_spin.setSuffix(" sec")
        self._interval_spin.setValue(300)
        refresh_form.addRow(t("Interval"), self._interval_spin)
        root.addWidget(refresh_grp)
        self._on_refresh_mode_changed()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        add_dialog_help_button(buttons, self, "Data Source window help")
        root.addWidget(buttons)

        self._on_type_changed(0)

    def _build_page(self, st: SourceType) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        match st:
            case SourceType.CSV | SourceType.EXCEL | SourceType.GEOPACKAGE:
                path_widget = QWidget()
                row = QHBoxLayout(path_widget)
                row.setContentsMargins(0, 0, 0, 0)
                edit = QLineEdit()
                edit.setObjectName("file_path")
                btn = QPushButton(t("Browse…"))
                btn.clicked.connect(lambda: self._browse_file(edit))
                row.addWidget(edit)
                row.addWidget(btn)
                form.addRow(t("File Path"), path_widget)
                if st in (SourceType.CSV, SourceType.EXCEL):
                    sheet = QLineEdit()
                    sheet.setObjectName("sheet_name")
                    sheet.setPlaceholderText(t("Sheet name or index (default: 0)"))
                    form.addRow(t("Sheet"), sheet)
                else:
                    table = QLineEdit()
                    table.setObjectName("table_name")
                    table.setPlaceholderText(t("Optional feature table (default: first)"))
                    form.addRow(t("Feature Table"), table)

            case SourceType.SQL:
                conn_edit = QLineEdit()
                conn_edit.setObjectName("connection_string")
                conn_edit.setPlaceholderText(t("e.g. postgresql://user:pass@host/db"))
                form.addRow(t("Connection"), conn_edit)
                query_edit = QLineEdit()
                query_edit.setObjectName("query")
                query_edit.setPlaceholderText(t("SELECT * FROM table"))
                form.addRow(t("Query"), query_edit)

            case SourceType.REST_API:
                url_edit = QLineEdit()
                url_edit.setObjectName("url")
                url_edit.setPlaceholderText(t("https://api.example.com/data"))
                form.addRow(t("URL"), url_edit)
                path_edit = QLineEdit()
                path_edit.setObjectName("data_path")
                path_edit.setPlaceholderText("e.g. results.items  (leave empty for root)")
                form.addRow(t("Data Path"), path_edit)
                lat_edit = QLineEdit()
                lat_edit.setObjectName("lat_field")
                lat_edit.setPlaceholderText(t("optional — draws each record as a point"))
                form.addRow(t("Latitude field"), lat_edit)
                lon_edit = QLineEdit()
                lon_edit.setObjectName("lon_field")
                lon_edit.setPlaceholderText(t("optional"))
                form.addRow(t("Longitude field"), lon_edit)
                loc_edit = QLineEdit()
                loc_edit.setObjectName("location_field")
                loc_edit.setPlaceholderText(t("optional — one text field like “Lon: -5.6, Lat: 43.5”"))
                form.addRow(t("Location text field"), loc_edit)
                utm_x_edit = QLineEdit()
                utm_x_edit.setObjectName("utm_x_field")
                utm_x_edit.setPlaceholderText(t("optional — UTM easting field (X)"))
                form.addRow(t("UTM X field"), utm_x_edit)
                utm_y_edit = QLineEdit()
                utm_y_edit.setObjectName("utm_y_field")
                utm_y_edit.setPlaceholderText(t("optional — UTM northing field (Y)"))
                form.addRow(t("UTM Y field"), utm_y_edit)
                utm_epsg_edit = QLineEdit()
                utm_epsg_edit.setObjectName("utm_epsg")
                utm_epsg_edit.setPlaceholderText(t("EPSG of the UTM fields: 25830 (ETRS89) or 23030 (ED50)"))
                form.addRow(t("UTM EPSG"), utm_epsg_edit)
                token_edit = QLineEdit()
                token_edit.setObjectName("auth_token")
                token_edit.setEchoMode(QLineEdit.EchoMode.Password)
                form.addRow(t("Auth Token"), token_edit)

            case SourceType.GEOJSON:
                src_widget = QWidget()
                row = QHBoxLayout(src_widget)
                row.setContentsMargins(0, 0, 0, 0)
                edit = QLineEdit()
                edit.setObjectName("path_or_url")
                edit.setPlaceholderText(t("Local path or https://…"))
                btn = QPushButton(t("Browse…"))
                btn.clicked.connect(lambda: self._browse_file(edit))
                row.addWidget(edit)
                row.addWidget(btn)
                form.addRow(t("Source"), src_widget)

            case SourceType.WFS:
                wfs_url_widget = QWidget()
                wfs_url_row = QHBoxLayout(wfs_url_widget)
                wfs_url_row.setContentsMargins(0, 0, 0, 0)
                wfs_url = QLineEdit()
                wfs_url.setObjectName("url")
                wfs_url.setPlaceholderText("https://…/wfs")
                wfs_disc_btn = QPushButton(t("🔍 Discover…"))
                wfs_disc_btn.setToolTip(t("Fetch GetCapabilities and pick a feature type"))
                wfs_disc_btn.clicked.connect(self._on_discover_wfs)
                wfs_url_row.addWidget(wfs_url, 1)
                wfs_url_row.addWidget(wfs_disc_btn)
                form.addRow(t("WFS URL"), wfs_url_widget)
                self._wfs_url_edit = wfs_url
                type_name = QLineEdit()
                type_name.setObjectName("type_name")
                type_name.setPlaceholderText("e.g. namespace:FeatureType  (blank = first available)")
                type_name.setToolTip(t("Namespace-qualified WFS feature type to request"))
                form.addRow(t("Feature Type"), type_name)
                self._wfs_type_edit = type_name
                track_chk = QCheckBox(t("Re-fetch on pan / zoom  (use viewport as bbox)"))
                track_chk.setObjectName("_viewport_bbox_chk")
                form.addRow("", track_chk)
                self._wfs_track_viewport = track_chk

                # Rarely-needed options live in a collapsible section.
                toggle = QToolButton()
                toggle.setText(t("Advanced options"))
                toggle.setCheckable(True)
                toggle.setArrowType(Qt.ArrowType.RightArrow)
                toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                toggle.setAutoRaise(True)
                form.addRow(toggle)
                adv_box = QWidget()
                adv_form = QFormLayout(adv_box)
                adv_form.setContentsMargins(0, 0, 0, 0)
                max_feat = QLineEdit("500")
                max_feat.setObjectName("max_features")
                max_feat.setToolTip(t("Maximum number of features requested from the service"))
                adv_form.addRow(t("Max Features"), max_feat)
                bbox_edit = QLineEdit()
                bbox_edit.setObjectName("bbox")
                bbox_edit.setPlaceholderText("minx,miny,maxx,maxy")
                bbox_edit.setToolTip(t("Optional bbox as minx,miny,maxx,maxy; leave empty when using viewport tracking"))
                adv_form.addRow(t("Bounding Box"), bbox_edit)
                cql_edit = QLineEdit()
                cql_edit.setObjectName("cql_filter")
                cql_edit.setPlaceholderText(t("CQL filter expression  (optional)"))
                cql_edit.setToolTip(t("Optional OGC CQL filter expression sent to the WFS service"))
                adv_form.addRow(t("CQL Filter"), cql_edit)
                adv_box.setVisible(False)
                form.addRow(adv_box)

                def _toggle_adv(on: bool, box=adv_box, btn=toggle) -> None:
                    box.setVisible(on)
                    btn.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)

                toggle.toggled.connect(_toggle_adv)
                self._wfs_adv_toggle = toggle

            case SourceType.WMS:
                url = QLineEdit()
                url.setObjectName("url")
                url.setPlaceholderText("https://…/wms")
                form.addRow(t("WMS URL"), url)
                layers = QLineEdit()
                layers.setObjectName("layers")
                layers.setPlaceholderText(t("Layer name(s), comma separated"))
                form.addRow(t("Layers"), layers)
                version = QLineEdit("1.3.0")
                version.setObjectName("version")
                form.addRow(t("WMS version"), version)
                info = QLineEdit()
                info.setObjectName("info_layer")
                info.setPlaceholderText(t("Optional: layer to query when clicking with the Identify tool"))
                form.addRow(t("Query layer"), info)
                form.addRow(QLabel(t("The map is drawn as one picture per view and per PDF page — fast, and no geometry is downloaded.")))
                # Settings without a visible field are kept so editing never loses them
                for key, val in (("mode", "image"), ("format", "image/png"),
                                 ("styles", ""), ("identify", "")):
                    hidden = QLineEdit(val, page)
                    hidden.setObjectName(key)
                    hidden.hide()

            case _:
                form.addRow(QLabel(f"Source type '{st}' not yet configurable in UI."))
        return page

    def _browse_file(self, edit: QLineEdit) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("Open File"), "", t("All Files (*.*)"))
        if path:
            edit.setText(path)

    def _on_discover_wfs(self) -> None:
        from bimap.ui.dialogs.ogc_discover_dialog import OgcDiscoverDialog
        url = self._wfs_url_edit.text().strip() if self._wfs_url_edit else ""
        dlg = OgcDiscoverDialog("WFS", url=url, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if self._wfs_type_edit:
                self._wfs_type_edit.setText(dlg.selected_name)
            # Auto-fill bbox if empty
            page = self._pages.get(SourceType.WFS.value)
            if page:
                bbox_edit = page.findChild(QLineEdit, "bbox")
                if bbox_edit and not bbox_edit.text().strip():
                    bbox_str = dlg.selected_bbox
                    if bbox_str:
                        bbox_edit.setText(bbox_str)
            if not self._name_edit.text().strip():
                self._name_edit.setText(dlg.selected_title or dlg.selected_name)

    def _on_refresh_mode_changed(self, _index: int = 0) -> None:
        self._interval_spin.setEnabled(self._refresh_combo.currentData() == RefreshMode.INTERVAL)

    def _on_type_changed(self, _index: int) -> None:
        st = self._type_combo.currentData()
        if st:
            page = self._pages.get(st.value)
            if page:
                self._stack.setCurrentWidget(page)

    def _load(self, source: DataSource) -> None:
        self._name_edit.setText(source.name)
        idx = self._type_combo.findData(source.source_type)
        if idx < 0:
            # Legacy/unsupported type: keep it selectable so it is not silently changed.
            self._type_combo.addItem(source.source_type.value, source.source_type)
            idx = self._type_combo.count() - 1
        if idx >= 0:
            self._type_combo.setCurrentIndex(idx)
        rm_idx = self._refresh_combo.findData(source.refresh_mode)
        if rm_idx >= 0:
            self._refresh_combo.setCurrentIndex(rm_idx)
        self._interval_spin.setValue(source.refresh_interval_sec)
        # Populate page fields from connection dict
        page = self._pages.get(source.source_type.value)
        if page:
            conn = dict(source.connection)
            # Restore the secret fields from the keychain for editing
            from bimap.secrets import connection_secret
            for field in ("connection_string", "auth_token"):
                if field not in conn and connection_secret(source, field):
                    conn[field] = connection_secret(source, field)
            for key, val in conn.items():
                edit = page.findChild(QLineEdit, key)
                if edit:
                    edit.setText(str(val))
        if self._wfs_adv_toggle is not None:
            c = source.connection
            if c.get("bbox") or c.get("cql_filter") or c.get("max_features", "500") != "500":
                self._wfs_adv_toggle.setChecked(True)
        # Restore viewport-tracking checkbox for WFS
        if source.source_type == SourceType.WFS and self._wfs_track_viewport is not None:
            self._wfs_track_viewport.setChecked(
                source.connection.get("viewport_bbox", "") == "true"
            )

    def _on_accept(self) -> None:
        self._source.name = self._name_edit.text().strip() or "Data Source"
        self._source.source_type = self._type_combo.currentData()
        self._source.refresh_mode = self._refresh_combo.currentData()
        self._source.refresh_interval_sec = self._interval_spin.value()
        st = self._type_combo.currentData()
        cur = self._pages.get(st.value)
        for fname, flabel in _REQUIRED_FIELD.get(st, []):
            edit = cur.findChild(QLineEdit, fname) if cur else None
            if edit is not None and not edit.text().strip():
                QMessageBox.warning(
                    self, t("Missing information"),
                    t("Please fill in: {field}").format(field=t(flabel)),
                )
                edit.setFocus()
                return
        # Gather connection params from current page
        page = self._pages.get(self._source.source_type.value)
        if page:
            conn: dict[str, str] = {}
            for edit in page.findChildren(QLineEdit):
                if edit.objectName():
                    conn[edit.objectName()] = edit.text()
            self._source.connection = conn
        if self._source.source_type == SourceType.WMS:
            conn["mode"] = "image"
            if conn.get("info_layer", "").strip() and not conn.get("identify"):
                conn["identify"] = "wms_json"       # clicking asks the service about that layer
        # Save/clear viewport-tracking flag for WFS
        if self._source.source_type == SourceType.WFS and self._wfs_track_viewport is not None:
            if self._wfs_track_viewport.isChecked():
                conn["viewport_bbox"] = "true"
            else:
                conn.pop("viewport_bbox", None)
        conn.pop("_viewport_bbox_chk", None)
        # Secrets go to the OS keychain so they are not saved in the project file
        from bimap.secrets import move_connection_secrets
        move_connection_secrets(self._source)
        self.accept()

    @property
    def source(self) -> DataSource:
        return self._source
