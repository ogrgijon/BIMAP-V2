"""Project-type templates for the New Project wizard.

A template is plain data (layers, symbol palette, line/area style presets and
data-collection forms) that :func:`build_project` turns into a ready-to-use
:class:`~bimap.models.project.Project`.  All user-visible text is stored as
``(english, spanish)`` pairs and resolved once, when the project is built, so
the resulting ``.bimap`` file is self-contained in the chosen language.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from bimap.i18n import get_language
from bimap.models.form_design import FieldType, FormDesign, FormField
from bimap.models.layer import Layer
from bimap.models.project import Project
from bimap.models.style import (
    BorderStyle,
    HatchPattern,
    LabelStyle,
    StylePreset,
    ZoneStyle,
)
from bimap.models.symbol_palette import PaletteSymbol
from bimap.data.symbol_library import SYMBOLS, symbol_value

Bi = tuple[str, str]   # (English, Spanish)


def _pick(text: Bi, lang: str) -> str:
    return text[1] if lang == "es" else text[0]


# ── Spec dataclasses ──────────────────────────────────────────────────────────

@dataclass(frozen=True)
class FieldSpec:
    label: Bi
    type: FieldType = FieldType.TEXT
    options: tuple[Bi, ...] = ()
    required: bool = False


@dataclass(frozen=True)
class FormSpec:
    key: str
    name: Bi
    target: str                       # "keypoint" | "zone" | "both"
    fields: tuple[FieldSpec, ...]


@dataclass(frozen=True)
class LayerSpec:
    key: str
    name: Bi
    color: str


@dataclass(frozen=True)
class SymbolSpec:
    symbol: str                       # id in symbol_library.SYMBOLS
    layer: str                        # LayerSpec.key
    form: str = ""                    # FormSpec.key


@dataclass(frozen=True)
class StyleSpec:
    name: Bi
    color: str
    width: int = 3
    border: BorderStyle = BorderStyle.SOLID
    fill_alpha: int = 0               # 0 = line style, >0 = area style
    hatch: HatchPattern = HatchPattern.NONE


@dataclass(frozen=True)
class ProjectTemplate:
    id: str
    name: Bi
    description: Bi
    color: str
    icon: str                         # symbol id shown on the wizard card
    layers: tuple[LayerSpec, ...] = ()
    symbols: tuple[SymbolSpec, ...] = ()
    styles: tuple[StyleSpec, ...] = ()
    forms: tuple[FormSpec, ...] = ()
    zoom: int = 16
    tags: tuple[Bi, ...] = field(default_factory=tuple)


# ── Compact constructors ──────────────────────────────────────────────────────

def _L(key: str, en: str, es: str, color: str) -> LayerSpec:
    return LayerSpec(key, (en, es), color)


def _S(symbol: str, layer: str, form: str = "") -> SymbolSpec:
    return SymbolSpec(symbol, layer, form)


def _line(en: str, es: str, color: str, width: int = 3,
          border: BorderStyle = BorderStyle.SOLID) -> StyleSpec:
    return StyleSpec((en, es), color, width, border)


def _area(en: str, es: str, color: str, alpha: int = 60,
          hatch: HatchPattern = HatchPattern.NONE) -> StyleSpec:
    return StyleSpec((en, es), color, 2, BorderStyle.SOLID, alpha, hatch)


def _f(en: str, es: str, ftype: FieldType = FieldType.TEXT,
       options: tuple[Bi, ...] = (), required: bool = False) -> FieldSpec:
    return FieldSpec((en, es), ftype, options, required)


def _opts(*pairs: Bi) -> tuple[Bi, ...]:
    return pairs


_DASH, _DOT = BorderStyle.DASHED, BorderStyle.DOTTED
_TEXT, _NUM, _DD = FieldType.TEXT, FieldType.NUMBER, FieldType.DROPDOWN
_DATE, _CHK, _AREA = FieldType.DATE, FieldType.CHECKBOX, FieldType.TEXTAREA

_CONDITION = _opts(("Good", "Bueno"), ("Fair", "Regular"), ("Poor", "Deficiente"),
                   ("Out of service", "Fuera de servicio"))
_PRIORITY = _opts(("Low", "Baja"), ("Medium", "Media"), ("High", "Alta"),
                  ("Critical", "Crítica"))
_STATUS = _opts(("Open", "Abierta"), ("In progress", "En curso"),
                ("Resolved", "Resuelta"), ("Closed", "Cerrada"))


def _asset(key: str, en: str, es: str, *extra: FieldSpec,
           target: str = "keypoint") -> FormSpec:
    """Asset form: common identification + condition fields plus *extra*."""
    return FormSpec(key, (en, es), target, (
        _f("Asset ID", "Código de activo", required=True),
        *extra,
        _f("Condition", "Estado de conservación", _DD, _CONDITION),
        _f("Installation date", "Fecha de instalación", _DATE),
        _f("Last inspection", "Última inspección", _DATE),
        _f("Notes", "Observaciones", _AREA),
    ))


def _incident(key: str = "incident", *extra: FieldSpec) -> FormSpec:
    return FormSpec(key, ("Incident report", "Parte de incidencia"), "both", (
        _f("Reference", "Referencia", required=True),
        _f("Type", "Tipo"),
        *extra,
        _f("Priority", "Prioridad", _DD, _PRIORITY),
        _f("Reported on", "Fecha de aviso", _DATE),
        _f("Status", "Estado", _DD, _STATUS),
        _f("Resolved on", "Fecha de resolución", _DATE),
        _f("Description", "Descripción", _AREA),
    ))


# ── Templates ─────────────────────────────────────────────────────────────────

_ELECTRIC = ProjectTemplate(
    "electric", ("Electric supply", "Suministro eléctrico"),
    ("Generation, transmission and distribution networks: towers, poles, transformer "
     "centres, switchgear, cabinets, meters and the HV / MV / LV lines between them.",
     "Redes de generación, transporte y distribución: torres, apoyos, centros de "
     "transformación, aparamenta, armarios, contadores y las líneas AT / MT / BT."),
    "#F9A825", "el_transformer",
    layers=(
        _L("gen", "Generation", "Generación", "#2E7D32"),
        _L("hv", "High voltage", "Alta tensión", "#C62828"),
        _L("mv", "Medium voltage", "Media tensión", "#EF6C00"),
        _L("lv", "Low voltage", "Baja tensión", "#F9A825"),
        _L("ct", "Transformer centres", "Centros de transformación", "#6A1B9A"),
        _L("meter", "Meters & customers", "Contadores y clientes", "#1565C0"),
        _L("inc", "Incidents", "Incidencias", "#B71C1C"),
    ),
    symbols=(
        _S("el_tower", "hv", "asset"), _S("el_substation", "hv", "asset"),
        _S("el_ct", "ct", "ct"), _S("el_transformer", "ct", "ct"),
        _S("el_pole", "mv", "asset"), _S("el_switch", "mv", "asset"),
        _S("el_cabinet", "lv", "asset"), _S("el_manhole", "lv", "asset"),
        _S("el_ev", "lv", "asset"), _S("el_meter", "meter", "meter"),
        _S("el_solar", "gen", "asset"), _S("el_generator", "gen", "asset"),
        _S("el_fault", "inc", "incident"),
    ),
    styles=(
        _line("HV line (>45 kV)", "Línea AT (>45 kV)", "#C62828", 5),
        _line("MV line (1–45 kV)", "Línea MT (1–45 kV)", "#EF6C00", 4),
        _line("LV line (<1 kV)", "Línea BT (<1 kV)", "#F9A825", 3),
        _line("MV underground cable", "Cable subterráneo MT", "#EF6C00", 3, _DASH),
        _line("LV underground cable", "Cable subterráneo BT", "#F9A825", 3, _DASH),
        _area("Easement strip", "Franja de servidumbre", "#C62828", 40, HatchPattern.DIAGONAL),
        _area("Supply area", "Área de suministro", "#F9A825", 45),
    ),
    forms=(
        _asset("asset", "Electrical asset", "Activo eléctrico",
               _f("Voltage level", "Nivel de tensión", _DD,
                  _opts(("LV", "BT"), ("MV", "MT"), ("HV", "AT"))),
               _f("Owner", "Titular")),
        _asset("ct", "Transformer centre", "Centro de transformación",
               _f("Rated power (kVA)", "Potencia (kVA)", _NUM),
               _f("Primary voltage (kV)", "Tensión primaria (kV)", _NUM),
               _f("Secondary voltage (V)", "Tensión secundaria (V)", _NUM)),
        FormSpec("meter", ("Meter", "Contador"), "keypoint", (
            _f("Serial number", "Nº de serie", required=True),
            _f("Supply point (CUPS)", "Punto de suministro (CUPS)"),
            _f("Contracted power (kW)", "Potencia contratada (kW)", _NUM),
            _f("Tariff", "Tarifa"),
            _f("Smart meter", "Contador inteligente", _CHK),
        )),
        _incident(),
    ),
)

_WATER = ProjectTemplate(
    "water", ("Water supply", "Abastecimiento de agua"),
    ("Drinking-water networks: sources, reservoirs, pumping, mains, valves, hydrants, "
     "connections and meters, plus leak and burst tracking.",
     "Redes de agua potable: captaciones, depósitos, bombeos, conducciones, válvulas, "
     "hidrantes, acometidas y contadores, con seguimiento de fugas y averías."),
    "#1976D2", "wa_valve",
    layers=(
        _L("src", "Sources & reservoirs", "Captaciones y depósitos", "#0277BD"),
        _L("main", "Trunk mains", "Conducciones principales", "#0D47A1"),
        _L("dist", "Distribution network", "Red de distribución", "#1976D2"),
        _L("valve", "Valves & control", "Válvulas y maniobra", "#00838F"),
        _L("hyd", "Hydrants", "Hidrantes", "#C62828"),
        _L("conn", "Connections & meters", "Acometidas y contadores", "#26A69A"),
        _L("inc", "Leaks & bursts", "Fugas y averías", "#E65100"),
    ),
    symbols=(
        _S("wa_tank", "src", "asset"), _S("wa_well", "src", "asset"),
        _S("wa_treatment", "src", "asset"), _S("wa_pump", "main", "asset"),
        _S("wa_join", "dist", "asset"), _S("wa_valve", "valve", "pipe"),
        _S("wa_prv", "valve", "pipe"), _S("wa_hydrant", "hyd", "pipe"),
        _S("wa_meter", "conn", "asset"), _S("wa_connection", "conn", "asset"),
        _S("wa_leak", "inc", "incident"),
    ),
    styles=(
        _line("Trunk main (DN>300)", "Conducción principal (DN>300)", "#0D47A1", 5),
        _line("Distribution main", "Red de distribución", "#1976D2", 3),
        _line("Service connection", "Acometida", "#4FC3F7", 2),
        _line("Main to renew", "Tubería a renovar", "#E65100", 3, _DASH),
        _area("Hydraulic sector (DMA)", "Sector hidráulico (DMA)", "#1976D2", 40),
        _area("Low-pressure zone", "Zona de baja presión", "#E65100", 45, HatchPattern.DIAGONAL),
    ),
    forms=(
        _asset("asset", "Water asset", "Activo de agua",
               _f("Capacity / flow", "Capacidad / caudal")),
        _asset("pipe", "Valve / hydrant", "Válvula / hidrante",
               _f("Diameter (mm)", "Diámetro (mm)", _NUM),
               _f("Material", "Material", _DD,
                  _opts(("Ductile iron", "Fundición dúctil"), ("PE", "PE"),
                        ("PVC", "PVC"), ("Steel", "Acero"),
                        ("Fibre cement", "Fibrocemento"))),
               _f("Normally open", "Normalmente abierta", _CHK)),
        _incident("incident",
                  _f("Cause", "Causa"),
                  _f("Estimated loss (m³/h)", "Pérdida estimada (m³/h)", _NUM)),
    ),
)

_SEWER = ProjectTemplate(
    "sewer", ("Sewer & drainage", "Alcantarillado y drenaje"),
    ("Wastewater and stormwater networks: collectors, manholes, gullies, pumping "
     "stations, outfalls and treatment works, with CCTV inspection records.",
     "Redes de saneamiento y pluviales: colectores, pozos de registro, imbornales, "
     "bombeos, vertidos y depuradoras, con inspecciones CCTV."),
    "#6D4C41", "sw_manhole",
    layers=(
        _L("coll", "Collectors", "Colectores", "#5D4037"),
        _L("ww", "Wastewater network", "Red de residuales", "#8D6E63"),
        _L("sw", "Stormwater network", "Red de pluviales", "#0288D1"),
        _L("mh", "Manholes", "Pozos de registro", "#455A64"),
        _L("inlet", "Inlets & gullies", "Imbornales y sumideros", "#00897B"),
        _L("plant", "Pumping & treatment", "Bombeos y depuración", "#6A1B9A"),
        _L("inc", "Blockages & floods", "Obstrucciones e inundaciones", "#D84315"),
    ),
    symbols=(
        _S("sw_manhole", "mh", "manhole"), _S("sw_inlet", "inlet", "asset"),
        _S("sw_valve", "mh", "asset"), _S("sw_pump", "plant", "asset"),
        _S("sw_wwtp", "plant", "asset"), _S("sw_tank", "plant", "asset"),
        _S("sw_outfall", "plant", "asset"), _S("sw_camera", "mh", "cctv"),
        _S("sw_clog", "inc", "incident"),
    ),
    styles=(
        _line("Combined collector", "Colector unitario", "#5D4037", 5),
        _line("Wastewater sewer", "Colector de residuales", "#8D6E63", 3),
        _line("Stormwater sewer", "Colector de pluviales", "#0288D1", 3, _DASH),
        _line("Pressure main (rising main)", "Impulsión", "#6A1B9A", 3, _DOT),
        _area("Drainage catchment", "Cuenca de drenaje", "#29B6F6", 40),
        _area("Flood-prone area", "Zona inundable", "#1565C0", 55, HatchPattern.DIAGONAL),
    ),
    forms=(
        _asset("manhole", "Manhole", "Pozo de registro",
               _f("Depth (m)", "Profundidad (m)", _NUM),
               _f("Cover type", "Tipo de tapa", _DD,
                  _opts(("Cast iron", "Fundición"), ("Concrete", "Hormigón"),
                        ("Composite", "Composite"))),
               _f("Last cleaning", "Última limpieza", _DATE)),
        _asset("asset", "Drainage asset", "Activo de drenaje"),
        FormSpec("cctv", ("CCTV inspection", "Inspección CCTV"), "keypoint", (
            _f("Inspection date", "Fecha de inspección", _DATE, required=True),
            _f("Pipe section", "Tramo"),
            _f("Defect", "Defecto", _DD,
               _opts(("None", "Ninguno"), ("Crack", "Fisura"), ("Root intrusion", "Raíces"),
                     ("Deposit", "Sedimentos"), ("Collapse", "Colapso"))),
            _f("Structural grade (1–5)", "Grado estructural (1–5)", _NUM),
            _f("Video file", "Archivo de vídeo"),
        )),
        _incident(),
    ),
)

_TELECOM = ProjectTemplate(
    "telecom", ("Telecommunications network", "Red de telecomunicaciones"),
    ("Fibre / radio networks: backbone, distribution, drop, ducts, street cabinets, "
     "splice closures, towers and access points, with port capacity records.",
     "Redes de fibra y radio: troncal, distribución, acometida, canalizaciones, "
     "armarios, cajas de empalme, torres y puntos de acceso, con control de puertos."),
    "#7B1FA2", "tc_cto",
    layers=(
        _L("bb", "Backbone fibre", "Fibra troncal", "#7B1FA2"),
        _L("dist", "Distribution fibre", "Fibra de distribución", "#AB47BC"),
        _L("drop", "Access / drop", "Acometidas / acceso", "#CE93D8"),
        _L("duct", "Ducts & chambers", "Canalizaciones y arquetas", "#6D4C41"),
        _L("cab", "Cabinets & CTO", "Armarios y CTO", "#00796B"),
        _L("site", "Sites & towers", "Emplazamientos y torres", "#283593"),
        _L("inc", "Faults", "Averías", "#C62828"),
    ),
    symbols=(
        _S("tc_datacenter", "site", "site"), _S("tc_tower", "site", "site"),
        _S("tc_router", "site", "site"), _S("tc_node", "bb", "asset"),
        _S("tc_splice", "dist", "asset"), _S("tc_cto", "cab", "cto"),
        _S("tc_cabinet", "cab", "asset"), _S("tc_handhole", "duct", "asset"),
        _S("tc_pole", "duct", "asset"), _S("tc_wifi", "site", "asset"),
    ),
    styles=(
        _line("Backbone fibre", "Fibra troncal", "#7B1FA2", 5),
        _line("Distribution fibre", "Fibra de distribución", "#AB47BC", 3),
        _line("Drop cable", "Acometida / drop", "#CE93D8", 2),
        _line("Duct / conduit", "Canalización", "#6D4C41", 3, _DASH),
        _line("Copper / coax", "Cobre / coaxial", "#546E7A", 2),
        _area("Coverage area", "Área de cobertura", "#7B1FA2", 40),
        _area("No-coverage area", "Zona sin cobertura", "#C62828", 45, HatchPattern.CROSSHATCH),
    ),
    forms=(
        _asset("asset", "Network element", "Elemento de red",
               _f("Operator", "Operador"), _f("Fibre count", "Nº de fibras", _NUM)),
        _asset("cto", "CTO / splitter box", "Caja CTO / splitter",
               _f("Splitter ratio", "Ratio de splitter", _DD,
                  _opts(("1:8", "1:8"), ("1:16", "1:16"), ("1:32", "1:32"))),
               _f("Ports total", "Puertos totales", _NUM),
               _f("Ports used", "Puertos ocupados", _NUM),
               _f("Feeder / OLT", "Alimentación / OLT")),
        _asset("site", "Site / tower", "Emplazamiento / torre",
               _f("Height (m)", "Altura (m)", _NUM),
               _f("Technology", "Tecnología", _DD,
                  _opts(("4G", "4G"), ("5G", "5G"), ("FTTH", "FTTH"), ("Microwave", "Radioenlace"))),
               _f("Landlord", "Propietario del terreno")),
        _incident("incident", _f("Affected customers", "Clientes afectados", _NUM)),
    ),
)

_LIGHTING = ProjectTemplate(
    "lighting", ("Public street lighting", "Alumbrado público"),
    ("Street-lighting inventory: columns, luminaires, control panels, circuits, "
     "photocells and dark spots, ready for maintenance and energy audits.",
     "Inventario de alumbrado viario: columnas, luminarias, cuadros de mando, "
     "circuitos, fotocélulas y zonas deficientes, para mantenimiento y auditoría energética."),
    "#FBC02D", "li_column",
    layers=(
        _L("pt", "Light points", "Puntos de luz", "#F9A825"),
        _L("panel", "Control panels", "Cuadros de mando", "#455A64"),
        _L("circ", "Circuits", "Circuitos", "#F57F17"),
        _L("spec", "Special lighting", "Alumbrado especial", "#00897B"),
        _L("inc", "Outages", "Averías", "#C62828"),
    ),
    symbols=(
        _S("li_column", "pt", "point"), _S("li_lamp", "pt", "point"),
        _S("li_bollard", "spec", "point"), _S("li_floodlight", "spec", "point"),
        _S("li_panel", "panel", "panel"), _S("li_photocell", "panel", "panel"),
        _S("li_fault", "inc", "incident"),
    ),
    styles=(
        _line("Lighting circuit", "Circuito de alumbrado", "#F9A825", 3),
        _line("Underground line", "Línea subterránea", "#F57F17", 3, _DASH),
        _line("Aerial line", "Línea aérea", "#8D6E63", 2, _DOT),
        _area("Lighting sector", "Sector de alumbrado", "#FFD54F", 50),
        _area("Under-lit area", "Zona deficiente", "#37474F", 55, HatchPattern.DIAGONAL),
    ),
    forms=(
        FormSpec("point", ("Light point", "Punto de luz"), "keypoint", (
            _f("Reference", "Referencia", required=True),
            _f("Lamp type", "Tipo de lámpara", _DD,
               _opts(("LED", "LED"), ("High-pressure sodium", "Sodio alta presión"),
                     ("Metal halide", "Halogenuro metálico"), ("Mercury vapour", "Vapor de mercurio"))),
            _f("Power (W)", "Potencia (W)", _NUM),
            _f("Mounting height (m)", "Altura de montaje (m)", _NUM),
            _f("Circuit", "Circuito"),
            _f("Status", "Estado", _DD,
               _opts(("OK", "Correcto"), ("Off", "Apagada"), ("Flickering", "Parpadeo"),
                     ("Damaged", "Dañada"))),
            _f("Installation year", "Año de instalación", _NUM),
        )),
        _asset("panel", "Control panel", "Cuadro de mando",
               _f("Contracted power (kW)", "Potencia contratada (kW)", _NUM),
               _f("Number of circuits", "Nº de circuitos", _NUM),
               _f("Remote control", "Telegestión", _CHK)),
        _incident(),
    ),
)

_ORNAMENTAL = ProjectTemplate(
    "ornamental", ("Ornamental & sports lighting", "Iluminación ornamental y deportiva"),
    ("Architectural, monumental, park and sports-field lighting: facade washers, "
     "uplights, floodlights, towers and their control cabinets.",
     "Iluminación arquitectónica, monumental, de parques e instalaciones deportivas: "
     "proyectores de fachada, empotrables, torres y cuadros de control."),
    "#8E24AA", "li_uplight",
    layers=(
        _L("fac", "Facades & monuments", "Fachadas y monumentos", "#8E24AA"),
        _L("park", "Parks & gardens", "Parques y jardines", "#2E7D32"),
        _L("sport", "Sports facilities", "Instalaciones deportivas", "#0277BD"),
        _L("panel", "Control", "Control", "#455A64"),
        _L("inc", "Outages", "Averías", "#C62828"),
    ),
    symbols=(
        _S("li_wall", "fac", "point"), _S("li_uplight", "fac", "point"),
        _S("li_floodlight", "fac", "point"), _S("li_lamp", "park", "point"),
        _S("li_bollard", "park", "point"), _S("li_sports", "sport", "point"),
        _S("li_panel", "panel", "point"), _S("li_fault", "inc", "point"),
    ),
    styles=(
        _line("LED strip / contour lighting", "Cinta LED / contorno", "#8E24AA", 3),
        _line("Feeder line", "Línea de alimentación", "#455A64", 2, _DASH),
        _area("Lit facade", "Fachada iluminada", "#CE93D8", 55),
        _area("Sports pitch", "Campo deportivo", "#0277BD", 45),
        _area("Park lighting zone", "Zona de iluminación de parque", "#66BB6A", 45),
    ),
    forms=(
        FormSpec("point", ("Luminaire", "Luminaria"), "keypoint", (
            _f("Reference", "Referencia", required=True),
            _f("Type", "Tipo", _DD,
               _opts(("Wall washer", "Bañador"), ("Uplight", "Empotrable"),
                     ("Floodlight", "Proyector"), ("Bollard", "Baliza"))),
            _f("Power (W)", "Potencia (W)", _NUM),
            _f("Colour temperature (K)", "Temperatura de color (K)", _NUM),
            _f("Dimmable / RGB", "Regulable / RGB", _CHK),
            _f("Schedule", "Programación horaria"),
            _f("Notes", "Observaciones", _AREA),
        )),
    ),
)

_MAINTENANCE = ProjectTemplate(
    "maintenance", ("Urban maintenance", "Mantenimiento urbano"),
    ("Street-level upkeep: potholes, pavement, furniture, signs, playgrounds, works "
     "and citizen reports, with ready-made incident forms and work-zone styles.",
     "Conservación del espacio público: baches, pavimento, mobiliario, señales, zonas "
     "infantiles, obras y avisos ciudadanos, con partes de incidencia y estilos de obra."),
    "#EF6C00", "mn_repair",
    layers=(
        _L("pave", "Pavement & sidewalks", "Pavimento y aceras", "#6D4C41"),
        _L("furn", "Street furniture", "Mobiliario urbano", "#00897B"),
        _L("sign", "Signs", "Señalización", "#1565C0"),
        _L("play", "Playgrounds", "Zonas infantiles", "#7CB342"),
        _L("works", "Works & closures", "Obras y cortes", "#EF6C00"),
        _L("inc", "Citizen reports", "Avisos ciudadanos", "#C62828"),
    ),
    symbols=(
        _S("mn_pothole", "pave", "incident"), _S("mn_crack", "pave", "incident"),
        _S("mn_manhole", "pave", "asset"), _S("mn_bench", "furn", "asset"),
        _S("mn_bin", "furn", "asset"), _S("mn_fountain", "furn", "asset"),
        _S("mn_sign", "sign", "asset"), _S("mn_playground", "play", "asset"),
        _S("mn_tree", "furn", "asset"), _S("mn_barrier", "works", "incident"),
        _S("mn_repair", "works", "incident"), _S("mn_graffiti", "inc", "incident"),
    ),
    styles=(
        _line("Section to repair", "Tramo a reparar", "#EF6C00", 4),
        _line("Damaged sidewalk", "Acera deteriorada", "#8D6E63", 3, _DASH),
        _line("Street closed", "Calle cortada", "#C62828", 5),
        _area("Work zone", "Zona de obra", "#FF9800", 60, HatchPattern.DIAGONAL),
        _area("Intervention area", "Ámbito de actuación", "#1976D2", 40),
        _area("Resurfacing plan", "Plan de asfaltado", "#455A64", 50),
    ),
    forms=(
        _incident("incident", _f("Location detail", "Detalle de ubicación"),
                  _f("Estimated cost (€)", "Coste estimado (€)", _NUM)),
        _asset("asset", "Street furniture / asset", "Mobiliario / activo urbano",
               _f("Type", "Tipo"), _f("Manufacturer", "Fabricante")),
    ),
)

_MOBILITY = ProjectTemplate(
    "mobility", ("Mobility & transport", "Movilidad y transporte"),
    ("Public transport, cycling, parking, pedestrian areas and EV charging: stops, "
     "stations, lanes, low-emission zones and traffic counts.",
     "Transporte público, ciclabilidad, aparcamiento, áreas peatonales y recarga "
     "eléctrica: paradas, estaciones, carriles, zonas de bajas emisiones y aforos."),
    "#00897B", "mo_bus",
    layers=(
        _L("transit", "Public transport", "Transporte público", "#C62828"),
        _L("cycle", "Cycling", "Ciclabilidad", "#2E7D32"),
        _L("park", "Parking", "Aparcamiento", "#1565C0"),
        _L("walk", "Pedestrian", "Peatonal", "#8D6E63"),
        _L("ev", "EV charging", "Recarga VE", "#00ACC1"),
        _L("road", "Road network", "Viario", "#455A64"),
        _L("count", "Counts & enforcement", "Aforos y control", "#6A1B9A"),
    ),
    symbols=(
        _S("mo_bus", "transit", "stop"), _S("mo_train", "transit", "stop"),
        _S("mo_taxi", "transit", "stop"), _S("mo_bike", "cycle", "stop"),
        _S("mo_scooter", "cycle", "stop"), _S("mo_parking", "park", "stop"),
        _S("mo_charge", "ev", "stop"), _S("mo_crosswalk", "walk", "stop"),
        _S("mo_roundabout", "road", "stop"), _S("mo_oneway", "road", "stop"),
        _S("mo_speed", "count", "count"), _S("mo_counter", "count", "count"),
    ),
    styles=(
        _line("Bus lane", "Carril bus", "#C62828", 4),
        _line("Cycle lane", "Carril bici", "#2E7D32", 3),
        _line("Pedestrian street", "Calle peatonal", "#8D6E63", 3, _DASH),
        _line("One-way street", "Calle de sentido único", "#455A64", 3),
        _line("Rail / tram line", "Línea de tren / tranvía", "#1565C0", 4, _DASH),
        _area("30 km/h zone", "Zona 30", "#FFC107", 50),
        _area("Low-emission zone", "Zona de bajas emisiones", "#43A047", 45),
        _area("Pedestrian zone", "Zona peatonal", "#8D6E63", 45),
        _area("Regulated parking", "Aparcamiento regulado", "#1976D2", 40),
    ),
    forms=(
        FormSpec("stop", ("Stop / station", "Parada / estación"), "keypoint", (
            _f("Name", "Nombre", required=True),
            _f("Lines / services", "Líneas / servicios"),
            _f("Shelter", "Marquesina", _CHK),
            _f("Step-free access", "Accesible", _CHK),
            _f("Real-time panel", "Panel de tiempo real", _CHK),
            _f("Capacity / spaces", "Capacidad / plazas", _NUM),
            _f("Notes", "Observaciones", _AREA),
        )),
        FormSpec("count", ("Traffic count", "Aforo de tráfico"), "keypoint", (
            _f("Date", "Fecha", _DATE, required=True),
            _f("Vehicles / day", "Vehículos / día", _NUM),
            _f("Heavy vehicles (%)", "Pesados (%)", _NUM),
            _f("Average speed (km/h)", "Velocidad media (km/h)", _NUM),
            _f("Method", "Método"),
        )),
    ),
)

_TRAFFIC = ProjectTemplate(
    "traffic", ("Traffic signals", "Semaforización"),
    ("Signalised junctions: traffic lights, pedestrian signals, controllers, loop "
     "detectors, cameras, message signs and coordinated corridors.",
     "Cruces semaforizados: semáforos, pulsadores, reguladores, espiras, cámaras, "
     "paneles de mensaje variable y ejes coordinados."),
    "#D32F2F", "tf_light",
    layers=(
        _L("junc", "Junctions", "Cruces regulados", "#D32F2F"),
        _L("light", "Signal heads", "Semáforos", "#2E7D32"),
        _L("ctrl", "Controllers", "Reguladores", "#455A64"),
        _L("det", "Detection & cameras", "Detección y cámaras", "#1565C0"),
        _L("sign", "Signs & beacons", "Paneles y balizas", "#F9A825"),
        _L("inc", "Faults", "Averías", "#B71C1C"),
    ),
    symbols=(
        _S("tf_junction", "junc", "junction"), _S("tf_controller", "ctrl", "junction"),
        _S("tf_light", "light", "head"), _S("tf_ped", "light", "head"),
        _S("tf_button", "light", "head"), _S("tf_loop", "det", "asset"),
        _S("tf_cctv", "det", "asset"), _S("tf_vms", "sign", "asset"),
        _S("tf_beacon", "sign", "asset"), _S("tf_fault", "inc", "incident"),
    ),
    styles=(
        _line("Coordinated corridor (green wave)", "Eje coordinado (onda verde)", "#2E7D32", 5),
        _line("Main street", "Calle principal", "#455A64", 4),
        _line("Signal cabling", "Cableado semafórico", "#6D4C41", 2, _DASH),
        _area("Control area (UTC)", "Área de control (UTC)", "#1976D2", 40),
        _area("School zone", "Zona escolar", "#FFC107", 50),
    ),
    forms=(
        FormSpec("junction", ("Signalised junction", "Cruce semaforizado"), "keypoint", (
            _f("Junction code", "Código de cruce", required=True),
            _f("Controller model", "Modelo de regulador"),
            _f("Cycle time (s)", "Duración de ciclo (s)", _NUM),
            _f("Number of phases", "Nº de fases", _NUM),
            _f("Coordinated", "Coordinado", _CHK),
            _f("Connected to central (UTC)", "Conectado a central (UTC)", _CHK),
            _f("Last maintenance", "Último mantenimiento", _DATE),
        )),
        FormSpec("head", ("Signal head", "Semáforo"), "keypoint", (
            _f("Reference", "Referencia", required=True),
            _f("Type", "Tipo", _DD,
               _opts(("Vehicle", "Vehículos"), ("Pedestrian", "Peatones"),
                     ("Cyclist", "Ciclistas"), ("Bus priority", "Prioridad bus"))),
            _f("LED", "LED", _CHK), _f("Battery backup", "Alimentación de respaldo", _CHK),
            _f("Acoustic signal", "Señal acústica", _CHK),
            _f("Installation year", "Año de instalación", _NUM),
        )),
        _asset("asset", "Traffic equipment", "Equipo de tráfico"),
        _incident("incident", _f("Affected phase", "Fase afectada")),
    ),
)

_GAS = ProjectTemplate(
    "gas", ("Gas network", "Red de gas"),
    ("Natural-gas transmission and distribution: pipelines by pressure tier, "
     "regulator stations, valves, meters, connections and cathodic protection.",
     "Transporte y distribución de gas natural: tuberías por presión, estaciones de "
     "regulación, válvulas, contadores, acometidas y protección catódica."),
    "#FB8C00", "gs_regulator",
    layers=(
        _L("hp", "High pressure", "Alta presión", "#E65100"),
        _L("mp", "Medium pressure", "Media presión", "#FB8C00"),
        _L("lp", "Low pressure", "Baja presión", "#FFB300"),
        _L("erm", "Regulator stations", "Estaciones de regulación", "#6A1B9A"),
        _L("valve", "Valves", "Válvulas", "#455A64"),
        _L("conn", "Connections & meters", "Acometidas y contadores", "#1565C0"),
        _L("inc", "Leaks", "Fugas", "#C62828"),
    ),
    symbols=(
        _S("gs_regulator", "erm", "asset"), _S("gs_cabinet", "erm", "asset"),
        _S("gs_valve", "valve", "asset"), _S("gs_cp", "hp", "asset"),
        _S("gs_meter", "conn", "asset"), _S("gs_connection", "conn", "asset"),
        _S("gs_leak", "inc", "incident"),
    ),
    styles=(
        _line("High-pressure pipeline", "Gasoducto de alta presión", "#E65100", 5),
        _line("Medium-pressure main", "Red de media presión", "#FB8C00", 4),
        _line("Low-pressure main", "Red de baja presión", "#FFB300", 3),
        _line("Service line", "Acometida", "#FFE082", 2),
        _area("Safety / exclusion zone", "Zona de seguridad", "#C62828", 45, HatchPattern.CROSSHATCH),
    ),
    forms=(
        _asset("asset", "Gas asset", "Activo de gas",
               _f("Pressure tier", "Nivel de presión", _DD,
                  _opts(("HP", "AP"), ("MP", "MP"), ("LP", "BP"))),
               _f("Diameter (mm)", "Diámetro (mm)", _NUM),
               _f("Material", "Material", _DD,
                  _opts(("Steel", "Acero"), ("PE", "PE")))),
        _incident("incident", _f("Gas detected (% LEL)", "Gas detectado (% LIE)", _NUM)),
    ),
)

_WASTE = ProjectTemplate(
    "waste", ("Waste & street cleaning", "Residuos y limpieza viaria"),
    ("Waste containers by fraction, recycling and clean points, collection routes, "
     "sweeping sectors and illegal-dumping reports.",
     "Contenedores por fracción, puntos de reciclaje y puntos limpios, rutas de "
     "recogida, sectores de barrido y avisos de vertidos ilegales."),
    "#558B2F", "ws_container",
    layers=(
        _L("cont", "Containers", "Contenedores", "#558B2F"),
        _L("pc", "Clean & recycling points", "Puntos limpios y reciclaje", "#00897B"),
        _L("route", "Collection routes", "Rutas de recogida", "#1565C0"),
        _L("sweep", "Street sweeping", "Barrido", "#6D4C41"),
        _L("inc", "Reports", "Avisos", "#C62828"),
    ),
    symbols=(
        _S("ws_container", "cont", "container"), _S("ws_bin", "cont", "container"),
        _S("ws_recycling", "pc", "container"), _S("ws_clean", "pc", "container"),
        _S("ws_truck", "route", "container"), _S("ws_dump", "inc", "incident"),
    ),
    styles=(
        _line("Collection route A", "Ruta de recogida A", "#1565C0", 4),
        _line("Collection route B", "Ruta de recogida B", "#C62828", 4),
        _line("Collection route C", "Ruta de recogida C", "#2E7D32", 4),
        _line("Sweeping route", "Ruta de barrido", "#6D4C41", 3, _DASH),
        _area("Collection sector", "Sector de recogida", "#8BC34A", 40),
        _area("Sweeping sector", "Sector de barrido", "#A1887F", 40),
    ),
    forms=(
        FormSpec("container", ("Container", "Contenedor"), "keypoint", (
            _f("Container ID", "Código de contenedor", required=True),
            _f("Fraction", "Fracción", _DD,
               _opts(("Organic", "Orgánica"), ("Packaging", "Envases"),
                     ("Paper & card", "Papel y cartón"), ("Glass", "Vidrio"),
                     ("General waste", "Resto"), ("Textile", "Textil"),
                     ("Oil", "Aceite"))),
            _f("Capacity (L)", "Capacidad (L)", _NUM),
            _f("Type", "Tipo", _DD,
               _opts(("Side-loader", "Carga lateral"), ("Rear-loader", "Carga trasera"),
                     ("Underground", "Soterrado"))),
            _f("Collection frequency", "Frecuencia de recogida"),
            _f("Last collection", "Última recogida", _DATE),
        )),
        _incident(),
    ),
)

_GREEN = ProjectTemplate(
    "green", ("Green spaces & trees", "Zonas verdes y arbolado"),
    ("Parks, street trees, lawns, flower beds and irrigation: tree inventory with "
     "species and risk, pruning plans and playground / furniture upkeep.",
     "Parques, arbolado viario, céspedes, parterres y riego: inventario de árboles con "
     "especie y riesgo, planes de poda y mantenimiento de zonas infantiles y mobiliario."),
    "#2E7D32", "gr_tree",
    layers=(
        _L("tree", "Trees", "Arbolado", "#2E7D32"),
        _L("lawn", "Lawns & meadows", "Céspedes y praderas", "#7CB342"),
        _L("bed", "Flower beds", "Parterres", "#D81B60"),
        _L("irr", "Irrigation", "Riego", "#0288D1"),
        _L("furn", "Furniture & play", "Mobiliario y juegos", "#6D4C41"),
        _L("inc", "Hazards", "Riesgos", "#C62828"),
    ),
    symbols=(
        _S("gr_tree", "tree", "tree"), _S("gr_garden", "bed", "asset"),
        _S("gr_lawn", "lawn", "asset"), _S("gr_irrigation", "irr", "asset"),
        _S("gr_fountain", "irr", "asset"), _S("gr_bench", "furn", "asset"),
        _S("gr_playground", "furn", "asset"), _S("gr_pruning", "inc", "incident"),
    ),
    styles=(
        _line("Tree-lined avenue", "Alineación de arbolado", "#2E7D32", 3, _DOT),
        _line("Irrigation pipe", "Tubería de riego", "#0288D1", 2, _DASH),
        _area("Park / garden", "Parque / jardín", "#66BB6A", 55),
        _area("Lawn", "Césped", "#9CCC65", 55),
        _area("Natural area", "Zona natural", "#2E7D32", 55, HatchPattern.CROSSHATCH),
        _area("Planting plan", "Plan de plantación", "#AED581", 45, HatchPattern.DIAGONAL),
    ),
    forms=(
        FormSpec("tree", ("Tree", "Árbol"), "keypoint", (
            _f("Tree ID", "Código de árbol", required=True),
            _f("Species", "Especie"),
            _f("Height (m)", "Altura (m)", _NUM),
            _f("Trunk diameter (cm)", "Diámetro de tronco (cm)", _NUM),
            _f("Health", "Estado sanitario", _DD, _CONDITION),
            _f("Risk level", "Nivel de riesgo", _DD,
               _opts(("Low", "Bajo"), ("Moderate", "Moderado"), ("High", "Alto"),
                     ("Extreme", "Extremo"))),
            _f("Last pruning", "Última poda", _DATE),
            _f("Notes", "Observaciones", _AREA),
        )),
        _asset("asset", "Green-space asset", "Elemento de zona verde"),
        _incident(),
    ),
)

_EMERGENCY = ProjectTemplate(
    "emergency", ("Emergency & civil protection", "Emergencias y protección civil"),
    ("Hydrants, stations, hospitals, assembly points, shelters, hazards and "
     "evacuation routes for emergency plans and drills.",
     "Hidrantes, parques, hospitales, puntos de reunión, refugios, riesgos y rutas de "
     "evacuación para planes de emergencia y simulacros."),
    "#C62828", "em_assembly",
    layers=(
        _L("fire", "Fire & hydrants", "Bomberos e hidrantes", "#C62828"),
        _L("med", "Medical", "Sanitario", "#00897B"),
        _L("pol", "Police", "Seguridad", "#1565C0"),
        _L("meet", "Assembly & shelters", "Reunión y refugios", "#2E7D32"),
        _L("risk", "Hazards", "Riesgos", "#EF6C00"),
        _L("evac", "Evacuation routes", "Rutas de evacuación", "#558B2F"),
    ),
    symbols=(
        _S("em_hydrant", "fire", "asset"), _S("em_fire", "fire", "asset"),
        _S("em_hospital", "med", "asset"), _S("em_police", "pol", "asset"),
        _S("em_assembly", "meet", "meeting"), _S("em_shelter", "meet", "meeting"),
        _S("em_hazard", "risk", "hazard"),
    ),
    styles=(
        _line("Evacuation route", "Ruta de evacuación", "#2E7D32", 4, _DASH),
        _line("Emergency access road", "Vía de acceso de emergencia", "#1565C0", 4),
        _line("Closed road", "Vía cortada", "#C62828", 5),
        _area("Risk zone", "Zona de riesgo", "#C62828", 50, HatchPattern.DIAGONAL),
        _area("Exclusion perimeter", "Perímetro de exclusión", "#B71C1C", 35),
        _area("Safe zone", "Zona segura", "#43A047", 45),
    ),
    forms=(
        _asset("asset", "Emergency resource", "Recurso de emergencia",
               _f("Contact phone", "Teléfono de contacto")),
        FormSpec("meeting", ("Assembly point / shelter", "Punto de reunión / refugio"),
                 "both", (
            _f("Name", "Nombre", required=True),
            _f("Capacity (people)", "Capacidad (personas)", _NUM),
            _f("Accessible", "Accesible", _CHK),
            _f("Contact", "Contacto"),
            _f("Notes", "Observaciones", _AREA),
        )),
        FormSpec("hazard", ("Hazard", "Riesgo"), "both", (
            _f("Hazard type", "Tipo de riesgo", _DD,
               _opts(("Flood", "Inundación"), ("Fire", "Incendio"),
                     ("Chemical", "Químico"), ("Structural", "Estructural"),
                     ("Other", "Otro"))),
            _f("Severity", "Gravedad", _DD, _PRIORITY),
            _f("Mitigation", "Medidas de mitigación", _AREA),
        )),
    ),
)

_BLANK = ProjectTemplate(
    "blank", ("Blank project", "Proyecto en blanco"),
    ("Start from an empty map with a single layer. Optionally includes a few general "
     "symbols (point of interest, photo, survey point, incident).",
     "Empieza con un mapa vacío y una sola capa. Opcionalmente incluye unos símbolos "
     "generales (punto de interés, foto, punto topográfico, incidencia)."),
    "#546E7A", "ge_pin",
    symbols=(_S("ge_pin", ""), _S("ge_photo", ""), _S("ge_survey", ""),
             _S("ge_building", ""), _S("ge_alert", "")),
    zoom=12,
)

TEMPLATES: tuple[ProjectTemplate, ...] = (
    _ELECTRIC, _WATER, _SEWER, _TELECOM, _LIGHTING, _ORNAMENTAL, _MAINTENANCE,
    _MOBILITY, _TRAFFIC, _GAS, _WASTE, _GREEN, _EMERGENCY, _BLANK,
)
_BY_ID = {tpl.id: tpl for tpl in TEMPLATES}


def get_template(template_id: str) -> ProjectTemplate:
    try:
        return _BY_ID[template_id]
    except KeyError as exc:
        raise KeyError(f"Unknown project template: {template_id!r}") from exc


def template_name(tpl: ProjectTemplate, lang: str | None = None) -> str:
    return _pick(tpl.name, lang or get_language())


def template_description(tpl: ProjectTemplate, lang: str | None = None) -> str:
    return _pick(tpl.description, lang or get_language())


# ── Build ─────────────────────────────────────────────────────────────────────

@dataclass
class TemplateOptions:
    """What the wizard asks for; every ``include_*`` defaults to everything."""

    name: str = ""
    lat: float | None = None
    lon: float | None = None
    zoom: int | None = None
    include_layers: bool = True
    include_symbols: bool = True
    include_styles: bool = True
    include_forms: bool = True
    language: str | None = None


def build_project(template_id: str, options: TemplateOptions | None = None) -> Project:
    """Create a new, unsaved :class:`Project` from a template."""
    opts = options or TemplateOptions()
    tpl = get_template(template_id)
    lang = opts.language or get_language()
    project = Project(name=opts.name.strip() or _pick(tpl.name, lang))
    project.template_id = tpl.id

    if opts.lat is not None and opts.lon is not None:
        project.map_state.center_lat = opts.lat
        project.map_state.center_lon = opts.lon
    if opts.lat is not None or opts.zoom is not None:
        project.map_state.zoom = max(1, min(21, opts.zoom or tpl.zoom))

    forms: dict[str, FormDesign] = {}
    if opts.include_forms:
        for spec in tpl.forms:
            forms[spec.key] = FormDesign(
                name=_pick(spec.name, lang),
                target=spec.target,
                fields=[
                    FormField(
                        label=_pick(f.label, lang),
                        field_type=f.type,
                        options=[_pick(o, lang) for o in f.options],
                        required=f.required,
                    )
                    for f in spec.fields
                ],
            )
        project.form_designs.extend(forms.values())

    layer_names: dict[str, str] = {}
    if opts.include_layers and tpl.layers:
        project.layers = []
        for spec in tpl.layers:
            name = _pick(spec.name, lang)
            layer_names[spec.key] = name
            project.layers.append(Layer(name=name, color=spec.color))
    layer_color = {s.key: s.color for s in tpl.layers}

    if opts.include_symbols:
        for spec in tpl.symbols:
            if spec.symbol not in SYMBOLS:
                raise ValueError(f"Template {tpl.id}: unknown symbol {spec.symbol!r}")
            sym = SYMBOLS[spec.symbol]
            layer = layer_names.get(spec.layer, "Default")
            form = forms.get(spec.form)
            project.symbol_palette.append(PaletteSymbol(
                icon=symbol_value(spec.symbol),
                label=sym.label_es if lang == "es" else sym.label_en,
                color=layer_color.get(spec.layer, "#546E7A"),
                layer=layer,
                group=layer,
                form_design_id=str(form.id) if form else "",
            ))
        # Suggest the form's field labels as metadata keys on each layer.
        for lyr in project.layers:
            for entry in project.symbol_palette:
                if entry.layer != lyr.name or not entry.form_design_id:
                    continue
                form = next(f for f in project.form_designs
                            if str(f.id) == entry.form_design_id)
                for fld in form.fields:
                    if fld.label not in lyr.key_library:
                        lyr.key_library.append(fld.label)

    if opts.include_styles:
        for st in tpl.styles:
            project.style_presets.append(StylePreset(
                name=_pick(st.name, lang),
                zone_style=ZoneStyle(
                    fill_color=st.color,
                    fill_alpha=st.fill_alpha,
                    border_color=st.color,
                    border_width=st.width,
                    border_style=st.border,
                    hatch=st.hatch,
                ),
                label_style=LabelStyle(),
            ))
    return project
