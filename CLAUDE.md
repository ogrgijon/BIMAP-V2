# BIMAP (MerekaiBIMAP) — v2.2.0

Desktop map designer: PyQt6 + Pydantic. Draw zones/keypoints/annotations on OSM tiles, bind data, export PDF. EN/ES UI.
Python 3.11+, Windows primary. Venv: `.venv` (use `.venv\Scripts\python`).

## Commands
- Run: `$env:PYTHONPATH="src"; .venv\Scripts\python -m bimap.app`
- Test all: `.venv\Scripts\python -m pytest -q` (offscreen Qt, set in tests/conftest.py)
- One test: `.venv\Scripts\python -m pytest tests/test_commands.py -q -k name`
- Missing i18n keys: `.venv\Scripts\python dev/find_missing_translations.py`
- Version bump (pyproject + config.py): `python dev/bump_version.py patch|minor|major`
- Build release: `installer/build_installer.ps1 -Version X.Y.Z` (PyInstaller; specs in installer/)

## Layout (src/bimap/)
- `models/` Pydantic domain; root `project.py` (Project holds zones, keypoints, annotations, layers, data_sources, data_layers, pdf_layout, form_designs, live_layers, extension_library...)
- `engine/` logic: `commands.py` (all QUndoCommand), `project_io.py` (.bimap JSON), `pdf_renderer.py` (QPdfWriter), `geocoding.py`, `live_feed_fetcher.py`, `tile_math.py`, `delimitation.py`
- `data/` connectors (csv, sql, api, geojson, geopackage, wfs, wms, csw), `refresh.py`, `source_pack.py` (.bsp packs in `packs/`)
- `ui/main_window.py` (3.2k lines — grep, never read whole), `toolbar.py`, `widgets.py`
- `ui/map_canvas/` tile_widget (tiles), overlay_renderer (painting), interaction (mouse/draw state machine), tile_cache/fetcher
- `ui/panels/` layers, properties, keynotes, data, live_layers; `ui/dialogs/` one file per dialog
- `config.py` constants/tile providers/APP_VERSION; `i18n.py` EN→ES dict; `secrets.py` keyring
- In-app manual (Help → User manual, F1): `manual/en|es/manual.md` + `img/`; viewer `ui/dialogs/manual_dialog.py` (+ `manual_render.py`). Regenerate screenshots with `dev/generate_manual_screenshots.py` (real display, needs internet); keep both languages' chapters/images identical (tests/test_manual.py).
- Docs: `docs/ARCHITECTURE.md`, `docs/EXTENSIONS.md` (native viewers). Don't read unless needed.

## Conventions
- Every user mutation = a `_ProjectCommand` subclass in `engine/commands.py`: `redo()`/`undo()` mutate project, call `project.mark_modified()` then `_notify()`. Deepcopy stored objects. Push via the window's undo stack.
- UI strings: wrap in `t("English text")`; add the Spanish value to `_ES` in `i18n.py` (key = English text). Run the missing-translations script after.
- Models are Pydantic v2; keep fields defaulted so old `.bimap` files still load.
- No eval of user expressions (AST whitelist for data-binding transforms). No WebEngine anywhere (map and viewers are QPainter only); viewers are native panel specs (`engine/panel_spec.py`), never HTML/JS.
- `from __future__ import annotations` at top of modules; type hints throughout.
- Never commit `.bimap` files, secrets, `~/.bimap` data. `dist/*.exe` is intentionally tracked.

## Token-saving rules for Claude
- Use Grep with a symbol, then Read with offset/limit. Do not read `main_window.py`, `i18n.py`, `interaction.py`, `overlay_renderer.py` in full.
- Skip `dist/`, `.venv/`, `*.png`, `*.ico`, `*.bsp`, `dark_theme.qss` unless asked.
- Run only the relevant test file, not the whole suite, until the end.
- Tests exist for commands, project_io, tile_math, ui widgets, extension html; add a test beside the matching file when changing engine/models.
