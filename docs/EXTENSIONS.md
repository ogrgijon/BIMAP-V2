# MerekaiBIMAP Viewers Manual

A **viewer** shows the data of a zone or keypoint as a card, a table or a chart. Viewers are
drawn natively by the application (`QPainter`): there is no HTML, JavaScript or embedded browser,
so opening a project can never run code.

---

## 1. Looks

| Look | Shows |
|------|-------|
| Card | The name and the element's data (the info-card fields of a keypoint, or its metadata) |
| Table | Every value, row by row |
| Bars | Numeric values side by side |
| Gauge | The first numeric value on a dial (range configurable, 0–100 by default) |
| Lines | Numeric values as a trend line |
| Donut | The share of each numeric value |
| Radar | Three or more numeric values at once |

Charts use the element's numeric attributes: the values of its metadata (decimal commas are
accepted) plus fields such as `width_m`, `radius_m` or `rotation_deg`. Non-numeric values are
ignored by charts and shown by cards and tables.

## 2. Options

| Option | Effect |
|--------|--------|
| Title | Heading of the viewer. Empty uses the element's name |
| Values | Comma-separated names of the values to show. Empty shows all of them |
| Gauge range | Minimum and maximum of the dial |

## 3. Creating and using a viewer

1. Open **Extensions → Viewers** and press **➕ New Viewer**.
2. Pick a look, set the options and press **Preview** (optionally with sample data from a form).
3. Select an element on the map and press **Use on “element”**, then **Save**.

You can also choose a ready-made look directly in the Inspector under **Form and viewer**, and
adjust that element's copy with **Edit viewer…**. **Open Data Viewer** shows the element's current
data; use **Reload** after changing it.

Each element keeps its own copy of the viewer, filled with its own data.

## 4. File format

A viewer is a small JSON document stored as text in the element's `extension_html` field (the
name is kept so older files keep loading) and in the project's `extension_library`:

```json
{"panel":"bimap-panel","version":1,"look":"gauge","title":"","keys":["temp"],
 "min_value":0.0,"max_value":50.0}
```

## 5. Projects from older versions

Earlier versions stored viewers as HTML/JavaScript. The built-in ones are recognised and
shown with the equivalent native look. Custom HTML/JavaScript is **never executed**: the file keeps
it untouched, the viewer shows a notice, and picking a look replaces it.
