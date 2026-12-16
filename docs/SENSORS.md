# Connecting markers to real sensors

[← Back to README](../readme.md) · [Full manual](../MANUAL.md#12a-sensors) · [Versión en español](SENSORS.es.md)

Show the **current reading** of a real sensor on a map marker, and open its **history** chart. Everything is set up with one guided wizard: **External Data → Add sensors…**

```
Sensor ──► collector ──► database / REST API ──► BIMAP (wizard) ──► marker value + history chart
(MQTT, LoRa,  (Node-RED,    (PostgreSQL, Timescale,    refreshes every N s
 Modbus…)      Telegraf…)    MySQL, SQLite, JSON API)
```

> BIMAP does **not** talk to the sensors directly. It reads what your collector or IoT platform has already stored. This is deliberate: BIMAP is a desktop app that is not open all day, but a collector can record around the clock, so the history has no gaps.

## 1. What you need

| You need | Why |
|----------|-----|
| Readings stored in a **SQL database** or served by a **REST API (JSON)** | That is what BIMAP connects to |
| One **sensor id** on every row (e.g. `sensor_id`) | Matches each row to a marker |
| A **value** column, and ideally a **timestamp** column | The reading and its time |
| Markers already placed on the map | The wizard binds markers; it does not create them |

If your devices speak **MQTT**, LoRa/TTN or Modbus, put a collector in between. Two common options:

- **Node-RED**: MQTT-in node → function node → PostgreSQL/SQLite node.
- **Telegraf**: `mqtt_consumer` input → PostgreSQL/TimescaleDB/InfluxDB output.

A table like this is enough:

```sql
CREATE TABLE readings (sensor_id TEXT, ts TIMESTAMPTZ, value DOUBLE PRECISION);
-- latest reading per sensor, handy for step 1 of the wizard:
CREATE VIEW latest_readings AS
  SELECT DISTINCT ON (sensor_id) sensor_id, ts, value
  FROM readings ORDER BY sensor_id, ts DESC;
```

## 2. Try it in five minutes (no real sensor)

Create a demo database with the Python from the project's `.venv`:

```python
import sqlite3, time, random
con = sqlite3.connect("C:/temp/iot_demo.db")
con.execute("CREATE TABLE IF NOT EXISTS readings (sensor_id TEXT, ts REAL, value REAL)")
now = time.time()
for s in ("S-1", "S-2"):
    for i in range(200):
        con.execute("INSERT INTO readings VALUES (?,?,?)",
                    (s, now - (200 - i) * 600, 20 + random.random() * 5))
con.commit()
```

Place two markers named `S-1` and `S-2`, then run the wizard with:

| Step | Setting | Value |
|------|---------|-------|
| 1 | Type | SQL |
| 1 | Connection | `sqlite:///C:/temp/iot_demo.db` |
| 1 | Query | `SELECT sensor_id, value, ts FROM (SELECT sensor_id, value, ts, MAX(ts) FROM readings GROUP BY sensor_id)` |
| 2 | Columns | `sensor_id` / `value` / `ts` (detected automatically), label *Temperature*, unit *°C* |
| 3 | Markers | `S-1` and `S-2` are ticked automatically |
| 4 | History | *Read it from the source*; query `SELECT ts, value FROM readings WHERE sensor_id = :sensor ORDER BY ts`; time `ts`, value `value` |

## 3. The wizard, step by step

Press the **?** button of the wizard at any step for the help of that step.

**Step 1 — Data source.** Choose SQL or REST, fill in the connection and press **Test connection**. *Next* unlocks only when the source returns rows.

| | SQL | REST |
|---|---|---|
| Connection | SQLAlchemy URL, e.g. `postgresql+psycopg2://user:pass@host:5432/iot` | URL returning JSON |
| Query / path | A `SELECT` returning **one row per sensor** with its latest reading | Path of the list inside the JSON, e.g. `data.items` (empty if the JSON is already a list) |
| Auth | In the URL | Optional Bearer token |

A database driver may be needed: `pip install psycopg2-binary` (PostgreSQL) or `pymysql` (MySQL).

**Step 2 — Columns.** Pick the sensor-id, value and (optional) timestamp columns; set the label and unit shown on the marker; choose what to show: *latest value*, *sum* (counters), *average* or *number of readings*.

**Step 3 — Markers.** Tick the markers that are sensors and choose each one's sensor id. A marker whose **name equals a sensor id** is matched automatically; markers you had selected are pre-ticked.

**Step 4 — History.** Choose where the history comes from:

| Option | How it works | Gaps while BIMAP is closed? |
|--------|--------------|-----------------------------|
| **Read it from the source** (recommended) | Runs a parameterised query / URL when you open the chart | No (the collector keeps recording) |
| **Record it here** | Appends each refresh to `~/.bimap/sensor_history.sqlite` (max. 5 000 points per sensor) | **Yes** |
| **Only the latest value** | Nothing is kept | — |

History query rules:

- SQL: a `SELECT` that uses the bound parameter `:sensor`. Optionally `:since` (start of the chosen range).
- REST: a URL containing `{sensor}`, e.g. `https://api.example.com/v1/sensors/{sensor}/history`.
- Give the names of the **time** and **value** columns it returns.

The whole setup (the data source and every marker binding) is **one undo step** (`Ctrl+Z`).

## 4. Using the result

- **Current value:** right-click the marker → **View Metadata…**. A key such as `Temperature (°C)` holds the latest value, plus `Temperature (°C) (time)` when a timestamp column was chosen. It refreshes every *Refresh every* seconds while BIMAP is open.
- **History:** right-click the marker → **📈 Sensor history…**. Pick the range (1 h, 24 h, 7 d, 30 d, all); the window shows last / min / max / average.
- **Elsewhere:** the values are ordinary marker metadata, so info cards, viewers (see [EXTENSIONS.md](EXTENSIONS.md)) and the PDF can use them.
- **More than one measure per marker** (temperature *and* humidity): run the wizard again with another query/label for the same markers.
- **Change or remove:** the sensor source appears in the **Data Sources** panel like any other (edit, refresh now, remove). Bindings are listed under the marker's metadata.

## 5. Security notes

- Only `SELECT` queries are accepted. History parameters are **bound**, never pasted into the SQL.
- The SQL connection string (with password) is stored in the **system keychain**, not in the `.bimap` file.
- A **REST Bearer token is stored in the project file** (same as any REST source). Use a read-only token and do not share projects containing production tokens.
- Use a database account with **read-only** rights on the readings tables.

## 6. Limits

- Every source row needs a **sensor id**. APIs that return a bare value with no id (one endpoint per sensor) are not covered yet.
- No native **MQTT** subscription: use a collector (section 1).
- Values update while BIMAP is open; there are no alerts or threshold colouring yet.
- The wizard binds existing markers; it does not create markers from the sensors it finds.
- Local history only grows while BIMAP is open.

## 7. Troubleshooting

| Message / symptom | Cause and fix |
|-------------------|---------------|
| `DB connection failed: …` | Wrong URL, host unreachable, or driver not installed (`pip install psycopg2-binary`) |
| `✗ The source answered but returned no rows` | The query returns nothing, or the REST list path is wrong |
| `Only SELECT queries are allowed.` | The query must start with `SELECT` |
| The marker shows an empty value | No row has that sensor id; compare the id typed in step 3 with the data (case-sensitive) |
| Chart says *No data in this range* | Widen the range, or the history query returned no rows for that id |
| *Only one reading so far* | Local history needs at least two refreshes |
| *This sensor was added without history* | Run the wizard again and choose a history option in step 4 |
| `The history query must be a SELECT that uses :sensor.` | Add `WHERE sensor_id = :sensor` |
