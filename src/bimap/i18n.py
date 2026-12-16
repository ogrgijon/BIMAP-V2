"""Simple EN/ES translation support for MerekaiBIMAP.

Usage
-----
    from bimap.i18n import t, set_language, get_language

    set_language("es")   # or "en"
    label = t("Save")    # → "Guardar"
"""

from __future__ import annotations

_ES: dict[str, str] = {
    "🗒 Data": "🗒 Datos",
    "🎨 Appearance": "🎨 Apariencia",
    "🔍 Search…": "🔍 Buscar…",
    "More actions": "Más acciones",
    "✏ Edit connection…": "✏ Editar conexión…",
    "— no label —": "— sin etiqueta —",
    "Custom text…": "Texto personalizado…",
    "Custom text": "Texto personalizado",
    "On hover": "Al pasar el ratón",
    "Colour by": "Colorear por",
    "▾ Advanced options": "▾ Opciones avanzadas",
    "▸ Advanced options": "▸ Opciones avanzadas",
    "Hover text": "Texto al pasar el ratón",
    "Colour bands": "Bandas de color",
    "bands": "bandas",
    "🎨 Colour": "🎨 Color",
    "Draw only rows that meet ALL these conditions": "Dibujar solo las filas que cumplan TODAS estas condiciones",
    "updated {when}": "actualizado {when}",
    "No rows loaded yet": "Aún no hay filas",
    "Refresh the source to see its data here.": "Refresca la fuente para ver sus datos aquí.",
    "Select a row to see all its fields.": "Selecciona una fila para ver todos sus campos.",
    "Row": "Fila",
    "🔍 Find a column…": "🔍 Buscar una columna…",
    "All types": "Todos los tipos",
    "# Numbers": "# Números",
    "Aa Text": "Aa Texto",
    "📅 Dates": "📅 Fechas",
    "◐ Yes/No": "◐ Sí/No",
    "Apply": "Aplicar",
    "⟳ Refreshing…": "⟳ Actualizando…",
    "Reload the data from the source": "Recargar los datos desde la fuente",
    "✏ Edit connection": "✏ Editar conexión",
    "Change the connection settings of this source": "Cambiar los ajustes de conexión de esta fuente",
    "Close and zoom the map to this data": "Cerrar y encuadrar el mapa en estos datos",
    "🔎 Filter": "🔎 Filtro",
    "⭳ Export CSV": "⭳ Exportar CSV",
    "Save the rows currently shown (search and sort applied) as a CSV file": "Guarda las filas mostradas (con búsqueda y orden aplicados) como CSV",
    "Export CSV": "Exportar CSV",
    "Show on the map only the rows that meet a condition on this column": "Mostrar en el mapa solo las filas que cumplan una condición sobre esta columna",
    "Draw on the map only the rows that meet ALL these conditions.": "Dibuja en el mapa solo las filas que cumplan TODAS estas condiciones.",
    "＋ Add condition": "＋ Añadir condición",
    "value": "valor",
    "Remove condition": "Quitar condición",
    "<b>{shown}</b> of {total} rows shown on the map": "<b>{shown}</b> de {total} filas mostradas en el mapa",
    "Thresholds": "Umbrales",
    "🔬  Inspect…": "🔬  Inspeccionar…",
    "Disabled source": "Fuente desactivada",
    "Show labels on the map": "Mostrar etiquetas en el mapa",
    "Hover tooltip": "Texto al pasar el ratón",
    "Hover text · use \\n for a new line · blank = automatic": "Texto al pasar el ratón · usa \\n para salto de línea · vacío = automático",
    "Insert column:": "Insertar columna:",
    "Label, first row → ": "Etiqueta, primera fila → ",
    "Hover, first row → ": "Hover, primera fila → ",
    "Hover: automatic (first attributes)": "Hover: automático (primeros atributos)",
    "Data Studio": "Estudio de datos",
    "🗒 Table": "🗒 Tabla",
    "🧬 Columns": "🧬 Columnas",
    "🎨 Map style": "🎨 Estilo en mapa",
    "{n} columns": "{n} columnas",
    "{n} on the map": "{n} en el mapa",
    "{n} without location": "{n} sin ubicación",
    "No rows loaded yet. Refresh the source to see its data here.": "Aún no hay filas cargadas. Refresca la fuente para ver sus datos aquí.",
    "🔍 Search in all columns…": "🔍 Buscar en todas las columnas…",
    "{shown} of {total} rows": "{shown} de {total} filas",
    "Click a header to sort · double-click it to inspect that column.": "Clic en la cabecera para ordenar · doble clic para inspeccionar esa columna.",
    "min {lo} · avg {mean} · max {hi}": "mín {lo} · media {mean} · máx {hi}",
    "Empty column": "Columna vacía",
    "{n} distinct": "{n} distintos",
    "filled": "completo",
    "🏷 Label": "🏷 Etiquetar",
    "Show this column as the label of each map marker": "Mostrar esta columna como etiqueta de cada marcador del mapa",
    "🎨 Colour by": "🎨 Colorear por",
    "Colour the markers by the values of this column": "Colorear los marcadores según los valores de esta columna",
    "e.g. {name} · {value} °C": "p. ej. {name} · {value} °C",
    "— one colour —": "— un solo color —",
    "Equal count": "Mismo nº de filas",
    "Equal range": "Rango uniforme",
    "One colour for all": "Un solo color para todos",
    "First row → ": "Primera fila → ",
    "No label on the map": "Sin etiqueta en el mapa",
    "🔬 Inspect": "🔬 Inspeccionar",
    "Open Data Studio: browse the rows, understand the columns and style the map layer": "Abrir el Estudio de datos: explora las filas, entiende las columnas y da estilo a la capa del mapa",
    "Refresh all data sources": "Refrescar todas las fuentes de datos",
    "🔍 Filter sources…": "🔍 Filtrar fuentes…",
    "Colour of its map layer": "Color de su capa en el mapa",
    "Refreshes every {s} s": "Se refresca cada {s} s",
    "<b>{n}</b> sources": "<b>{n}</b> fuentes",
    "<b>{n}</b> rows": "<b>{n}</b> filas",
    # Inspector
    'Coordinates:': 'Coordenadas:',
    'Feature Info': 'Datos del elemento',
    'Field': 'Campo',
    'Source:': 'Fuente:',
    'Type:': 'Tipo:',
    '📍  Place a marker': '📍  Poner un marcador',
    'Attributes': 'Atributos',
    'Information': 'Información',
    'Identity': 'Identificación',
    'Location': 'Ubicación',
    'Link': 'Enlace',
    'Icons…': 'Iconos…',
    'Image…': 'Imagen…',
    'Thickness': 'Grosor',
    'Pattern': 'Trazo',
    'Size and rotation': 'Tamaño y giro',
    'Height': 'Alto',
    'Radius': 'Radio',
    'No label': 'Sin etiqueta',
    'Use the zone name': 'Usar el nombre de la zona',
    'Tip: you can also drag the label on the map.': 'También puedes arrastrar la etiqueta en el mapa.',
    'Element name; the label follows it while both are equal': 'Nombre del elemento; la etiqueta lo sigue mientras coincidan',
    'Visible label text; the name follows it while both are equal': 'Texto visible de la etiqueta; el nombre lo sigue mientras coincidan',
    'Name of this place': 'Nombre del lugar',
    'Centre the map on this element': 'Centrar el mapa en este elemento',
    'Show or hide this element on the map': 'Mostrar u ocultar este elemento en el mapa',
    'Delete this element': 'Eliminar este elemento',
    '👁  Visible': '👁  Visible',
    '🚫  Hidden': '🚫  Oculto',
    'Data Feature': 'Elemento de datos',
    'Untitled marker': 'Marcador sin título',
    'Layer this element belongs to': 'Capa a la que pertenece el elemento',
    'Color used for the marker': 'Color del marcador',
    'Name, e.g. Owner': 'Nombre, p. ej. Propietario',
    '+ Add attribute': '+ Añadir atributo',
    'No attributes yet. Use them to record any data about this element.': 'Aún no hay atributos. Úsalos para anotar cualquier dato de este elemento.',
    'Calculated automatically': 'Calculados automáticamente',
    'Delete this attribute': 'Eliminar este atributo',
    'Show or hide this attribute in the data viewer': 'Mostrar u ocultar este atributo en el visor de datos',
    '🔗  Linked': '🔗  Vinculado',
    '🔗  Link data…': '🔗  Vincular…',
    'Take this value from a data source': 'Tomar este valor de una fuente de datos',
    'This value is updated from the linked data source': 'Este valor se actualiza desde la fuente vinculada',
    # ── Menu bar ────────────────────────────────────────────────────────────
    "File": "Archivo",
    "Edit": "Editar",
    "View": "Vista",
    "Data": "Datos",
    "External Data": "Datos Externos",
    "Identify": "Identificar",
    "Click: open viewer": "Clic: abrir visor",
    "Double-click: open form": "Doble clic: abrir formulario",
    "Identify needs an active image layer with queries (e.g. Catastro or SIGPAC).": "Identificar necesita una capa de imagen activa que admita consultas (p. ej. Catastro o SIGPAC).",
    "Identify: click a marker to open its viewer, double-click to open its form; click a parcel / feature on an active image layer to see its data": "Identificar: clic en un marcador para abrir su visor, doble clic para abrir su formulario; clic en una parcela o elemento de una capa de imagen activa para ver sus datos",
    "Querying…": "Consultando…",
    "Cadastral reference": "Referencia catastral",
    "Address": "Dirección",
    "Sede Electrónica del Catastro": "Sede Electrónica del Catastro",
    "WMS image layer (maps, parcels…)": "Capa de imagen WMS (mapas, parcelas…)",
    "WMS URL": "URL del WMS",
    "WMS version": "Versión WMS",
    "Query layer": "Capa de consulta",
    "Layer name(s), comma separated": "Nombre(s) de capa, separados por comas",
    "Optional: layer to query when clicking with the Identify tool": "Opcional: capa a consultar al hacer clic con la herramienta Identificar",
    "The map is drawn as one picture per view and per PDF page — fast, and no geometry is downloaded.": "El mapa se dibuja como una imagen por vista y por página de PDF: es rápido y no se descarga geometría.",
    "The service did not return a valid picture.": "El servicio no devolvió una imagen válida.",
    "Spain · Agriculture (SIGPAC)": "España · Agricultura (SIGPAC)",
    "Use the Identify tool (I) and click a parcel to see its data.": "Usa la herramienta Identificar (I) y haz clic en una parcela para ver sus datos.",
    "Cadastral map": "Mapa catastral",
    "Cadastral cartography of Spain (parcels, buildings, labels) as a map image. Visible from street level.": "Cartografía catastral de España (parcelas, edificios, textos) como imagen. Visible a nivel de calle.",
    "Only the parcel boundaries, lighter and cleaner to draw over.": "Solo los límites de parcela: más ligero y limpio para dibujar encima.",
    "Buildings and constructions (Catastro)": "Edificios y construcciones (Catastro)",
    "Building footprints and constructions from the cadastre.": "Huellas de edificios y construcciones del catastro.",
    "SIGPAC — plots (recintos)": "SIGPAC — recintos",
    "Agricultural plots of Spain's land-parcel identification system (FEGA). Click a plot for province, municipality, polygon, parcel, area, slope, altitude and land use.": "Recintos agrícolas del sistema de identificación de parcelas de España (FEGA). Haz clic en uno para ver provincia, municipio, polígono, parcela, superficie, pendiente, altitud y uso.",
    "SIGPAC — declared crops": "SIGPAC — cultivo declarado",
    "Crop declared in each plot (current campaign). Click for the plot's data.": "Cultivo declarado en cada recinto (campaña actual). Haz clic para ver los datos del recinto.",
    "SIGPAC — landscape elements": "SIGPAC — elementos del paisaje",
    "Hedges, walls, ponds and other landscape elements protected in agricultural plots.": "Setos, muros, charcas y otros elementos del paisaje protegidos en recintos agrícolas.",
    "area too large to download — only zoomed-in sheets include this layer.": "zona demasiado grande para descargar — solo las hojas con más zoom incluyen esta capa.",
    "result limited to {n} features in some areas.": "resultado limitado a {n} elementos en algunas zonas.",
    "Data layers": "Capas de datos",
    "Some data could not be included in the export:": "Algunos datos no se pudieron incluir en la exportación:",
    "Open Data Catalog": "Catálogo de Datos Abiertos",
    "Open Data Catalog…": "Catálogo de Datos Abiertos…",
    "Browse ready-made free geodata (Catastro, Eurostat, USGS…) and add it with one click": "Explora datos geográficos libres ya preparados (Catastro, Eurostat, USGS…) y añádelos con un clic",
    "Spain · Cadastre": "España · Catastro",
    "Europe · Boundaries": "Europa · Límites administrativos",
    "Europe · France": "Europa · Francia",
    "World · Explore": "Mundo · Explorar",
    "Zoom in (street level) and pan: only the visible area is downloaded.": "Acércate (nivel de calle) y desplázate: solo se descarga la zona visible.",
    "Cadastral parcels": "Parcelas catastrales",
    "EU countries (NUTS 0)": "Países de la UE (NUTS 0)",
    "Country boundaries of Europe, Eurostat GISCO (NUTS level 0, 2021).": "Límites de países de Europa, Eurostat GISCO (NUTS nivel 0, 2021).",
    "Major regions (NUTS 1)": "Grandes regiones (NUTS 1)",
    "Large regions of Europe, Eurostat GISCO (NUTS level 1, 2021).": "Grandes regiones de Europa, Eurostat GISCO (NUTS nivel 1, 2021).",
    "Regions (NUTS 2)": "Regiones (NUTS 2)",
    "Basic regions of Europe, Eurostat GISCO (NUTS level 2, 2021). In Spain: autonomous communities.": "Regiones básicas de Europa, Eurostat GISCO (NUTS nivel 2, 2021). En España: comunidades autónomas.",
    "Provinces / counties (NUTS 3)": "Provincias / condados (NUTS 3)",
    "Small regions of Europe, Eurostat GISCO (NUTS level 3, 2021). In Spain: provinces.": "Regiones pequeñas de Europa, Eurostat GISCO (NUTS nivel 3, 2021). En España: provincias.",
    "Buildings (France, BD TOPO)": "Edificios (Francia, BD TOPO)",
    "French building footprints from IGN BD TOPO (Licence Ouverte).": "Huellas de edificios de Francia del IGN BD TOPO (Licence Ouverte).",
    "Earthquakes — last 24 h": "Terremotos — últimas 24 h",
    "Worldwide earthquakes of the last day (USGS, public domain). Updates every minute.": "Terremotos de todo el mundo del último día (USGS, dominio público). Se actualiza cada minuto.",
    "Earthquakes M2.5+ — last 7 days": "Terremotos M2.5+ — últimos 7 días",
    "Worldwide earthquakes of magnitude 2.5 or more in the last week (USGS).": "Terremotos de magnitud 2.5 o superior en la última semana (USGS).",
    "Significant earthquakes — last 30 days": "Terremotos significativos — últimos 30 días",
    "The most significant earthquakes of the last month (USGS).": "Los terremotos más significativos del último mes (USGS).",
    "World countries": "Países del mundo",
    "Country polygons of the world, Natural Earth 1:110m (public domain).": "Polígonos de países del mundo, Natural Earth 1:110m (dominio público).",
    "Populated places": "Lugares poblados",
    "Major cities and towns of the world, Natural Earth 1:110m (public domain).": "Principales ciudades del mundo, Natural Earth 1:110m (dominio público).",
    "Free and open geodata from Spain, Europe and the world. Pick a layer, tweak it and add it to your map.": "Datos geográficos libres y abiertos de España, Europa y el mundo. Elige una capa, ajústala y añádela a tu mapa.",
    "Open data — check the terms of reuse of each provider": "Datos abiertos — consulta las condiciones de reutilización de cada proveedor",
    "Source Packs": "Paquetes de Fuentes",
    "Connect a file, database, API or OGC service (WFS) as a data source": "Conectar un archivo, base de datos, API o servicio OGC (WFS) como fuente de datos",
    "CSV file": "Archivo CSV",
    "Excel file": "Archivo Excel",
    "GeoJSON (file or URL)": "GeoJSON (archivo o URL)",
    "GeoPackage file": "Archivo GeoPackage",
    "SQL database": "Base de datos SQL",
    "REST API (JSON)": "API REST (JSON)",
    "WFS service (OGC)": "Servicio WFS (OGC)",
    "Manual": "Manual",
    "On project open": "Al abrir el proyecto",
    "Every interval": "Cada intervalo",
    "Missing information": "Información incompleta",
    "Please fill in: {field}": "Por favor, completa: {field}",
    "Help": "Ayuda",

    # ── File menu ────────────────────────────────────────────────────────────
    "New Project": "Nuevo Proyecto",
    "Open…": "Abrir…",
    "Recent Projects": "Proyectos Recientes",
    "Save As…": "Guardar Como…",
    "Import GeoJSON…": "Importar GeoJSON…",
    "📤  Export Data Backup…": "📤  Exportar Copia de Seguridad…",
    "📥  Import Data Backup…": "📥  Importar Copia de Seguridad…",
    "Print / Export PDF…": "Imprimir / Exportar PDF…",
    "Quit": "Salir",

    # ── Unsaved-changes / exit dialogs ──────────────────────────────────────
    "Unsaved Changes": "Cambios sin guardar",
    "You have unsaved changes. Discard them?": "Hay cambios sin guardar. ¿Descartarlos?",
    "Replace Project?": "¿Reemplazar proyecto?",
    "This will replace the current project with the backup.\nUnsaved changes will be lost. Continue?": "Esto reemplazará el proyecto actual con la copia de seguridad.\nSe perderán los cambios sin guardar. ¿Continuar?",

    # ── Edit menu ────────────────────────────────────────────────────────────
    "Undo": "Deshacer",
    "Redo": "Rehacer",
    "Delete Selected": "Eliminar Seleccionado",
    "Draw Polygon Zone": "Dibujar Zona Polígono",
    "Draw Line": "Dibujar Línea",
    "Draw Polyline": "Dibujar polilínea",
    "Fuse Selected Lines": "Fusionar líneas seleccionadas",
    "Select at least two lines first.": "Seleccione primero al menos dos líneas.",
    "Selected lines are too far apart to join.": "Las líneas seleccionadas están demasiado separadas para unirlas.",
    "Fused Polyline": "Polilínea fusionada",
    "Export Elements…": "Exportar elementos…",
    "Import Elements…": "Importar elementos…",
    "Exportar": "Exportar",
    "Importar": "Importar",
    "Format": "Formato",
    "GeoPackage project import is not available yet; use it as a data source layer.": "La importación de proyectos GeoPackage aún no está disponible; úselo como capa de datos.",
    "Draw Rectangle Zone": "Dibujar Zona Rectángulo",
    "Draw Circle Zone": "Dibujar Zona Círculo",
    "Place Keypoint": "Colocar marcador",
    "Place Text Annotation": "Colocar Anotación de Texto",

    # ── View menu ────────────────────────────────────────────────────────────
    "Save Bookmark…": "Guardar Marcador…",
    "Bookmarks": "Marcadores",

    # ── Map menu ─────────────────────────────────────────────────────────────
    "Search Location…": "Buscar Ubicación…",
    "Zoom In": "Acercar",
    "Zoom Out": "Alejar",
    "Set Delimitation…": "Establecer Delimitación…",
    "Clear Delimitation": "Borrar Delimitación",
    "Place by Coordinates…": "Colocar por Coordenadas…",

    # ── Data menu ────────────────────────────────────────────────────────────
    "Add Data Source…": "Agregar Fuente de Datos…",
    "Add WFS Source…": "Añadir fuente WFS…",
    "Open": "Abrir",
    "🔗  Open: {name}": "🔗  Abrir: {name}",
    "Refresh All Sources": "Actualizar Todas las Fuentes",
    "Connecting to {name}…": "Conectando con {name}…",
    "Browse OGC Catalog…": "Explorar Catálogo OGC…",
    "Import Source Pack…": "Importar Paquete de Fuentes…",
    "Export Source Pack…": "Exportar Paquete de Fuentes…",

    "📊  Export Elements CSV…": "📊  Exportar Elementos a CSV…",

    # ── OGC Catalog Browser dialog ───────────────────────────────────────────
    "Browse OGC Catalog": "Explorar Catálogo OGC",
    "Catalog endpoint": "Punto de conexión del catálogo",
    "Connect": "Conectar",
    "Search datasets…": "Buscar conjuntos de datos…",
    "No URL": "Sin URL",
    "Enter a catalog URL first.": "Introduzca primero una URL de catálogo.",
    "{n} results": "{n} resultados",
    "Add as WFS Data Source": "Añadir como Fuente de Datos WFS",
    "Copy this endpoint URL into a new WFS data source:\n\n{url}": (
        "Copie esta URL en una nueva fuente de datos WFS:\n\n{url}"
    ),

    # ── OGC Discover dialog ──────────────────────────────────────────────────
    "Discover {svc} Layers": "Descubrir capas {svc}",
    "Service URL": "URL del servicio",
    "Connect & Discover": "Conectar y Descubrir",
    "Layer Name": "Nombre de capa",
    "Queryable": "Consultable",
    "Fetching GetCapabilities…": "Obteniendo GetCapabilities…",
    "No layers found.": "No se encontraron capas.",
    "{n} layer(s) found — double-click or select and press OK.": (
        "{n} capa(s) encontrada(s) — doble clic o seleccionar y Aceptar."
    ),
    "Connection Error": "Error de conexión",
    "Enter a service URL first.": "Introduzca primero una URL de servicio.",
    "🔍 Discover…": "🔍 Descubrir…",
    "Fetch GetCapabilities and pick a feature type": (
        "Obtener GetCapabilities y elegir un tipo de entidad"
    ),
    "Fetch GetCapabilities and pick a layer": "Obtener GetCapabilities y elegir una capa",

    # ── Source Pack Import dialog ────────────────────────────────────────────    "Import Source Pack": "Importar Paquete de Fuentes",
    "No pack loaded.  Click 'Open Pack…' to begin.": "Sin paquete cargado. Haz clic en 'Abrir paquete…' para empezar.",
    "Open Pack…": "Abrir paquete…",
    "Category:": "Categoría:",
    "All": "Todo",
    "Search:": "Buscar:",
    "name, tag, description…": "nombre, etiqueta, descripción…",
    "Check All": "Marcar todo",
    "Uncheck All": "Desmarcar todo",
    "Service configuration (fixed)": "Configuración del servicio (fijo)",
    "Your parameters": "Tus parámetros",
    "Name in project:": "Nombre en proyecto:",
    "Add This Source ▶": "Agregar esta fuente ▶",
    "Add All Checked ({n})": "Agregar marcadas ({n})",
    "Sources Added": "Fuentes añadidas",
    "{n} data source(s) added to the project.": "{n} fuente(s) de datos añadida(s) al proyecto.",
    "Source Pack Files (*.bsp *.xml);;All Files (*.*)": "Archivos de paquete (*.bsp *.xml);;Todos los archivos (*.*)",

    # ── Source Pack Export dialog ────────────────────────────────────────────
    "Export Source Pack": "Exportar Paquete de Fuentes",
    "Pack information": "Información del paquete",
    "e.g. Spain Open Data": "p.ej. Datos Abiertos España",
    "Pack name": "Nombre del paquete",
    "Version": "Versión",
    "License": "Licencia",
    "Select sources to include": "Seleccionar fuentes a incluir",
    "Nothing selected": "Sin selección",
    "Choose at least one source.": "Elige al menos una fuente.",
    "Save Source Pack": "Guardar Paquete de Fuentes",
    "Source Pack Files (*.bsp);;XML Files (*.xml)": "Archivos de paquete (*.bsp);;Archivos XML (*.xml)",
    "Pack saved": "Paquete guardado",
    "Source pack saved to:\n{path}": "Paquete de fuentes guardado en:\n{path}",
    "No Sources": "Sin fuentes",
    "Add at least one data source to the project before exporting a pack.": "Añade al menos una fuente de datos al proyecto antes de exportar un paquete.",
    "Open Source Pack": "Abrir Paquete de Fuentes",

    # ── Measurement menu ─────────────────────────────────────────────────────
    "Measurement": "Medición",
    "Start Measuring": "Iniciar Medición",
    "Place Dimension": "Colocar Cota",
    "Place a persistent dimension (click two points)": "Colocar cota persistente (clic en dos puntos)",
    "Clear Measurement": "Limpiar Medición",
    "Cursor / Select": "Cursor / Seleccionar",
    "Pan": "Desplazar",
    "Rotate": "Rotar",
    "Move": "Mover",
    "Lasso Selector": "Selector de Lazo",

    # ── Help menu ────────────────────────────────────────────────────────────
    "About MerekaiBIMAP": "Acerca de MerekaiBIMAP",
    "Gijón · Open data": "Gijón · Datos abiertos",
    "Bus stops (Gijón)": "Paradas de autobús (Gijón)",
    "Every stop of the Gijón bus network, listed once (UTM coordinates converted automatically) (Ayuntamiento de Gijón open data portal).": "Todas las paradas de la red de autobuses de Gijón, una sola vez (las coordenadas UTM se convierten automáticamente) (portal de datos abiertos del Ayuntamiento de Gijón).",
    "UTM X field": "Campo UTM X",
    "UTM Y field": "Campo UTM Y",
    "UTM EPSG": "EPSG UTM",
    "optional — UTM easting field (X)": "opcional — campo UTM este (X)",
    "optional — UTM northing field (Y)": "opcional — campo UTM norte (Y)",
    "EPSG of the UTM fields: 25830 (ETRS89) or 23030 (ED50)": "EPSG de los campos UTM: 25830 (ETRS89) o 23030 (ED50)",
    "Libraries (Gijón)": "Bibliotecas (Gijón)",
    "Swimming pools (Gijón)": "Piscinas (Gijón)",
    "Sports facilities (Gijón)": "Instalaciones deportivas (Gijón)",
    "Public schools (Gijón)": "Colegios públicos (Gijón)",
    "Secondary schools (Gijón)": "Institutos (Gijón)",
    "Nursery schools (Gijón)": "Escuelas infantiles (Gijón)",
    "Emergency services (Gijón)": "Servicios de emergencia (Gijón)",
    "Municipal social centres (Gijón)": "Centros sociales municipales (Gijón)",
    "Citizen service offices (Gijón)": "Oficinas de atención ciudadana (Gijón)",
    "Citizen kiosks (Gijón)": "Cajeros ciudadanos (Gijón)",
    "Beaches (Gijón)": "Playas (Gijón)",
    "Parks and gardens (Gijón)": "Parques y jardines (Gijón)",
    "Museums (Gijón)": "Museos (Gijón)",
    "Monuments (Gijón)": "Monumentos (Gijón)",
    "Restaurants and tourist venues (Gijón)": "Restaurantes y locales turísticos (Gijón)",
    "Hotels (Gijón)": "Hoteles (Gijón)",
    "Tourist apartments (Gijón)": "Apartamentos turísticos (Gijón)",
    "Golf courses (Gijón)": "Campos de golf (Gijón)",
    "Street-lighting control cabinets (Gijón)": "Cuadros de mando del alumbrado (Gijón)",
    "Municipal libraries and reading centres of Gijón (Ayuntamiento de Gijón open data portal).": "Bibliotecas municipales y centros de lectura de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Municipal swimming pools of Gijón (Ayuntamiento de Gijón open data portal).": "Piscinas municipales de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Sports complexes and pavilions of Gijón (Ayuntamiento de Gijón open data portal).": "Complejos y pabellones deportivos de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Public primary schools of Gijón (Ayuntamiento de Gijón open data portal).": "Colegios públicos de primaria de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Secondary schools (IES) of Gijón (Ayuntamiento de Gijón open data portal).": "Institutos de secundaria (IES) de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Municipal early-childhood schools of Gijón (Ayuntamiento de Gijón open data portal).": "Escuelas infantiles municipales de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Fire brigade, local police and traffic office of Gijón (Ayuntamiento de Gijón open data portal).": "Bomberos, Policía Local y oficina de tráfico de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Social services, senior centres and community facilities of Gijón (Ayuntamiento de Gijón open data portal).": "Servicios sociales, centros de mayores y equipamientos comunitarios de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Citizen service offices of Gijón (Ayuntamiento de Gijón open data portal).": "Oficinas de atención a la ciudadanía de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Citizen self-service kiosks of Gijón (Ayuntamiento de Gijón open data portal).": "Cajeros ciudadanos de autoservicio de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Beaches of Gijón (Ayuntamiento de Gijón open data portal).": "Playas de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Parks and gardens of Gijón (Ayuntamiento de Gijón open data portal).": "Parques y jardines de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Museums and exhibition spaces of Gijón (Ayuntamiento de Gijón open data portal).": "Museos y espacios expositivos de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Monuments and sculptures of Gijón (Ayuntamiento de Gijón open data portal).": "Monumentos y esculturas de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Restaurants, cider houses and venues listed by the tourism service of Gijón (Ayuntamiento de Gijón open data portal).": "Restaurantes, sidrerías y locales del servicio de turismo de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Hotels of Gijón with address and contact (Ayuntamiento de Gijón open data portal).": "Hoteles de Gijón con dirección y contacto (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Tourist apartments of Gijón (Ayuntamiento de Gijón open data portal).": "Apartamentos turísticos de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Golf courses of Gijón (Ayuntamiento de Gijón open data portal).": "Campos de golf de Gijón (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Cultural heritage (BIC)": "Patrimonio cultural (BIC)",
    "Assets of Cultural Interest: points, areas and protection zones, plus the Ruta de la Plata - La Carisa. Source: Principado de Asturias.": "Bienes de Interés Cultural: puntos, áreas y entornos de protección, además de la Ruta de la Plata - La Carisa. Fuente: Principado de Asturias.",
    "Tourist offices": "Oficinas de turismo",
    "Tourist information offices of Asturias. Source: Principado de Asturias.": "Oficinas de información turística de Asturias. Fuente: Principado de Asturias.",
    "Caves in protected areas": "Cuevas en espacios protegidos",
    "Inventory of caves and cavities in the protected natural areas (grouped). Source: Principado de Asturias.": "Inventario de cuevas y cavidades de los espacios naturales protegidos (agrupadas). Fuente: Principado de Asturias.",
    "Climbing zones": "Zonas de escalada",
    "Climbing zones and the areas subject to climbing regulation. Source: Principado de Asturias.": "Zonas de escalada y áreas sometidas a regulación. Fuente: Principado de Asturias.",
    "Hunting grounds": "Terrenos cinegéticos",
    "Boundaries of the hunting grounds. Source: Principado de Asturias.": "Límites de los terrenos cinegéticos. Fuente: Principado de Asturias.",
    "Town halls": "Ayuntamientos",
    "Town halls (casas consistoriales) of the Asturian municipalities. Source: Principado de Asturias.": "Casas consistoriales de los concejos asturianos. Fuente: Principado de Asturias.",
    "Railway network and stations": "Red ferroviaria y estaciones",
    "Railway lines, stops and stations of Asturias. Source: Principado de Asturias.": "Líneas, apeaderos y estaciones de ferrocarril de Asturias. Fuente: Principado de Asturias.",
    "Wind turbines": "Aerogeneradores",
    "Wind turbines of Asturias. Source: Principado de Asturias.": "Aerogeneradores de Asturias. Fuente: Principado de Asturias.",
    "Reservoirs and lakes": "Embalses y lagos",
    "Reservoirs, lakes and ponds of Asturias. Source: Principado de Asturias.": "Embalses, lagos y lagunas de Asturias. Fuente: Principado de Asturias.",
    "River network (Asturias)": "Red fluvial (Asturias)",
    "Detailed river network of Asturias. Source: Principado de Asturias.": "Red fluvial detallada de Asturias. Fuente: Principado de Asturias.",
    "Control cabinets of the public lighting network with their installed power in watts (Ayuntamiento de Gijón open data portal).": "Cuadros de mando de la red de alumbrado público con su potencia instalada en vatios (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Air quality stations (Gijón)": "Estaciones de calidad del aire (Gijón)",
    "Latest air-quality reading (NO₂, PM10, PM2.5, O₃, SO₂, CO…) at each monitoring station of Gijón. Click a marker for all values (Ayuntamiento de Gijón open data portal).": "Última medición de calidad del aire (NO₂, PM10, PM2.5, O₃, SO₂, CO…) en cada estación de Gijón. Pulsa un marcador para ver todos los valores (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Weather stations (Gijón)": "Estaciones meteorológicas (Gijón)",
    "Latest temperature, humidity, wind, pressure, radiation and rain at each station of Gijón, drawn as markers labelled with the temperature. Click a marker for all values (Ayuntamiento de Gijón open data portal).": "Última temperatura, humedad, viento, presión, radiación y lluvia de cada estación de Gijón, dibujadas como marcadores con la temperatura. Pulsa un marcador para ver todos los valores (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Station": "Estación",
    "Hour": "Hora",
    "Temperature (°C)": "Temperatura (°C)",
    "Relative humidity (%)": "Humedad relativa (%)",
    "Wind speed (m/s)": "Velocidad del viento (m/s)",
    "Wind direction (°)": "Dirección del viento (°)",
    "Pressure (mbar)": "Presión (mbar)",
    "Solar radiation (W/m²)": "Radiación solar (W/m²)",
    "Rain (l/m²)": "Lluvia (l/m²)",
    "Benzene (µg/m³)": "Benceno (µg/m³)",
    "Toluene (µg/m³)": "Tolueno (µg/m³)",
    "Xylene (µg/m³)": "Xileno (µg/m³)",
    "Click: view data": "Clic: ver datos",
    "Layer style": "Estilo de capa",
    "e.g. {tmp} °C · {título}": "p. ej. {tmp} °C · {título}",
    "Insert column…": "Insertar columna…",
    "A shape, or type any letter/emoji to draw it on a disc": "Una forma, o escribe una letra/emoji para dibujarla sobre un disco",
    "From value ≥": "Desde valor ≥",
    "Colour": "Color",
    "Add threshold": "Añadir umbral",
    "Remove selected": "Quitar seleccionado",
    "Label text": "Texto de la etiqueta",
    "Base colour": "Color base",
    "Colour by column": "Color según columna",
    "Below the lowest threshold the base colour is used.": "Por debajo del umbral más bajo se usa el color base.",
    "Choose a colour": "Elige un color",
    "🎨  Style…": "🎨  Estilo…",
    "Change layer style": "Cambiar estilo de capa",
    "Accommodation (Gijón)": "Alojamientos (Gijón)",
    "Hotels, apartments and rural houses of Gijón with address and contact (Ayuntamiento de Gijón open data portal).": "Hoteles, apartamentos y casas rurales de Gijón con dirección y contacto (portal de datos abiertos del Ayuntamiento de Gijón).",
    "Latitude field": "Campo de latitud",
    "Longitude field": "Campo de longitud",
    "optional — draws each record as a point": "opcional — dibuja cada registro como un punto",
    "optional": "opcional",
    "Location text field": "Campo de texto de ubicación",
    "optional — one text field like “Lon: -5.6, Lat: 43.5”": "opcional — un campo de texto como “Lon: -5.6, Lat: 43.5”",
    "📖 User manual": "📖 Manual de usuario",
    "User manual": "Manual de usuario",
    "Illustrated guide to every part of the application": "Guía ilustrada de todas las partes de la aplicación",
    "Language": "Idioma",
    "English": "English",
    "Spanish": "Español",
    "Restart required": "Reinicio requerido",
    "Language changed. Please restart MerekaiBIMAP to apply.": (
        "Idioma cambiado. Por favor reinicie MerekaiBIMAP para aplicar."
    ),

    # ── Toolbar tooltips ─────────────────────────────────────────────────────
    "Select / move elements": "Seleccionar / mover elementos",
    "Pan the map": "Desplazar el mapa",
    "Dynamic Selector": "Selector Dinámico",
    "Move element (click to pick, click to drop)": "Mover elemento (clic para seleccionar, clic para soltar)",
    "Edit zone vertices (drag handles; double-click a segment to add; Delete removes)": (
        "Editar vértices de zona (arrastre los controles; doble clic en un segmento para añadir; Supr elimina)"
    ),
    "Edit Vertices": "Editar vértices",
    "Drag vertices; double-click a segment to add one; select a vertex and press Delete to remove it.": (
        "Arrastre los vértices; doble clic en un segmento para añadir uno; seleccione un vértice y pulse Supr para eliminarlo."
    ),
    "Rotation angle — type a value or use ↑/↓ on the map": (
        "Ángulo de rotación — escriba un valor o use ↑/↓ en el mapa"
    ),
    "Measure distance on map (click points, Esc to clear)": (
        "Medir distancia en el mapa (clic para agregar puntos, Esc para borrar)"
    ),
    "Lasso: area-select to batch remove": "Zona Dinámica: selección de área para eliminar en lote",
    "Draw polygon zone": "Dibujar zona polígono",
    "Draw line": "Dibujar línea",
    "Draw line (click start, click end)": "Dibujar línea (haga clic en el inicio y después en el final)",
    "Draw polyline (click points, double-click to finish)": "Dibujar polilínea (haga clic en los puntos y doble clic para finalizar)",
    "Solid": "Continua",
    "Dashed": "Discontinua",
    "Dotted": "Punteada",
    "Line Type": "Tipo de línea",
    "Line pattern": "Patrón de línea",
    "Draw rectangle zone": "Dibujar zona rectángulo",
    "Draw circle zone": "Dibujar zona círculo",
    "Place marker": "Colocar marcador",
    "Place text annotation": "Colocar anotación de texto",
    "Add and configure a new data source": "Añadir y configurar una nueva fuente de datos",
    "Edit the selected data source configuration": "Editar la configuración de la fuente seleccionada",
    "Reload data from the selected source": "Recargar datos de la fuente seleccionada",
    "Remove the selected data source from the project": "Eliminar la fuente seleccionada del proyecto",
    "Check layers and elements to show or hide them; right-click for actions": (
        "Marque capas y elementos para mostrarlos u ocultarlos; clic derecho para ver acciones"
    ),
    "Check data layers to show or hide them; adjust opacity with the slider": (
        "Marque capas de datos para mostrarlas u ocultarlas; ajuste la opacidad con el deslizador"
    ),
    "Fill color used inside the zone": "Color de relleno usado dentro de la zona",
    "Fill opacity from transparent to opaque": "Opacidad del relleno, de transparente a opaco",
    "Color of the zone border": "Color del borde de la zona",
    "Border width in pixels (0 to 20)": "Anchura del borde en píxeles (de 0 a 20)",
    "Label font size in points (6 to 72)": "Tamaño de fuente de la etiqueta en puntos (de 6 a 72)",
    "Label text color": "Color del texto de la etiqueta",
    "Background color behind the label text": "Color de fondo detrás del texto de la etiqueta",
    "Horizontal label offset in pixels; positive values move right": (
        "Desplazamiento horizontal de la etiqueta en píxeles; los valores positivos mueven a la derecha"
    ),
    "Vertical label offset in pixels; positive values move down": (
        "Desplazamiento vertical de la etiqueta en píxeles; los valores positivos mueven hacia abajo"
    ),
    "Column whose value will be displayed or aggregated": "Columna cuyo valor se mostrará o agregará",
    "Optional source field used to match this element": "Campo opcional de la fuente usado para coincidir con este elemento",
    "Value to match; supports {{element.name}} and {{element.id}}": "Valor a coincidir; admite {{element.name}} y {{element.id}}",
    "How multiple matching source values are combined": "Cómo se combinan varios valores coincidentes de la fuente",
    "Metadata attribute name": "Nombre del atributo de metadatos",
    "Metadata attribute value": "Valor del atributo de metadatos",
    "Add this metadata attribute": "Añadir este atributo de metadatos",
    "Delete the selected metadata attributes": "Eliminar los atributos de metadatos seleccionados",
    "Namespace-qualified WFS feature type to request": "Tipo de entidad WFS cualificado por espacio de nombres que se solicitará",
    "Maximum number of features requested from the service": "Número máximo de entidades solicitadas al servicio",
    "Optional bbox as minx,miny,maxx,maxy; leave empty when using viewport tracking": "BBox opcional como minx,miny,maxx,maxy; déjelo vacío al usar el seguimiento de la vista",
    "Optional OGC CQL filter expression sent to the WFS service": "Expresión de filtro CQL de OGC opcional enviada al servicio WFS",
    "WFS URL": "URL de WFS",
    "Feature Type": "Tipo de entidad",
    "Max Features": "Máximo de entidades",
    "CQL Filter": "Filtro CQL",
    "Open File": "Abrir archivo",
    "All Files (*.*)": "Todos los archivos (*.*)",
    "e.g. postgresql://user:pass@host/db": "p.ej. postgresql://usuario:contraseña@servidor/bd",
    "SELECT * FROM table": "SELECT * FROM tabla",
    "Local path or https://…": "Ruta local o https://…",
    "URL of a WFS service exposing GetCapabilities": "URL de un servicio WFS que expone GetCapabilities",
    "Retrieve the available feature types from this service": "Obtener los tipos de entidad disponibles de este servicio",
    "CSW catalog endpoint used to search datasets": "Punto de conexión del catálogo CSW usado para buscar conjuntos de datos",
    "Connect to the catalog endpoint": "Conectar con el punto de conexión del catálogo",
    "Search the connected catalog by title or keywords": "Buscar en el catálogo conectado por título o palabras clave",
    "Search the catalog": "Buscar en el catálogo",
    "Create a WFS data source from the selected catalog record": "Crear una fuente de datos WFS a partir del registro seleccionado",
    "Add a live data feed": "Añadir un feed de datos en vivo",
    "Edit the selected live feed configuration": "Editar la configuración del feed en vivo seleccionado",
    "Pause or resume polling for the selected live feed": "Pausar o reanudar la consulta del feed en vivo seleccionado",
    "Remove the selected live feed": "Eliminar el feed en vivo seleccionado",
    "Refresh the debug log contents": "Actualizar el contenido del registro de depuración",
    "Clear the debug log": "Borrar el registro de depuración",
    "Copy the complete debug log to the clipboard": "Copiar todo el registro de depuración al portapapeles",
    "Assign #": "Asignar n.º",
    "Clear #": "Borrar n.º",
    "Assign the next number to the selected marker": "Asignar el siguiente número al marcador seleccionado",
    "Clear the number from the selected marker": "Borrar el número del marcador seleccionado",
    "Inject current data and open in the system browser": "Inyectar los datos actuales y abrirlos en el navegador del sistema",
    "min": "mín.",
    "max": "máx.",
    "Export all zones and keypoints as a GeoJSON file": "Exportar todas las zonas y marcadores como archivo GeoJSON",
    "Save a portable backup file you can transfer to another PC": "Guardar una copia portátil que pueda transferir a otro equipo",
    "Load a backup or .bimap file and replace the current project": "Cargar una copia o archivo .bimap y reemplazar el proyecto actual",
    "Export all zones and keypoints with their attributes to CSV": "Exportar todas las zonas y marcadores con sus atributos a CSV",
    "Download and cache map tiles for the current region so the map works without internet access": "Descargar y guardar en caché los mosaicos de la región actual para usar el mapa sin internet",
    "Design forms to fill in on zones and keypoints": "Diseñar formularios para completar en zonas y marcadores",
    "Connect to an OGC WFS service and add a feature layer": "Conectar a un servicio OGC WFS y añadir una capa de entidades",
    "Search an OGC CSW catalogue (e.g. IDEE Spain) and add WFS layers as data sources": "Buscar en un catálogo OGC CSW (p.ej. IDEE España) y añadir capas WFS como fuentes de datos",
    "Open a .bsp source pack file and add its entries as data sources": "Abrir un paquete de fuentes .bsp y añadir sus entradas como fuentes de datos",
    "Bundle selected project data sources into a shareable .bsp pack file": "Agrupar las fuentes de datos seleccionadas en un paquete .bsp compartible",
    "Element name; changing it can also update the label text": (
        "Nombre del elemento; al cambiarlo también puede actualizar el texto de etiqueta"
    ),
    "Visible label text; changing it can also update the element name": (
        "Texto de etiqueta visible; al cambiarlo también puede actualizar el nombre del elemento"
    ),
    "Update label text?": "¿Actualizar texto de etiqueta?",
    "Update the label text to match the new name?": (
        "¿Actualizar el texto de etiqueta para que coincida con el nuevo nombre?"
    ),
    "Update name?": "¿Actualizar nombre?",
    "Update the name to match the new label text?": (
        "¿Actualizar el nombre para que coincida con el nuevo texto de etiqueta?"
    ),

    # ── Search bar ───────────────────────────────────────────────────────────
    "Search location…": "Buscar ubicación…",
    "Search location (Enter)": "Buscar ubicación (Enter)",
    "Search": "Buscar",
    "Search map attributes…": "Buscar atributos del mapa…",
    "Search map attributes and element values": "Buscar atributos y valores de elementos del mapa",
    "Feature": "Entidad",
    "Online": "En línea",
    "Offline": "Sin conexión",
    "Sources": "Fuentes",
    "Tile provider": "Proveedor de mosaicos",
    "Zoom in  [ + ]": "Acercar  [ + ]",
    "Zoom out  [ - ]": "Alejar  [ - ]",

    # ── Dock widget titles ───────────────────────────────────────────────────
    "Layers": "Capas",
    "Panel Help": "Ayuda del panel",
    "Application Help": "Ayuda de la aplicación",
    "Open help for this panel": "Abrir la ayuda de este panel",
    "Open help for this window": "Abrir la ayuda de esta ventana",
    "Explore window help": (
        "<h2>Explorar datos abiertos</h2><p>Elige por temas la capa que quieres ver en el mapa; no hace falta saber qué es un WFS o un CSV.</p>"
        "<p>Pulsa una tarjeta para añadirla. Usa <b>Mis datos</b> para conectar un archivo propio. Después la capa aparece en el panel <b>Datos</b> y en <b>Capas</b>.</p>"
    ),
    "Advanced sources window help": (
        "<h2>Fuentes avanzadas</h2><p>Reúne las vías menos habituales de conectar datos: catálogos OGC, paquetes de fuentes, bases de datos y servicios.</p>"
        "<p>Si dudas, empieza por <b>Explorar</b> en el panel Datos: es el camino más corto.</p>"
    ),
    "Identify window help": (
        "<h2>Identificar</h2><p>Muestra lo que cada capa de datos conectada sabe del punto donde has hecho clic.</p>"
        "<p>Los resultados llegan según responde cada servicio; una capa sin respuesta indica el motivo.</p>"
    ),
    "New Project window help": (
        "<h2>Nuevo proyecto</h2><p>Elige un tipo de proyecto para empezar con capas, estilos y fuentes ya preparados, o parte de un mapa en blanco.</p>"
        "<p>En <b>Detalles</b> indica el nombre y la vista inicial; en <b>Resumen</b> revisa lo que se creará. Todo se puede cambiar después.</p>"
    ),
    "Layers panel help": (
        "<h2>Panel de Capas</h2>"
        "<p>Organiza los elementos del mapa por capas. Haz clic en una zona, marcador o anotación para seleccionarlo y abrir sus propiedades.</p>"
        "<p>Haz clic en el nombre de una capa para que sea la <b>capa activa</b> (✏): ahí se crean los elementos nuevos. Las casillas muestran u ocultan capas y elementos.</p>"
        "<p>Mueve uno o varios elementos arrastrándolos a otra capa o con el botón derecho → <b>Mover a la capa</b>. Con el botón derecho sobre una capa puedes renombrarla, exportarla o eliminarla.</p>"
        "<p>La sección de capas de datos muestra fuentes WFS, CSV o API. Ajusta su opacidad, visibilidad y acciones desde el menú contextual.</p>"
    ),
    "Data Sources panel help": (
        "<h2>Panel de Fuentes de Datos</h2>"
        "<p>Aquí se configuran las conexiones que aportan información externa al proyecto, como WFS, GeoJSON, CSV, Excel, API REST, SQL o Google Sheets.</p>"
        "<p><b>Explorar datos abiertos:</b> añade capas listas para usar. <b>Usar mis propios datos:</b> conecta un archivo, base de datos o servicio. <b>Editar:</b> modifica su conexión. <b>Actualizar:</b> vuelve a cargar los datos.</p>"
        "<p><b>Ir a:</b> encuadra en el mapa la extensión de la fuente. El punto de estado indica si la última carga fue correcta, está en curso o produjo un error.</p>"
        "<p><b>Inspeccionar</b> (o doble clic) abre el <b>Estudio de datos</b>: explora y busca las filas, analiza cada columna y define la etiqueta, el texto al pasar el ratón, el icono y los umbrales de color de la capa. La cabecera muestra totales de fuentes y filas y un botón para refrescar todo; usa el filtro para encontrar una fuente.</p>"
    ),
    "Live Feeds panel help": (
        "<h2>Panel de Feeds en Vivo</h2>"
        "<p>Gestiona capas que consultan datos periódicamente y actualizan sus elementos en el mapa.</p>"
        "<p><b>Añadir:</b> configura un feed. <b>Editar:</b> cambia su URL, intervalo o filtros. <b>Pausar/Reanudar:</b> detiene o continúa la consulta automática.</p>"
        "<p>El punto de color indica el estado del feed y el número entre paréntesis muestra cuántos elementos se han recibido. Haz doble clic o usa el menú contextual para acciones rápidas.</p>"
    ),
    "Markers panel help": (
        "<h2>Panel de Marcadores</h2>"
        "<p><b>En el mapa</b> lista todos los marcadores del proyecto, los numerados primero. Elegir uno lo selecciona y centra el mapa; doble clic lo edita; clic derecho abre sus acciones. Usa el buscador para filtrar, <b>Renumerar</b> para cerrar huecos y quitar duplicados, y <b>Eliminar</b> para borrarlo (se puede deshacer). Los ocultos aparecen en gris.</p>"
        "<p><b>Tipos</b> son los modelos (icono, color, capa y atributos). Todo lo que arrastres desde ahí al mapa es un marcador.</p>"
        "<p>Selecciona un punto para centrarlo en el mapa. <b>Asignar n.º</b> le da el siguiente número disponible para usarlo en leyendas o documentos. <b>Borrar n.º</b> elimina esa numeración.</p>"
        "<p>Para editar título, notas, icono, posición y metadatos, usa el panel <b>Propiedades</b> del punto seleccionado.</p>"
    ),
    "Properties Help": "Ayuda de Propiedades",
    "Open contextual help for the Properties panel": "Abrir ayuda contextual del panel de Propiedades",
    "Properties help with no selection": (
        "<h2>Panel de Propiedades</h2>"
        "<p>Selecciona una zona, un marcador, una anotación o un elemento de datos en el mapa o en el panel Capas para ver sus propiedades.</p>"
        "<p>Los cambios se aplican al terminar de editar cada campo. Usa la pestaña <b>Atributos</b> para añadir información libre, controlar su visibilidad y vincular valores a fuentes de datos.</p>"
    ),
    "Properties help for zones": (
        "<h2>Propiedades de zonas</h2>"
        "<p><b>Nombre y grupo:</b> identifican la zona y ayudan a organizarla.</p>"
        "<p><b>Relleno y borde:</b> controlan su apariencia en el mapa. La opacidad permite ver elementos situados debajo.</p>"
        "<p><b>Etiqueta:</b> define el texto, fuente, tamaño, color y posición del rótulo. El nombre y la etiqueta pueden mantenerse sincronizados cuando los cambias.</p>"
        "<p><b>Geometría:</b> ajusta radio, ancho, alto y rotación según el tipo de zona. Las medidas están expresadas en metros.</p>"
        "<p><b>Relleno SVG:</b> permite usar un patrón vectorial en lugar de un color plano. La pestaña <b>Atributos</b> contiene visores, formularios y atributos adicionales.</p>"
    ),
    "Properties help for markers": (
        "<h2>Propiedades de marcadores</h2>"
        "<p><b>Título, subtítulo y notas:</b> forman el contenido de la ficha informativa del punto.</p>"
        "<p><b>URL:</b> añade un enlace asociado que puede abrirse desde la ficha.</p>"
        "<p><b>Pin, icono y tamaño:</b> controlan cómo se representa el punto en el mapa. Puedes elegir un icono incluido o cargar una imagen.</p>"
        "<p><b>Latitud y longitud:</b> definen la posición geográfica exacta. La pestaña <b>Atributos</b> permite añadir atributos, formularios y visores.</p>"
    ),
    "Properties help for annotations": (
        "<h2>Propiedades de anotaciones</h2>"
        "<p><b>Texto:</b> es el contenido que se muestra en la anotación.</p>"
        "<p><b>Tamaño y color del texto:</b> controlan la legibilidad del contenido.</p>"
        "<p><b>Fondo:</b> define el color de la caja de la anotación. La pestaña <b>Atributos</b> permite guardar información adicional.</p>"
    ),
    "Properties help for data features": (
        "<h2>Propiedades de elementos de datos</h2>"
        "<p>Esta vista muestra información proporcionada por una fuente WFS, CSV o API. El origen, el tipo geométrico y las coordenadas describen el elemento seleccionado.</p>"
        "<p>La tabla de atributos permite consultar los valores recibidos. Para cambiar la fuente, sus filtros o su actualización, usa el panel <b>Fuentes de Datos</b>.</p>"
    ),
    "Data Layers help": (
        "<h2>Capas de Datos</h2>"
        "<p>Esta sección muestra las capas creadas a partir de fuentes externas, como WFS, CSV o API. Cada fila representa una fuente cargada en el mapa.</p>"
        "<p>Usa la casilla para mostrar u ocultar una capa. El control de opacidad ajusta cuánto se ve sobre el mapa base. El menú contextual permite editar la fuente o realizar acciones relacionadas.</p>"
        "<p>Si una capa no contiene datos visibles, revisa su extensión, filtros y estado de actualización en <b>Fuentes de Datos</b>.</p>"
    ),
    "Map tools help": (
        "<h2>Herramientas del mapa</h2>"
        "<p><b>Seleccionar:</b> elige elementos para ver o editar sus propiedades. <b>Desplazar:</b> mueve el mapa sin modificar elementos.</p>"
        "<p><b>Girar:</b> rota una zona seleccionada. <b>Mover:</b> cambia la posición de un elemento. <b>Selector dinámico:</b> selecciona elementos según una región o criterio.</p>"
        "<p><b>Medir:</b> calcula distancias entre puntos del mapa. <b>Dibujar:</b> crea zonas poligonales, rectangulares o circulares, marcadores y anotaciones de texto.</p>"
        "<p><b>Cuadrícula:</b> ayuda a mover elementos con precisión. <b>Importar:</b> carga GeoJSON. <b>PDF:</b> abre la exportación o impresión del proyecto.</p>"
        "<p>La barra de búsqueda localiza lugares y el selector <b>Map</b> cambia el proveedor de teselas.</p>"
    ),
    "Data Source window help": (
        "<h2>Fuente de datos</h2><p>Define el nombre, tipo y conexión de una fuente externa.</p>"
        "<p>Configura la actualización automática o manual. En fuentes WFS puedes descubrir tipos, filtros y límites de consulta. Usa <b>Aceptar</b> para guardar la conexión.</p>"
    ),
    "Export PDF window help": (
        "<h2>Exportar PDF</h2><p>Elige tamaño, orientación y resolución del documento.</p>"
        "<p>Indica una ruta de salida para generar un PDF con el mapa, leyenda, elementos y tabla de marcadores del proyecto.</p>"
    ),
    "Search Location window help": (
        "<h2>Buscar ubicación</h2><p>Escribe una dirección o nombre de lugar y pulsa Buscar.</p>"
        "<p>Selecciona un resultado para centrar el mapa. La búsqueda utiliza un servicio de geocodificación y necesita conexión a Internet.</p>"
    ),
    "Place by Coordinates window help": (
        "<h2>Colocar por coordenadas</h2><p>Elige entre colocar un marcador o crear una zona con vértices.</p>"
        "<p>Para un punto, introduce latitud y longitud. Para una zona, escribe un vértice por línea con el formato <b>lat, lon</b>; se necesitan al menos tres.</p>"
    ),
    "Set Delimitation window help": (
        "<h2>Delimitación</h2><p>Busca una ciudad, provincia, país u otro límite administrativo.</p>"
        "<p>Selecciona un resultado con polígono para aplicarlo al mapa. Usa <b>Borrar delimitación</b> para quitar el límite actual.</p>"
    ),
    "Live Feed window help": (
        "<h2>Feed en vivo</h2><p>Configura la URL, formato, filtros e intervalo de consulta de una capa actualizada automáticamente.</p>"
        "<p>La pestaña de estilo controla la apariencia de los elementos recibidos. Pausar el feed detiene las consultas sin eliminar su configuración.</p>"
    ),
    "Offline Map window help": (
        "<h2>Mapa sin conexión</h2><p>Descarga y guarda teselas del área seleccionada para utilizarlas sin conexión.</p>"
        "<p>Define los límites y niveles de zoom. Usa <b>Estimar teselas</b> para comprobar el tamaño de la descarga antes de iniciarla.</p>"
    ),
    "Discover WFS window help": (
        "<h2>Descubrir capas WFS</h2><p>Introduce la URL de un servicio WFS y pulsa Conectar para consultar sus tipos de entidad.</p>"
        "<p>Selecciona una fila para añadirla como fuente de datos. El servicio debe publicar una respuesta GetCapabilities accesible.</p>"
    ),
    "Preferences window help": (
        "<h2>Preferencias</h2><p>Configura idioma, autoguardado, historial de deshacer, mapa inicial y comportamiento de las fuentes.</p>"
        "<p><b>Aplicar</b> guarda los cambios sin cerrar esta ventana. <b>Aceptar</b> los guarda y cierra; <b>Cancelar</b> descarta los cambios pendientes.</p>"
    ),
    "Browse OGC Catalog window help": (
        "<h2>Catálogo OGC</h2><p>Conecta con un catálogo CSW y busca conjuntos de datos por título o palabras clave.</p>"
        "<p>Selecciona un resultado para consultar sus detalles y pulsa <b>Añadir como fuente WFS</b> cuando el registro contenga un servicio compatible.</p>"
    ),
    "Form Designer window help": (
        "<h2>Diseñador de formularios</h2><p>Crea formularios reutilizables para rellenar metadatos de zonas y marcadores.</p>"
        "<p>Define nombre, descripción y destino. Añade campos, indica su tipo, obligatoriedad y valor inicial, y ordénalos con las flechas.</p>"
    ),
    "Import Source Pack window help": (
        "<h2>Importar paquete de fuentes</h2><p>Abre un archivo .bsp y revisa sus fuentes antes de añadirlas al proyecto.</p>"
        "<p>Puedes filtrar entradas, editar sus parámetros y añadir una fuente individual o todas las seleccionadas.</p>"
    ),
    "Export Source Pack window help": (
        "<h2>Exportar paquete de fuentes</h2><p>Selecciona las fuentes del proyecto que quieres compartir en un archivo .bsp.</p>"
        "<p>Completa la información del paquete, revisa la selección y pulsa <b>Guardar</b> para elegir la ruta de salida.</p>"
    ),
    "Map Composer window help": (
        "<h2>Compositor de mapas</h2><p>Prepara la página final antes de imprimir o exportar a PDF.</p>"
        "<p>Configura página y zoom, leyenda, bloque de título e información adicional. La vista previa se actualiza mientras editas.</p>"
        "<p>Indica la ruta de salida para PDF. <b>Imprimir</b> envía el diseño a la impresora y <b>Exportar PDF</b> crea el archivo.</p>"
    ),
    "Debug Log window help": (
        "<h2>Registro de depuración</h2><p>Muestra los mensajes de registro capturados durante la ejecución de MerekaiBIMAP.</p>"
        "<p>Usa <b>Actualizar</b> para cargar los mensajes recientes, <b>Limpiar</b> para vaciar el registro en memoria y <b>Copiar todo</b> para compartirlo al diagnosticar un problema.</p>"
    ),
    "Element Editor window help": (
        "<h2>Editor de elementos</h2><p>Edita las propiedades de una zona o marcador en una copia temporal.</p>"
        "<p>Los cambios se aplican al proyecto al pulsar <b>Aceptar</b>. <b>Cancelar</b> cierra la ventana sin guardar los cambios.</p>"
    ),
    "Form Fill window help": (
        "<h2>Rellenar formulario</h2><p>Completa los campos definidos por el formulario seleccionado.</p>"
        "<p>Los campos obligatorios están marcados con un asterisco. Pulsa <b>Guardar</b> para escribir las respuestas en los metadatos del elemento.</p>"
    ),
    "Metadata Viewer window help": (
        "<h2>Visor de metadatos</h2><p>Muestra los pares clave-valor guardados como información adicional del elemento.</p>"
        "<p>Esta vista es solo de lectura. Para modificar los datos, vuelve al editor de propiedades o al formulario del elemento.</p>"
    ),
    "Apply a saved style to this zone": "Aplicar un estilo guardado a esta zona",
    "Choose the font family used by the label": "Elegir la familia tipográfica de la etiqueta",
    "Make the label text bold": "Mostrar el texto de la etiqueta en negrita",
    "Make the label text italic": "Mostrar el texto de la etiqueta en cursiva",
    "Circle radius in metres": "Radio del círculo en metros",
    "Rectangle width in metres": "Ancho del rectángulo en metros",
    "Rectangle height in metres": "Alto del rectángulo en metros",
    "Rotate the zone in degrees clockwise": "Girar la zona en grados en sentido horario",
    "Choose an SVG file to use as the zone fill": "Elegir un archivo SVG para rellenar la zona",
    "Remove the SVG fill from the zone": "Quitar el relleno SVG de la zona",
    "Open the selected form and write its answers to metadata": "Abrir el formulario seleccionado y guardar sus respuestas en los metadatos",
    "Main title shown in the marker information card": "Título principal de la ficha informativa del marcador",
    "Secondary text shown below the marker title": "Texto secundario mostrado bajo el título del marcador",
    "Additional information shown in the marker information card": "Información adicional mostrada en la ficha informativa del marcador",
    "Optional web link associated with this marker": "Enlace web opcional asociado a este marcador",
    "Color used for the marker marker": "Color usado para el icono del marcador",
    "Marker size in pixels (8 to 40)": "Tamaño del marcador en píxeles (8 a 40)",
    "Choose the marker shape or a custom icon": "Elegir la forma del marcador o un icono personalizado",
    "Choose an image file for a custom marker icon": "Elegir una imagen para el icono personalizado del marcador",
    "Latitude in decimal degrees (-90 to 90)": "Latitud en grados decimales (-90 a 90)",
    "Longitude in decimal degrees (-180 to 180)": "Longitud en grados decimales (-180 a 180)",
    "Text displayed inside the annotation": "Texto mostrado dentro de la anotación",
    "Annotation font size in points (6 to 72)": "Tamaño de fuente de la anotación en puntos (6 a 72)",
    "Color used for annotation text": "Color usado para el texto de la anotación",
    "Background color of the annotation box": "Color de fondo de la caja de anotación",
    "Select a form design to populate metadata fields": "Seleccionar un diseño de formulario para rellenar campos de metadatos",
    "Read-only attributes received from the selected data source": "Atributos de solo lectura recibidos de la fuente de datos seleccionada",
    "Choose the data source that provides values for this metadata key": "Elegir la fuente de datos que proporciona valores para esta clave de metadatos",
    "Remove the data-source binding from this metadata key": "Quitar la vinculación con la fuente de datos de esta clave de metadatos",
    "Markers": "Marcadores",
    "Data Sources": "Fuentes de Datos",

    # ── Geocode dialog ───────────────────────────────────────────────────────
    "Search Location": "Buscar Ubicación",
    "Enter address or place name:": "Introduzca una dirección o nombre de lugar:",
    "e.g. Madrid, Spain": "Ej: Madrid, España",
    "Searching…": "Buscando…",
    "No results found.": "No se encontraron resultados.",

    # ── Place by Coordinates dialog ──────────────────────────────────────────
    "Place by Coordinates": "Colocar por Coordenadas",
    "Keypoint (single point)": "Marcador (un punto)",
    "Zone (polygon vertices)": "Zona (vértices de polígono)",
    "Enter one vertex per line as:  lat, lon\n(minimum 3 vertices to create a zone)": (
        "Introduzca un vértice por línea como:  lat, lon\n(mínimo 3 vértices para crear una zona)"
    ),
    "At least 3 vertices are required to create a zone.": (
        "Se necesitan al menos 3 vértices para crear una zona."
    ),
    "No forms match this element type. Select from all available forms:": (
        "No hay formularios para este tipo de elemento. Seleccione de los disponibles:"
    ),

    # ── Export dialog ────────────────────────────────────────────────────────
    "Export PDF": "Exportar PDF",
    "Page Settings": "Configuración de Página",
    "Page Size": "Tamaño de Página",
    "Orientation": "Orientación",
    "DPI": "DPI",
    "Output file path…": "Ruta del archivo de salida…",
    "Output File:": "Archivo de Salida:",
    "Save PDF": "Guardar PDF",
    "PDF Files (*.pdf)": "Archivos PDF (*.pdf)",

    # ── Properties panel tabs ────────────────────────────────────────────────
    "Style": "Estilo",
    "Metadata": "Metadatos",
    "Select an element to view its metadata.": "Seleccione un elemento para ver sus metadatos.",

    # ── Extension editor / viewer ────────────────────────────────────────────
    "Launch Viewer": "Abrir Visor",
    "Load Template": "Cargar Plantilla",
    "Hello World (starter)": "Hola Mundo (plantilla inicial)",
    "Choose from Library": "Elegir de la Biblioteca",
    "Select a template to load into the editor:": "Selecciona una plantilla para cargar en el editor:",
    "Bar Chart (metadata values)": "Gráfico de Barras (valores metadata)",
    "Gauge (single value)": "Medidor (valor único)",
    "Table (all metadata)": "Tabla (toda la metadata)",
    "Open in Browser": "Abrir en Navegador",
    "Save": "Guardar",
    "No element selected.": "Ningún elemento seleccionado.",

    # ── Properties panel form labels ─────────────────────────────────────────
    "Properties": "Propiedades",
    "Zone": "Zona",
    "New Zone": "Nueva Zona",
    "New Circle": "Nuevo Círculo",
    "Refresh map tiles": "Actualizar teselas del mapa",
    "Keypoint": "Punto de Interés",
    "Annotation": "Anotación",
    "Preset": "Preajuste",
    "Name": "Nombre",
    "Group": "Grupo",
    "Fill": "Relleno",
    "Color": "Color",
    "Opacity": "Opacidad",
    "Border": "Borde",
    "Width": "Ancho",
    "Label": "Etiqueta",
    "Text": "Texto",
    "Font": "Fuente",
    "Size": "Tamaño",
    "Bold": "Negrita",
    "Italic": "Cursiva",
    "Bg Color": "Color Fondo",
    "Offset X": "Desp. X",
    "Offset Y": "Desp. Y",
    "Geometry": "Geometría",
    "Radius (m)": "Radio (m)",
    "Width (m)": "Ancho (m)",
    "Height (m)": "Alto (m)",
    "Rotation": "Rotación",
    "SVG Fill": "Relleno SVG",
    "Browse\u2026": "Examinar\u2026",
    "Clear": "Limpiar",
    "No file selected": "Sin archivo seleccionado",
    "Toggle coordinate grid (precision move)": "Activar cuadrícula de coordenadas (mover con precisión)",
    "Rotate zone (click zone, then \u2191/\u2193 to rotate 1\u00b0 at a time)": "Rotar zona (clic en zona, luego \u2191/\u2193 para rotar 1\u00b0)",
    "Form Designer": "Diseñador de Formularios",
    "Form Designer\u2026": "Diseñador de Formularios\u2026",
    "Forms": "Formularios",
    "Form": "Formulario",
    "Design": "Diseño",
    "--- none ---": "--- ninguno ---",
    "Fill Form...": "Rellenar Formulario...",
    "Fill Form…": "Rellenar Formulario…",
    "Open Form Designer...": "Abrir Diseñador de Formularios...",
    "No forms defined. Use Data > Form Designer to create one.": (
        "Sin formularios definidos. Use Datos > Diseñador de Formularios para crear uno."
    ),
    "+ General Info": "+ Info General",
    "Insert a pre-built General Information form with common fields": (
        "Insertar un formulario de Información General predefinido con campos comunes"
    ),
    "General Information": "Información General",
    "Standard general-purpose information form for zones and keypoints.": (
        "Formulario de información general para zonas y marcadores."
    ),
    "Active": "Activo",
    "Inactive": "Inactivo",
    "Pending": "Pendiente",
    "Under Review": "En Revisión",
    "Low": "Bajo",
    "Medium": "Medio",
    "High": "Alto",
    "Critical": "Crítico",
    "Tags": "Etiquetas",
    "\ud83d\udcdd  Edit Info\u2026": "\ud83d\udcdd  Editar Info\u2026",
    "Edit Info": "Editar Info",
    "Select form:": "Seleccionar formulario:",
    "Icon": "Icono",
    "Pin": "Pin",
    "Circle": "Círculo",
    "Square": "Cuadrado",
    "Diamond": "Diamante",
    "Star": "Estrella",
    "Custom\u2026": "Personalizado\u2026",
    "Choose Icon": "Elegir Icono",
    "New Form": "Nuevo Formulario",
    "Add Field": "Añadir Campo",
    "+ Add Field": "+ Añadir Campo",
    "New Field": "Nuevo Campo",
    "Remove Field": "Eliminar Campo",
    "Field Label": "Etiqueta del Campo",
    "Field Type": "Tipo de Campo",
    "Type": "Tipo",
    "Status": "Estado",
    "Priority": "Prioridad",
    "Fields": "Campos",
    "Default value": "Valor por defecto",
    "Options (one per line):": "Opciones (una por línea):",
    "Required": "Obligatorio",
    "Default Value": "Valor por Defecto",
    "Target": "Destino",
    "Zone & Keypoint": "Zona y Punto de Interés",
    "Form Properties": "Propiedades del Formulario",
    "Field Editor": "Editor de Campo",
    "Default": "Por Defecto",
    "Move field up": "Subir campo",
    "Move field down": "Bajar campo",
    "Delete form '{name}'? This cannot be undone.": "¿Eliminar formulario '{name}'? No se puede deshacer.",
    "Required Field": "Campo Obligatorio",
    "Field '{label}' is required.": "El campo '{label}' es obligatorio.",
    "* Required fields": "* Campos obligatorios",
    "+ New Form": "+ Nuevo Formulario",
    "Delete": "Eliminar",
    "Title": "Título",
    "Subtitle": "Subtítulo",
    "Notes": "Notas",
    "URL": "URL",
    "Pin Color": "Color Pin",
    "Pin Size": "Tamaño Pin",
    "Latitude": "Latitud",
    "Longitude": "Longitud",
    "Font Size": "Tamaño Fuente",
    "Text Color": "Color Texto",
    "Background": "Fondo",
    "Key": "Clave",
    "Value": "Valor",
    "+ Add": "+ Añadir",
    "Remove Selected": "Eliminar Selección",
    "Source": "Fuente",
    "Bind Metadata Key": "Vincular Clave de Metadato",
    "Data Source": "Fuente de Datos",
    "Column": "Columna",
    "Filter Field": "Campo Filtro",
    "Filter Value": "Valor Filtro",
    "Aggregate": "Agregar",
    "Clear Binding": "Eliminar Vínculo",
    "— none —": "— ninguno —",
    "(optional) e.g. zone_name": "(opcional) ej. nombre_zona",
    "Use {{element.name}} or {{element.id}} as dynamic filter values.": "Usa {{element.name}} o {{element.id}} como valores de filtro dinámicos.",
    "Double-click Source column to bind a key to a data source": "Doble clic en columna Fuente para vincular una clave a un origen de datos",
    "Select from library or choose Custom:": "Seleccionar de biblioteca o elegir Personalizado:",
    "Choose Color": "Elegir color",
    "➕ New Data Source…": "➕ Nueva fuente de datos…",

    # ── Context menu (tile_widget) ───────────────────────────────────────────
    "📝  Add Text here": "📝  Agregar Texto aquí",
    "✏  Edit…": "✏  Editar…",
    "↔  Move": "↔  Mover",
    "🏷  Move Label": "🏷  Mover etiqueta",
    "Drag to move the label. Press Esc to finish.": "Arrastra para mover la etiqueta. Pulsa Esc para terminar.",
    "📋  View Metadata…": "📋  Ver Metadatos…",
    "🗑  Remove…": "🗑  Eliminar…",

    # ── Data source dialog ───────────────────────────────────────────────────
    "Add Data Source": "Agregar Fuente de Datos",
    "Refresh": "Actualizar",
    "Mode": "Modo",
    "Interval": "Intervalo",
    "File Path": "Ruta de Archivo",
    "Sheet": "Hoja",
    "Connection": "Conexión",
    "Query": "Consulta",
    "Auth Token": "Token de Autenticación",
    "Data Path": "Ruta de Datos",
    "Host": "Host",
    "Port": "Puerto",
    "Database": "Base de datos",
    "User": "Usuario",
    "Password": "Contraseña",
    "Table": "Tabla",
    "Filter": "Filtro",
    "Sheet name or index (default: 0)": "Nombre de hoja o índice (por defecto: 0)",

    # ── Layers panel ─────────────────────────────────────────────────────────
    "+ Layer": "+ Capa",
    "Add a new layer": "Añadir nueva capa",
    "Export Layer CSV…": "Exportar Capa a CSV…",
    "Export elements of the selected layer to CSV": "Exportar elementos de la capa seleccionada a CSV",
    "🗑  Remove Layer…": "🗑  Eliminar Capa…",
    "Cannot Remove": "No se puede eliminar",
    "The 'Default' layer cannot be removed.": "La capa 'Default' no se puede eliminar.",
    "🎯  Go to": "🎯  Ir a",
    "🔄  Update": "🔄  Actualizar",
    "📊 Data Layers": "📊 Capas de Datos",

    # ── Data Sources panel ───────────────────────────────────────────────────
    "just now": "ahora mismo",
    "{m}m ago": "hace {m}m",
    "Connecting…": "Conectando…",
    "Error": "Error",
    "Connected": "Conectado",
    "{n} rows": "{n} filas",
    "Not refreshed": "Sin actualizar",
    "Never refreshed  [{mode}]": "Sin actualizar  [{mode}]",
    "⟳ Refresh": "⟳ Actualizar",
    "⟳ Connecting…": "⟳ Conectando…",
    "🎯 Fly to": "🎯 Ir a",
    "Zoom map to the extent of this data source": "Enfocar mapa en la extensión de esta fuente de datos",
    "Refreshing data source…": "Actualizando fuente de datos…",
    "{n} rows loaded in {ms} ms": "{n} filas cargadas en {ms} ms",

    # ── Delimitation dialog ──────────────────────────────────────────────────
    "Set Delimitation": "Fijar Delimitación",
    "Current delimitation:": "Delimitación actual:",
    "Search for a city, province, country, etc.:": "Buscar ciudad, provincia, país, etc.:",

    "Please select a result first.": "Seleccione primero un resultado.",

    # ── Dynamic Zone / multi-select ────────────────────────────────────────────────
    "Dynamic Zone": "Zona Dinámica",
    "No elements found inside Dynamic Zone.": "No se encontraron elementos dentro de la Zona Dinámica.",
    "{n} element(s) inside the Dynamic Zone.": "{n} elemento(s) dentro de la Zona Dinámica.",

    # ── GeoJSON / CSV export ────────────────────────────────────────────────────
    "Export GeoJSON": "Exportar GeoJSON",
    "Export GeoJSON…": "Exportar GeoJSON…",
    "Export Elements CSV": "Exportar Elementos a CSV",
    "CSV Exported": "CSV exportado",
    "Exported": "Exportados",
    "zone(s)": "zona(s)",
    "keypoint(s)": "punto(s) de interés",
    "to": "en",

    # ── main_window.py dialog titles / messages ──────────────────────────────
    "Open Project": "Abrir proyecto",
    "Save Project As": "Guardar proyecto como",
    "Open Failed": "Error al abrir",
    "Save Failed": "Error al guardar",
    "Import GeoJSON": "Importar GeoJSON",
    "Import Failed": "Error al importar",
    "Export Data Backup": "Exportar copia de seguridad",
    "Backup Exported": "Copia exportada",
    "Backup saved to:\n{path}\n\nCopy this file to transfer your project to another PC.": (
        "Copia guardada en:\n{path}\n\nCopie este archivo para transferir su proyecto a otro PC."
    ),
    "Export Failed": "Error al exportar",
    "Import Data Backup": "Importar copia de seguridad",
    "Backup imported successfully.": "Copia importada correctamente.",
    "Print Error": "Error al imprimir",
    "Save Bookmark": "Guardar marcador",
    "Bookmark name:": "Nombre del marcador:",
    "Add Layer": "Añadir capa",
    "Layer name:": "Nombre de la capa:",
    "Active layer": "Capa activa",
    "Rename Layer": "Renombrar capa",
    "Rename Layer…": "Renombrar capa…",
    "Rename layer": "Renombrar capa",
    "✏  Set as active layer": "✏  Usar como capa activa",
    "✏ Drawing on layer: {layer}": "✏ Dibujando en la capa: {layer}",
    "Click a layer name to draw on it": "Haz clic en el nombre de una capa para dibujar en ella",
    "Active layer: new elements are added here": "Capa activa: aquí se añaden los elementos nuevos",
    "Click a layer to make it active; checkboxes show or hide; right-click for actions": "Haz clic en una capa para activarla; las casillas muestran u ocultan; clic derecho para acciones",
    "New elements will be added to layer '{layer}'.": "Los elementos nuevos se añadirán a la capa '{layer}'.",
    "Moved {n} element(s) to layer '{layer}'.": "{n} elemento(s) movido(s) a la capa '{layer}'.",
    "That layer is hidden.": "Esa capa está oculta.",
    "Duplicate Layer": "Capa duplicada",
    "A layer named '{name}' already exists.": "Ya existe una capa llamada '{name}'.",
    "Delimitation cleared.": "Delimitación eliminada.",
    "Confirm Remove": "Confirmar eliminación",
    "Remove '{name}'?": "¿Eliminar '{name}'?",
    "🗑  Delete {n} element(s)": "🗑  Eliminar {n} elemento(s)",
    "⬠  Create Polygon Zone": "⬠  Crear zona polígono",

    # ── Metadata view dialog ─────────────────────────────────────────────────
    "No metadata entries for this element.": "Sin entradas de metadatos para este elemento.",
    "Close": "Cerrar",
    "Copy All": "Copiar Todo",
    "Copied to clipboard.": "Copiado al portapapeles.",

    # ── Map Composer dialog ──────────────────────────────────────────────────
    "Map Composer": "Compositor de Mapa",
    "Page && Zoom": "Página y Zoom",
    "Legend": "Leyenda",
    "Title Block": "Bloque de Título",
    "Info Box": "Cuadro de Info",
    "Cancel": "Cancelar",
    "Yes": "Sí",
    "No": "No",
    "🖶  Print…": "🖶  Imprimir…",
    "📄  Export PDF": "📄  Exportar PDF",
    "Capture Zoom": "Zoom Captura",
    "Show legend overlay on output": "Mostrar leyenda en salida",
    "Legend Title": "Título de Leyenda",
    "Zones (uncheck to hide, edit Display Label to rename):": "Zonas (desmarcar para ocultar, editar Etiqueta para renombrar):",
    "Layer": "Capa",
    "Display Label": "Etiqueta Mostrada",
    "Show architectural title block on output": "Mostrar bloque de título arquitectónico en salida",
    "Project Name": "Nombre del Proyecto",
    "Description": "Descripción",
    "Drawn by": "Dibujado por",
    "Checked by": "Verificado por",
    "Revision": "Revisión",
    "Scale": "Escala",
    "Show info box overlay on output": "Mostrar cuadro de info en salida",
    "Text block (appears in the info box):": "Bloque de texto (aparece en el cuadro de info):",
    "Author": "Autor",
    "Date": "Fecha",
    "Output File  (required for Export PDF)": "Archivo de Salida  (requerido para Exportar PDF)",
    "Choose output .pdf path…": "Elegir ruta del archivo .pdf de salida…",

    # ── Extension library / manager ──────────────────────────────────────────
    "Duplicate": "Duplicar",
    "Preview": "Vista previa",
    "Data Reference": "Referencia de datos",
    "Show MerekaiBIMAP_DATA fields and JavaScript examples": "Mostrar campos MerekaiBIMAP_DATA y ejemplos JavaScript",
    "MerekaiBIMAP_DATA Reference": "Referencia de MerekaiBIMAP_DATA",
    "Copy JavaScript Example": "Copiar ejemplo JavaScript",
    "Available fields": "Campos disponibles",
    "JavaScript": "JavaScript",
    "Contents": "Contenido",
    "or": "o",
    "Object UUID": "UUID del objeto",
    "Object name": "Nombre del objeto",
    "Object group": "Grupo del objeto",
    "Map layer": "Capa del mapa",
    "Visible custom metadata": "Metadatos personalizados visibles",
    "All metadata and object attributes": "Todos los metadatos y atributos del objeto",
    "Geometry type and coordinates": "Tipo de geometría y coordenadas",
    "Keypoint information card": "Tarjeta de información del marcador",
    "Common object attributes": "Atributos comunes del objeto",
    "and": "y",
    "JavaScript examples": "Ejemplos JavaScript",
    "Tip": "Consejo",
    "Use attributes for dimensions, hidden derived values, and object defaults.": "Usa attributes para dimensiones, valores derivados ocultos y valores predeterminados del objeto.",
    "Apply from Library": "Aplicar desde Biblioteca",
    "From Library…": "Desde Biblioteca…",
    "HTML content is required.": "El contenido HTML es obligatorio.",
    "Sample Element": "Elemento de ejemplo",
    "Sample Group": "Grupo de ejemplo",
    "Sample Layer": "Capa de ejemplo",
    "Open Data Viewer": "Abrir Visor de Datos",
    "Confirm Delete": "Confirmar Eliminación",
    "✏\u2002Custom (open editor)": "✏\u2002Personalizado (abrir editor)",
    "Reload": "Recargar",
    "— Apply Preset —": "— Aplicar Preajuste —",

    # ── Preferences dialog ───────────────────────────────────────────────────
    "Preferences…": "Preferencias…",
    "Preferences": "Preferencias",
    "General": "General",
    "Map": "Mapa",
    "Cache": "Caché",
    "Appearance": "Apariencia",
    "Advanced": "Avanzado",
    "Autosave interval": "Intervalo de autoguardado",
    "Autosave interval in seconds (10–600)": "Intervalo de autoguardado en segundos (10–600)",
    "Undo stack limit": "Límite de historial deshacer",
    "Maximum number of undo steps (10–500)": "Número máximo de pasos deshacer (10–500)",
    "On startup": "Al iniciar",
    "Empty project": "Proyecto vacío",
    "Reopen last project": "Reabrir último proyecto",
    "Default zoom": "Zoom predeterminado",
    "Default latitude": "Latitud predeterminada",
    "Default longitude": "Longitud predeterminada",
    "Show Markers": "Mostrar Marcadores",
    "Show Data Sources": "Mostrar Fuentes de Datos",
    "Show scale bar": "Mostrar barra de escala",
    "Show north arrow": "Mostrar flecha norte",
    "Grid size": "Tamaño de cuadrícula",
    "Fine (0.5×)": "Fina (0.5×)",
    "Normal (1×)": "Normal (1×)",
    "Coarse (2×)": "Gruesa (2×)",
    "Very Coarse (4×)": "Muy gruesa (4×)",
    "Max tile cache size": "Tamaño máximo de caché",
    "Tile expiry": "Caducidad de mosaicos",
    " days": " días",
    "Cache size and expiry take effect on next launch.": "El tamaño y caducidad de caché se aplican al próximo inicio.",
    "Clear cache now": "Limpiar caché ahora",
    "Current size": "Tamaño actual",
    "Theme settings are not yet available.\nThis page is reserved for a future release.": (
        "Los ajustes de tema aún no están disponibles.\nEsta página está reservada para una versión futura."
    ),
    "Projects folder": "Carpeta de proyectos",
    "(default)": "(predeterminado)",
    "Choose folder": "Elegir carpeta",
    "Reset all to defaults": "Restablecer todo a valores predeterminados",
    "Reset all preferences to their default values?": "¿Restablecer todas las preferencias a sus valores predeterminados?",

    # ── Live Feeds — Preferences page ───────────────────────────────────────
    "Live Feeds": "Feeds en Vivo",
    "live_network_timeout": "Tiempo de espera de red",
    "live_timeout_tip": "Segundos antes de que falle una solicitud de feed (1–60)",
    "live_max_markers": "Marcadores máximos",
    "live_trail_default": "Longitud de historial predeterminada",
    "live_follow_fastest": "Centrar mapa en el marcador más rápido",
    "live_show_error_badge": "Mostrar errores de feed en la barra de estado",
    "trail_off": "Desactivado",

    # ── Live Feed layer dialog ───────────────────────────────────────────────
    "add_live_feed": "Agregar Feed en Vivo",
    "edit_live_feed": "Editar Feed en Vivo",
    "manage_live_feeds": "Gestionar Feeds en Vivo",
    "tab_feed": "Feed",
    "tab_style": "Estilo",
    "quick_start": "Inicio rápido",
    "preset_choose": "— Elegir preset —",
    "feed_name": "Nombre",
    "feed_name_placeholder": "p.ej. Autobuses en tiempo real",
    "feed_url": "URL del Feed",
    "poll_interval": "Intervalo de actualización",
    "auth_header": "Cabecera de autenticación",
    "lat_field": "Campo latitud",
    "lon_field": "Campo longitud",
    "label_field": "Campo etiqueta",
    "test_connection": "Probar conexión",
    "test_preview_placeholder": "El JSON de respuesta aparecerá aquí…",
    "preview": "Vista previa",
    "icon_type": "Tipo de icono",
    "icon_color": "Color del icono",
    "icon_size": "Tamaño del icono",
    "trail_length": "Longitud del rastro",
    "visible": "Visible",
    "enter_url_first": "Ingrese primero la URL del feed.",
    "connecting": "Conectando…",
    "network_unavailable": "Módulo de red no disponible.",
    "unnamed_feed": "Feed sin nombre",
    "pick_color": "Elegir color",
    "Invalid URL": "URL no válida",
    "URL must start with http:// or https://": "La URL debe comenzar con http:// o https://",

    # ── Live Layers panel ────────────────────────────────────────────────────
    "edit": "Editar",
    "pause": "Pausar",
    "resume": "Reanudar",
    "remove": "Eliminar",
    "remove_live_feed": "Eliminar Feed en Vivo",
    "confirm_remove_live_feed": "¿Eliminar este feed en vivo?",
    # ── Keypoint → Zone conversion ──────────────────────────────────────────
    "\u2b21  Convert to Zone by Color\u2026": "\u2b21  Convertir a Zona por Color\u2026",
    "Convert to Zone by Color": "Convertir a Zona por Color",
    "Color tolerance (0 = exact match, 100 = all colors):": (
        "Tolerancia de color (0 = exacto, 100 = todos los colores):"
    ),

    # ── Offline map dialog ───────────────────────────────────────────────────
    "Offline Map…": "Mapa sin conexión…",
    "🗺  Work Offline — Save Map Region…": "🗺  Trabajar sin conexión — Guardar región del mapa…",
    "Work Offline — Save Map Region": "Trabajar sin conexión — Guardar región del mapa",
    "Bounding Box": "Área de cobertura",
    "Lat min (South):": "Lat mín (Sur):",
    "Lat max (North):": "Lat máx (Norte):",
    "Lon min (West):": "Lon mín (Oeste):",
    "Lon max (East):": "Lon máx (Este):",
    "Use Current View": "Usar vista actual",
    "Zoom Levels": "Niveles de zoom",
    "Min zoom:": "Zoom mín:",
    "Max zoom:": "Zoom máx:",
    "Estimate Tile Count": "Estimar número de teselas",
    "Invalid bounds or zoom range": "Límites o rango de zoom no válidos",
    " ⚠ exceeds limit — reduce zoom or area": " ⚠ supera el límite — reduzca el zoom o el área",
    " (large — may take a while)": " (grande — puede tardar un momento)",
    "tiles": "teselas",
    "⬇  Download && Cache Tiles": "⬇  Descargar y guardar teselas",
    "Cancel Download": "Cancelar descarga",
    "Invalid Region": "Región no válida",
    "Please check bounds and zoom levels.": "Compruebe los límites y niveles de zoom.",
    "Region Too Large": "Región demasiado grande",
    "This region requires {count} tiles, which exceeds the safety limit of {limit}.\n"
    "Reduce the area or zoom range and try again.": (
        "Esta región requiere {count} teselas, lo que supera el límite de {limit}.\n"
        "Reduzca el área o el rango de zoom e inténtelo de nuevo."
    ),
    "Start Download?": "¿Iniciar descarga?",
    "Download {count} tiles for offline use?\n\nTiles already in cache will be skipped.": (
        "¿Descargar {count} teselas para uso sin conexión?\n\nLas teselas ya en caché se omitirán."
    ),
    "Downloading {done} / {total} tiles…": "Descargando {done} / {total} teselas…",
    "Cancelling…": "Cancelando…",
    "Done — {downloaded} tiles downloaded, {skipped} already cached / skipped.": (
        "Listo — {downloaded} teselas descargadas, {skipped} ya en caché / omitidas."
    ),

    # ── Sensors wizard ───────────────────────────────────────────────────────
    "Add sensors…": "Añadir sensores…",
    "Add sensors": "Añadir sensores",
    "Connect markers to real sensors (SQL or REST) with live values and history": "Conecta marcadores con sensores reales (SQL o REST) con valores en vivo e histórico",
    "Sensor history…": "Histórico del sensor…",
    "📈  Sensor history…": "📈  Histórico del sensor…",
    "Sensor history": "Histórico del sensor",
    "Show the history of the selected marker's sensor": "Muestra el histórico del sensor del marcador seleccionado",
    "{n} markers connected to '{name}'.": "{n} marcadores conectados a «{name}».",
    "This marker has no sensor. Use External Data → Add sensors…": "Este marcador no tiene sensor. Usa Datos externos → Añadir sensores…",
    "Select a marker first.": "Selecciona primero un marcador.",
    "1. Data source": "1. Fuente de datos",
    "Where do the sensor readings live? A database or a web API (REST/JSON). For MQTT, LoRa or Modbus, store them with Node-RED / Telegraf and read them here.": "¿Dónde están las lecturas de los sensores? En una base de datos o una API web (REST/JSON). Para MQTT, LoRa o Modbus, guárdalas con Node-RED / Telegraf y léelas aquí.",
    "Sensors": "Sensores",
    "SQL database (Postgres, TimescaleDB, MySQL, SQL Server, SQLite…)": "Base de datos SQL (Postgres, TimescaleDB, MySQL, SQL Server, SQLite…)",
    "Query (latest readings)": "Consulta (últimas lecturas)",
    "e.g. data.items (empty if the JSON is already a list)": "p. ej. data.items (vacío si el JSON ya es una lista)",
    "List path in the JSON": "Ruta de la lista en el JSON",
    "Token": "Token",
    "Bearer token (optional)": "Token Bearer (opcional)",
    "Refresh every": "Actualizar cada",
    "Test connection": "Probar conexión",
    "✗ The source answered but returned no rows.": "✗ La fuente respondió pero no devolvió filas.",
    "✓ {n} rows, {c} columns.": "✓ {n} filas, {c} columnas.",
    "2. Columns": "2. Columnas",
    "Tell BIMAP which column identifies the sensor, which holds the reading and (optionally) the timestamp.": "Indica a BIMAP qué columna identifica el sensor, cuál contiene la lectura y (opcionalmente) la marca de tiempo.",
    "Sensor-id column": "Columna del id de sensor",
    "Value column": "Columna del valor",
    "Timestamp column": "Columna de fecha/hora",
    "Label on the marker": "Etiqueta en el marcador",
    "Unit": "Unidad",
    "What to show": "Qué mostrar",
    "e.g. Temperature": "p. ej. Temperatura",
    "Latest value": "Último valor",
    "First value": "Primer valor",
    "Average": "Media",
    "Sum (counter)": "Suma (contador)",
    "Number of readings": "Número de lecturas",
    "3. Markers": "3. Marcadores",
    "Pick the markers that represent a sensor and choose which sensor each one is. Markers whose name equals a sensor id are matched automatically.": "Elige los marcadores que representan un sensor y cuál es cada uno. Los marcadores cuyo nombre coincide con un id de sensor se emparejan automáticamente.",
    "Use": "Usar",
    "Sensor id": "Id de sensor",
    "(unnamed)": "(sin nombre)",
    "{n} sensors found in the source.": "{n} sensores encontrados en la fuente.",
    "This project has no markers yet. Finish anyway and bind them later, or cancel, place the markers, and run the wizard again.": "Este proyecto aún no tiene marcadores. Finaliza igualmente y enlázalos después, o cancela, coloca los marcadores y vuelve a ejecutar el asistente.",
    "4. History": "4. Histórico",
    "The app is not always open, so choose where the history comes from.": "La app no está siempre abierta, así que elige de dónde viene el histórico.",
    "Only the latest value": "Solo el último valor",
    "Read the history from the source (recommended: no gaps while BIMAP is closed)": "Leer el histórico de la fuente (recomendado: sin huecos con BIMAP cerrado)",
    "Record it here while BIMAP is open (gaps when closed)": "Registrarlo aquí mientras BIMAP está abierto (huecos al cerrarlo)",
    "List path in the JSON (optional)": "Ruta de la lista en el JSON (opcional)",
    "List path": "Ruta de la lista",
    "Time column": "Columna de tiempo",
    "Connect sensors": "Conectar sensores",
    "A connection string is required.": "Hace falta una cadena de conexión.",
    "Only SELECT queries are allowed.": "Solo se permiten consultas SELECT.",
    "Choose the sensor-id column and the value column.": "Elige la columna del id de sensor y la del valor.",
    "Choose the time and value columns of the history query.": "Elige las columnas de tiempo y valor de la consulta de histórico.",
    "The history query must be a SELECT that uses :sensor.": "La consulta de histórico debe ser un SELECT que use :sensor.",
    "The history URL must contain {sensor}.": "La URL de histórico debe contener {sensor}.",
    "No data in this range": "Sin datos en este rango",
    "Only one reading so far": "Solo hay una lectura por ahora",
    "Loading…": "Cargando…",
    "This sensor was added without history. Run Add sensors… again to enable it.": "Este sensor se añadió sin histórico. Ejecuta Añadir sensores… de nuevo para activarlo.",
    "Last {last:.4g}{u}   Min {min:.4g}   Max {max:.4g}   Avg {avg:.4g}   ({n:.0f} points)": "Último {last:.4g}{u}   Mín {min:.4g}   Máx {max:.4g}   Media {avg:.4g}   ({n:.0f} puntos)",
    "Recorded locally while BIMAP is open; gaps are expected while it is closed.": "Registrado localmente mientras BIMAP está abierto; es normal que haya huecos cuando está cerrado.",
    # ── Sensors help ─────────────────────────────────────────────────────────
    "Sensor wizard step 1 help": (
        "<h2>Paso 1 — Fuente de datos</h2><p>Indica dónde se guardan las lecturas. BIMAP las lee de una <b>base de datos</b> o de una <b>API REST</b>; no habla directamente con los sensores. Si tus dispositivos usan MQTT, LoRa o Modbus, guarda antes las lecturas con Node-RED, Telegraf o tu plataforma IoT y conecta aquí esa base de datos o API.</p><p><b>SQL.</b> Ejemplos de cadena de conexión:</p><ul><li><code>postgresql+psycopg2://usuario:clave@host:5432/iot</code></li><li><code>mysql+pymysql://usuario:clave@host/iot</code></li><li><code>sqlite:///C:/datos/iot.db</code></li></ul><p>La consulta debe ser un <code>SELECT</code> que devuelva <b>una fila por sensor con su última lectura</b>, por ejemplo <code>SELECT sensor_id, value, ts FROM ultimas_lecturas</code>. La contraseña se guarda en el llavero del sistema, no en el archivo del proyecto.</p><p><b>REST.</b> Indica la URL que devuelve las últimas lecturas en JSON. Si la lista está anidada, escribe su ruta (p. ej. <code>data.items</code>). El token Bearer es opcional.</p><p>Pulsa <b>Probar conexión</b>: Siguiente se activa cuando la fuente devuelve filas. <b>Actualizar cada</b> define cada cuánto se actualizan los valores mientras BIMAP está abierto.</p>"
    ),
    "Sensor wizard step 2 help": (
        "<h2>Paso 2 — Columnas</h2><p><b>Columna del id de sensor:</b> identifica cada sensor (p. ej. <code>sensor_id</code>). Se compara con el id que asignes a cada marcador.</p><p><b>Columna del valor:</b> la lectura a mostrar. <b>Columna de fecha/hora:</b> opcional; si existe se muestra en el marcador y se usa para el histórico.</p><p><b>Etiqueta / Unidad:</b> el marcador muestra <i>Etiqueta (unidad)</i>, p. ej. <i>Temperatura (°C)</i>.</p><p><b>Qué mostrar:</b> <i>Último valor</i> para medidores; <i>Suma</i> para contadores cuando la fuente devuelve incrementos; <i>Media</i> cuando varias filas comparten id de sensor.</p><p>Cada fila de la fuente debe llevar un id de sensor. La vista previa muestra las primeras filas para comprobar la elección.</p>"
    ),
    "Sensor wizard step 3 help": (
        "<h2>Paso 3 — Marcadores</h2><p>Marca los marcadores que representan un sensor y elige el id de sensor de cada uno. Un marcador cuyo <b>nombre coincide con un id de sensor</b> se empareja automáticamente; los marcadores que tenías seleccionados vienen marcados.</p><p>El id también se puede escribir a mano. Puedes terminar sin marcadores y enlazarlos después volviendo a ejecutar el asistente. Aquí no se crean marcadores: colócalos antes en el mapa.</p><p>Los valores aparecen en los metadatos del marcador (clic derecho → Ver metadatos) y se pueden usar en fichas, visores y en el PDF.</p>"
    ),
    "Sensor wizard step 4 help": (
        "<h2>Paso 4 — Histórico</h2><p>BIMAP no está siempre abierto, así que elige de dónde viene el histórico:</p><ul><li><b>Leerlo de la fuente (recomendado).</b> La base de datos o la API ya guarda el histórico, así que no hay huecos con BIMAP cerrado. SQL: un <code>SELECT</code> con el parámetro <code>:sensor</code>, p. ej. <code>SELECT ts, value FROM readings WHERE sensor_id = :sensor ORDER BY ts</code>. REST: una URL que contenga <code>{sensor}</code>. Indica los nombres de las columnas de tiempo y valor que devuelve.</li><li><b>Registrarlo aquí.</b> BIMAP guarda cada actualización en un archivo local mientras está abierto. Habrá huecos cuando esté cerrado.</li><li><b>Solo el último valor.</b> No se guarda histórico.</li></ul><p>Consulta el histórico con clic derecho en el marcador → <b>Histórico del sensor…</b>.</p>"
    ),
    "Sensor history window help": (
        "<h2>Histórico del sensor</h2><p>Muestra las lecturas del sensor del marcador a lo largo del tiempo, con el último valor, el mínimo, el máximo y la media del rango elegido.</p><p>Si el marcador tiene varios sensores, elige uno en la lista. <b>Recargar</b> vuelve a pedir los datos.</p><p>Un histórico <i>registrado en local</i> solo contiene el tiempo que BIMAP estuvo abierto. Uno <i>leído de la fuente</i> es completo si la fuente lo conserva.</p>"
    ),

    # ── Map book ─────────────────────────────────────────────────────────────
    "Generate Map Book…": "Generar libro maestro de mapa…",
    "Generate Map Book": "Generar libro maestro de mapa",
    "Split the selected zone(s) into numbered sheets with a master index": "Divide la(s) zona(s) seleccionada(s) en hojas numeradas con un índice maestro",
    "Select a zone on the map first, then choose Generate Map Book.": "Selecciona primero una zona en el mapa y luego elige Generar libro maestro de mapa.",
    "Generating map book…": "Generando libro maestro…",
    "Map book saved": "Libro maestro guardado",
    "Map book cancelled.": "Generación cancelada.",
    "Map Book": "Libro maestro",
    "Master index": "Índice maestro",
    "Paper size": "Formato de papel",
    "Automatic (fewest sheets)": "Automática (menos hojas)",
    "Landscape": "Horizontal",
    "Portrait": "Vertical",
    "landscape": "horizontal",
    "portrait": "vertical",
    "Output scale": "Escala de salida",
    "Sheet overlap": "Solape entre hojas",
    "Margin": "Margen",
    "Quality": "Calidad",
    "Skip sheets that do not touch the zone": "Omitir hojas que no tocan la zona",
    "Include master index page": "Incluir página de índice maestro",
    "Output file": "Archivo de salida",
    "Enter a valid scale, e.g. 1:5000.": "Introduce una escala válida, p. ej. 1:5000.",
    "sectors": "sectores",
    "grid": "cuadrícula",
    "pages": "páginas",
    "Each sheet covers": "Cada hoja cubre",
    "Many pages: generation will take long. Consider a smaller scale.": "Muchas páginas: la generación tardará. Considera una escala menor.",
    "Save Map Book": "Guardar libro maestro",
    "Cannot write to this folder:": "No se puede escribir en esta carpeta:",
    "The file already exists. Overwrite?": "El archivo ya existe. ¿Sobrescribir?",
    "The file already exists.": "El archivo ya existe.",
    "Save as a new file": "Guardar como archivo nuevo",
    "Overwrite": "Sobrescribir",
    "map tiles could not be downloaded.": "teselas del mapa no se pudieron descargar.",
    "The map server refused or did not answer (free servers such as OpenStreetMap limit bulk downloads). Those areas would be blank or low detail.": "El servidor del mapa las rechazó o no respondió (los servidores gratuitos como OpenStreetMap limitan las descargas masivas). Esas zonas quedarían en blanco o con poco detalle.",
    "Retry, or switch the map provider in the map settings and generate again.": "Reintenta, o cambia el proveedor de mapa en los ajustes del mapa y vuelve a generar.",
    "Retry": "Reintentar",
    "Continue anyway": "Continuar de todos modos",
    "Automatic": "Automático",
    "High — sharper, 4× more tiles": "Alto — más nítido, 4× más teselas",
    "Maximum — finest detail, 16× more tiles": "Máximo — máximo detalle, 16× más teselas",
    "Map detail": "Detalle del mapa",
    "Uses a more detailed map level so small features such as houses show clearly. Downloads more tiles.": "Usa un nivel de mapa más detallado para que los elementos pequeños, como las casas, se vean con claridad. Descarga más teselas.",
    "Title (book and legend)": "Título (libro y leyenda)",
    "Title of the book. It is also the heading of the legend.": "Título del libro. También es el encabezado de la leyenda.",
    "the book title; change it in the last step": "el título del libro; cámbialo en el último paso",
    "Index page name": "Nombre de la página de índice",
    "Name shown on the index page (and in its info strip). Leave empty for the default.": "Nombre que se muestra en la página de índice (y en su franja de información). Déjalo vacío para usar el predeterminado.",
    "of": "de",
    "map tiles of this area are already stored from a previous export.": "teselas de esta zona ya están guardadas de una exportación anterior.",
    "Use the stored tiles (fast) or download them all again (up to date, slower)?": "¿Usar las teselas guardadas (rápido) o descargarlas todas de nuevo (actualizadas, más lento)?",
    "Use stored tiles": "Usar las guardadas",
    "Download again": "Descargar de nuevo",
    "Could not open the file:": "No se pudo abrir el archivo:",
    "Could not open the folder of:": "No se pudo abrir la carpeta de:",
    "Downloading map tiles…": "Descargando teselas del mapa…",
    "tiles/s": "teselas/s",
    "left": "restantes",
    "Already stored": "Ya almacenadas",
    "Failed": "Fallidas",
    "Continue anyway?": "¿Continuar de todos modos?",
    "This scale is more detailed than the map provider offers: the map will look pixelated.": "Esta escala es más detallada que la que ofrece el proveedor de mapas: el mapa se verá pixelado.",
    "{n} pages exceeds the limit of {max}. Use a smaller scale (larger number), a bigger paper size or a smaller zone.": "{n} páginas superan el límite de {max}. Usa una escala menor (número mayor), un papel más grande o una zona más pequeña.",
    "About {n} map tiles would be downloaded (limit {max}). Use a smaller scale or lower quality.": "Se descargarían unas {n} teselas de mapa (límite {max}). Usa una escala menor o menos calidad.",
    "{n} pages: generation will take several minutes.": "{n} páginas: la generación tardará varios minutos.",
    "Up to ~{n} map tiles will be downloaded.": "Se descargarán hasta ~{n} teselas de mapa.",
    "The zone is far too large for this scale and paper ({cols} × {rows} sheets). Use a smaller scale (larger number), a bigger paper size or a smaller zone.": "La zona es demasiado grande para esta escala y papel ({cols} × {rows} hojas). Usa una escala menor (número mayor), un papel más grande o una zona más pequeña.",
    "Map Book Wizard": "Asistente de libro maestro",
    "Turn an area of your map into a numbered set of printable sheets.": "Convierte un área del mapa en un conjunto numerado de hojas imprimibles.",
    "Choose the area": "Elige el área",
    "Use a zone you drew, a searched city/province, or draw a new area.": "Usa una zona que dibujaste, una ciudad/provincia buscada, o dibuja un área nueva.",
    "Pick paper size and scale": "Elige papel y escala",
    "You see instantly how many sheets you will get. Need fewer? Use “Suggest scale”.": "Verás al instante cuántas hojas saldrán. ¿Quieres menos? Usa «Sugerir escala».",
    "Review and generate": "Revisa y genera",
    "You get one PDF: a master index page showing how the sheets are laid out, then one page per sector.": "Obtienes un PDF: una página de índice maestro con la distribución de las hojas y luego una página por sector.",
    "Don't show this introduction again": "No volver a mostrar esta introducción",
    "Tip: press the Help button at any step for guidance.": "Consejo: pulsa Ayuda en cualquier paso para obtener orientación.",
    "Step 1 · Choose the area": "Paso 1 · Elige el área",
    "Which part of the map should the book cover?": "¿Qué parte del mapa debe cubrir el libro?",
    "Zone(s) of this project": "Zona(s) de este proyecto",
    "none yet": "ninguna aún",
    "Project delimitation": "Delimitación del proyecto",
    "not set": "no definida",
    "Delimitation": "Delimitación",
    "Search a city, province or country": "Buscar una ciudad, provincia o país",
    "Search…": "Buscar…",
    "Outlines come from OpenStreetMap (Nominatim).": "Los contornos provienen de OpenStreetMap (Nominatim).",
    "Also set it as the project delimitation": "Establecerla también como delimitación del proyecto",
    "Draw a new area on the map": "Dibujar un área nueva en el mapa",
    "Polygon": "Polígono",
    "Rectangle": "Rectángulo",
    "The wizard closes and reopens when you finish drawing.": "El asistente se cierra y se reabre al terminar de dibujar.",
    "Area": "Área",
    "Tick at least one zone.": "Marca al menos una zona.",
    "Choose a place with “Search…”.": "Elige un lugar con «Buscar…».",
    "Use one of the drawing buttons.": "Usa uno de los botones de dibujo.",
    "No area selected.": "Ningún área seleccionada.",
    "Step 2 · Paper size and scale": "Paso 2 · Papel y escala",
    "The preview shows how the area is split into numbered sheets.": "La vista previa muestra cómo se divide el área en hojas numeradas.",
    "Physical paper the sheets will be printed on.": "Papel físico en el que se imprimirán las hojas.",
    "Automatic picks whichever orientation needs fewer sheets.": "Automática elige la orientación que necesite menos hojas.",
    "1:5000 means 1 cm on paper = 50 m on the ground. You can type any value.": "1:5000 significa 1 cm en papel = 50 m en el terreno. Puedes escribir cualquier valor.",
    "Not sure which scale? Let me suggest one": "¿No sabes qué escala? Te sugiero una",
    "About": "Unas",
    "sheets": "hojas",
    "Suggest scale": "Sugerir escala",
    "No standard scale fits that many sheets. Try a bigger paper size or more sheets.": "Ninguna escala estándar cabe en ese número de hojas. Prueba un papel más grande o más hojas.",
    "Block / building detail — every house and small street.": "Detalle de manzana / edificio — cada casa y calle pequeña.",
    "Street-level detail — good for urban plots and utilities.": "Detalle de calle — bueno para parcelas urbanas y servicios.",
    "Neighbourhood — streets, buildings and points of interest.": "Barrio — calles, edificios y puntos de interés.",
    "District — main streets and blocks.": "Distrito — calles principales y manzanas.",
    "Town overview — roads and districts.": "Vista de ciudad — carreteras y distritos.",
    "Region overview — general layout only.": "Vista de región — solo la distribución general.",
    "Step 3 · Review and generate": "Paso 3 · Revisa y genera",
    "Check the summary, choose where to save the PDF and press Generate.": "Revisa el resumen, elige dónde guardar el PDF y pulsa Generar.",
    "Advanced options": "Opciones avanzadas",
    "How much neighbouring sheets repeat, so nothing is cut at the edges.": "Cuánto se repiten las hojas vecinas, para que nada quede cortado en los bordes.",
    "Draft": "Borrador",
    "Standard": "Estándar",
    "Print": "Impresión",
    "Higher quality downloads more map tiles and creates a larger file.": "Más calidad descarga más teselas y crea un archivo mayor.",
    "Summary": "Resumen",
    "Paper": "Papel",
    "index": "índice",
    "Next >": "Siguiente >",
    "< Back": "< Atrás",
    "This wizard splits an area into printable sheets and builds a PDF map book.": "Este asistente divide un área en hojas imprimibles y crea un libro de mapa en PDF.",
    "Pick what the book covers. If you drew a zone, tick it in the list. Searching a city downloads its official outline. ‘Draw’ lets you sketch a new area on the map first.": "Elige qué cubre el libro. Si dibujaste una zona, márcala en la lista. Buscar una ciudad descarga su contorno oficial. «Dibujar» te permite trazar un área nueva en el mapa primero.",
    "Scale 1:5000 means 1 cm on paper = 50 m on the ground. A smaller scale (bigger number) needs fewer sheets but shows less detail. Use ‘Suggest scale’ to aim for a number of sheets.": "Escala 1:5000 significa 1 cm en papel = 50 m en el terreno. Una escala menor (número mayor) necesita menos hojas pero muestra menos detalle. Usa «Sugerir escala» para apuntar a un número de hojas.",
    "Sheets overlap slightly so nothing is cut at the edges. The PDF starts with a master index whose numbers are the page numbers of each sector.": "Las hojas se solapan un poco para que nada quede cortado en los bordes. El PDF empieza con un índice maestro cuyos números son las páginas de cada sector.",
    "Drag on the map to draw the area.": "Arrastra en el mapa para dibujar el área.",
    "Click to add points, double-click to finish the area.": "Haz clic para añadir puntos y doble clic para terminar el área.",
    "The Map Book wizard reopens afterwards.": "El asistente de libro maestro se reabrirá después.",
    "Open PDF": "Abrir PDF",
    "Show in folder": "Mostrar en carpeta",
    "Generate": "Generar",
    "Sector": "Sector",
    "Page": "Página",
    "Sheets": "Hojas",
    # ── New Project wizard / symbol library ──────────────────────────────────
    "What kind of project are you starting?": "¿Qué tipo de proyecto vas a empezar?",
    "Each type installs layers, technical symbols, line styles and data forms so you can start mapping straight away.": "Cada tipo instala capas, símbolos técnicos, estilos de línea y formularios de datos para que puedas empezar a mapear de inmediato.",
    "{layers} layers · {symbols} symbols · {styles} line/area styles · {forms} forms": "{layers} capas · {symbols} símbolos · {styles} estilos de línea/área · {forms} formularios",
    "Symbol pack": "Paquete de símbolos",
    "Project details": "Datos del proyecto",
    "Name the project, choose where the map opens and what to install.": "Pon nombre al proyecto, elige dónde se abre el mapa y qué instalar.",
    "Project name": "Nombre del proyecto",
    "Use current map view": "Usar la vista actual del mapa",
    "Starting view": "Vista inicial",
    "Zoom": "Zoom",
    "Install in the new project": "Instalar en el nuevo proyecto",
    "Layers (colour-coded by network / theme)": "Capas (con color por red / temática)",
    "Technical symbol palette": "Paleta de símbolos técnicos",
    "Line and area style presets": "Estilos predefinidos de líneas y áreas",
    "Data-collection forms": "Formularios de toma de datos",
    "Symbols link to forms and layers, so keep all of them for the best result.": "Los símbolos se enlazan con formularios y capas, así que conserva todo para el mejor resultado.",
    "Ready to create": "Listo para crear",
    "Review what will be created, then press Create.": "Revisa lo que se va a crear y pulsa Crear.",
    "Start view": "Vista inicial",
    "Symbols": "Símbolos",
    "Style presets": "Estilos predefinidos",
    "Find the symbols in a marker's Properties → Icon → Symbols…, and the line/area styles in the style-preset menu.": "Encuentra los símbolos en Propiedades de un marcador → Icono → Símbolos…, y los estilos de línea/área en el menú de estilos predefinidos.",
    "Create": "Crear",
    "Choose Symbol": "Elegir símbolo",
    "Project palette": "Paleta del proyecto",
    "All symbols": "Todos los símbolos",
    "Search symbols...": "Buscar símbolos...",
    "Symbols…": "Símbolos…",
    "Technical symbols and the project's symbol palette": "Símbolos técnicos y paleta de símbolos del proyecto",
    # ── Palette / presets ────────────────────────────────────────────────────
    "Palette": "Paleta",
    "Show Palette": "Mostrar paleta",
    "Search presets...": "Buscar predefinidos...",
    "New…": "Nuevo…",
    "From selection": "Desde la selección",
    "Save the selected marker as a type": "Guardar el marcador seleccionado como tipo",
    "Edit…": "Editar…",
    "On map": "En el mapa",
    "Choose the form and viewer of the selected marker": "Elegir el formulario y el visor del marcador seleccionado",
    "Configure…": "Configurar…",
    "Edit code…": "Editar código…",
    "Form and viewer": "Formulario y visor",
    "How the element's data is shown": "Cómo se muestran los datos del elemento",
    "New form…": "Nuevo formulario…",
    "New marker…": "Nuevo marcador…",
    "New viewer…": "Nuevo visor…",
    "Plain marker": "Marcador simple",
    "Preview viewer": "Vista previa del visor",
    "Ready-made: {name}": "Listo para usar: {name}",
    "The questions asked about this element": "Las preguntas que se hacen sobre este elemento",
    "Marker Catalogue": "Biblioteca de marcadores",
    "Search all types...": "Buscar en todos los tipos...",
    "In this project": "En este proyecto",
    "Generic point": "Punto genérico",
    "New type…": "Nuevo tipo…",
    "Line": "Línea",
    "Types": "Biblioteca",
    "Zone styles": "Estilos de zona",
    "Get preset packs…": "Obtener paquetes de predefinidos…",
    "Drag onto the map. Double-click to place several in a row (Esc to stop). Drop a style on a zone or line to apply it.": "Arrastra al mapa. Doble clic para colocar varios seguidos (Esc para parar). Suelta un estilo sobre una zona o línea para aplicarlo.",
    "All sections": "Todas las secciones",
    "Add marker type": "Añadir marcador a la biblioteca",
    "Edit marker type": "Editar marcador de la biblioteca",
    "Delete marker type": "Eliminar marcador de la biblioteca",
    "Duplicate marker type": "Duplicar marcador de la biblioteca",
    "Place on map": "Colocar en el mapa",
    "Add style preset": "Añadir estilo predefinido",
    "Edit style preset": "Editar estilo predefinido",
    "Delete style preset": "Eliminar estilo predefinido",
    "Add preset packs": "Añadir paquetes de predefinidos",
    "Get Preset Packs": "Obtener paquetes de predefinidos",
    "Everything in the selected packs is already in this project.": "Todo lo de los paquetes seleccionados ya está en este proyecto.",
    "Drop a style onto a zone or line to apply it.": "Suelta el estilo sobre una zona o línea para aplicarlo.",
    "Click on the map to place '{name}'. Press Esc to stop.": "Haz clic en el mapa para colocar «{name}». Pulsa Esc para parar.",
    "Select a zone or line first, or drag the style onto one.": "Selecciona antes una zona o línea, o arrastra el estilo sobre una.",
    "Edit Marker Type": "Configurar marcador",
    "New Marker Type": "Nuevo marcador",
    "e.g. Fire hydrant": "p. ej. Hidrante",
    "Choose symbol…": "Elegir símbolo…",
    "Section in the palette (default: the layer)": "Sección en la paleta (por defecto: la capa)",
    "(none)": "(ninguno)",
    "Symbol": "Símbolo",
    "Palette section": "Sección de la paleta",
    "Attribute": "Atributo",
    "Add attribute": "Añadir atributo",
    "Remove attribute": "Quitar atributo",
    "Attributes pre-filled on every marker of this type": "Atributos que se rellenan en cada marcador de este tipo",
    "Please enter a name.": "Introduce un nombre.",
    "Edit Style Preset": "Editar estilo predefinido",
    "New Style Preset": "Nuevo estilo predefinido",
    "0 = line style (no fill); above 0 = area style": "0 = estilo de línea (sin relleno); mayor que 0 = estilo de área",
    "Line width": "Grosor de línea",
    "Line style": "Tipo de línea",
    "Fill opacity": "Opacidad de relleno",
    "Hatch": "Trama",
    "A style preset with that name already exists.": "Ya existe un estilo predefinido con ese nombre.",
    "{n} of {total} marker types already in this project": "{n} de {total} tipos de marcador ya están en este proyecto",
    "Packs only add what is missing — nothing in your project is replaced.": "Los paquetes solo añaden lo que falta: no se reemplaza nada de tu proyecto.",
    "Add selected packs": "Añadir paquetes seleccionados",
    "Search markers...": "Buscar marcadores...",
    "Renumber": "Renumerar",
    "Renumber the numbered markers 1, 2, 3… keeping their order": "Renumera los marcadores numerados 1, 2, 3… manteniendo su orden",
    "Delete the selected marker": "Eliminar el marcador seleccionado",
    "Go to marker": "Ir al marcador",
    "Renumber markers": "Renumerar marcadores",
    "Hidden on the map": "Oculto en el mapa",
    # ── Legend ───────────────────────────────────────────────────────────────
    "Lines": "Líneas",
    "Zones": "Zonas",
    "+{n} more": "+{n} más",
    "The legend is empty: every entry is hidden or there is nothing on the map.": "La leyenda está vacía: todas las entradas están ocultas o no hay nada en el mapa.",
    "Step 3 · Legend": "Paso 3 · Leyenda",
    "Step 3 · Legend and north arrow": "Paso 3 · Leyenda y símbolo de norte",
    "The legend is built from your map and drawn on every sheet. Pick what it lists, and where the legend and the north symbol go.": "La leyenda se construye a partir de tu mapa y se dibuja en cada hoja. Elige qué incluye y dónde van la leyenda y el símbolo de norte.",
    "Show a true-north symbol on every sheet": "Mostrar el símbolo de norte verdadero en cada hoja",
    "North arrow": "Símbolo de norte",
    "The legend is built from your map and drawn on every sheet. Pick what it lists and where it goes.": "La leyenda se construye a partir de tu mapa y se dibuja en cada hoja. Elige qué incluye y dónde va.",
    "Add a legend to the map book": "Añadir una leyenda al libro de mapas",
    "Legend title": "Título de la leyenda",
    "Position on the map": "Posición en el mapa",
    "On each sheet, list only what appears on that sheet": "En cada hoja, listar solo lo que aparece en esa hoja",
    "Keeps the legend short. The master index always shows everything.": "Mantiene la leyenda corta. El índice maestro siempre muestra todo.",
    "Also add a full legend page at the end": "Añadir también una página con la leyenda completa al final",
    "Nothing to show yet — your project has no zones or markers. Add some, or continue without a legend.": "Aún no hay nada que mostrar: tu proyecto no tiene zonas ni marcadores. Añade alguno o continúa sin leyenda.",
    "none": "ninguna",
    "Step 4 · Review and generate": "Paso 4 · Revisar y generar",
    "The legend is generated from your map: zones and lines grouped by style, markers grouped by symbol. Untick entries to hide them, edit a label to rename it, and choose a corner. With ‘only what appears on that sheet’ every sheet lists just its own entries; the master index shows everything.": "La leyenda se genera a partir de tu mapa: zonas y líneas agrupadas por estilo, marcadores agrupados por símbolo. Desmarca entradas para ocultarlas, edita una etiqueta para renombrarla y elige una esquina. Con «solo lo que aparece en esa hoja» cada hoja lista únicamente sus entradas; el índice maestro muestra todo.",
    "Set up the legend": "Configura la leyenda",
    "Choose what the legend lists, rename entries and pick its corner. It is drawn on every sheet, listing only what appears there.": "Elige qué lista la leyenda, renombra entradas y escoge su esquina. Se dibuja en cada hoja con lo que aparece en ella.",
    "Entries — untick to leave one out, edit a label to rename it:": "Entradas: desmarca para excluir una, edita la etiqueta para renombrarla:",
    "Show": "Mostrar",
    "Items": "Elementos",
    "Select all": "Seleccionar todo",
    "Select none": "Quitar selección",
    "top left": "arriba izquierda",
    "top right": "arriba derecha",
    "bottom left": "abajo izquierda",
    "bottom right": "abajo derecha",
    "entries": "entradas",
    "Every entry is unticked — the legend will not be drawn.": "Todas las entradas están desmarcadas: no se dibujará la leyenda.",
    "Top left": "Arriba izquierda",
    "Top right": "Arriba derecha",
    "Bottom left": "Abajo izquierda",
    "Bottom right": "Abajo derecha",
    "plus a legend page": "más una página de leyenda",
    "The preview shows the whole legend; with “only what appears on that sheet” each sheet may list fewer entries.": "La vista previa muestra la leyenda completa; con «solo lo que aparece en esa hoja» cada hoja puede listar menos entradas.",
    "Preview of one sheet": "Vista previa de una hoja",
    "legend": "leyenda",
    "The legend is built from what is on your map: zones and lines grouped by style, and markers grouped by symbol. Untick an entry to leave it out or edit its label to rename it.": "La leyenda se construye con lo que hay en tu mapa: zonas y líneas agrupadas por estilo y marcadores agrupados por símbolo. Desmarca una entrada para excluirla o edita su etiqueta para renombrarla.",
    "Nothing to show yet — draw zones or place markers to build a legend.": "Aún no hay nada que mostrar: dibuja zonas o coloca marcadores para crear una leyenda.",
    "Explore open data…": "Explorar datos abiertos…",
    "Explore open data": "Explorar datos abiertos",
    "Advanced…": "Avanzado…",
    "Your own sources, live feeds, OGC catalogues and source packs": "Fuentes propias, feeds en vivo, catálogos OGC y paquetes de fuentes",
    "What do you want to see on your map?": "¿Qué quieres ver en tu mapa?",
    "My plot": "Mi parcela",
    "Countryside": "Campo",
    "Europe": "Europa",
    "Earthquakes": "Terremotos",
    "World": "Mundo",
    "Show on map": "Ver en el mapa",
    "Add to map": "Añadir al mapa",
    "Nothing matches your search.": "Nada coincide con tu búsqueda.",
    "Customise a layer…": "Personalizar una capa…",
    "Click a parcel on the map to see its data.": "Haz clic en una parcela del mapa para ver sus datos.",
    "This layer is already in your project. Check that it is visible in Layers.": "Esta capa ya está en tu proyecto. Comprueba que esté visible en Capas.",
    "Your own data": "Tus propios datos",
    "Add a catalogue layer after editing its parameters": "Añade una capa del catálogo editando antes sus parámetros",
    "Add Live Feed…": "Agregar Feed en Vivo…",
    "Follow moving positions in real time (vehicles, people, devices)": "Sigue posiciones en movimiento en tiempo real (vehículos, personas, dispositivos)",
    "Manage Live Feeds…": "Gestionar Feeds en Vivo…",
    "Edit, pause or remove the live feeds of this project": "Edita, pausa o elimina los feeds en vivo de este proyecto",
    "Spain · Photos and maps": "España · Fotos y mapas",
    "Aerial photo (PNOA)": "Ortofoto actual (PNOA)",
    "Latest aerial orthophoto of all Spain. Source: IGN, CC BY 4.0.": "Ortofoto aérea más reciente de toda España. Fuente: IGN, CC BY 4.0.",
    "Aerial photo 1956-57 (American flight)": "Foto aérea 1956-57 (vuelo americano)",
    "See how a place looked in the 1950s. Source: IGN, CC BY 4.0.": "Cómo era un lugar en los años 50. Fuente: IGN, CC BY 4.0.",
    "National topographic map (IGN)": "Mapa topográfico nacional (IGN)",
    "The classic IGN topographic map, with relief, paths and place names. CC BY 4.0.": "El mapa topográfico clásico del IGN, con relieve, caminos y topónimos. CC BY 4.0.",
    "Historic map, first edition (MTN50)": "Mapa histórico, primera edición (MTN50)",
    "Scanned first edition of the 1:50,000 national map. Source: IGN, CC BY 4.0.": "Primera edición escaneada del mapa nacional 1:50.000. Fuente: IGN, CC BY 4.0.",
    "Spain · Territory": "España · Territorio",
    "Administrative boundaries": "Límites administrativos",
    "Regions, provinces and municipalities. Best seen zoomed out. Source: IGN, CC BY 4.0.": "Comunidades, provincias y municipios. Se ven mejor alejando el mapa. Fuente: IGN, CC BY 4.0.",
    "Contour lines": "Curvas de nivel",
    "Elevation contour lines from the national terrain model. Source: IGN, CC BY 4.0.": "Curvas de nivel del modelo digital del terreno. Fuente: IGN, CC BY 4.0.",
    "Land cover and use (SIOSE)": "Ocupación del suelo (SIOSE)",
    "What each piece of land is used for. Source: IGN, CC BY 4.0.": "Para qué se usa cada trozo de terreno. Fuente: IGN, CC BY 4.0.",
    "Rivers": "Ríos",
    "River network with names. Source: IGN, CC BY 4.0.": "Red hidrográfica con sus nombres. Fuente: IGN, CC BY 4.0.",
    "Railway network": "Red ferroviaria",
    "Railway lines of Spain. Source: IGN, CC BY 4.0.": "Líneas de ferrocarril de España. Fuente: IGN, CC BY 4.0.",
    "Geological map (1:1,000,000)": "Mapa geológico (1:1.000.000)",
    "Rock types of Spain, for a regional view. Source: IGME, under its licence of use.": "Tipos de roca de España, a escala regional. Fuente: IGME, según su licencia de uso.",
    "Spain · Nature and flood risk": "España · Naturaleza y riesgo de inundación",
    "Flood zones, high probability (10 years)": "Zonas inundables, probabilidad alta (10 años)",
    "River flooding expected on average every 10 years. Source: MITECO, CC BY 4.0.": "Inundación fluvial esperable de media cada 10 años. Fuente: MITECO, CC BY 4.0.",
    "Flood zones, medium probability (100 years)": "Zonas inundables, probabilidad media (100 años)",
    "River flooding expected on average every 100 years. Source: MITECO, CC BY 4.0.": "Inundación fluvial esperable de media cada 100 años. Fuente: MITECO, CC BY 4.0.",
    "Natura 2000 network": "Red Natura 2000",
    "Sites protected under European nature directives. Source: MITECO (IEPNB).": "Espacios protegidos por las directivas europeas de naturaleza. Fuente: MITECO (IEPNB).",
    "Protected natural areas": "Espacios naturales protegidos",
    "National and natural parks, reserves and other protected areas. Source: MITECO (IEPNB).": "Parques nacionales y naturales, reservas y otras figuras de protección. Fuente: MITECO (IEPNB).",
    "Photos and maps": "Fotos y mapas",
    "Territory": "Territorio",
    "Nature and risks": "Naturaleza y riesgos",
    "Click on the map to see the data of that spot.": "Haz clic en el mapa para ver los datos de ese punto.",
    "Principado de Asturias": "Principado de Asturias",
    "Municipalities (concejos)": "Concejos",
    "The 78 municipalities of Asturias. Source: Principado de Asturias.": "Los 78 concejos asturianos. Fuente: Principado de Asturias.",
    "Parishes": "Parroquias",
    "Boundaries of the rural and urban parishes. Source: Principado de Asturias.": "Límites de las parroquias rurales y urbanas. Fuente: Principado de Asturias.",
    "Protected areas of Asturias": "Espacios protegidos de Asturias",
    "National park, natural parks, reserves, monuments and protected landscapes. Source: Principado de Asturias.": "Parque nacional, parques naturales, reservas, monumentos y paisajes protegidos. Fuente: Principado de Asturias.",
    "Greenways": "Sendas verdes",
    "Greenways for walking and cycling, such as the Senda del Oso. Source: Principado de Asturias.": "Sendas para caminar y pedalear, como la Senda del Oso. Fuente: Principado de Asturias.",
    "Camino de Santiago": "Camino de Santiago",
    "Official stages and public pilgrim hostels. Source: Principado de Asturias.": "Etapas oficiales y albergues públicos de peregrinos. Fuente: Principado de Asturias.",
    "Beaches and lighthouses": "Playas y faros",
    "Beaches and lighthouses of the Asturian coast. Source: Principado de Asturias.": "Playas y faros de la costa asturiana. Fuente: Principado de Asturias.",
    "Viewpoints": "Miradores",
    "Viewpoints of Asturias. Click one for its name. Source: Principado de Asturias.": "Miradores de Asturias. Haz clic en uno para ver su nombre. Fuente: Principado de Asturias.",
    "Recreation areas": "Áreas recreativas",
    "Picnic and recreation areas. Source: Principado de Asturias.": "Áreas de recreo y merenderos. Fuente: Principado de Asturias.",
    "Campsites": "Campings",
    "Campsites with category and number of places. Source: Principado de Asturias.": "Campings con categoría y número de plazas. Fuente: Principado de Asturias.",
    "Heritage and museums": "Patrimonio y museos",
    "Pre-Romanesque art, World Heritage sites, museums and archaeological sites. Source: Principado de Asturias.": "Prerrománico, Patrimonio de la Humanidad, museos y yacimientos visitables. Fuente: Principado de Asturias.",
    "Salmon fishing pools": "Pozos salmoneros",
    "Salmon pools on the Asturian rivers, with their names. Source: Principado de Asturias.": "Pozos de pesca del salmón en los ríos asturianos, con su nombre. Fuente: Principado de Asturias.",
    "Apple orchards": "Pomaradas (manzanos)",
    "Parcels planted with apple trees. Source: Principado de Asturias.": "Parcelas plantadas de manzanos. Fuente: Principado de Asturias.",
    "Agrological land classes": "Clases agrológicas del suelo",
    "How suitable the land is for farming (classes I to VIII). Source: Principado de Asturias.": "Aptitud del terreno para el cultivo (clases I a VIII). Fuente: Principado de Asturias.",
    "Forest fire susceptibility": "Susceptibilidad a incendios forestales",
    "How prone each area is to forest fires. Source: Principado de Asturias.": "Propensión de cada zona a sufrir incendios forestales. Fuente: Principado de Asturias.",
    "Landslide and rockfall susceptibility": "Susceptibilidad a argayos y desprendimientos",
    "Rockfalls, large mass movements and shallow landslides. Source: Principado de Asturias.": "Desprendimientos, grandes movimientos en masa y deslizamientos superficiales. Fuente: Principado de Asturias.",
    "Snow avalanche susceptibility": "Susceptibilidad a aludes de nieve",
    "Avalanche-prone slopes of the mountains. Source: Principado de Asturias.": "Laderas de montaña propensas a aludes. Fuente: Principado de Asturias.",
    # ── Game hub ──
    'Inventory': 'Inventario',
    'Inspect': 'Inspector',
    'Inspector': 'Inspector',
    'Points': 'Puntos',
    'Live': 'En vivo',
    'Drag a type onto the map to place a marker.': 'Arrastra un tipo al mapa para colocar un marcador.',
    'Tune whatever you have selected.': 'Ajusta lo que tengas seleccionado.',
    'Connect files, databases or services to your map.': 'Conecta archivos, bases de datos o servicios a tu mapa.',
    'Follow positions that move in real time.': 'Sigue posiciones que se mueven en tiempo real.',
    'Show all missions': 'Ver todas las misiones',
    '⭐ Level {level} · {rank}': '⭐ Nivel {level} · {rank}',
    'Next mission: click to start (+{xp} XP)': 'Siguiente misión: haz clic para empezar (+{xp} XP)',
    'Rookie': 'Novato',
    'Explorer': 'Explorador',
    'Cartographer': 'Cartógrafo',
    'Map Master': 'Maestro del mapa',
    'Draw your first zone': 'Dibuja tu primera zona',
    'Place a marker': 'Coloca un marcador',
    'Number a marker': 'Numera un marcador',
    'Write a note on the map': 'Escribe una nota en el mapa',
    'Organize with a second layer': 'Organiza con una segunda capa',
    'Connect a data source': 'Conecta una fuente de datos',
    '🏆 Mission complete: {title} (+{xp} XP)': '🏆 Misión cumplida: {title} (+{xp} XP)',
    'Select a point and press Assign #.': 'Selecciona un punto y pulsa Asignar #.',
    'Click something on the map or in Layers, or create it now:': 'Haz clic en algo del mapa o de Capas, o créalo ahora:',
    '🟦  Draw a zone': '🟦  Dibujar una zona',
    '📍  Place a point': '📍  Colocar un punto',
    '💬  Write a note': '💬  Escribir una nota',
    '➕ Add feed': '➕ Añadir feed',
    '✏ Edit': '✏ Editar',
    '⏸ Pause': '⏸ Pausar',
    '▶ Resume': '▶ Reanudar',
    '🗑 Remove': '🗑 Quitar',
    # ── Panels review ──
    '🎓 Learning mode': '🎓 Modo aprendizaje',
    'Step-by-step guide with progress and XP': 'Guía paso a paso con progreso y XP',
    'Leave learning mode': 'Salir del modo aprendizaje',
    'Step {n} of {total}: {title}': 'Paso {n} de {total}: {title}',
    'Show me  ▶': 'Muéstrame  ▶',
    '✅ All steps completed. You know the basics.': '✅ Todos los pasos completados. Ya dominas lo básico.',
    'Show all steps': 'Ver todos los pasos',
    'Design a form': 'Diseña un formulario',
    'Compose your map sheet': 'Compón la hoja del mapa',
    'Open Forms from the Viewers menu and create a list of questions.': 'Abre Formularios desde el menú Visores y crea una lista de preguntas.',
    'Open Viewers and start from a template to show an element\'s data.': 'Abre Visores y parte de una plantilla para mostrar los datos de un elemento.',
    'Open the Map Composer: set the paper, legend and title block, then export the PDF.': 'Abre el Compositor de mapas: elige papel, leyenda y cajetín, y exporta el PDF.',
    '🏆 Step completed: {title} (+{xp} XP)': '🏆 Paso completado: {title} (+{xp} XP)',
    'Click each corner on the map, then double-click or press Enter to close it.': 'Haz clic en cada esquina del mapa y cierra con doble clic o Intro.',
    'Click on the map where you want the point.': 'Haz clic en el mapa donde quieras el punto.',
    'In the Points panel, select a point and press “Assign #”.': 'En el panel Puntos, selecciona uno y pulsa «Asignar n.º».',
    'Click on the map and type the text of the note.': 'Haz clic en el mapa y escribe el texto de la nota.',
    'Name the new layer, then drag elements onto it in the Layers panel.': 'Pon nombre a la capa y arrastra elementos a ella en el panel Capas.',
    'Pick a ready-made open data layer, or connect your own file.': 'Elige una capa de datos abiertos o conecta tu propio archivo.',
    'Change visibility': 'Cambiar visibilidad',
    'Change opacity': 'Cambiar opacidad',
    '🧭 Explore': '🧭 Explorar',
    '📂 My data…': '📂 Mis datos…',
    '➕ Add': '➕ Añadir',
    'Font icons…': 'Iconos…',
    'Choose from all available font icons': 'Elegir entre todos los iconos disponibles',
    '📂 Use my own data…': '📂 Usar mis propios datos…',
    'No data yet': 'Aún no hay datos',
    'Add ready-made open data, or bring your own file or service.': 'Añade datos abiertos listos para usar, o trae tu propio archivo o servicio.',
    '🧭  Explore open data': '🧭  Explorar datos abiertos',
    'No markers yet': 'Aún no hay marcadores',
    'Mark the places that matter; then number them for legends and prints.': 'Marca los lugares importantes y numéralos para leyendas e impresiones.',
    'No live feeds': 'No hay feeds en vivo',
    'Follow vehicles, people or devices that move in real time.': 'Sigue vehículos, personas o dispositivos que se mueven en tiempo real.',
    'No marker types yet': 'Aún no hay tipos de marcador',
    'Get a ready-made pack or create your first type.': 'Descarga un paquete listo o crea tu primer tipo.',
    'Apply to selection': 'Aplicar a la selección',
    'Marker': 'Marcador',
    'Data you add appears here. Start from the 📊 Data panel.': 'Los datos que añadas aparecen aquí. Empieza en el panel 📊 Datos.',
    'Exported {n} element(s) to:\n{path}': '{n} elemento(s) exportados a:\n{path}',
    'Add layer': 'Añadir capa',
    'Remove layer': 'Quitar capa',
    'Move to layer': 'Mover a capa',
    'Number marker': 'Numerar marcador',
    'Add live feed': 'Añadir feed en vivo',
    'Edit live feed': 'Editar feed en vivo',
    'Remove live feed': 'Quitar feed en vivo',
    'Double-click a point to edit it.': 'Haz doble clic en un punto para editarlo.',
    'Show Marker Types': 'Mostrar tipos de marcador',
    'Show Live Feeds': 'Mostrar feeds en vivo',
    'Export elements…': 'Exportar elementos…',
    'Import elements…': 'Importar elementos…',
    'Remove the selected field': 'Quitar la pregunta seleccionada',
    # ── Extensions window ──
    'A form asks': 'Un formulario pregunta',
    'The element stores': 'El elemento lo guarda',
    'Create a form': 'Crea un formulario',
    'Use it on an element': 'Úsalo en un elemento',
    'Show it on an element': 'Muéstrala en un elemento',
    'My forms': 'Mis formularios',
    'Empty form': 'Formulario vacío',
    'No forms yet': 'Aún no hay formularios',
    'A form is a list of questions you answer for each zone or marker.': 'Un formulario es una lista de preguntas que respondes en cada zona o marcador.',
    'Start from General Information': 'Empezar con Información general',
    'Start from scratch': 'Empezar de cero',
    'Form name': 'Nombre del formulario',
    'What is this form for? (optional)': '¿Para qué sirve este formulario? (opcional)',
    'Use it on': 'Se usa en',
    'Add a question': 'Añade una pregunta',
    'Short text': 'Texto corto',
    'Number': 'Número',
    'Choice list': 'Lista de opciones',
    'Yes / No': 'Sí / No',
    'Long text': 'Texto largo',
    'This is what people will fill in': 'Así lo verá quien lo rellene',
    '{questions} questions · used on {count}': '{questions} preguntas · usado en {count}',
    'Press one of the buttons above to add your first question.': 'Pulsa uno de los botones de arriba para añadir la primera pregunta.',
    'Question': 'Pregunta',
    'One choice per line': 'Una opción por línea',
    'Answer filled in beforehand (optional)': 'Respuesta ya rellenada (opcional)',
    'Select an element on the map to use it': 'Selecciona un elemento del mapa para usarlo',
    '✓ Will be used on “{name}”': '✓ Se usará en «{name}»',
    '📌 Use on “{name}”': '📌 Usar en «{name}»',
    'Option A': 'Opción A',
    'Option B': 'Opción B',
    'Inspection': 'Inspección',
    'Record a site visit: condition, date and who checked it.': 'Registra una visita: estado, fecha y quién la revisó.',
    'Incident': 'Incidencia',
    'Report a problem found on the map and how urgent it is.': 'Anota un problema detectado en el mapa y su urgencia.',
    'Condition': 'Estado de conservación',
    'Good': 'Bueno',
    'Fair': 'Regular',
    'Poor': 'Malo',
    'Score': 'Puntuación',
    'Needs repair': 'Necesita reparación',
    'What happened': 'Qué ha pasado',
    'Resolved': 'Resuelto',
    'Sample text': 'Texto de ejemplo',
    'Sample notes': 'Notas de ejemplo',
    '1. Pick how the data looks': '1. Elige cómo se ven los datos',
    '2. Try it': '2. Pruébala',
    '3. Put it on the map': '3. Ponla en el mapa',
    'Card': 'Ficha',
    'Name and data on one card.': 'Nombre y datos en una ficha.',
    'Every piece of data, row by row.': 'Todos los datos, fila a fila.',
    'Bars': 'Barras',
    'Compare numbers side by side.': 'Compara números entre sí.',
    'Gauge': 'Medidor',
    'One number as a dial.': 'Un número como indicador.',
    'Numbers as a trend line.': 'Números como línea de tendencia.',
    'Donut': 'Anillo',
    'Share of each number.': 'Proporción de cada número.',
    'Radar': 'Radar',
    'Several scores at once.': 'Varias puntuaciones a la vez.',
    'Sample data from': 'Datos de prueba de',
    'Example values': 'Valores de ejemplo',
    'Edit the code (advanced)': 'Editar el código (avanzado)',
    'used on {count}': 'usada en {count}',
    '✨ Custom design. Picking a look above replaces its code.': '✨ Diseño personalizado. Elegir un estilo de arriba sustituye su código.',
    'Each element gets its own copy, filled with its own data.': 'Cada elemento recibe su propia copia, con sus propios datos.',
    'Replace your custom code with this look?': '¿Sustituir tu código personalizado por este estilo?',
    "Cards and charts that show an element's data": 'Fichas y gráficos que muestran los datos de un elemento',
    'Forms collect data about a zone or marker.': 'Los formularios recogen datos de una zona o marcador.',
    'Forms window help': '<h2>Formularios</h2><p>Listas de preguntas que recogen datos de una zona o marcador.</p><p>Selecciona un elemento en el mapa antes de abrir esta ventana para asignarle un formulario. Los cambios se aplican al pulsar Guardar y se pueden deshacer.</p>',
    # ── Viewers ──
    'Viewers': 'Visores',
    'Viewer Manager': 'Gestor de Visores',
    'Edit viewers': 'Editar visores',
    'Viewer': 'Visor',
    'Custom Viewer': 'Visor personalizado',
    'Name of the viewer assigned to this element': 'Nombre del visor asignado a este elemento',
    'Choose a viewer from the library or edit custom HTML': 'Elegir un visor de la biblioteca o editar HTML personalizado',
    'Viewer name': 'Nombre del visor',
    'Viewer description': 'Descripción del visor',
    'Edit Viewer…': 'Editar Visor…',
    'Set Viewer…': 'Establecer Visor…',
    'Set Viewer': 'Establecer Visor',
    'Open the selected viewer with the current element data': 'Abrir el visor seleccionado con los datos actuales del elemento',
    'No viewer configured for this element.': 'Sin visor configurado para este elemento.',
    'Viewer Editor': 'Editor de Visores',
    'Viewer Library': 'Biblioteca de Visores',
    'Import HTML from a saved viewer library template': 'Importar HTML desde una plantilla guardada de la biblioteca de visores',
    'The viewer receives the selected zone or keypoint as the global JavaScript object MerekaiBIMAP_DATA.': 'El visor recibe la zona o marcador seleccionado como el objeto JavaScript global MerekaiBIMAP_DATA.',
    'Create a viewer': 'Crea un visor',
    'A viewer shows': 'Un visor lo muestra',
    'Viewers show the data of a zone or marker as cards and charts.': 'Los visores muestran los datos de una zona o marcador como fichas y gráficos.',
    "Answers are saved in the element's data, so a viewer can show them.": 'Las respuestas se guardan en los datos del elemento, y un visor puede mostrarlas.',
    'My viewers': 'Mis visores',
    'Filter viewers…': 'Filtrar visores…',
    'New Viewer': 'Nuevo Visor',
    'No viewers yet': 'Aún no hay visores',
    "A viewer is a visual card or chart that shows an element's data.": 'Un visor es una ficha o gráfico que muestra los datos de un elemento.',
    'Create my first viewer': 'Crear mi primer visor',
    "Delete viewer '{name}'? This cannot be undone.": "¿Eliminar el visor '{name}'? Esta acción no se puede deshacer.",
    'Viewer Editor window help': '<h2>Editor de visores</h2><p>Crea o modifica una plantilla HTML, CSS y JavaScript para mostrar información del elemento.</p><p>Selecciona una plantilla, edita el código y usa la vista previa para comprobar el resultado. Guarda solo cuando el contenido esté listo para reutilizarse.</p>',
    'Viewer window help': '<h2>Visor</h2><p>Dibuja los datos actuales del elemento seleccionado como ficha, tabla o gráfico.</p><p>Usa <b>Recargar</b> después de cambiar los datos. Para cambiar el aspecto, usa <b>Editar visor…</b> en las propiedades del elemento.</p>',
    'Viewer Manager window help': '<h2>Gestor de Visores</h2><p>Fichas y gráficos que muestran los datos de una zona o marcador.</p><p>Selecciona un elemento en el mapa antes de abrir esta ventana para asignarle un visor. Los cambios se aplican al pulsar Guardar y se pueden deshacer.</p>',
    "A radar needs at least 3 numeric values.": "Un radar necesita al menos 3 valores numéricos.",
    "Edit viewer": "Editar visor",
    "Edit viewer…": "Editar visor…",
    "Gauge from": "Medidor desde",
    "up to": "hasta",
    "Look": "Aspecto",
    "No data yet.": "Aún no hay datos.",
    "No numeric data to draw.": "No hay datos numéricos que dibujar.",
    "Only these values, comma separated (empty = all)": "Solo estos valores, separados por comas (vacío = todos)",
    "Options": "Opciones",
    "Pick a look first.": "Elige primero un aspecto.",
    "Values": "Valores",
    "Replace the old custom code with this look?": "¿Reemplazar el código personalizado antiguo por este aspecto?",
    "Title (empty = the element's name)": "Título (vacío = nombre del elemento)",
    "{name} (unsupported)": "{name} (no compatible)",
    "This viewer was made with custom HTML/JavaScript, which is no longer supported. Pick a ready-made look for it to see the data.": "Este visor se hizo con HTML/JavaScript personalizado, que ya no es compatible. Elige un aspecto predefinido para ver los datos.",
    "⚠ This viewer used custom HTML/JavaScript, which is no longer supported. Pick a look above to replace it.": "⚠ Este visor usaba HTML/JavaScript personalizado, que ya no es compatible. Elige un aspecto arriba para reemplazarlo.",
}

_EN_HELP: dict[str, str] = {
    "Properties help with no selection": (
        "<h2>Properties panel</h2>"
        "<p>Select a zone, marker, annotation, or data feature on the map or in Layers to inspect its properties.</p>"
        "<p>Changes are applied when each field is finished. Use <b>Attributes</b> to add free-form information, control visibility, and bind values to data sources.</p>"
    ),
    "Properties help for zones": (
        "<h2>Zone properties</h2>"
        "<p><b>Name and group:</b> identify the zone and help organize it.</p>"
        "<p><b>Fill and border:</b> control its map appearance. Opacity lets you see items underneath.</p>"
        "<p><b>Label:</b> controls the text, font, size, color, and position of the label. Name and label can be kept in sync when edited.</p>"
        "<p><b>Geometry:</b> adjusts radius, width, height, and rotation for the zone type. Measurements are in metres.</p>"
        "<p><b>SVG fill:</b> uses a vector pattern instead of a flat color. The <b>Attributes</b> tab contains viewers, forms, and extra attributes.</p>"
    ),
    "Properties help for markers": (
        "<h2>Marker properties</h2>"
        "<p><b>Title, subtitle, and notes:</b> make up the point information card.</p>"
        "<p><b>URL:</b> adds a link associated with the point.</p>"
        "<p><b>Pin, icon, and size:</b> control how the point is drawn on the map. You can choose a built-in icon or load an image.</p>"
        "<p><b>Latitude and longitude:</b> define the exact geographic position. The <b>Attributes</b> tab adds attributes, forms, and viewers.</p>"
    ),
    "Properties help for annotations": (
        "<h2>Annotation properties</h2>"
        "<p><b>Text:</b> is the content displayed by the annotation.</p>"
        "<p><b>Text size and color:</b> control content readability.</p>"
        "<p><b>Background:</b> sets the annotation box color. The <b>Attributes</b> tab stores additional information.</p>"
    ),
    "Properties help for data features": (
        "<h2>Data feature properties</h2>"
        "<p>This view shows information supplied by a WFS, CSV, or API source. The source, geometry type, and coordinates describe the selected feature.</p>"
        "<p>The attributes table lets you inspect received values. Change the source, filters, or refresh behavior in <b>Data Sources</b>.</p>"
    ),
    "Data Layers help": (
        "<h2>Data Layers</h2>"
        "<p>This section shows layers created from external sources such as WFS, CSV, or APIs. Each row represents a source loaded on the map.</p>"
        "<p>Use the checkbox to show or hide a layer. The opacity control adjusts how strongly it appears over the base map. The context menu provides source editing and related actions.</p>"
        "<p>If a layer has no visible data, check its extent, filters, and refresh status in <b>Data Sources</b>.</p>"
    ),
    "Map tools help": (
        "<h2>Map tools</h2>"
        "<p><b>Select:</b> choose elements to inspect or edit their properties. <b>Pan:</b> move the map without changing elements.</p>"
        "<p><b>Rotate:</b> rotate a selected zone. <b>Move:</b> change an element's position. <b>Dynamic Selector:</b> select elements by region or criteria.</p>"
        "<p><b>Measure:</b> calculate distances between map points. <b>Draw:</b> create polygon, rectangle, or circle zones, markers, and text annotations.</p>"
        "<p><b>Grid:</b> helps move elements precisely. <b>Import:</b> load GeoJSON. <b>PDF:</b> open project export or printing.</p>"
        "<p>The search bar finds places and the <b>Map</b> selector changes the tile provider.</p>"
    ),
    "Data Source window help": (
        "<h2>Data source</h2><p>Define the name, type, and connection for an external source.</p>"
        "<p>Configure manual or automatic refresh. For WFS sources you can discover types, filters, and query bounds. Use <b>OK</b> to save the connection.</p>"
    ),
    "Export PDF window help": (
        "<h2>Export PDF</h2><p>Choose the document size, orientation, and resolution.</p>"
        "<p>Set an output path to create a PDF containing the map, legend, elements, and project key-point table.</p>"
    ),
    "Search Location window help": (
        "<h2>Search location</h2><p>Enter an address or place name and press Search.</p>"
        "<p>Select a result to center the map. Geocoding uses an online service and requires an internet connection.</p>"
    ),
    "Place by Coordinates window help": (
        "<h2>Place by coordinates</h2><p>Choose between placing a marker or creating a zone from vertices.</p>"
        "<p>For a point, enter latitude and longitude. For a zone, enter one vertex per line as <b>lat, lon</b>; at least three are required.</p>"
    ),
    "Set Delimitation window help": (
        "<h2>Delimitation</h2><p>Search for a city, province, country, or other administrative boundary.</p>"
        "<p>Select a result with a polygon to apply it to the map. Use <b>Clear Delimitation</b> to remove the current boundary.</p>"
    ),
    "Live Feed window help": (
        "<h2>Live feed</h2><p>Configure the URL, format, filters, and polling interval for an automatically updated layer.</p>"
        "<p>The style tab controls the appearance of received features. Pausing a feed stops requests without deleting its configuration.</p>"
    ),
    "Offline Map window help": (
        "<h2>Offline map</h2><p>Download and cache tiles for a selected area so they can be used without an internet connection.</p>"
        "<p>Set the bounds and zoom levels. Use <b>Estimate Tile Count</b> to check download size before starting.</p>"
    ),
    "Discover WFS window help": (
        "<h2>Discover WFS layers</h2><p>Enter a WFS service URL and press Connect to retrieve its feature types.</p>"
        "<p>Select a row to add it as a data source. The service must expose an accessible GetCapabilities response.</p>"
    ),
    "Preferences window help": (
        "<h2>Preferences</h2><p>Configure language, autosave, undo history, initial map view, and source behavior.</p>"
        "<p><b>Apply</b> saves changes without closing this window. <b>OK</b> saves and closes; <b>Cancel</b> discards pending changes.</p>"
    ),
    "Browse OGC Catalog window help": (
        "<h2>OGC catalog</h2><p>Connect to a CSW catalog and search datasets by title or keywords.</p>"
        "<p>Select a result to inspect its details and press <b>Add as WFS Data Source</b> when the record contains a compatible service.</p>"
    ),
    "Form Designer window help": (
        "<h2>Form Designer</h2><p>Create reusable forms for entering metadata on zones and markers.</p>"
        "<p>Set the name, description, and target. Add fields, choose their type, required state, and default value, then reorder them with the arrows.</p>"
    ),
    "Import Source Pack window help": (
        "<h2>Import Source Pack</h2><p>Open a .bsp file and review its sources before adding them to the project.</p>"
        "<p>Filter entries, edit their parameters, and add one source or all checked sources.</p>"
    ),
    "Export Source Pack window help": (
        "<h2>Export Source Pack</h2><p>Select project sources to share in a .bsp file.</p>"
        "<p>Complete the pack information, review the selection, and press <b>Save</b> to choose the output path.</p>"
    ),
    "Map Composer window help": (
        "<h2>Map Composer</h2><p>Prepare the final page before printing or exporting to PDF.</p>"
        "<p>Configure page and zoom, legend, title block, and additional information. The preview updates as you edit.</p>"
        "<p>Set an output path for PDF. <b>Print</b> sends the layout to a printer and <b>Export PDF</b> creates the file.</p>"
    ),
    "Debug Log window help": (
        "<h2>Debug log</h2><p>Shows log messages captured while MerekaiBIMAP is running.</p>"
        "<p>Use <b>Refresh</b> to load recent messages, <b>Clear</b> to empty the in-memory log, and <b>Copy All</b> to share it when diagnosing a problem.</p>"
    ),
    "Element Editor window help": (
        "<h2>Element Editor</h2><p>Edit the properties of a zone or marker in a temporary copy.</p>"
        "<p>Changes are applied to the project when you press <b>OK</b>. <b>Cancel</b> closes the window without saving them.</p>"
    ),
    "Form Fill window help": (
        "<h2>Form Fill</h2><p>Complete the fields defined by the selected form.</p>"
        "<p>Required fields are marked with an asterisk. Press <b>Save</b> to write the answers to the element metadata.</p>"
    ),
    "Metadata Viewer window help": (
        "<h2>Metadata Viewer</h2><p>Shows the key-value pairs stored as additional information for the element.</p>"
        "<p>This view is read-only. To change the data, return to the element properties editor or form.</p>"
    ),
    "Explore window help": (
        "<h2>Explore open data</h2><p>Pick a layer by theme; you do not need to know what a WFS or a CSV is.</p>"
        "<p>Click a card to add it. Use <b>My data</b> to connect your own file. The layer then appears in the <b>Data</b> and <b>Layers</b> panels.</p>"
    ),
    "Advanced sources window help": (
        "<h2>Advanced sources</h2><p>Groups the less common ways to connect data: OGC catalogs, source packs, databases and services.</p>"
        "<p>If unsure, start with <b>Explore</b> in the Data panel: it is the shortest path.</p>"
    ),
    "Identify window help": (
        "<h2>Identify</h2><p>Shows what each connected data layer knows about the point you clicked.</p>"
        "<p>Results arrive as each service answers; a layer that does not answer shows the reason.</p>"
    ),
    "New Project window help": (
        "<h2>New project</h2><p>Pick a project type to start with layers, styles and sources already prepared, or begin with a blank map.</p>"
        "<p>In <b>Details</b> set the name and starting view; in <b>Review</b> check what will be created. Everything can be changed later.</p>"
    ),
    "Layers panel help": (
        "<h2>Layers panel</h2>"
        "<p>Organizes map elements by layer. Click a zone, marker, or annotation to select it and open its properties.</p>"
        "<p>Click a layer name to make it the <b>active layer</b> (✏): new elements are created there. Checkboxes show or hide layers and elements.</p>"
        "<p>Move one or several elements by dragging them to another layer or with right-click → <b>Move to layer</b>. Right-click a layer to rename, export or remove it.</p>"
        "<p>The data-layers section shows WFS, CSV, or API sources. Adjust visibility and opacity, and use the context menu for source actions.</p>"
    ),
    "Data Sources panel help": (
        "<h2>Data Sources panel</h2>"
        "<p>Configure external connections that provide project data, such as WFS, GeoJSON, CSV, Excel, REST API, SQL, or Google Sheets.</p>"
        "<p><b>Explore open data:</b> add ready-made layers. <b>Use my own data:</b> connect a file, database or service. <b>Edit:</b> change its connection. <b>Refresh:</b> load its data again.</p>"
        "<p><b>Fly to:</b> fit the source extent on the map. The status indicator shows whether the last load succeeded, is in progress, or failed.</p>"
        "<p><b>Inspect</b> (or double-click) opens <b>Data Studio</b>: browse and search the rows, profile every column, and set the map label, hover text, icon and colour thresholds of the layer. The header shows source/row totals and a button to refresh all; use the filter box to find a source.</p>"
    ),
    "Live Feeds panel help": (
        "<h2>Live Feeds panel</h2>"
        "<p>Manage layers that query data periodically and update their map features.</p>"
        "<p><b>Add:</b> configure a feed. <b>Edit:</b> change its URL, interval, or filters. <b>Pause/Resume:</b> stop or continue automatic polling.</p>"
        "<p>The colored dot shows feed status and the number in parentheses shows received features. Double-click or use the context menu for quick actions.</p>"
    ),
    "Markers panel help": (
        "<h2>Markers panel</h2>"
        "<p><b>On map</b> lists every marker in the project, numbered ones first. Picking one selects it and centres the map; double-click edits it; right-click shows its actions. Use the search box to filter, <b>Renumber</b> to close gaps and remove duplicates, and <b>Delete</b> to remove it (undoable). Hidden markers are shown in grey.</p>"
        "<p><b>Types</b> are templates (icon, colour, layer and attributes). Anything you drag from there onto the map is a marker.</p>"
        "<p><b>Assign #</b> gives the point the next available number for legends or documents. <b>Clear #</b> removes its number.</p>"
        "<p>To edit title, notes, icon, position, and metadata, use the selected point's <b>Properties</b> panel.</p>"
    ),
    # ── Keys that are not readable English ──
    'live_network_timeout': 'Network timeout',
    'live_timeout_tip': 'Seconds before a feed request fails (1–60)',
    'live_max_markers': 'Maximum markers',
    'live_trail_default': 'Default trail length',
    'live_follow_fastest': 'Center map on the fastest marker',
    'live_show_error_badge': 'Show feed errors in the status bar',
    'trail_off': 'Off',
    'add_live_feed': 'Add Live Feed',
    'edit_live_feed': 'Edit Live Feed',
    'manage_live_feeds': 'Manage Live Feeds',
    'tab_feed': 'Feed',
    'tab_style': 'Style',
    'quick_start': 'Quick start',
    'preset_choose': '— Choose a preset —',
    'feed_name': 'Name',
    'feed_name_placeholder': 'e.g. Real-time buses',
    'feed_url': 'Feed URL',
    'poll_interval': 'Refresh interval',
    'auth_header': 'Authentication header',
    'lat_field': 'Latitude field',
    'lon_field': 'Longitude field',
    'label_field': 'Label field',
    'test_connection': 'Test connection',
    'test_preview_placeholder': 'The JSON response will appear here…',
    'icon_type': 'Icon type',
    'icon_color': 'Icon color',
    'icon_size': 'Icon size',
    'trail_length': 'Trail length',
    'enter_url_first': 'Enter the feed URL first.',
    'network_unavailable': 'Network module not available.',
    'unnamed_feed': 'Unnamed feed',
    'pick_color': 'Pick color',
    'remove_live_feed': 'Remove Live Feed',
    'confirm_remove_live_feed': 'Remove this live feed?',
    # ── Extensions window ──
    'Forms window help': '<h2>Forms</h2><p>Lists of questions that collect data for a zone or marker.</p><p>Select an element on the map before opening this window to give it a form. Changes apply when you press Save and can be undone.</p>',
    # ── Viewers ──
    'Viewer Editor window help': '<h2>Viewer Editor</h2><p>Create or edit an HTML, CSS, and JavaScript template for displaying element information.</p><p>Select a template, edit the code, and use preview to check the result. Save when the content is ready to reuse.</p>',
    'Viewer window help': "<h2>Viewer</h2><p>Draws the selected element's current data as a card, table or chart.</p><p>Use <b>Reload</b> after changing data. To change its look, use <b>Edit viewer…</b> in the element's properties.</p>",
    'Viewer Manager window help': '<h2>Viewer Manager</h2><p>Cards and charts that show the data of a zone or marker.</p><p>Select an element on the map before opening this window to give it a viewer. Changes apply when you press Save and can be undone.</p>',
    # ── Sensors help ──
    "Sensor wizard step 1 help": (
        "<h2>Step 1 — Data source</h2><p>Tell BIMAP where the readings are stored. It reads them from a <b>database</b> or a <b>REST API</b>; it does not talk to the sensors directly. For MQTT, LoRa or Modbus devices, first store the readings with Node-RED, Telegraf or your IoT platform, then connect that database or API here.</p><p><b>SQL.</b> Connection string examples:</p><ul><li><code>postgresql+psycopg2://user:password@host:5432/iot</code></li><li><code>mysql+pymysql://user:password@host/iot</code></li><li><code>sqlite:///C:/data/iot.db</code></li></ul><p>The query must be a <code>SELECT</code> that returns <b>one row per sensor with its latest reading</b>, e.g. <code>SELECT sensor_id, value, ts FROM latest_readings</code>. The password is kept in the system keychain, not in the project file.</p><p><b>REST.</b> Give the URL that returns the latest readings as JSON. If the list is nested, enter its path (e.g. <code>data.items</code>). A Bearer token is optional.</p><p>Press <b>Test connection</b>: Next unlocks once the source returns rows. <b>Refresh every</b> sets how often the values update while BIMAP is open.</p>"
    ),
    "Sensor wizard step 2 help": (
        "<h2>Step 2 — Columns</h2><p><b>Sensor-id column:</b> identifies each sensor (e.g. <code>sensor_id</code>). It is matched against the id you assign to each marker.</p><p><b>Value column:</b> the reading to show. <b>Timestamp column:</b> optional; when present it is shown on the marker and used for the history.</p><p><b>Label / Unit:</b> the marker shows <i>Label (unit)</i>, e.g. <i>Temperature (°C)</i>.</p><p><b>What to show:</b> <i>Latest value</i> for gauges; <i>Sum</i> for counters when the source returns increments; <i>Average</i> when several rows share a sensor id.</p><p>Each row of the source must carry a sensor id. The preview shows the first rows so you can check the choice.</p>"
    ),
    "Sensor wizard step 3 help": (
        "<h2>Step 3 — Markers</h2><p>Tick the markers that represent a sensor and pick the sensor id of each one. A marker whose <b>name equals a sensor id</b> is matched automatically; markers you had selected are pre-ticked.</p><p>The id can also be typed. You can finish with no markers and bind them later by running the wizard again. Markers are not created here: place them on the map first.</p><p>The values appear in the marker's metadata (right-click → View Metadata) and can be used in info cards, viewers and the PDF.</p>"
    ),
    "Sensor wizard step 4 help": (
        "<h2>Step 4 — History</h2><p>BIMAP is not always open, so choose where the history comes from:</p><ul><li><b>Read it from the source (recommended).</b> The database or API already keeps the history, so there are no gaps while BIMAP is closed. SQL: a <code>SELECT</code> using the parameter <code>:sensor</code>, e.g. <code>SELECT ts, value FROM readings WHERE sensor_id = :sensor ORDER BY ts</code>. REST: a URL containing <code>{sensor}</code>. Enter the names of the time and value columns it returns.</li><li><b>Record it here.</b> BIMAP stores each refresh in a local file while it is open. Expect gaps when it is closed.</li><li><b>Only the latest value.</b> No history is kept.</li></ul><p>See the history from the marker's right-click menu → <b>Sensor history…</b>.</p>"
    ),
    "Sensor history window help": (
        "<h2>Sensor history</h2><p>Shows the readings of the marker's sensor over time, with the last, minimum, maximum and average values for the chosen range.</p><p>If the marker has several sensors, pick one in the list. <b>Reload</b> fetches the data again.</p><p>A history <i>recorded locally</i> only contains the time BIMAP was open. A history <i>read from the source</i> is complete if the source keeps it.</p>"
    ),
}


_current_lang: str = "en"


def set_language(lang: str) -> None:
    """Set the active language.  Supported: ``'en'``, ``'es'``."""
    global _current_lang
    if lang in ("en", "es"):
        _current_lang = lang


def get_language() -> str:
    """Return the current language code (``'en'`` or ``'es'``)."""
    return _current_lang


def t(key: str) -> str:
    """Translate *key* to the current language.  Returns *key* unchanged when
    running in English or when no translation is found."""
    if _current_lang == "en":
        return _EN_HELP.get(key, key)
    return _ES.get(key, key)
