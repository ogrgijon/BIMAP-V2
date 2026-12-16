# Conectar marcadores con sensores reales

[← Volver al README](../README.es.md) · [Manual completo](../MANUAL.md#12a-sensors) · [English version](SENSORS.md)

Muestra la **lectura actual** de un sensor real en un marcador del mapa y abre su **gráfica de histórico**. Todo se configura con un asistente guiado: **Datos externos → Añadir sensores…**

```
Sensor ──► colector ──► base de datos / API REST ──► BIMAP (asistente) ──► valor en el marcador + histórico
(MQTT, LoRa,  (Node-RED,    (PostgreSQL, Timescale,      se actualiza cada N s
 Modbus…)      Telegraf…)    MySQL, SQLite, API JSON)
```

> BIMAP **no** habla directamente con los sensores. Lee lo que tu colector o plataforma IoT ya ha guardado. Es deliberado: BIMAP es una aplicación de escritorio que no está abierta todo el día, pero un colector sí puede grabar las 24 horas, de modo que el histórico no tiene huecos.

## 1. Qué necesitas

| Necesitas | Para qué |
|-----------|----------|
| Lecturas guardadas en una **base de datos SQL** o servidas por una **API REST (JSON)** | Es a lo que se conecta BIMAP |
| Un **id de sensor** en cada fila (p. ej. `sensor_id`) | Empareja cada fila con un marcador |
| Una columna de **valor** y, idealmente, una de **fecha/hora** | La lectura y su momento |
| Marcadores ya colocados en el mapa | El asistente enlaza marcadores; no los crea |

Si tus dispositivos usan **MQTT**, LoRa/TTN o Modbus, pon un colector en medio. Dos opciones habituales:

- **Node-RED**: nodo MQTT-in → nodo función → nodo PostgreSQL/SQLite.
- **Telegraf**: entrada `mqtt_consumer` → salida PostgreSQL/TimescaleDB/InfluxDB.

Con una tabla así basta:

```sql
CREATE TABLE readings (sensor_id TEXT, ts TIMESTAMPTZ, value DOUBLE PRECISION);
-- última lectura por sensor, útil para el paso 1 del asistente:
CREATE VIEW latest_readings AS
  SELECT DISTINCT ON (sensor_id) sensor_id, ts, value
  FROM readings ORDER BY sensor_id, ts DESC;
```

## 2. Pruébalo en cinco minutos (sin sensor real)

Crea una base de datos de ejemplo con el Python del `.venv` del proyecto:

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

Coloca dos marcadores llamados `S-1` y `S-2` y ejecuta el asistente con:

| Paso | Ajuste | Valor |
|------|--------|-------|
| 1 | Tipo | SQL |
| 1 | Conexión | `sqlite:///C:/temp/iot_demo.db` |
| 1 | Consulta | `SELECT sensor_id, value, ts FROM (SELECT sensor_id, value, ts, MAX(ts) FROM readings GROUP BY sensor_id)` |
| 2 | Columnas | `sensor_id` / `value` / `ts` (se detectan solas), etiqueta *Temperatura*, unidad *°C* |
| 3 | Marcadores | `S-1` y `S-2` vienen marcados automáticamente |
| 4 | Histórico | *Leerlo de la fuente*; consulta `SELECT ts, value FROM readings WHERE sensor_id = :sensor ORDER BY ts`; tiempo `ts`, valor `value` |

## 3. El asistente, paso a paso

Pulsa el botón **Ayuda** del asistente en cualquier paso para ver la ayuda de ese paso.

**Paso 1 — Fuente de datos.** Elige SQL o REST, rellena la conexión y pulsa **Probar conexión**. *Siguiente* solo se activa cuando la fuente devuelve filas.

| | SQL | REST |
|---|---|---|
| Conexión | URL de SQLAlchemy, p. ej. `postgresql+psycopg2://usuario:clave@host:5432/iot` | URL que devuelve JSON |
| Consulta / ruta | Un `SELECT` que devuelva **una fila por sensor** con su última lectura | Ruta de la lista dentro del JSON, p. ej. `data.items` (vacía si el JSON ya es una lista) |
| Autenticación | En la URL | Token Bearer opcional |

Puede hacer falta un driver: `pip install psycopg2-binary` (PostgreSQL) o `pymysql` (MySQL).

**Paso 2 — Columnas.** Elige las columnas del id de sensor, del valor y (opcional) de la fecha/hora; define la etiqueta y la unidad que verá el marcador; y qué mostrar: *último valor*, *suma* (contadores), *media* o *número de lecturas*.

**Paso 3 — Marcadores.** Marca los marcadores que son sensores y elige el id de cada uno. Un marcador cuyo **nombre coincide con un id de sensor** se empareja solo; los marcadores que tenías seleccionados vienen marcados.

**Paso 4 — Histórico.** Elige de dónde viene:

| Opción | Cómo funciona | ¿Huecos con BIMAP cerrado? |
|--------|---------------|----------------------------|
| **Leerlo de la fuente** (recomendado) | Ejecuta una consulta / URL parametrizada al abrir la gráfica | No (el colector sigue grabando) |
| **Registrarlo aquí** | Añade cada actualización a `~/.bimap/sensor_history.sqlite` (máx. 5 000 puntos por sensor) | **Sí** |
| **Solo el último valor** | No se guarda nada | — |

Reglas de la consulta de histórico:

- SQL: un `SELECT` que use el parámetro enlazado `:sensor`. Opcionalmente `:since` (inicio del rango elegido).
- REST: una URL que contenga `{sensor}`, p. ej. `https://api.ejemplo.com/v1/sensors/{sensor}/history`.
- Indica los nombres de las columnas de **tiempo** y **valor** que devuelve.

Toda la configuración (la fuente de datos y los enlaces de cada marcador) es **un solo paso de deshacer** (`Ctrl+Z`).

## 4. Usar el resultado

- **Valor actual:** clic derecho en el marcador → **Ver metadatos…**. Una clave como `Temperatura (°C)` contiene el último valor, y `Temperatura (°C) (time)` si elegiste columna de fecha/hora. Se actualiza cada *Actualizar cada* segundos mientras BIMAP está abierto.
- **Histórico:** clic derecho en el marcador → **📈 Histórico del sensor…**. Elige el rango (1 h, 24 h, 7 d, 30 d, todo); la ventana muestra último / mínimo / máximo / media.
- **En otros sitios:** los valores son metadatos normales del marcador, así que fichas, visores (`BIMAP_DATA.metadata`, ver [EXTENSIONS.md](EXTENSIONS.md)) y el PDF pueden usarlos.
- **Más de una magnitud por marcador** (temperatura *y* humedad): vuelve a ejecutar el asistente con otra consulta/etiqueta para los mismos marcadores.
- **Cambiar o quitar:** la fuente de sensores aparece en el panel **Datos** como cualquier otra (editar, actualizar ahora, eliminar). Los enlaces se ven en los metadatos del marcador.

## 5. Notas de seguridad

- Solo se aceptan consultas `SELECT`. Los parámetros del histórico se **enlazan**, nunca se pegan en el SQL.
- La cadena de conexión SQL (con la contraseña) se guarda en el **llavero del sistema**, no en el archivo `.bimap`.
- Un **token Bearer REST se guarda en el archivo del proyecto** (igual que en cualquier fuente REST). Usa un token de solo lectura y no compartas proyectos con tokens de producción.
- Usa una cuenta de base de datos con permisos de **solo lectura** sobre las tablas de lecturas.

## 6. Límites

- Cada fila de la fuente necesita un **id de sensor**. Las APIs que devuelven un valor suelto sin id (un endpoint por sensor) aún no están cubiertas.
- No hay suscripción **MQTT** nativa: usa un colector (sección 1).
- Los valores se actualizan mientras BIMAP está abierto; todavía no hay alertas ni coloreado por umbrales.
- El asistente enlaza marcadores existentes; no crea marcadores a partir de los sensores que encuentra.
- El histórico local solo crece mientras BIMAP está abierto.

## 7. Solución de problemas

| Mensaje / síntoma | Causa y solución |
|-------------------|------------------|
| `DB connection failed: …` | URL incorrecta, host inaccesible o driver sin instalar (`pip install psycopg2-binary`) |
| `✗ La fuente respondió pero no devolvió filas` | La consulta no devuelve nada, o la ruta de la lista REST es errónea |
| `Solo se permiten consultas SELECT.` | La consulta debe empezar por `SELECT` |
| El marcador muestra el valor vacío | Ninguna fila tiene ese id de sensor; compara el id escrito en el paso 3 con los datos (distingue mayúsculas) |
| La gráfica dice *Sin datos en este rango* | Amplía el rango, o la consulta de histórico no devolvió filas para ese id |
| *Solo hay una lectura por ahora* | El histórico local necesita al menos dos actualizaciones |
| *Este sensor se añadió sin histórico* | Ejecuta el asistente de nuevo y elige una opción de histórico en el paso 4 |
| `La consulta de histórico debe ser un SELECT que use :sensor.` | Añade `WHERE sensor_id = :sensor` |
