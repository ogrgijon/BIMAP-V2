# MerekaiBIMAP — User Manual

MerekaiBIMAP is a desktop map designer. You draw **zones**, place **markers** and **annotations** on an OpenStreetMap base, connect them to **data**, and export the result as a **PDF**. This manual explains every part of the application. Use the list on the left to jump to a chapter, and the search box to find a word.

---

## 1. Quick tour

![The main window](img/main_window.png)

| Area | Where | What it is for |
|------|-------|----------------|
| **Menu bar** | Top | All commands: File, Edit, View, Map, Viewers, External Data, Measurement, Help |
| **Toolbar** | Under the menu | Drawing and editing tools, import, PDF, zoom |
| **Layers panel** | Left | Every layer and element of the project; data layers below |
| **Map canvas** | Centre | The interactive map where you draw |
| **Hub** | Right | Four sections: **Markers**, **Inspector**, **Data**, **Live** |
| **Status bar** | Bottom | Location search, base map, coordinates, zoom, active layer, sources, connection |

All panels can be resized. Every panel has a blue **?** button that explains it.

### The first five minutes

1. **File → New Project** (Ctrl+N) and follow the wizard.
2. Search a place with **Ctrl+F** or type in the search box of the status bar.
3. Pick a drawing tool from the toolbar (for example *Draw polygon zone*) and click on the map. Double-click to finish.
4. Select the zone: the **Inspector** shows its style and data.
5. **File → Print / Export PDF…** (Ctrl+P) to produce the document.

Turn on **Help → 🎓 Learning mode** for a step-by-step guide with progress and XP.

### Learning mode

**Help → 🎓 Learning mode** adds a guide to the right-hand hub: nine missions (draw a zone, place a marker, number it, write a note, add a second layer, connect a data source, design a form, create a viewer, compose the map sheet), a level and XP that grow as you complete them, and a short hint for the next step. Progress is computed from your project, so it also advances if you do the steps in another order. Turn it off at any time from the same menu.

![Learning mode — hub](img/hub_learning.png)

---

## 2. Projects

![File menu](img/menu_0.png)

| Command | Shortcut | Description |
|---------|----------|-------------|
| New Project | Ctrl+N | Starts the new-project wizard |
| Open… | Ctrl+O | Opens a `.bimap` file (also `.bimap.zip` backups) |
| Recent Projects | | The last projects you opened |
| Save / Save As… | Ctrl+S / Ctrl+Shift+S | Saves the project as a `.bimap` file |
| Export elements… / Import elements… | | GeoJSON, CSV, Excel and GeoPackage (see chapter 14) |
| Print / Export PDF… | Ctrl+P | Map composer and PDF export (chapter 15) |
| Generate Map Book… | | Splits zones into numbered sheets with an index (chapter 16) |

### New-project wizard

![New project wizard](img/dlg_new_project.png)

1. **Kind of project** — choose the starting point.
2. **Details** — name, where the map opens, and what to install (for example ready-made marker types).
3. **Review** — check what will be created and press **Create**.

### The wizard step by step

![Project details](img/dlg_new_project_p2.png)

![Review](img/dlg_new_project_p3.png)

### Saving and safety

- **Autosave** runs on a timer (see *Preferences*), so a crash loses little.
- Every change is **undoable** (Ctrl+Z / Ctrl+Y), including data-source and form changes.
- To move a project between computers use **Export data backup**: a `.bimap.zip` with the project and its local files.

---

## 3. The map canvas

![Map canvas](img/map_canvas.png)

### Navigating

| Action | How |
|--------|-----|
| Pan | Drag with the **Pan** tool (H), or hold the middle button |
| Zoom | Mouse wheel, **+** / **−**, or the toolbar buttons |
| Search a place | **Map → Search Location…** (Ctrl+F) |
| Go to coordinates | **Map → Place by Coordinates…** (Ctrl+G) |
| Rotate the zone you selected | **Rotate** tool (R), then ↑ / ↓ (1° per press) |

### Base map

The base map selector is in the status bar. Tiles are cached, and you can download a region for offline use (chapter 12).

![View menu](img/menu_2.png)

![Map menu](img/menu_3.png)

### Searching and going to a place

**Map → Search Location…** (Ctrl+F) finds an address or place name (it uses OpenStreetMap's Nominatim service) and centres the map on the result.

![Search location](img/dlg_geocode.png)

**Map → Place by Coordinates…** (Ctrl+G) puts a marker at a latitude/longitude, or creates a zone from a list of vertices, one `lat, lon` per line (at least three).

![Place by coordinates](img/dlg_goto.png)

### Bookmarks

**View → Save Bookmark…** (Ctrl+B) stores the current view. Reopen it from **View → Bookmarks**.

### Coordinate grid

The toolbar grid button shows a coordinate grid for precise placing.

---

## 4. Toolbar and tools

![Toolbar](img/toolbar.png)

![Edit menu](img/menu_1.png)

| Tool | Key | What it does |
|------|-----|--------------|
| Select / move | C | Select elements; drag to move |
| Pan | H | Move the map |
| Identify | — | Click a marker to open its viewer; double-click to open its form; click a feature on an image layer to see its data |
| Rotate | R | Rotate the selected zone |
| Move | G | Click an element to pick it up, click again to drop it |
| Dynamic selector (lasso) | L | Draw a free shape to select many elements |
| Measure distance | M | See chapter 10 |
| Place dimension | D | A persistent two-point dimension |
| Polygon zone | Ctrl+Shift+P | Click corners, double-click to close |
| Line | Ctrl+Shift+L | Click the start and the end |
| Polyline | Ctrl+Shift+Y | Click points, double-click to finish |
| Rectangle zone | Ctrl+Shift+R | Drag or click two corners |
| Circle zone | Ctrl+Shift+C | Click the centre, then set the radius |
| Place marker | Ctrl+Shift+K | Drop a marker |
| Text annotation | Ctrl+Shift+T | Drop a text box |
| Grid | | Toggle the coordinate grid |
| Import | | Import elements from a file |
| Print | | Open the PDF composer |
| ? | | Help for the toolbar |
| + / − | | Zoom |

**Esc** cancels the drawing in progress.

### Editing vertices and many elements

- **Edit Vertices** (V) drags the corners of a zone.
- **Delete Selected** (Del) removes the selection.
- **Fuse Selected Lines** joins several lines into one.
- With the lasso you can move, restyle or delete a whole group.

---

## 5. Zones

Zones are areas: **polygon**, **rectangle**, **circle**, **line** or **polyline**. Select one and open the **Inspector**.

![Selecting a zone](img/main_selected.png)

The **Inspector** has three tabs. **General** holds identification, fill, border and geometry:

![Inspector — General](img/inspector_zone_general.png)

**Label** controls the text drawn on the zone (it can show a metadata value):

![Inspector — Label](img/inspector_zone_label.png)

**Attributes** is the metadata table of chapter 9:

![Inspector — Attributes](img/inspector_zone_attributes.png)

### Style

| Group | Options |
|-------|---------|
| Identification | Name, layer, visible, locked |
| Fill | Colour, opacity, pattern or SVG fill |
| Border | Colour, width, dash style |
| Label | Text (can use data values), font, colour, position |
| Geometry | Rectangle width/height, circle radius, rotation |

Locked zones cannot be selected or moved.

### Style presets

A preset stores fill, border and label together. Pick one from the **Preset** list of the Inspector to apply it in a single click.

---

## 6. Markers and keynotes

Markers are points of interest. Open the **Markers** section of the hub.

![Markers section](img/hub_points.png)

- Drag a **marker type** onto the map, or use the *Place marker* tool.
- **In the map** lists what is on the map; **Library** lists the available marker types; **Zone styles** lists zone presets. Use the search box to filter.
- **New / Edit / Delete** manage your own marker types. *Get preset packs* installs ready-made sets.
- Each marker has an icon, a colour, a size and an **info card** (title, subtitle, fields, image, link, notes).

![Inspector — marker](img/inspector_marker_general.png)

Its **Attributes** tab shows the same metadata table as zones, plus the form and viewer assigned to it:

![Inspector — marker attributes](img/inspector_marker_attributes.png)

### Marker types, symbols and presets

A **marker type** (preset) bundles an icon, a colour, a size, a layer and the attributes that every marker of that type starts with, so a hundred hydrants are created identical. Open the catalogue from the **Markers** section or **View → Show Marker Types** (Ctrl+Shift+I).

![Marker catalogue](img/dlg_type_picker.png)

**New / Edit** opens the marker-type editor:

![New marker type](img/dlg_marker_preset.png)

**Choose symbol…** opens the symbol library, with a search box:

![Choose symbol](img/dlg_symbol_picker.png)

Besides the built-in symbols there is a library of font icons:

![Choose font icon](img/dlg_icon_font.png)

**Zone styles** work the same way for areas: a named set of colour, border and label.

![New style preset](img/dlg_style_preset.png)

**Get preset packs** installs ready-made sets of types and styles in one click:

![Preset packs](img/dlg_preset_pack.png)

### The right-click menu

Right-click a zone or marker on the map:

| Command | What it does |
|---------|--------------|
| ✏ Edit… | Selects it, opens the Inspector and, for a zone, starts vertex editing |
| ↔ Move | Pick it up and drop it somewhere else |
| 🏷 Move Label | Moves a zone's label (zones with a label) |
| 📝 Edit Info… | Fills the form assigned to the element (only if a form applies) |
| 📋 View Metadata… | Read-only window with all its metadata |
| Open Data Viewer | Opens its viewer (only if it has one) |
| 📈 Sensor history… | History chart (markers bound to a sensor) |
| ⬡ Convert to Zone by Color… | Turns a marker into a zone |
| 🗑 Remove… | Deletes it (can be undone) |

### Keynotes

Keynotes give markers consecutive reference numbers. Select a marker and assign the next number, or clear it. A **Keynote Table** annotation prints them in the PDF, sorted by number.

---

## 7. Annotations

Annotations are items laid over the map: **text box**, **callout**, **dimension**, **legend**, **title block**, **scale bar**, **keynote table** and **north arrow**. Place a text box with **T**, then edit the content and style in the Inspector. Annotations can be anchored to a map coordinate so they follow the map.

---

## 8. Layers

![Layers panel](img/layers_panel.png)

The screenshots in this manual come from one real example, **“Gijón — Tourism and air quality”**: eight places of interest (marker layer *Turismo*), three real outlines — San Lorenzo beach, Isabel la Católica park and the Cimavilla quarter (layer *Zonas*) — the city's air-quality stations and accommodation as data, and the aircraft flying over the Cantabrian coast as a live feed. Places and outlines come from OpenStreetMap; the sensor readings shown in the sensor wizard are sample values. Each element belongs to one layer, and the layer's colour and visibility apply to all of them.

The **Layers** panel is a tree of layers and their elements.

| Task | How |
|------|-----|
| Add a layer | **+ Layer** |
| Show / hide | The check box |
| Choose where new elements go | Select the layer: the label *Drawing in layer…* shows the active one |
| Rename, reorder, delete | Right-click |
| Export one layer | Right-click → export |
| Move an element to another layer | Drag it |

**Data layers** (below) hold WMS/image or vector layers loaded from external data; each has an opacity control.

---

## 9. Metadata and data binding

Every element has free **metadata**: key/value pairs. They appear in labels and in the PDF.

- **Static metadata** — type the value.
- **Bound metadata** — a key can read from a **data source**: choose the source, the column, how to match rows (for example by element name) and how to combine them (*first, last, sum, average, count*).
- **Field mapping** — drive a property from a column, for example fill colour from a value.

Data-binding transforms use a safe expression list; arbitrary code is never evaluated.

### Reading metadata

Right-click an element → **View Metadata…** shows its metadata (including values that come from data sources and sensors) in a read-only window:

![Metadata window](img/dlg_metadata_view.png)

---

## 10. Measuring

![Measurement menu](img/menu_6.png)

1. Press **M** (or **Measurement → Start Measuring**).
2. Click points to build a line. The overlay shows the segment, the total length and, if closed, the area.
3. **Ctrl+M** or **Esc** clears it.

**Place Dimension** (D) draws a permanent dimension between two points that is printed in the PDF.

---

## 11. Data

![Data section](img/hub_data.png)

![External Data menu](img/menu_5.png)

The **Data** section lists your sources. **External Data** menu:

| Command | Purpose |
|---------|---------|
| Explore open data… (Ctrl+E) | Ready-made free geodata (cadastre, Eurostat, USGS, …) in one click |
| Refresh All Sources | Reloads every source |
| Add sensors… | Show real sensor values on markers |
| Advanced… | Your own sources, live feeds, OGC catalogues, source packs |

![Explore open data](img/dlg_explore.png)

### Your own data source

![Data source dialog](img/dlg_data_source.png)

| Type | Notes |
|------|-------|
| CSV / Excel | File path, sheet |
| SQL | PostgreSQL, MySQL, SQLite — **SELECT only**; the connection string is stored in the system keychain |
| REST API (JSON) | URL, data path, optional bearer token. Fill **Latitude field** and **Longitude field** (or **Location text field** for a value such as `Lon: -5.6, Lat: 43.5`) to draw each record as a point |
| GeoJSON | Local file or HTTPS URL; polygons become zones, points become markers |
| GeoPackage, WFS, WMS, CSW | Available through **Advanced…** and the OGC browser |

**Refresh modes:** manual, on open, or every N seconds. A status indicator shows OK or the error.

### Data Studio

Select a source and press **🔬 Inspect** (or double-click it; also *Inspect…* in the data-layer menu of the Layers panel). Data Studio has two tabs:

- **Data** — every loaded row with search and sorting. Click any cell: the right-hand panel summarises that column (type, how complete it is, range or most frequent values, distribution) and shows all fields of the row. **🏷 Label** and **🎨 Colour** use the column on the map in one click.
- **Appearance** — three simple choices: the **label** (a column), what shows **on hover** (tick the columns) and **colour by** (a column; numbers get a colour ramp, text gets one colour per value). A live preview shows the result.
- **▸ Advanced options** (collapsed by default) — custom label and hover text (use `\n` for a new line), marker shape/size/colour, number of colour bands and thresholds, and **filters**: draw only the rows that meet all your conditions (e.g. `temp ≥ 20`).

The top bar of Data Studio has **⟳ Refresh** (the table updates when the new data arrives, keeping your unsaved style edits), **✏ Edit connection** and **🎯 Fly to**, so you never have to leave it.

The Data header also shows the number of sources and rows, a button to refresh them all, and a filter box. Disabled buttons appear greyed out with a dashed border.

### Source packs

A **source pack** (`.bsp`) is a file with ready-configured sources that you can share. **Advanced… → Import source pack** opens it, lets you filter by category or text, tick the sources you want, edit the parameters you are allowed to change and add them all at once. **Export source pack** builds one from the sources of your project.

![Import source pack](img/dlg_source_pack.png)

### Open data of Gijón (ready-made demo)

**Explore open data…** includes a **Gijón** group with two ready-made sources from the city's open-data portal (free, no key): **Air quality stations** (8 stations with coordinates) and **Accommodation** (35 hotels, apartments and rural houses with address and contact). Pick one, press add, and it appears in the **Data** section as a REST source. Each record that has coordinates is also **drawn on the map as a point** (6 of the 8 stations, all 35 accommodations); click a point with the Identify tool to read its data. You can refresh the source and bind its columns to your elements. It is a good way to try the data workflow without preparing any file.

### Sensors

![Add sensors wizard](img/dlg_sensors.png)

The screenshots use a small local SQLite table of readings (`latest_readings`: sensor id, temperature, humidity, timestamp) whose sensor ids match the marker names. The wizard pages are: data source, columns, markers and history.

![Sensors — columns](img/dlg_sensors_p2.png)

![Sensors — markers](img/dlg_sensors_p3.png)

![Sensors — history](img/dlg_sensors_p4.png)


**External Data → Add sensors…** is a four-step wizard: data source, columns, markers, history. Afterwards, right-click a marker for **View Metadata…** (current value) or **Sensor history…** (chart). BIMAP reads from SQL or REST; it does not talk directly to MQTT/LoRa devices. See `docs/SENSORS.md` for details.

---

## 12. Live feeds

![Live section](img/hub_live.png)

Live feeds draw moving positions (vehicles, aircraft, bikes) refreshed on a timer.

![Live feed dialog](img/dlg_live_layer.png)

The **Feed** tab defines where the data comes from; the **Style** tab defines how the points look:

![Live feed — Style](img/dlg_live_layer_tab2.png)

| Setting | Meaning |
|---------|---------|
| URL | Endpoint returning JSON |
| Lat / Lon / Label / Speed / Heading fields | Which JSON fields to use |
| Icon and colour | How points are drawn |
| Poll interval | Seconds between updates |
| Trail length | Past positions drawn as a trail |

Presets are included (ISS, flights, city bikes). Status colours: **green** live, **orange** polling, **red** error, **grey** paused.

---

## 13. Forms and viewers

![Viewers menu](img/menu_4.png)

**a form asks → the element stores the answers → a viewer shows them.**

- **Forms…** designs questions: short text, number, choice list, yes/no, date, long text. Assign the form to zones, markers or both; then *Fill form…* from the Inspector.
- **Viewer Manager…** builds cards and charts (card, table, bars, gauge, lines, donut, radar) to show an element's data. Viewers are drawn natively: no HTML or JavaScript is involved.

![Forms](img/dlg_forms.png)

![Viewer manager](img/dlg_viewers.png)

### Filling a form

Select a zone or marker, pick the form in the Inspector and press **Fill form…**. Required fields are marked with *; the answers are stored as the element's metadata.

![Fill a form](img/dlg_form_fill.png)

### Editing a viewer

Select an element and press **Edit viewer…** in the Inspector. Pick the look, an optional title, which values to show (empty means every numeric value) and, for the gauge, its range. The preview updates as you change them.

![Viewer editor](img/dlg_ext_editor.png)

> **Note:** projects made with older versions may hold custom HTML/JavaScript viewers. They are never run; the viewer shows a notice and you can pick a look to replace them.

---

## 14. Import and export

![Import and export](img/menu_0.png)

| Format | Import | Export |
|--------|--------|--------|
| GeoJSON | ✓ | ✓ |
| CSV | ✓ | ✓ |
| Excel | ✓ | ✓ |
| GeoPackage | | ✓ |
| Backup `.bimap.zip` | ✓ | ✓ |
| Source pack `.bsp` | ✓ | ✓ |

Use **Export elements…** / **Import elements…** and choose the format.

---

## 15. Offline maps and delimitation

![Offline map](img/dlg_offline.png)

**Map → Offline Map…** downloads tiles for the current area and a zoom range into the local cache. Without internet the app uses them automatically.

![Delimitation](img/dlg_delimitation.png)

**Map → Set Delimitation…** fetches an administrative boundary (country, region, city) from OpenStreetMap and draws it. **Clear Delimitation** removes it.

---

## 16. PDF, composer and map book

![Export PDF](img/dlg_export_pdf.png)

**File → Print / Export PDF…** (Ctrl+P) opens the map composer.

![Map composer](img/dlg_composer.png)

The composer has four tabs.

**Page & Zoom** — size, orientation, DPI, margins and the map scale:

![Composer — Page and Zoom](img/dlg_composer_tab1.png)

**Legend** — which layers and entries appear:

![Composer — Legend](img/dlg_composer_tab2.png)

**Title Block** — the architectural-style block with project, author, revision, scale and sheet:

![Composer — Title Block](img/dlg_composer_tab3.png)

**Info Box** — free text above or below the map:

![Composer — Info Box](img/dlg_composer_tab4.png)

| Section | Options |
|---------|---------|
| Page | Size (A4, A3, Letter, Legal), orientation, DPI, margins |
| Legend | Which layers appear, custom labels |
| Title block | Project, drawn by, checked by, revision, scale, sheet, date |
| Info box | Free text above or below the map |

**Generate Map Book…** turns selected zones into a numbered series of sheets with a master index.

![Map book wizard](img/dlg_map_book.png)

The wizard has four steps: **1 Choose the area**, **2 Paper size and scale**, **3 Legend and north arrow**, **4 Review and generate**.

![Map book — step 1](img/dlg_map_book_p2.png)

![Map book — step 2](img/dlg_map_book_p3.png)

![Map book — step 3](img/dlg_map_book_p4.png)

![Map book — step 4](img/dlg_map_book_p5.png)

---

## 17. Preferences

![Preferences](img/dlg_preferences.png)

**Edit → Preferences…** (Ctrl+,): autosave interval, undo limit, default base map, scale bar units, grid, network timeout, live-feed limits and language. **Help → Language** switches English/Spanish; the change applies after a restart.

---

## 18. Keyboard shortcuts

| Shortcut | Action |
|----------|--------|
| Ctrl+N / O / S / Shift+S | New / Open / Save / Save As |
| Ctrl+P | Print / Export PDF |
| Ctrl+Z / Ctrl+Y | Undo / Redo |
| Del | Delete selected |
| C / H / R / G / L | Select / Pan / Rotate / Move / Lasso |
| V | Edit vertices |
| Ctrl+Shift+P / R / C / K / T | Polygon / Rectangle / Circle / Marker / Text |
| Ctrl+Shift+L / Y | Line / Polyline |
| M / D / Ctrl+M | Measure / Dimension / Clear |
| Ctrl+F / Ctrl+G | Search place / Go to coordinates |
| Ctrl+B | Save bookmark |
| Ctrl+E | Explore open data |
| Ctrl+Shift+I / N / D | Show marker types / markers / data sources |
| + / − | Zoom |
| Esc | Cancel |
| F1 | This manual |

The one-letter shortcuts (C, H, R, G, V, L, M, D) work with the map focused. The tooltips of some drawing tools show single letters, but the shortcuts that work are the `Ctrl+Shift+…` ones in the table.

---

## 19. Troubleshooting and tips

| Problem | What to try |
|---------|-------------|
| The map is grey | No connection: check the status bar. Use cached or offline tiles |
| A source shows an error | Open it from the Data section and check the URL, path or query |
| A viewer does not open | Check that the element has a viewer and data |
| Language did not change | Restart the application |

### Typical workflow

1. New project → find the area.
2. Draw zones and place markers.
3. Add data (CSV, SQL, REST or *Explore open data*).
4. Bind metadata, use values in labels and colours.
5. Compose the page and export the PDF.

Project files are plain JSON. Do not store passwords or tokens in projects you share. Help → **About** shows the version.

![Help menu](img/menu_7.png)
