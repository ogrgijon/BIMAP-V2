"""Built-in catalogue of free / open geodata (Spain, Europe, world).

Every entry was checked against the live service when added. The catalogue is
exposed as a regular :class:`SourcePack`, so it is browsed with the same
dialog as user ``.bsp`` packs (categories, search, editable parameters).

Design rule — *ask the server for a picture, not for geometry*:

* Parcel maps (Catastro, SIGPAC) are WMS **image layers**: one PNG per screen /
  PDF page (0.3–1.6 s) and, on click, the attributes of one parcel.  The WFS
  download of the same parcels needed minutes for a single page, so it is not offered.
* Vector data is only offered when it is small (GeoJSON of a few MB) or when the
  service answers a screen-sized request quickly (French BD TOPO).
"""

from __future__ import annotations

from bimap.data.source_pack import PackParam, PackSourceEntry, SourcePack, SourcePackMeta
from bimap.i18n import t

_CATASTRO_WMS = "http://ovc.catastro.meh.es/Cartografia/WMS/ServidorWMS.aspx"
_SIGPAC_WMS = "https://sigpac-hubcloud.es/wms"
_IGN = "https://www.ign.es"
_IDEE = "https://servicios.idee.es/wms-inspire"
_IGME = "https://mapas.igme.es/gis/services/Cartografia_Geologica/IGME_Geologico_1M/MapServer/WMSServer"
_AGUA = "https://gis.miteco.gob.es/geoserver/agua/wms"
_IEPNB = "https://iepnb.gob.es/geoserver"
_ASTURIAS = "https://sig.asturias.es/servicios/services"
_GISCO = "https://gisco-services.ec.europa.eu/distribution/v2"
_USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary"
_GIJON = "https://opendata.gijon.es/descargar.php"
_NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"


def _max_features(default: int, high: int = 2000) -> PackParam:
    return PackParam("max_features", str(default), fixed=False, label=t("Max Features"),
                     param_type="int", min_value="1", max_value=str(high))


def _wfs_viewport(
    sid: str, name: str, category: str, desc: str, url: str, type_name: str,
    tags: list[str], *, latlon: bool = True, srsname: str = "", default_max: int = 300,
) -> PackSourceEntry:
    params = [
        PackParam("url", url),
        PackParam("type_name", type_name),
        PackParam("viewport_bbox", "true"),
        _max_features(default_max),
    ]
    if latlon:
        params.append(PackParam("bbox_axis", "latlon"))
    if srsname:
        params.append(PackParam("srsname", srsname))
    return PackSourceEntry(sid, name, "wfs", category, desc, tags, params)


def _asturias(service: str) -> str:
    return f"{_ASTURIAS}/{service}/MapServer/WMSServer"


def _wms_image(
    sid: str, name: str, category: str, desc: str, url: str, layers: str, version: str,
    tags: list[str], *, identify: str = "", info_layer: str = "", view_click: bool = False,
) -> PackSourceEntry:
    params = [
        PackParam("url", url),
        PackParam("layers", layers),
        PackParam("version", version),
        PackParam("format", "image/png"),
        PackParam("mode", "image"),
        PackParam("identify", identify),
        PackParam("info_layer", info_layer),
    ]
    if view_click:   # ArcGIS: GeoJSON answers, and a click tolerance that follows the zoom
        params += [PackParam("info_format", "application/geo+json"),
                   PackParam("identify_scale", "view")]
    return PackSourceEntry(sid, name, "wms", category, desc, tags, params)


def _rest(sid: str, name: str, category: str, desc: str, url: str, data_path: str,
          tags: list[str], *, lat_field: str = "", lon_field: str = "",
          location_field: str = "", extra: dict[str, str] | None = None) -> PackSourceEntry:
    """A key-less JSON API; with coordinates fields each record is also drawn as a point."""
    params = [PackParam("url", url), PackParam("data_path", data_path)]
    for key, val in (("lat_field", lat_field), ("lon_field", lon_field), ("location_field", location_field),
                     *(extra or {}).items()):
        if val:
            params.append(PackParam(key, val))
    return PackSourceEntry(sid, name, "rest_api", category, desc, tags, params)


def _geojson(sid: str, name: str, category: str, desc: str, url: str,
             tags: list[str]) -> PackSourceEntry:
    return PackSourceEntry(sid, name, "geojson", category, desc, tags,
                           [PackParam("path_or_url", url)])


# Where each family of entries can actually be seen:
# id prefix -> (area (south, west, north, east), fallback view (lat, lon, zoom), min zoom, max zoom)
_SPAIN = (27.5, -18.3, 43.9, 4.4)
_EARTH = (-90.0, -180.0, 90.0, 180.0)
_VIEWS: dict[str, tuple[tuple[float, float, float, float], tuple[float, float, int], int, int]] = {
    "es-cat-": (_SPAIN, (40.4168, -3.7038, 18), 17, 19),
    "es-sigpac-": (_SPAIN, (41.82, -4.93, 15), 15, 19),
    "es-ast-concejos": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 9), 8, 12),
    "es-ast-parroquias": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 10, 14),
    "es-ast-protegidos": ((42.88, -7.19, 43.67, -4.5), (43.25, -5.85, 9), 8, 12),
    "es-ast-sendas": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 10, 16),
    "es-ast-camino": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 10), 9, 15),
    "es-ast-playas": ((43.35, -7.19, 43.67, -4.5), (43.56, -5.7, 12), 11, 16),
    "es-ast-miradores": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 9, 12),
    "es-ast-areas-recreativas": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 9, 13),
    "es-ast-campings": ((42.88, -7.19, 43.67, -4.5), (43.5, -5.7, 11), 9, 13),
    "es-ast-cultura": ((42.88, -7.19, 43.67, -4.5), (43.362, -5.848, 13), 9, 16),
    "es-ast-salmon": ((43.2, -6.4, 43.55, -5.9), (43.45, -6.12, 11), 9, 14),
    "es-ast-manzanos": ((42.88, -7.19, 43.67, -4.5), (43.47, -5.45, 12), 10, 14),
    "es-ast-agrologicas": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 9, 14),
    "es-ast-incendios": ((42.88, -7.19, 43.67, -4.5), (43.3, -5.85, 11), 9, 13),
    "es-ast-argayos": ((42.88, -7.19, 43.67, -4.5), (43.3, -5.85, 12), 10, 15),
    "es-ast-aludes": ((42.88, -7.19, 43.15, -4.5), (43.05, -5.9, 11), 9, 13),
    "es-ast-bic": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 11), 9, 16),
    "es-ast-turismo": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 10), 9, 15),
    "es-ast-cuevas": ((42.88, -7.19, 43.67, -4.5), (43.2, -5.0, 10), 9, 14),
    "es-ast-escalada": ((42.88, -7.19, 43.67, -4.5), (43.2, -5.5, 10), 9, 14),
    "es-ast-caza": ((42.88, -7.19, 43.67, -4.5), (43.3, -5.8, 9), 8, 12),
    "es-ast-ayuntamientos": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 10), 9, 15),
    "es-ast-tren": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 10), 9, 15),
    "es-ast-eolica": ((42.88, -7.19, 43.67, -4.5), (43.3, -6.0, 10), 8, 14),
    "es-ast-embalses": ((42.88, -7.19, 43.67, -4.5), (43.1, -6.1, 10), 8, 14),
    "es-ast-rios": ((42.88, -7.19, 43.67, -4.5), (43.36, -5.85, 10), 8, 14),
    "es-img-pnoa": (_SPAIN, (40.4153, -3.6845, 16), 6, 19),
    "es-img-ams": (_SPAIN, (40.4153, -3.6845, 16), 14, 17),
    "es-img-mtn50": (_SPAIN, (40.4153, -3.6900, 14), 13, 16),
    "es-img-mtn": (_SPAIN, (40.78, -4.00, 13), 8, 16),
    "es-ter-admin": (_SPAIN, (41.65, -4.72, 8), 6, 11),
    "es-ter-curvas": (_SPAIN, (40.78, -4.00, 14), 14, 16),
    "es-ter-siose": (_SPAIN, (41.65, -4.72, 12), 10, 18),
    "es-ter-rios": (_SPAIN, (41.65, -4.72, 9), 8, 13),
    "es-ter-tren": (_SPAIN, (41.65, -4.72, 10), 8, 14),
    "es-ter-geologia": (_SPAIN, (40.40, -3.70, 8), 7, 11),
    "es-nat-q": (_SPAIN, (41.66, -0.88, 13), 11, 17),
    "es-nat-": (_SPAIN, (37.00, -6.45, 10), 8, 13),
    "eu-": ((34.0, -25.0, 71.0, 45.0), (50.0, 10.0, 4), 3, 7),
    "fr-": ((41.3, -5.2, 51.1, 9.6), (48.8566, 2.3522, 17), 16, 19),
    "es-gijon-": ((43.4, -5.9, 43.7, -5.4), (43.5453, -5.6615, 13), 10, 17),
    "usgs-": (_EARTH, (20.0, 0.0, 2), 2, 4),
    "ne-": (_EARTH, (20.0, 0.0, 2), 2, 4),
}


def target_view(entry_id: str, lat: float, lon: float, zoom: int) -> tuple[float, float, int]:
    """Viewport that shows *entry_id*, staying near the current one when possible."""
    for prefix, ((south, west, north, east), fallback, lowest, highest) in _VIEWS.items():
        if entry_id.startswith(prefix):
            if south <= lat <= north and west <= lon <= east:
                return lat, lon, max(lowest, min(highest, zoom))
            return fallback
    return lat, lon, zoom


# Coloured areas are drawn see-through so the base map stays readable.
LAYER_OPACITY: dict[str, float] = {
    "es-ter-siose": 0.6, "es-ter-geologia": 0.6,
    "es-ast-protegidos": 0.6,
    "es-ast-agrologicas": 0.6,
    "es-ast-incendios": 0.6,
    "es-ast-argayos": 0.6,
    "es-ast-aludes": 0.6,
    "es-nat-q10": 0.6, "es-nat-q100": 0.6, "es-nat-rn2000": 0.5, "es-nat-enp": 0.5,
}


_FIELD_LABELS: dict[str, str] = {
    "estacion": "Station", "título": "Name", "latitud": "Latitude", "longitud": "Longitude",
    "fecha": "Date", "periodo": "Hour", "tmp": "Temperature (°C)", "hr": "Relative humidity (%)",
    "vv": "Wind speed (m/s)", "dd": "Wind direction (°)", "prb": "Pressure (mbar)",
    "rs": "Solar radiation (W/m²)", "ll": "Rain (l/m²)", "so2": "SO₂ (µg/m³)", "no": "NO (µg/m³)",
    "no2": "NO₂ (µg/m³)", "co": "CO (mg/m³)", "pm10": "PM10 (µg/m³)", "pm25": "PM2.5 (µg/m³)",
    "o3": "O₃ (µg/m³)", "ben": "Benzene (µg/m³)", "tol": "Toluene (µg/m³)", "mxil": "Xylene (µg/m³)",
}


def field_label(column: str) -> str:
    """Readable (translated) name of a data column, or the column itself."""
    return t(_FIELD_LABELS[column]) if column in _FIELD_LABELS else column


# Starting look of a catalogue layer (editable afterwards with Layers → Style…):
# label text, marker shape, the column that drives the colour and its thresholds.
LAYER_STYLE: dict[str, dict] = {
    "es-gijon-meteo": {
        "label_template": "{estacion}", "tooltip_template": "{estacion}\nTemp: {tmp} °C\nHum: {hr} %",
        "icon": "circle", "icon_size": 16,
        "color_column": "tmp", "icon_color": "#3b82f6",
        "rules": [(0, "#3b82f6"), (10, "#22c55e"), (20, "#f59e0b"), (30, "#ef4444")]},
    "es-gijon-aire": {
        "label_template": "{estacion}", "tooltip_template": "{estacion}\nNO₂: {no2} µg/m³\nPM10: {pm10} µg/m³",
        "icon": "circle", "icon_size": 16,
        "color_column": "no2", "icon_color": "#22c55e",
        "rules": [(0, "#22c55e"), (40, "#eab308"), (100, "#f97316"), (200, "#ef4444")]},
}


def is_backdrop(entry_id: str) -> bool:
    """Opaque pictures (photos, scanned maps) belong underneath the other layers."""
    return entry_id.startswith("es-img-")


def build_catalog() -> SourcePack:
    """Return the built-in open-data catalogue (names localised via ``t``)."""
    es_cat = t("Spain · Cadastre")
    es_agri = t("Spain · Agriculture (SIGPAC)")
    eu_adm = t("Europe · Boundaries")
    eu_fr = t("Europe · France")
    world = t("World · Explore")
    zoom_hint = " " + t("Zoom in (street level) and pan: only the visible area is downloaded.")

    click = " " + t("Use the Identify tool (I) and click a parcel to see its data.")
    es = [
        _wms_image(
            "es-cat-map", t("Cadastral map"), es_cat,
            t("Cadastral cartography of Spain (parcels, buildings, labels) as a map image. Visible from street level.")
            + click,
            _CATASTRO_WMS, "Catastro", "1.1.1",
            ["catastro", "parcelas", "parcels", "edificios", "España"], identify="catastro"),
        _wms_image(
            "es-cat-parcels", t("Cadastral parcels"), es_cat,
            t("Only the parcel boundaries, lighter and cleaner to draw over.") + click,
            _CATASTRO_WMS, "PARCELA", "1.1.1",
            ["catastro", "parcelas", "parcels", "España"], identify="catastro"),
        _wms_image(
            "es-cat-buildings", t("Buildings and constructions (Catastro)"), es_cat,
            t("Building footprints and constructions from the cadastre.") + click,
            _CATASTRO_WMS, "CONSTRU", "1.1.1",
            ["catastro", "edificios", "buildings", "España"], identify="catastro"),
        _wms_image(
            "es-sigpac-recinto", t("SIGPAC — plots (recintos)"), es_agri,
            t("Agricultural plots of Spain's land-parcel identification system (FEGA). Click a plot for province, municipality, polygon, parcel, area, slope, altitude and land use.")
            + click,
            _SIGPAC_WMS, "AU.Sigpac:recinto", "1.3.0",
            ["sigpac", "agricultura", "recintos", "FEGA", "España"],
            identify="wms_json", info_layer="AU.Sigpac:recinto"),
        _wms_image(
            "es-sigpac-cultivo", t("SIGPAC — declared crops"), es_agri,
            t("Crop declared in each plot (current campaign). Click for the plot's data.") + click,
            _SIGPAC_WMS, "AU.Sigpac:cultivo_declarado", "1.3.0",
            ["sigpac", "cultivos", "crops", "FEGA", "España"],
            identify="wms_json", info_layer="AU.Sigpac:recinto"),
        _wms_image(
            "es-sigpac-paisaje", t("SIGPAC — landscape elements"), es_agri,
            t("Hedges, walls, ponds and other landscape elements protected in agricultural plots.") + click,
            _SIGPAC_WMS, "AU.Sigpac:e_paisaje", "1.3.0",
            ["sigpac", "paisaje", "landscape", "FEGA", "España"],
            identify="wms_json", info_layer="AU.Sigpac:recinto"),
    ]

    es_img_cat = t("Spain · Photos and maps")
    es_img = [
        _wms_image(
            "es-img-pnoa", t("Aerial photo (PNOA)"), es_img_cat,
            t("Latest aerial orthophoto of all Spain. Source: IGN, CC BY 4.0."),
            f"{_IGN}/wms-inspire/pnoa-ma", "OI.OrthoimageCoverage", "1.3.0",
            ["PNOA", "ortofoto", "satélite", "aerial"]),
        _wms_image(
            "es-img-ams", t("Aerial photo 1956-57 (American flight)"), es_img_cat,
            t("See how a place looked in the 1950s. Source: IGN, CC BY 4.0."),
            f"{_IGN}/wms/pnoa-historico", "AMS_1956-1957", "1.3.0",
            ["histórico", "historic", "1956", "ortofoto"]),
        _wms_image(
            "es-img-mtn", t("National topographic map (IGN)"), es_img_cat,
            t("The classic IGN topographic map, with relief, paths and place names. CC BY 4.0."),
            f"{_IGN}/wms-inspire/mapa-raster", "mtn_rasterizado", "1.3.0",
            ["MTN", "topográfico", "senderos", "topographic"]),
        _wms_image(
            "es-img-mtn50", t("Historic map, first edition (MTN50)"), es_img_cat,
            t("Scanned first edition of the 1:50,000 national map. Source: IGN, CC BY 4.0."),
            f"{_IGN}/wms/primera-edicion-mtn", "MTN50", "1.3.0",
            ["histórico", "historic", "antiguo", "MTN50"]),
    ]

    es_ter_cat = t("Spain · Territory")
    es_ter = [
        _wms_image(
            "es-ter-admin", t("Administrative boundaries"), es_ter_cat,
            t("Regions, provinces and municipalities. Best seen zoomed out. Source: IGN, CC BY 4.0."),
            f"{_IGN}/wms-inspire/unidades-administrativas", "AU.AdministrativeBoundary", "1.3.0",
            ["municipios", "provincias", "límites", "boundaries"], identify="wms_json", info_layer="AU.AdministrativeUnit"),
        _wms_image(
            "es-ter-curvas", t("Contour lines"), es_ter_cat,
            t("Elevation contour lines from the national terrain model. Source: IGN, CC BY 4.0."),
            f"{_IDEE}/mdt", "EL.ContourLine", "1.3.0",
            ["relieve", "altitud", "contour", "MDT"]),
        _wms_image(
            "es-ter-siose", t("Land cover and use (SIOSE)"), es_ter_cat,
            t("What each piece of land is used for. Source: IGN, CC BY 4.0."),
            f"{_IDEE}/ocupacion-suelo", "LC.LandCoverSurfaces", "1.3.0",
            ["SIOSE", "usos del suelo", "land use"], identify="wms_json", info_layer="LC.LandCoverSurfaces"),
        _wms_image(
            "es-ter-rios", t("Rivers"), es_ter_cat,
            t("River network with names. Source: IGN, CC BY 4.0."),
            f"{_IDEE}/hidrografia", "HY.Network", "1.3.0",
            ["agua", "hidrografía", "rivers"]),
        _wms_image(
            "es-ter-tren", t("Railway network"), es_ter_cat,
            t("Railway lines of Spain. Source: IGN, CC BY 4.0."),
            f"{_IDEE}/transportes", "TN.RailTransportNetwork.RailwayLink", "1.3.0",
            ["tren", "ferrocarril", "railway"]),
        _wms_image(
            "es-ter-geologia", t("Geological map (1:1,000,000)"), es_ter_cat,
            t("Rock types of Spain, for a regional view. Source: IGME, under its licence of use."),
            _IGME, "0", "1.3.0",
            ["IGME", "geología", "rocas", "geology"]),
    ]

    es_nat_cat = t("Spain · Nature and flood risk")
    es_nat = [
        _wms_image(
            "es-nat-q10", t("Flood zones, high probability (10 years)"), es_nat_cat,
            t("River flooding expected on average every 10 years. Source: MITECO, CC BY 4.0."),
            _AGUA, "Zi_laminas_q10", "1.3.0",
            ["inundación", "flood", "SNCZI", "riesgo"], identify="wms_json", info_layer="Zi_laminas_q10"),
        _wms_image(
            "es-nat-q100", t("Flood zones, medium probability (100 years)"), es_nat_cat,
            t("River flooding expected on average every 100 years. Source: MITECO, CC BY 4.0."),
            _AGUA, "Zi_laminas_q100", "1.3.0",
            ["inundación", "flood", "SNCZI", "riesgo"], identify="wms_json", info_layer="Zi_laminas_q100"),
        _wms_image(
            "es-nat-rn2000", t("Natura 2000 network"), es_nat_cat,
            t("Sites protected under European nature directives. Source: MITECO (IEPNB)."),
            f"{_IEPNB}/RN2000/rn2000/wms", "rn2000", "1.3.0",
            ["natura", "ZEPA", "LIC", "protegido"], identify="wms_json", info_layer="rn2000"),
        _wms_image(
            "es-nat-enp", t("Protected natural areas"), es_nat_cat,
            t("National and natural parks, reserves and other protected areas. Source: MITECO (IEPNB)."),
            f"{_IEPNB}/ENP/enp/wms", "enp", "1.3.0",
            ["parques", "ENP", "reservas", "protected"], identify="wms_json", info_layer="enp"),
    ]

    ast_cat = t("Principado de Asturias")
    ast = [
        _wms_image(
            "es-ast-concejos", t("Municipalities (concejos)"), ast_cat,
            t("The 78 municipalities of Asturias. Source: Principado de Asturias."),
            _asturias("UnidadesAdministrativas"), "Concejos", "1.3.0",
            ["Asturias", "concejos", "municipios"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-parroquias", t("Parishes"), ast_cat,
            t("Boundaries of the rural and urban parishes. Source: Principado de Asturias."),
            _asturias("UnidadesAdministrativas"), "Parroquias", "1.3.0",
            ["Asturias", "parroquias"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-protegidos", t("Protected areas of Asturias"), ast_cat,
            t("National park, natural parks, reserves, monuments and protected landscapes. Source: Principado de Asturias."),
            _asturias("EspaciosProtegidos"), "Parque_Nacional15294,Parques_Naturales18451,Reservas_Naturales9269,Paisajes_Protegidos15657,Monumentos_Naturales_-_Polígonos58284", "1.3.0",
            ["Asturias", "parques", "Picos de Europa", "Somiedo", "Redes"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-sendas", t("Greenways"), ast_cat,
            t("Greenways for walking and cycling, such as the Senda del Oso. Source: Principado de Asturias."),
            _asturias("SendasVerdes"), "Sendas_Verdes44784", "1.3.0",
            ["Asturias", "senderismo", "bici", "Senda del Oso"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-camino", t("Camino de Santiago"), ast_cat,
            t("Official stages and public pilgrim hostels. Source: Principado de Asturias."),
            _asturias("CaminoDeSantiago"), "Camino_de_Santiago9467,Albergues", "1.3.0",
            ["Asturias", "peregrinos", "albergues"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-playas", t("Beaches and lighthouses"), ast_cat,
            t("Beaches and lighthouses of the Asturian coast. Source: Principado de Asturias."),
            _asturias("PlayasYFaros"), "Playas,Faros", "1.3.0",
            ["Asturias", "playa", "faro", "costa"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-miradores", t("Viewpoints"), ast_cat,
            t("Viewpoints of Asturias. Click one for its name. Source: Principado de Asturias."),
            _asturias("Miradores"), "Miradores", "1.3.0",
            ["Asturias", "mirador", "vistas"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-areas-recreativas", t("Recreation areas"), ast_cat,
            t("Picnic and recreation areas. Source: Principado de Asturias."),
            _asturias("AreasRecreativas"), "Áreas_Recreativas32594", "1.3.0",
            ["Asturias", "merendero", "picnic"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-campings", t("Campsites"), ast_cat,
            t("Campsites with category and number of places. Source: Principado de Asturias."),
            _asturias("Campings"), "Campings", "1.3.0",
            ["Asturias", "camping", "alojamiento"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-cultura", t("Heritage and museums"), ast_cat,
            t("Pre-Romanesque art, World Heritage sites, museums and archaeological sites. Source: Principado de Asturias."),
            _asturias("Cultura_IDEAS"), "Prerrománico_Asturiano38618,Patrimonio_de_la_Humanidad39378,Museos_y_otros_espacios_culturales48880,Espacios_Arqueológicos_visitables60599", "1.3.0",
            ["Asturias", "prerrománico", "museos", "arqueología"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-salmon", t("Salmon fishing pools"), ast_cat,
            t("Salmon pools on the Asturian rivers, with their names. Source: Principado de Asturias."),
            _asturias("Pesca_Fluvial"), "Pozos_y_zonas_de_pesca_de_salmón43470", "1.3.0",
            ["Asturias", "salmón", "pesca", "Narcea", "Sella"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-manzanos", t("Apple orchards"), ast_cat,
            t("Parcels planted with apple trees. Source: Principado de Asturias."),
            _asturias("FrutalesYCultivos"), "Manzanos_-_Parcelas20592", "1.3.0",
            ["Asturias", "manzana", "sidra", "pomarada"]),
        _wms_image(
            "es-ast-agrologicas", t("Agrological land classes"), ast_cat,
            t("How suitable the land is for farming (classes I to VIII). Source: Principado de Asturias."),
            _asturias("ClasesAgrologicas"), "Clases_Agrológicas12197", "1.3.0",
            ["Asturias", "suelo", "agricultura"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-incendios", t("Forest fire susceptibility"), ast_cat,
            t("How prone each area is to forest fires. Source: Principado de Asturias."),
            _asturias("RiesgosNaturales"), "Incendios_Forestales50465", "1.3.0",
            ["Asturias", "incendio", "riesgo", "fuego"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-argayos", t("Landslide and rockfall susceptibility"), ast_cat,
            t("Rockfalls, large mass movements and shallow landslides. Source: Principado de Asturias."),
            _asturias("RiesgosNaturales"), "Desprendimientos_de_Rocas65049,Grandes_Movimientos_en_Masa24298,Deslizamientos_Superficiales26689", "1.3.0",
            ["Asturias", "argayo", "deslizamiento", "riesgo"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-aludes", t("Snow avalanche susceptibility"), ast_cat,
            t("Avalanche-prone slopes of the mountains. Source: Principado de Asturias."),
            _asturias("RiesgosNaturales"), "Aludes_de_nieve4167", "1.3.0",
            ["Asturias", "alud", "nieve", "riesgo"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-bic", t("Cultural heritage (BIC)"), ast_cat,
            t("Assets of Cultural Interest: points, areas and protection zones, plus the Ruta de la Plata - La Carisa. Source: Principado de Asturias."),
            _asturias("BienesDeInteresCultural"), "Bienes_de_Interés_Cultural_-_Puntos49598,Áreas,Entornos_de_Protección21788", "1.3.0",
            ["Asturias", "BIC", "patrimonio", "heritage"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-turismo", t("Tourist offices"), ast_cat,
            t("Tourist information offices of Asturias. Source: Principado de Asturias."),
            _asturias("Oficinas_Turismo"), "Oficinas_de_Turismo18713", "1.3.0",
            ["Asturias", "turismo", "oficinas", "tourism"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-cuevas", t("Caves in protected areas"), ast_cat,
            t("Inventory of caves and cavities in the protected natural areas (grouped). Source: Principado de Asturias."),
            _asturias("Inventario_Cavidades_ENP"), "Cavidades_(Agrupación)4409", "1.3.0",
            ["Asturias", "cuevas", "cavidades", "espeleología"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-escalada", t("Climbing zones"), ast_cat,
            t("Climbing zones and the areas subject to climbing regulation. Source: Principado de Asturias."),
            _asturias("Regulacion_Escalada"), "Zonas_de_Escalada45841,Áreas_sometidas_a_regulación60744", "1.3.0",
            ["Asturias", "escalada", "climbing", "montaña"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-caza", t("Hunting grounds"), ast_cat,
            t("Boundaries of the hunting grounds. Source: Principado de Asturias."),
            _asturias("Terrenos_Cinegeticos"), "Límites_de_terrenos_cinegético3267", "1.3.0",
            ["Asturias", "caza", "cinegético", "hunting"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-ayuntamientos", t("Town halls"), ast_cat,
            t("Town halls (casas consistoriales) of the Asturian municipalities. Source: Principado de Asturias."),
            _asturias("Servicios_Administrativos"), "Casas_Consistoriales27126", "1.3.0",
            ["Asturias", "ayuntamiento", "concejos", "administración"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-tren", t("Railway network and stations"), ast_cat,
            t("Railway lines, stops and stations of Asturias. Source: Principado de Asturias."),
            _asturias("RedesDeTransporte"), "Red_ferroviaria63246", "1.3.0",
            ["Asturias", "tren", "ferrocarril", "FEVE", "Renfe"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-eolica", t("Wind turbines"), ast_cat,
            t("Wind turbines of Asturias. Source: Principado de Asturias."),
            _asturias("ServiciosInstalaciones"), "Aerogeneradores", "1.3.0",
            ["Asturias", "eólica", "energía", "wind"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-embalses", t("Reservoirs and lakes"), ast_cat,
            t("Reservoirs, lakes and ponds of Asturias. Source: Principado de Asturias."),
            _asturias("Hidrografia"), "Embalses,Lagos_y_Lagunas47929", "1.3.0",
            ["Asturias", "embalses", "lagos", "agua"], identify="wms_json", view_click=True),
        _wms_image(
            "es-ast-rios", t("River network (Asturias)"), ast_cat,
            t("Detailed river network of Asturias. Source: Principado de Asturias."),
            _asturias("Hidrografia"), "Red_fluvial37347", "1.3.0",
            ["Asturias", "ríos", "rivers", "hidrografía"], identify="wms_json", view_click=True),
    ]

    eu = [
        _geojson("eu-nuts0", t("EU countries (NUTS 0)"), eu_adm,
                 t("Country boundaries of Europe, Eurostat GISCO (NUTS level 0, 2021)."),
                 f"{_GISCO}/nuts/geojson/NUTS_RG_20M_2021_4326_LEVL_0.geojson",
                 ["eurostat", "gisco", "NUTS", "countries", "paises"]),
        _geojson("eu-nuts1", t("Major regions (NUTS 1)"), eu_adm,
                 t("Large regions of Europe, Eurostat GISCO (NUTS level 1, 2021)."),
                 f"{_GISCO}/nuts/geojson/NUTS_RG_20M_2021_4326_LEVL_1.geojson",
                 ["eurostat", "gisco", "NUTS", "regions"]),
        _geojson("eu-nuts2", t("Regions (NUTS 2)"), eu_adm,
                 t("Basic regions of Europe, Eurostat GISCO (NUTS level 2, 2021). In Spain: autonomous communities."),
                 f"{_GISCO}/nuts/geojson/NUTS_RG_20M_2021_4326_LEVL_2.geojson",
                 ["eurostat", "gisco", "NUTS", "comunidades", "regions"]),
        _geojson("eu-nuts3", t("Provinces / counties (NUTS 3)"), eu_adm,
                 t("Small regions of Europe, Eurostat GISCO (NUTS level 3, 2021). In Spain: provinces."),
                 f"{_GISCO}/nuts/geojson/NUTS_RG_20M_2021_4326_LEVL_3.geojson",
                 ["eurostat", "gisco", "NUTS", "provincias", "provinces"]),
        _wfs_viewport(
            "fr-bdtopo-buildings", t("Buildings (France, BD TOPO)"), eu_fr,
            t("French building footprints from IGN BD TOPO (Licence Ouverte).") + zoom_hint,
            "https://data.geopf.fr/wfs/ows", "BDTOPO_V3:batiment",
            ["france", "IGN", "buildings", "BD TOPO"]),
    ]

    gijon_cat = t("Gijón · Open data")
    gijon = [
        _rest("es-gijon-aire", t("Air quality stations (Gijón)"), gijon_cat,
              t("Latest air-quality reading (NO₂, PM10, PM2.5, O₃, SO₂, CO…) at each monitoring station of Gijón. Click a marker for all values (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=1&tipo=JSON", "calidadairemediatemporales.calidadairemediatemporal",
              ["gijón", "aire", "air quality", "estaciones", "opendata"],
              lat_field="latitud", lon_field="longitud",
              extra={"latest_by": "estacion", "latest_order": "fecha,periodo",
                     "latest_require": "no2"}),
        _rest("es-gijon-meteo", t("Weather stations (Gijón)"), gijon_cat,
              t("Latest temperature, humidity, wind, pressure, radiation and rain at each station of Gijón, drawn as markers labelled with the temperature. Click a marker for all values (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=1&tipo=JSON", "calidadairemediatemporales.calidadairemediatemporal",
              ["gijón", "meteorología", "weather", "temperatura", "viento", "estaciones", "opendata"],
              lat_field="latitud", lon_field="longitud",
              extra={"latest_by": "estacion", "latest_order": "fecha,periodo",
                     "latest_require": "tmp"}),
        _rest("es-gijon-alojamientos", t("Accommodation (Gijón)"), gijon_cat,
              t("Hotels, apartments and rural houses of Gijón with address and contact (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=759&tipo=JSON", "",
              ["gijón", "alojamientos", "hoteles", "accommodation", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-bibliotecas", t("Libraries (Gijón)"), gijon_cat,
              t("Municipal libraries and reading centres of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=739&tipo=JSON", "",
              ["gijón", "bibliotecas", "libraries", "cultura", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-piscinas", t("Swimming pools (Gijón)"), gijon_cat,
              t("Municipal swimming pools of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=740&tipo=JSON", "",
              ["gijón", "piscinas", "pools", "deporte", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-deportes", t("Sports facilities (Gijón)"), gijon_cat,
              t("Sports complexes and pavilions of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=751&tipo=JSON", "",
              ["gijón", "deporte", "pabellones", "sports", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-colegios", t("Public schools (Gijón)"), gijon_cat,
              t("Public primary schools of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=754&tipo=JSON", "",
              ["gijón", "colegios", "schools", "educación", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-institutos", t("Secondary schools (Gijón)"), gijon_cat,
              t("Secondary schools (IES) of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=806&tipo=JSON", "",
              ["gijón", "institutos", "IES", "educación", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-infantil", t("Nursery schools (Gijón)"), gijon_cat,
              t("Municipal early-childhood schools of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=753&tipo=JSON", "",
              ["gijón", "escuelas infantiles", "guardería", "educación", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-emergencias", t("Emergency services (Gijón)"), gijon_cat,
              t("Fire brigade, local police and traffic office of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=755&tipo=JSON", "",
              ["gijón", "bomberos", "policía", "emergencias", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-mayores", t("Municipal social centres (Gijón)"), gijon_cat,
              t("Social services, senior centres and community facilities of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=742&tipo=JSON", "",
              ["gijón", "servicios sociales", "mayores", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-atencion", t("Citizen service offices (Gijón)"), gijon_cat,
              t("Citizen service offices of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=741&tipo=JSON", "",
              ["gijón", "atención ciudadana", "oficinas", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-cajeros", t("Citizen kiosks (Gijón)"), gijon_cat,
              t("Citizen self-service kiosks of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=748&tipo=JSON", "",
              ["gijón", "cajero ciudadano", "tramites", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-playas", t("Beaches (Gijón)"), gijon_cat,
              t("Beaches of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=749&tipo=JSON", "",
              ["gijón", "playas", "beaches", "costa", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-parques", t("Parks and gardens (Gijón)"), gijon_cat,
              t("Parks and gardens of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=792&tipo=JSON", "",
              ["gijón", "parques", "jardines", "parks", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-museos", t("Museums (Gijón)"), gijon_cat,
              t("Museums and exhibition spaces of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=790&tipo=JSON", "",
              ["gijón", "museos", "museums", "cultura", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-monumentos", t("Monuments (Gijón)"), gijon_cat,
              t("Monuments and sculptures of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=743&tipo=JSON", "",
              ["gijón", "monumentos", "monuments", "turismo", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-restaurantes", t("Restaurants and tourist venues (Gijón)"), gijon_cat,
              t("Restaurants, cider houses and venues listed by the tourism service of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=810&tipo=JSON", "",
              ["gijón", "restaurantes", "sidrerías", "turismo", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-hoteles", t("Hotels (Gijón)"), gijon_cat,
              t("Hotels of Gijón with address and contact (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=736&tipo=JSON", "",
              ["gijón", "hoteles", "hotels", "turismo", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-apartamentos", t("Tourist apartments (Gijón)"), gijon_cat,
              t("Tourist apartments of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=761&tipo=JSON", "",
              ["gijón", "apartamentos", "turismo", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-golf", t("Golf courses (Gijón)"), gijon_cat,
              t("Golf courses of Gijón (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=768&tipo=JSON", "",
              ["gijón", "golf", "deporte", "opendata"],
              location_field="localizacion"),
        _rest("es-gijon-paradas-bus", t("Bus stops (Gijón)"), gijon_cat,
              t("Every stop of the Gijón bus network, listed once (UTM coordinates converted automatically) (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=948&tipo=JSON", "agrupacion_paradalineabus.paradalineabus",
              ["gijón", "autobús", "bus", "paradas", "emtusa", "transporte", "opendata"],
              extra={"utm_x_field": "icoordenadautmx", "utm_y_field": "icoordenadautmy",
                     "utm_epsg": "23030", "unique_by": "iidparada", "label_template": "{parada}"}),
        _rest("es-gijon-alumbrado", t("Street-lighting control cabinets (Gijón)"), gijon_cat,
              t("Control cabinets of the public lighting network with their installed power in watts (Ayuntamiento de Gijón open data portal)."),
              f"{_GIJON}?id=163&tipo=JSON", "cuadromandos.cuadromando",
              ["gijón", "alumbrado", "lighting", "energía", "opendata"],
              lat_field="latitud", lon_field="longitud"),
    ]

    fun = [
        _geojson("usgs-quakes-day", t("Earthquakes — last 24 h"), world,
                 t("Worldwide earthquakes of the last day (USGS, public domain). Updates every minute."),
                 f"{_USGS}/all_day.geojson", ["USGS", "earthquakes", "sismos", "live"]),
        _geojson("usgs-quakes-week", t("Earthquakes M2.5+ — last 7 days"), world,
                 t("Worldwide earthquakes of magnitude 2.5 or more in the last week (USGS)."),
                 f"{_USGS}/2.5_week.geojson", ["USGS", "earthquakes", "sismos"]),
        _geojson("usgs-quakes-significant", t("Significant earthquakes — last 30 days"), world,
                 t("The most significant earthquakes of the last month (USGS)."),
                 f"{_USGS}/significant_month.geojson", ["USGS", "earthquakes", "sismos"]),
        _geojson("ne-countries", t("World countries"), world,
                 t("Country polygons of the world, Natural Earth 1:110m (public domain)."),
                 f"{_NE}/ne_110m_admin_0_countries.geojson", ["natural earth", "countries", "paises"]),
        _geojson("ne-places", t("Populated places"), world,
                 t("Major cities and towns of the world, Natural Earth 1:110m (public domain)."),
                 f"{_NE}/ne_110m_populated_places.geojson", ["natural earth", "cities", "ciudades"]),
    ]

    return SourcePack(
        meta=SourcePackMeta(
            name=t("Open Data Catalog"),
            author="BIMAP",
            description=t("Free and open geodata from Spain, Europe and the world. Pick a layer, tweak it and add it to your map."),
            version="1.1.0",
            license=t("Open data — check the terms of reuse of each provider"),
        ),
        sources=es + es_img + es_ter + es_nat + ast + gijon + eu + fun,
    )
