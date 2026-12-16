# MerekaiBIMAP — Manual de usuario

MerekaiBIMAP es un diseñador de mapas de escritorio. Dibujas **zonas**, colocas **marcadores** y **anotaciones** sobre una base de OpenStreetMap, las conectas con **datos** y exportas el resultado a **PDF**. Este manual explica cada parte de la aplicación. Usa la lista de la izquierda para saltar a un capítulo y el buscador para encontrar una palabra.

---

## 1. Visita rápida

![La ventana principal](img/main_window.png)

| Zona | Dónde | Para qué sirve |
|------|-------|----------------|
| **Barra de menús** | Arriba | Todos los comandos: Archivo, Editar, Vista, Mapa, Visores, Datos externos, Medición, Ayuda |
| **Barra de herramientas** | Bajo el menú | Herramientas de dibujo y edición, importar, PDF, zoom |
| **Panel de capas** | Izquierda | Todas las capas y elementos del proyecto; capas de datos debajo |
| **Lienzo del mapa** | Centro | El mapa interactivo donde dibujas |
| **Hub** | Derecha | Cuatro secciones: **Marcadores**, **Inspector**, **Datos**, **En vivo** |
| **Barra de estado** | Abajo | Búsqueda de lugares, mapa base, coordenadas, zoom, capa activa, fuentes, conexión |

Todos los paneles se pueden redimensionar. Cada panel tiene un botón azul **?** que lo explica.

### Los primeros cinco minutos

1. **Archivo → Nuevo proyecto** (Ctrl+N) y sigue el asistente.
2. Busca un lugar con **Ctrl+F** o escribe en el buscador de la barra de estado.
3. Elige una herramienta de dibujo de la barra (por ejemplo *Dibujar zona poligonal*) y haz clic en el mapa. Doble clic para terminar.
4. Selecciona la zona: el **Inspector** muestra su estilo y sus datos.
5. **Archivo → Imprimir / Exportar PDF…** (Ctrl+P) para generar el documento.

Activa **Ayuda → 🎓 Modo aprendizaje** para una guía paso a paso con progreso y XP.

### Modo aprendizaje

**Ayuda → 🎓 Modo aprendizaje** añade una guía al hub de la derecha: nueve misiones (dibujar una zona, colocar un marcador, numerarlo, escribir una nota, añadir una segunda capa, conectar una fuente de datos, diseñar un formulario, crear un visor, componer la hoja del mapa), un nivel y XP que suben al completarlas, y una pista breve para el siguiente paso. El progreso se calcula a partir de tu proyecto, así que también avanza si haces los pasos en otro orden. Desactívalo cuando quieras desde el mismo menú.

![Modo aprendizaje — hub](img/hub_learning.png)

---

## 2. Proyectos

![Menú Archivo](img/menu_0.png)

| Comando | Atajo | Descripción |
|---------|-------|-------------|
| Nuevo proyecto | Ctrl+N | Inicia el asistente de proyecto nuevo |
| Abrir… | Ctrl+O | Abre un archivo `.bimap` (también copias `.bimap.zip`) |
| Proyectos recientes | | Los últimos proyectos abiertos |
| Guardar / Guardar como… | Ctrl+S / Ctrl+Mayús+S | Guarda el proyecto como archivo `.bimap` |
| Exportar elementos… / Importar elementos… | | GeoJSON, CSV, Excel y GeoPackage (capítulo 14) |
| Imprimir / Exportar PDF… | Ctrl+P | Compositor de mapa y exportación a PDF (capítulo 16) |
| Generar libro de mapas… | | Divide zonas en hojas numeradas con un índice (capítulo 16) |

### Asistente de proyecto nuevo

![Asistente de proyecto nuevo](img/dlg_new_project.png)

1. **Tipo de proyecto** — elige el punto de partida.
2. **Detalles** — nombre, dónde se abre el mapa y qué instalar (por ejemplo tipos de marcador ya preparados).
3. **Revisión** — comprueba lo que se creará y pulsa **Crear**.

### El asistente paso a paso

![Detalles del proyecto](img/dlg_new_project_p2.png)

![Revisión](img/dlg_new_project_p3.png)

### Guardado y seguridad

- El **autoguardado** funciona con un temporizador (ver *Preferencias*), así que un fallo pierde poco.
- Todo cambio se puede **deshacer** (Ctrl+Z / Ctrl+Y), también los de fuentes de datos y formularios.
- Para mover un proyecto entre equipos usa **Exportar copia de datos**: un `.bimap.zip` con el proyecto y sus archivos locales.

---

## 3. El lienzo del mapa

![Lienzo del mapa](img/map_canvas.png)

### Navegación

| Acción | Cómo |
|--------|------|
| Desplazar | Arrastra con la herramienta **Mano** (H) o con el botón central |
| Zoom | Rueda del ratón, **+** / **−** o los botones de la barra |
| Buscar un lugar | **Mapa → Buscar ubicación…** (Ctrl+F) |
| Ir a unas coordenadas | **Mapa → Colocar por coordenadas…** (Ctrl+G) |
| Girar la zona seleccionada | Herramienta **Rotar** (R), luego ↑ / ↓ (1° por pulsación) |

### Mapa base

El selector de mapa base está en la barra de estado. Las teselas se guardan en caché y puedes descargar una región para usarla sin conexión (capítulo 15).

![Menú Vista](img/menu_2.png)

![Menú Mapa](img/menu_3.png)

### Buscar un lugar e ir a unas coordenadas

**Mapa → Buscar ubicación…** (Ctrl+F) encuentra una dirección o un nombre de lugar (usa el servicio Nominatim de OpenStreetMap) y centra el mapa en el resultado.

![Buscar ubicación](img/dlg_geocode.png)

**Mapa → Colocar por coordenadas…** (Ctrl+G) coloca un marcador en una latitud/longitud, o crea una zona a partir de una lista de vértices, uno `lat, lon` por línea (mínimo tres).

![Colocar por coordenadas](img/dlg_goto.png)

### Marcadores de vista

**Vista → Guardar marcador de vista…** (Ctrl+B) guarda la vista actual. Vuelve a ella desde **Vista → Marcadores**.

### Cuadrícula de coordenadas

El botón de cuadrícula de la barra muestra una cuadrícula para colocar con precisión.

---

## 4. Barra de herramientas y herramientas

![Barra de herramientas](img/toolbar.png)

![Menú Editar](img/menu_1.png)

| Herramienta | Tecla | Qué hace |
|-------------|-------|----------|
| Seleccionar / mover | C | Selecciona elementos; arrastra para moverlos |
| Mano | H | Desplaza el mapa |
| Identificar | — | Clic en un marcador abre su visor; doble clic abre su formulario; clic en un elemento de una capa de imagen muestra sus datos |
| Rotar | R | Gira la zona seleccionada |
| Mover | G | Clic para coger un elemento, otro clic para soltarlo |
| Selector dinámico (lazo) | L | Dibuja una forma libre para seleccionar varios elementos |
| Medir distancia | M | Ver capítulo 10 |
| Colocar cota | D | Una cota persistente entre dos puntos |
| Zona poligonal | Ctrl+Mayús+P | Clic en las esquinas, doble clic para cerrar |
| Línea | Ctrl+Mayús+L | Clic en el inicio y en el final |
| Polilínea | Ctrl+Mayús+Y | Clic en los puntos, doble clic para terminar |
| Zona rectangular | Ctrl+Mayús+R | Arrastra o haz clic en dos esquinas |
| Zona circular | Ctrl+Mayús+C | Clic en el centro y fija el radio |
| Colocar marcador | Ctrl+Mayús+K | Suelta un marcador |
| Anotación de texto | Ctrl+Mayús+T | Suelta un cuadro de texto |
| Cuadrícula | | Activa o desactiva la cuadrícula |
| Importar | | Importa elementos desde un archivo |
| Imprimir | | Abre el compositor de PDF |
| ? | | Ayuda de la barra de herramientas |
| + / − | | Zoom |

**Esc** cancela el dibujo en curso.

### Editar vértices y varios elementos

- **Editar vértices** (V) arrastra las esquinas de una zona.
- **Eliminar selección** (Supr) borra lo seleccionado.
- **Fusionar líneas seleccionadas** une varias líneas en una.
- Con el lazo puedes mover, cambiar el estilo o borrar un grupo entero.

---

## 5. Zonas

Las zonas son áreas: **polígono**, **rectángulo**, **círculo**, **línea** o **polilínea**. Selecciona una y abre el **Inspector**.

![Selección de una zona](img/main_selected.png)

El **Inspector** tiene tres pestañas. **General** contiene identificación, relleno, borde y geometría:

![Inspector — General](img/inspector_zone_general.png)

**Etiqueta** controla el texto dibujado sobre la zona (puede mostrar un valor de metadatos):

![Inspector — Etiqueta](img/inspector_zone_label.png)

**Atributos** es la tabla de metadatos del capítulo 9:

![Inspector — Atributos](img/inspector_zone_attributes.png)

### Estilo

| Grupo | Opciones |
|-------|----------|
| Identificación | Nombre, capa, visible, bloqueada |
| Relleno | Color, opacidad, patrón o relleno SVG |
| Borde | Color, grosor, tipo de trazo |
| Etiqueta | Texto (puede usar valores de datos), fuente, color, posición |
| Geometría | Ancho/alto del rectángulo, radio del círculo, rotación |

Las zonas bloqueadas no se pueden seleccionar ni mover.

### Estilos predefinidos

Un estilo guarda relleno, borde y etiqueta juntos. Elige uno en la lista **Estilo** del Inspector para aplicarlo con un clic.

---

## 6. Marcadores y notas clave

Los marcadores son puntos de interés. Abre la sección **Marcadores** del hub.

![Sección Marcadores](img/hub_points.png)

- Arrastra un **tipo de marcador** al mapa o usa la herramienta *Colocar marcador*.
- **En el mapa** lista lo que hay en el mapa; **Biblioteca** lista los tipos de marcador disponibles; **Estilos de zona** lista los estilos de zona. Usa el buscador para filtrar.
- **Nuevo / Editar / Eliminar** gestionan tus propios tipos. *Obtener paquetes predefinidos* instala conjuntos ya preparados.
- Cada marcador tiene icono, color, tamaño y una **ficha** (título, subtítulo, campos, imagen, enlace, notas).

![Inspector — marcador](img/inspector_marker_general.png)

Su pestaña **Atributos** muestra la misma tabla de metadatos que las zonas, más el formulario y el visor asignados:

![Inspector — atributos del marcador](img/inspector_marker_attributes.png)

### Tipos de marcador, símbolos y estilos

Un **tipo de marcador** (predefinido) agrupa icono, color, tamaño, capa y los atributos con los que nace cada marcador de ese tipo, así cien hidrantes se crean idénticos. Abre el catálogo desde la sección **Marcadores** o desde **Vista → Mostrar tipos de marcador** (Ctrl+Mayús+I).

![Catálogo de marcadores](img/dlg_type_picker.png)

**Nuevo / Editar** abre el editor de tipos de marcador:

![Nuevo tipo de marcador](img/dlg_marker_preset.png)

**Elegir símbolo…** abre la biblioteca de símbolos, con buscador:

![Elegir símbolo](img/dlg_symbol_picker.png)

Además de los símbolos incluidos hay una biblioteca de iconos de fuente:

![Elegir icono de fuente](img/dlg_icon_font.png)

Los **estilos de zona** funcionan igual para las áreas: un conjunto con nombre de color, borde y etiqueta.

![Nuevo estilo predefinido](img/dlg_style_preset.png)

**Obtener paquetes predefinidos** instala conjuntos ya preparados de tipos y estilos con un clic:

![Paquetes predefinidos](img/dlg_preset_pack.png)

### El menú de clic derecho

Haz clic derecho sobre una zona o un marcador del mapa:

| Comando | Qué hace |
|---------|----------|
| ✏ Editar… | Lo selecciona, abre el Inspector y, en una zona, inicia la edición de vértices |
| ↔ Mover | Lo coge y lo suelta en otro sitio |
| 🏷 Mover etiqueta | Mueve la etiqueta de una zona (zonas con etiqueta) |
| 📝 Editar información… | Rellena el formulario asignado al elemento (solo si hay uno aplicable) |
| 📋 Ver metadatos… | Ventana de solo lectura con todos sus metadatos |
| Abrir visor de datos | Abre su visor (solo si tiene uno) |
| 📈 Historial del sensor… | Gráfico de historial (marcadores vinculados a un sensor) |
| ⬡ Convertir en zona por color… | Convierte un marcador en zona |
| 🗑 Eliminar… | Lo borra (se puede deshacer) |

### Notas clave (keynotes)

Dan a los marcadores números de referencia consecutivos. Selecciona un marcador y asigna el siguiente número, o quítalo. Una anotación **Tabla de notas clave** los imprime en el PDF ordenados por número.

---

## 7. Anotaciones

Las anotaciones son elementos colocados sobre el mapa: **cuadro de texto**, **llamada**, **cota**, **leyenda**, **cajetín**, **barra de escala**, **tabla de notas clave** y **flecha norte**. Coloca un cuadro de texto con **T** y edita contenido y estilo en el Inspector. Pueden anclarse a una coordenada para que sigan al mapa.

---

## 8. Capas

![Panel de capas](img/layers_panel.png)

Las capturas de este manual salen de un único ejemplo real, **«Gijón — Turismo y calidad del aire»**: ocho lugares de interés (capa de marcadores *Turismo*), tres contornos reales —la playa de San Lorenzo, el parque de Isabel la Católica y el barrio de Cimavilla (capa *Zonas*)—, las estaciones de calidad del aire y los alojamientos de la ciudad como datos, y los aviones que sobrevuelan la costa cantábrica como datos en vivo. Los lugares y contornos proceden de OpenStreetMap; las lecturas que aparecen en el asistente de sensores son valores de ejemplo. Cada elemento pertenece a una capa, y el color y la visibilidad de la capa se aplican a todos.

El panel **Capas** es un árbol de capas y sus elementos.

| Tarea | Cómo |
|-------|------|
| Añadir una capa | **+ Capa** |
| Mostrar / ocultar | La casilla |
| Elegir dónde van los elementos nuevos | Selecciona la capa: la etiqueta *Dibujando en la capa…* indica la activa |
| Renombrar, reordenar, eliminar | Clic derecho |
| Exportar una capa | Clic derecho → exportar |
| Mover un elemento a otra capa | Arrástralo |

Las **capas de datos** (abajo) contienen capas WMS/imagen o vectoriales cargadas de datos externos; cada una tiene control de opacidad.

---

## 9. Metadatos y vinculación de datos

Cada elemento tiene **metadatos** libres: pares clave/valor. Aparecen en etiquetas y en el PDF.

- **Metadatos estáticos** — escribes el valor.
- **Metadatos vinculados** — una clave puede leer de una **fuente de datos**: elige la fuente, la columna, cómo emparejar filas (por ejemplo por nombre del elemento) y cómo combinarlas (*primero, último, suma, media, recuento*).
- **Mapeo de campos** — gobierna una propiedad con una columna, por ejemplo el color de relleno según un valor.

Las transformaciones usan una lista segura de expresiones; nunca se evalúa código arbitrario.

### Leer los metadatos

Clic derecho sobre un elemento → **Ver metadatos…** muestra sus metadatos (incluidos los valores que vienen de fuentes de datos y sensores) en una ventana de solo lectura:

![Ventana de metadatos](img/dlg_metadata_view.png)

---

## 10. Medición

![Menú Medición](img/menu_6.png)

1. Pulsa **M** (o **Medición → Empezar a medir**).
2. Haz clic en puntos para construir una línea. La capa muestra el segmento, la longitud total y, si se cierra, el área.
3. **Ctrl+M** o **Esc** la borra.

**Colocar cota** (D) dibuja una cota permanente entre dos puntos que se imprime en el PDF.

---

## 11. Datos

![Sección Datos](img/hub_data.png)

![Menú Datos externos](img/menu_5.png)

La sección **Datos** lista tus fuentes. Menú **Datos externos**:

| Comando | Para qué |
|---------|----------|
| Explorar datos abiertos… (Ctrl+E) | Geodatos gratuitos ya preparados (catastro, Eurostat, USGS, …) con un clic |
| Actualizar todas las fuentes | Recarga todas las fuentes |
| Añadir sensores… | Muestra valores reales de sensores en los marcadores |
| Avanzado… | Tus propias fuentes, datos en vivo, catálogos OGC, paquetes de fuentes |

![Explorar datos abiertos](img/dlg_explore.png)

### Tu propia fuente de datos

![Diálogo de fuente de datos](img/dlg_data_source.png)

| Tipo | Notas |
|------|-------|
| CSV / Excel | Ruta del archivo, hoja |
| SQL | PostgreSQL, MySQL, SQLite — **solo SELECT**; la cadena de conexión se guarda en el llavero del sistema |
| API REST (JSON) | URL, ruta de datos, token opcional. Rellena **Campo de latitud** y **Campo de longitud** (o **Campo de texto de ubicación** para un valor como `Lon: -5.6, Lat: 43.5`) para dibujar cada registro como un punto |
| GeoJSON | Archivo local o URL HTTPS; los polígonos son zonas, los puntos marcadores |
| GeoPackage, WFS, WMS, CSW | Disponibles en **Avanzado…** y en el explorador OGC |

**Modos de actualización:** manual, al abrir o cada N segundos. Un indicador muestra OK o el error.

### Estudio de datos

Selecciona una fuente y pulsa **🔬 Inspeccionar** (o haz doble clic; también *Inspeccionar…* en el menú de capas de datos del panel Capas). El Estudio de datos tiene dos pestañas:

- **Datos** — todas las filas cargadas con búsqueda y orden. Haz clic en cualquier celda: el panel de la derecha resume esa columna (tipo, completitud, rango o valores más frecuentes, distribución) y muestra todos los campos de la fila. **🏷 Etiquetar** y **🎨 Color** usan la columna en el mapa con un clic.
- **Apariencia** — tres decisiones simples: la **etiqueta** (una columna), qué se muestra **al pasar el ratón** (marca las columnas) y **colorear por** (una columna; los números usan una rampa de color y el texto un color por valor). Una vista previa muestra el resultado al instante.
- **▸ Opciones avanzadas** (plegadas por defecto) — etiqueta y texto de hover personalizados (usa `\n` para salto de línea), forma/tamaño/color del marcador, nº de bandas y umbrales, y **filtros**: dibuja solo las filas que cumplan todas tus condiciones (p. ej. `temp ≥ 20`).

La barra superior del Estudio de datos incluye **⟳ Actualizar** (la tabla se actualiza al llegar los datos nuevos, conservando tus cambios de estilo sin guardar), **✏ Editar conexión** y **🎯 Ir a**, para no tener que salir de él.

La cabecera de Datos muestra además el número de fuentes y filas, un botón para refrescarlas todas y un filtro. Los botones desactivados se ven en gris con borde punteado.

### Paquetes de fuentes

Un **paquete de fuentes** (`.bsp`) es un archivo con fuentes ya configuradas que puedes compartir. **Avanzado… → Importar paquete de fuentes** lo abre, te deja filtrar por categoría o texto, marcar las fuentes que quieres, editar los parámetros que se permiten cambiar y añadirlas todas de una vez. **Exportar paquete de fuentes** crea uno con las fuentes de tu proyecto.

![Importar paquete de fuentes](img/dlg_source_pack.png)

### Datos abiertos de Gijón (demo lista para usar)

**Explorar datos abiertos…** incluye un grupo **Gijón** con dos fuentes del portal de datos abiertos del Ayuntamiento (gratuitas, sin clave): **Estaciones de calidad del aire** (8 estaciones con coordenadas) y **Alojamientos** (35 hoteles, apartamentos y casas rurales con dirección y contacto). Elige una, pulsa añadir y aparece en la sección **Datos** como fuente REST. Cada registro con coordenadas se **dibuja también en el mapa como un punto** (6 de las 8 estaciones, los 35 alojamientos); haz clic en un punto con la herramienta Identificar para leer sus datos. Puedes actualizar la fuente y vincular sus columnas a tus elementos. Es una buena forma de probar el flujo de datos sin preparar ningún archivo.

### Sensores

![Asistente de sensores](img/dlg_sensors.png)

Las capturas usan una pequeña tabla SQLite local de lecturas (`latest_readings`: id de sensor, temperatura, humedad, fecha) cuyos ids coinciden con los nombres de los marcadores. Las páginas del asistente son: fuente de datos, columnas, marcadores e historial.

![Sensores — columnas](img/dlg_sensors_p2.png)

![Sensores — marcadores](img/dlg_sensors_p3.png)

![Sensores — historial](img/dlg_sensors_p4.png)


**Datos externos → Añadir sensores…** es un asistente de cuatro pasos: fuente de datos, columnas, marcadores, historial. Después, clic derecho en un marcador para **Ver metadatos…** (valor actual) o **Historial del sensor…** (gráfico). BIMAP lee de SQL o REST; no habla directamente con dispositivos MQTT/LoRa. Detalles en `docs/SENSORS.es.md`.

---

## 12. Datos en vivo

![Sección En vivo](img/hub_live.png)

Los datos en vivo dibujan posiciones en movimiento (vehículos, aviones, bicicletas) actualizadas con un temporizador.

![Diálogo de capa en vivo](img/dlg_live_layer.png)

La pestaña **Fuente** define de dónde vienen los datos; la pestaña **Estilo**, cómo se ven los puntos:

![Datos en vivo — Estilo](img/dlg_live_layer_tab2.png)

| Ajuste | Significado |
|--------|-------------|
| URL | Endpoint que devuelve JSON |
| Campos lat / lon / etiqueta / velocidad / rumbo | Qué campos JSON usar |
| Icono y color | Cómo se dibujan los puntos |
| Intervalo de consulta | Segundos entre actualizaciones |
| Longitud de estela | Posiciones pasadas dibujadas como estela |

Se incluyen modelos (ISS, vuelos, bicicletas urbanas). Colores de estado: **verde** en vivo, **naranja** consultando, **rojo** error, **gris** en pausa.

---

## 13. Formularios y visores

![Menú Visores](img/menu_4.png)

**un formulario pregunta → el elemento guarda las respuestas → un visor las muestra.**

- **Formularios…** diseña preguntas: texto corto, número, lista de opciones, sí/no, fecha, texto largo. Asigna el formulario a zonas, marcadores o ambos; luego *Rellenar formulario…* desde el Inspector.
- **Gestor de visores…** crea fichas y gráficos (ficha, tabla, barras, indicador, líneas, anillo, radar) para mostrar los datos de un elemento. Los visores se dibujan de forma nativa: no interviene HTML ni JavaScript.

![Formularios](img/dlg_forms.png)

![Gestor de visores](img/dlg_viewers.png)

### Rellenar un formulario

Selecciona una zona o un marcador, elige el formulario en el Inspector y pulsa **Rellenar formulario…**. Los campos obligatorios se marcan con *; las respuestas se guardan como metadatos del elemento.

![Rellenar un formulario](img/dlg_form_fill.png)

### Editar un visor

Selecciona un elemento y pulsa **Editar visor…** en el Inspector. Elige el aspecto, un título opcional, qué valores mostrar (vacío significa todos los numéricos) y, en el indicador, su rango. La vista previa se actualiza al cambiarlos.

![Editor del visor](img/dlg_ext_editor.png)

> **Nota:** los proyectos hechos con versiones anteriores pueden tener visores con HTML/JavaScript personalizado. Nunca se ejecutan; el visor muestra un aviso y puedes elegir un aspecto para reemplazarlos.

---

## 14. Importar y exportar

![Importar y exportar](img/menu_0.png)

| Formato | Importar | Exportar |
|---------|----------|----------|
| GeoJSON | ✓ | ✓ |
| CSV | ✓ | ✓ |
| Excel | ✓ | ✓ |
| GeoPackage | | ✓ |
| Copia `.bimap.zip` | ✓ | ✓ |
| Paquete de fuentes `.bsp` | ✓ | ✓ |

Usa **Exportar elementos…** / **Importar elementos…** y elige el formato.

---

## 15. Mapas sin conexión y delimitación

![Mapa sin conexión](img/dlg_offline.png)

**Mapa → Mapa sin conexión…** descarga las teselas del área actual y un rango de zoom a la caché local. Sin internet la aplicación las usa automáticamente.

![Delimitación](img/dlg_delimitation.png)

**Mapa → Definir delimitación…** obtiene un límite administrativo (país, región, ciudad) de OpenStreetMap y lo dibuja. **Quitar delimitación** lo elimina.

---

## 16. PDF, compositor y libro de mapas

![Exportar PDF](img/dlg_export_pdf.png)

**Archivo → Imprimir / Exportar PDF…** (Ctrl+P) abre el compositor de mapa.

![Compositor de mapa](img/dlg_composer.png)

El compositor tiene cuatro pestañas.

**Página y zoom** — tamaño, orientación, DPI, márgenes y escala del mapa:

![Compositor — Página y zoom](img/dlg_composer_tab1.png)

**Leyenda** — qué capas y entradas aparecen:

![Compositor — Leyenda](img/dlg_composer_tab2.png)

**Cajetín** — el bloque estilo plano con proyecto, autor, revisión, escala y hoja:

![Compositor — Cajetín](img/dlg_composer_tab3.png)

**Cuadro de información** — texto libre encima o debajo del mapa:

![Compositor — Cuadro de información](img/dlg_composer_tab4.png)

| Sección | Opciones |
|---------|----------|
| Página | Tamaño (A4, A3, Carta, Legal), orientación, DPI, márgenes |
| Leyenda | Qué capas aparecen, etiquetas personalizadas |
| Cajetín | Proyecto, dibujado por, revisado por, revisión, escala, hoja, fecha |
| Cuadro de información | Texto libre encima o debajo del mapa |

**Generar libro de mapas…** convierte las zonas seleccionadas en una serie numerada de hojas con un índice general.

![Asistente de libro de mapas](img/dlg_map_book.png)

El asistente tiene cuatro pasos: **1 Elegir el área**, **2 Tamaño de papel y escala**, **3 Leyenda y flecha norte**, **4 Revisar y generar**.

![Libro de mapas — paso 1](img/dlg_map_book_p2.png)

![Libro de mapas — paso 2](img/dlg_map_book_p3.png)

![Libro de mapas — paso 3](img/dlg_map_book_p4.png)

![Libro de mapas — paso 4](img/dlg_map_book_p5.png)

---

## 17. Preferencias

![Preferencias](img/dlg_preferences.png)

**Editar → Preferencias…** (Ctrl+,): intervalo de autoguardado, límite de deshacer, mapa base por defecto, unidades de la escala, cuadrícula, tiempo de espera de red, límites de datos en vivo e idioma. **Ayuda → Idioma** cambia entre inglés y español; el cambio se aplica al reiniciar.

---

## 18. Atajos de teclado

| Atajo | Acción |
|-------|--------|
| Ctrl+N / O / S / Mayús+S | Nuevo / Abrir / Guardar / Guardar como |
| Ctrl+P | Imprimir / Exportar PDF |
| Ctrl+Z / Ctrl+Y | Deshacer / Rehacer |
| Supr | Eliminar selección |
| C / H / R / G / L | Seleccionar / Mano / Rotar / Mover / Lazo |
| V | Editar vértices |
| Ctrl+Mayús+P / R / C / K / T | Polígono / Rectángulo / Círculo / Marcador / Texto |
| Ctrl+Mayús+L / Y | Línea / Polilínea |
| M / D / Ctrl+M | Medir / Cota / Borrar |
| Ctrl+F / Ctrl+G | Buscar lugar / Ir a coordenadas |
| Ctrl+B | Guardar marcador de vista |
| Ctrl+E | Explorar datos abiertos |
| Ctrl+Mayús+I / N / D | Mostrar tipos de marcador / marcadores / fuentes de datos |
| + / − | Zoom |
| Esc | Cancelar |
| F1 | Este manual |

Los atajos de una letra (C, H, R, G, V, L, M, D) funcionan con el foco en el mapa. Los tooltips de algunas herramientas de dibujo muestran letras sueltas, pero los atajos que funcionan son los `Ctrl+Mayús+…` de la tabla.

---

## 19. Solución de problemas y consejos

| Problema | Qué probar |
|----------|------------|
| El mapa está gris | Sin conexión: mira la barra de estado. Usa teselas en caché o sin conexión |
| Una fuente muestra un error | Ábrela desde la sección Datos y revisa la URL, la ruta o la consulta |
| Un visor no se abre | Comprueba que el elemento tiene visor y datos |
| El idioma no cambió | Reinicia la aplicación |

### Flujo de trabajo típico

1. Proyecto nuevo → busca la zona.
2. Dibuja zonas y coloca marcadores.
3. Añade datos (CSV, SQL, REST o *Explorar datos abiertos*).
4. Vincula metadatos y usa los valores en etiquetas y colores.
5. Compón la página y exporta el PDF.

Los archivos de proyecto son JSON en texto plano. No guardes contraseñas ni tokens en proyectos que compartas. **Ayuda → Acerca de** muestra la versión.

![Menú Ayuda](img/menu_7.png)
