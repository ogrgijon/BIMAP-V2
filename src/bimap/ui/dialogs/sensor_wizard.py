"""Guided wizard: connect markers to real sensors (SQL / REST) with optional history."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from bimap.engine.sensors import AGGREGATES, SensorSpec, probe_source
from bimap.i18n import t
from bimap.models.keypoint import Keypoint
from bimap.ui._utils import show_help_dialog

HELP_KEYS = tuple(f"Sensor wizard step {n} help" for n in (1, 2, 3, 4))
_NONE = "—"
_AGG_LABELS = {
    "last": "Latest value", "first": "First value", "avg": "Average",
    "sum": "Sum (counter)", "count": "Number of readings",
}


class _ProbeThread(QThread):
    """Runs the test query off the UI thread."""
    done = pyqtSignal(list, list, str)       # columns, rows, error

    def __init__(self, spec: SensorSpec) -> None:
        super().__init__()
        self._spec = spec

    def run(self) -> None:
        try:
            cols, rows = probe_source(self._spec)
            self.done.emit(cols, rows, "")
        except Exception as exc:  # noqa: BLE001 - shown to the user, never raised
            self.done.emit([], [], str(exc))


def _guess(columns: list[str], hints: tuple[str, ...]) -> str:
    for h in hints:
        for c in columns:
            if h in c.lower():
                return c
    return ""


# ── Page 1: where do the readings come from? ──────────────────────────────────

class _SourcePage(QWizardPage):
    def __init__(self, wiz: "SensorWizard") -> None:
        super().__init__()
        self._wiz = wiz
        self._ok = False
        self._thread: _ProbeThread | None = None
        self.setTitle(t("1. Data source"))
        self.setSubTitle(t("Where do the sensor readings live? A database or a web API (REST/JSON). "
                           "For MQTT, LoRa or Modbus, store them with Node-RED / Telegraf and read them here."))
        form = QFormLayout(self)

        self.name = QLineEdit(t("Sensors"))
        form.addRow(t("Name"), self.name)

        self.kind = QComboBox()
        self.kind.addItem(t("SQL database (Postgres, TimescaleDB, MySQL, SQL Server, SQLite…)"), "sql")
        self.kind.addItem(t("REST API (JSON)"), "rest")
        form.addRow(t("Type"), self.kind)

        self.stack = QStackedWidget()
        form.addRow(self.stack)

        sql = QWidget()
        sf = QFormLayout(sql)
        sf.setContentsMargins(0, 0, 0, 0)
        self.conn = QLineEdit()
        self.conn.setPlaceholderText("postgresql+psycopg2://user:password@host:5432/iot")
        self.conn.setEchoMode(QLineEdit.EchoMode.Password)
        sf.addRow(t("Connection"), self.conn)
        self.query = QPlainTextEdit()
        self.query.setPlaceholderText(
            "SELECT sensor_id, value, ts FROM latest_readings")
        self.query.setFixedHeight(80)
        sf.addRow(t("Query (latest readings)"), self.query)
        self.stack.addWidget(sql)

        rest = QWidget()
        rf = QFormLayout(rest)
        rf.setContentsMargins(0, 0, 0, 0)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://api.example.com/v1/sensors/latest")
        rf.addRow(t("URL"), self.url)
        self.data_path = QLineEdit()
        self.data_path.setPlaceholderText(t("e.g. data.items (empty if the JSON is already a list)"))
        rf.addRow(t("List path in the JSON"), self.data_path)
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setPlaceholderText(t("Bearer token (optional)"))
        rf.addRow(t("Token"), self.token)
        self.stack.addWidget(rest)

        self.interval = QSpinBox()
        self.interval.setRange(5, 86400)
        self.interval.setValue(60)
        self.interval.setSuffix(" s")
        form.addRow(t("Refresh every"), self.interval)

        row = QHBoxLayout()
        self.test_btn = QPushButton(t("Test connection"))
        self.status = QLabel("")
        self.status.setWordWrap(True)
        row.addWidget(self.test_btn)
        row.addWidget(self.status, 1)
        form.addRow(row)

        self.kind.currentIndexChanged.connect(self._kind_changed)
        self.test_btn.clicked.connect(self._test)
        for w in (self.conn, self.url, self.data_path, self.token):
            w.textChanged.connect(self._invalidate)
        self.query.textChanged.connect(self._invalidate)

    def _kind_changed(self) -> None:
        self.stack.setCurrentIndex(self.kind.currentIndex())
        self._invalidate()

    def _invalidate(self) -> None:
        if self._ok:
            self._ok = False
            self.status.setText("")
            self.completeChanged.emit()

    def spec_part(self, spec: SensorSpec) -> None:
        spec.kind = self.kind.currentData()
        spec.name = self.name.text().strip() or t("Sensors")
        spec.connection_string = self.conn.text().strip()
        spec.query = self.query.toPlainText().strip()
        spec.url = self.url.text().strip()
        spec.data_path = self.data_path.text().strip()
        spec.auth_token = self.token.text().strip()
        spec.refresh_interval_sec = self.interval.value()

    def _test(self) -> None:
        spec = SensorSpec()
        self.spec_part(spec)
        self.test_btn.setEnabled(False)
        self.status.setText(t("Connecting…"))
        self._thread = _ProbeThread(spec)
        self._thread.done.connect(self._tested)
        self._thread.start()

    def _tested(self, cols: list, rows: list, error: str) -> None:
        self.test_btn.setEnabled(True)
        if error:
            self._ok = False
            self.status.setText("✗ " + error)
        elif not rows:
            self._ok = False
            self.status.setText(t("✗ The source answered but returned no rows."))
        else:
            self._ok = True
            self._wiz.columns, self._wiz.rows = list(cols), list(rows)
            self.status.setText(t("✓ {n} rows, {c} columns.").format(n=len(rows), c=len(cols)))
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self._ok

    def cleanupPage(self) -> None:  # keep the user's input when going back
        pass


# ── Page 2: which columns? ────────────────────────────────────────────────────

class _ColumnsPage(QWizardPage):
    def __init__(self, wiz: "SensorWizard") -> None:
        super().__init__()
        self._wiz = wiz
        self.setTitle(t("2. Columns"))
        self.setSubTitle(t("Tell BIMAP which column identifies the sensor, which holds the reading "
                           "and (optionally) the timestamp."))
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.id_col = QComboBox()
        self.val_col = QComboBox()
        self.ts_col = QComboBox()
        self.label = QLineEdit(t("Value"))
        self.label.setPlaceholderText(t("e.g. Temperature"))
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("°C, m³, kWh…")
        self.agg = QComboBox()
        for a in AGGREGATES:
            self.agg.addItem(t(_AGG_LABELS[a]), a)
        form.addRow(t("Sensor-id column"), self.id_col)
        form.addRow(t("Value column"), self.val_col)
        form.addRow(t("Timestamp column"), self.ts_col)
        form.addRow(t("Label on the marker"), self.label)
        form.addRow(t("Unit"), self.unit)
        form.addRow(t("What to show"), self.agg)
        lay.addLayout(form)
        self.preview = QTableWidget()
        self.preview.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.preview, 1)
        for c in (self.id_col, self.val_col):
            c.currentIndexChanged.connect(self.completeChanged)

    def initializePage(self) -> None:
        cols, rows = self._wiz.columns, self._wiz.rows
        for combo in (self.id_col, self.val_col, self.ts_col):
            combo.clear()
        self.id_col.addItems(cols)
        self.val_col.addItems(cols)
        self.ts_col.addItem(_NONE)
        self.ts_col.addItems(cols)
        gid = _guess(cols, ("sensor", "device", "dev", "id", "name", "tag"))
        gval = _guess(cols, ("value", "valor", "reading", "temp", "count", "level"))
        gts = _guess(cols, ("time", "ts", "date", "fecha", "stamp"))
        if gid:
            self.id_col.setCurrentText(gid)
        if gval and gval != gid:
            self.val_col.setCurrentText(gval)
        elif len(cols) > 1:
            self.val_col.setCurrentIndex(1 if cols[0] == self.id_col.currentText() else 0)
        if gts:
            self.ts_col.setCurrentText(gts)
        self.preview.setColumnCount(len(cols))
        self.preview.setHorizontalHeaderLabels(cols)
        self.preview.setRowCount(min(8, len(rows)))
        for r, row in enumerate(rows[:8]):
            for c, name in enumerate(cols):
                self.preview.setItem(r, c, QTableWidgetItem(str(row.get(name, ""))))
        self.preview.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def isComplete(self) -> bool:
        return bool(self.id_col.currentText() and self.val_col.currentText()
                    and self.id_col.currentText() != self.val_col.currentText())

    def spec_part(self, spec: SensorSpec) -> None:
        spec.id_col = self.id_col.currentText()
        spec.value_col = self.val_col.currentText()
        ts = self.ts_col.currentText()
        spec.ts_col = "" if ts == _NONE else ts
        spec.label = self.label.text().strip() or t("Value")
        spec.unit = self.unit.text().strip()
        spec.aggregate = self.agg.currentData()


# ── Page 3: which markers? ────────────────────────────────────────────────────

class _MarkersPage(QWizardPage):
    def __init__(self, wiz: "SensorWizard") -> None:
        super().__init__()
        self._wiz = wiz
        self.setTitle(t("3. Markers"))
        self.setSubTitle(t("Pick the markers that represent a sensor and choose which sensor each one is. "
                           "Markers whose name equals a sensor id are matched automatically."))
        lay = QVBoxLayout(self)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([t("Use"), t("Marker"), t("Sensor id")])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        lay.addWidget(self.table, 1)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        lay.addWidget(self.hint)

    def initializePage(self) -> None:
        w = self._wiz
        id_col = w.page_columns.id_col.currentText()
        ids = list(dict.fromkeys(str(r.get(id_col, "")) for r in w.rows if r.get(id_col) not in (None, "")))
        self._ids = ids
        keypoints = w.keypoints
        self.table.setRowCount(len(keypoints))
        for row, kp in enumerate(keypoints):
            chk = QCheckBox()
            matched = kp.name in ids
            chk.setChecked(matched or str(kp.id) in w.preselected)
            host = QWidget()
            hl = QHBoxLayout(host)
            hl.setContentsMargins(8, 0, 0, 0)
            hl.addWidget(chk)
            self.table.setCellWidget(row, 0, host)
            item = QTableWidgetItem(kp.name or t("(unnamed)"))
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setData(Qt.ItemDataRole.UserRole, str(kp.id))
            self.table.setItem(row, 1, item)
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(ids)
            combo.setCurrentText(kp.name if matched else "")
            self.table.setCellWidget(row, 2, combo)
        self.hint.setText(
            t("{n} sensors found in the source.").format(n=len(ids)) if keypoints
            else t("This project has no markers yet. Finish anyway and bind them later, "
                   "or cancel, place the markers, and run the wizard again."))

    def assignments(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for row in range(self.table.rowCount()):
            chk = self.table.cellWidget(row, 0).findChild(QCheckBox)
            combo = self.table.cellWidget(row, 2)
            kid = self.table.item(row, 1).data(Qt.ItemDataRole.UserRole)
            sensor = combo.currentText().strip()
            if chk.isChecked() and sensor:
                out[kid] = sensor
        return out


# ── Page 4: history ───────────────────────────────────────────────────────────

class _HistoryPage(QWizardPage):
    def __init__(self, wiz: "SensorWizard") -> None:
        super().__init__()
        self._wiz = wiz
        self.setTitle(t("4. History"))
        self.setSubTitle(t("The app is not always open, so choose where the history comes from."))
        lay = QVBoxLayout(self)
        self.r_none = QRadioButton(t("Only the latest value"))
        self.r_query = QRadioButton(t("Read the history from the source (recommended: no gaps while BIMAP is closed)"))
        self.r_local = QRadioButton(t("Record it here while BIMAP is open (gaps when closed)"))
        self.r_query.setChecked(True)
        grp = QButtonGroup(self)
        for r in (self.r_query, self.r_local, self.r_none):
            grp.addButton(r)
            lay.addWidget(r)

        self.box = QWidget()
        form = QFormLayout(self.box)
        self.h_query = QPlainTextEdit()
        self.h_query.setFixedHeight(80)
        self.h_query.setPlaceholderText(
            "SELECT ts, value FROM readings WHERE sensor_id = :sensor ORDER BY ts DESC LIMIT 2000")
        self.h_url = QLineEdit()
        self.h_url.setPlaceholderText("https://api.example.com/v1/sensors/{sensor}/history")
        self.h_path = QLineEdit()
        self.h_path.setPlaceholderText(t("List path in the JSON (optional)"))
        self.h_ts = QLineEdit()
        self.h_ts.setPlaceholderText("ts")
        self.h_val = QLineEdit()
        self.h_val.setPlaceholderText("value")
        self.lbl_query = QLabel("SQL (:sensor)")
        self.lbl_url = QLabel("URL ({sensor})")
        form.addRow(self.lbl_query, self.h_query)
        form.addRow(self.lbl_url, self.h_url)
        form.addRow(t("List path"), self.h_path)
        form.addRow(t("Time column"), self.h_ts)
        form.addRow(t("Value column"), self.h_val)
        lay.addWidget(self.box)
        lay.addStretch(1)
        for r in (self.r_none, self.r_query, self.r_local):
            r.toggled.connect(self._toggle)

    def initializePage(self) -> None:
        sql = self._wiz.page_source.kind.currentData() == "sql"
        for w in (self.lbl_query, self.h_query):
            w.setVisible(sql)
        for w in (self.lbl_url, self.h_url, self.h_path):
            w.setVisible(not sql)
        w = self._wiz.page_columns
        if not self.h_val.text():
            self.h_val.setText(w.val_col.currentText())
        if not self.h_ts.text() and w.ts_col.currentText() != _NONE:
            self.h_ts.setText(w.ts_col.currentText())
        self._toggle()

    def _toggle(self) -> None:
        self.box.setVisible(self.r_query.isChecked())

    def spec_part(self, spec: SensorSpec) -> None:
        spec.history_mode = ("query" if self.r_query.isChecked()
                             else "local" if self.r_local.isChecked() else "none")
        spec.history_query = self.h_query.toPlainText().strip()
        spec.history_url = self.h_url.text().strip()
        spec.history_data_path = self.h_path.text().strip()
        spec.history_ts_col = self.h_ts.text().strip()
        spec.history_value_col = self.h_val.text().strip()

    def validatePage(self) -> bool:
        spec = SensorSpec()
        self._wiz.fill(spec)
        err = spec.validate()
        if err:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, t("Sensors"), t(err))
            return False
        return True


# ── Wizard ────────────────────────────────────────────────────────────────────

class SensorWizard(QWizard):
    def __init__(self, keypoints: list[Keypoint], preselected: set[str] | None = None,
                 parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Add sensors"))
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.resize(760, 620)
        self.keypoints = list(keypoints)
        self.preselected = preselected or set()
        self.columns: list[str] = []
        self.rows: list[dict] = []
        self.page_source = _SourcePage(self)
        self.page_columns = _ColumnsPage(self)
        self.page_markers = _MarkersPage(self)
        self.page_history = _HistoryPage(self)
        for p in (self.page_source, self.page_columns, self.page_markers, self.page_history):
            self.addPage(p)
        self.setButtonText(QWizard.WizardButton.FinishButton, t("Connect sensors"))
        self.setOption(QWizard.WizardOption.HaveHelpButton, True)
        self.setButtonText(QWizard.WizardButton.HelpButton, t("Help"))
        self.helpRequested.connect(self._show_help)

    def _show_help(self) -> None:
        """Help for the step being shown (ids 0-3 → "Sensor wizard step N help")."""
        step = max(0, min(self.currentId(), 3)) + 1
        show_help_dialog(self, t("Application Help"), t(HELP_KEYS[step - 1]))

    def fill(self, spec: SensorSpec) -> SensorSpec:
        self.page_source.spec_part(spec)
        self.page_columns.spec_part(spec)
        self.page_history.spec_part(spec)
        return spec

    def spec(self) -> SensorSpec:
        return self.fill(SensorSpec())

    def assignments(self) -> dict[str, str]:
        return self.page_markers.assignments()
