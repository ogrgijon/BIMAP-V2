"""Built-in technical symbol library (utility / urban-infrastructure icons).

Every symbol is a tiny vector glyph drawn inside a coloured round badge, so it
scales cleanly on the canvas and in PDF exports and takes the keypoint colour.
Symbols are referenced from ``Keypoint.icon`` as ``"sym:<id>"`` — a portable
value (no file paths), the same idea as the ``"fa:<name>"`` font icons.

Glyphs are authored in a 20x20 box with a white stroke; elements that need a
solid fill set ``fill="#fff"`` explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from bimap.i18n import get_language

try:  # QtSvg ships with PyQt6 but keep the module importable without it.
    from PyQt6.QtCore import QByteArray, QRectF
    from PyQt6.QtGui import QColor, QPainter, QPixmap
    from PyQt6.QtSvg import QSvgRenderer
    SVG_AVAILABLE = True
except ImportError:  # pragma: no cover
    SVG_AVAILABLE = False

SYMBOL_PREFIX = "sym:"


@dataclass(frozen=True)
class Symbol:
    id: str
    category: str
    label_en: str
    label_es: str
    glyph: str

    @property
    def value(self) -> str:
        return SYMBOL_PREFIX + self.id

    @property
    def label(self) -> str:
        return self.label_es if get_language() == "es" else self.label_en


# ── Glyph drawings (20x20 box) ────────────────────────────────────────────────
_BOLT = '<path d="M11.5 2 5 11h5l-1.5 7L15 9h-5z" fill="#fff"/>'
_GLYPHS: dict[str, str] = {
    # electric
    "transformer": '<circle cx="7.5" cy="10" r="5"/><circle cx="12.5" cy="10" r="5"/>',
    "pole": '<path d="M10 2v16M4 5.5h12M6 9h8"/>',
    "tower": '<path d="M10 2 4.5 18h11zM6.8 12h6.4M8.2 7.5h3.6M6.8 12l6.4 6M13.2 12l-6.4 6"/>',
    "substation": '<rect x="3" y="3.5" width="14" height="13" rx="1.5"/><path d="M10.800 6 7.500 10.500h2.600L9.200 14l3.300-4.500H9.900z" fill="#fff"/>',
    "switch": '<circle cx="4" cy="14" r="1.6" fill="#fff"/><circle cx="16" cy="14" r="1.6" fill="#fff"/><path d="M4 14 14 6"/>',
    "meter": '<circle cx="10" cy="10" r="7.5"/><path d="M10 10l3-4M5.5 13h9"/>',
    "cabinet": '<rect x="4" y="2.5" width="12" height="15" rx="1"/><path d="M10 2.5v15M7.5 10h-0.01M12.5 10h0.01"/>',
    "generator": '<circle cx="10" cy="10" r="7.5"/><path d="M5 10q2.5-5 5 0t5 0"/>',
    "solar": '<path d="M5 5h12l-2 10H3zM4 10h12.5M8 5l-1 10M12.5 5l-0.5 10"/>',
    "ev_charger": '<rect x="5" y="2.5" width="10" height="15" rx="2"/><path d="M10.8 5.5 8 10h2.5l-1 4.5 3-5H10z" fill="#fff"/>',
    "lightning": _BOLT,
    # water / sewer
    "valve": '<path d="M3 5v10l7-5zM17 5v10l-7-5z"/><path d="M10 10V4M7.5 4h5"/>',
    "hydrant": '<path d="M7 18V9a3 3 0 0 1 6 0v9M5 18h10M10 3v3M4 11.5h3M13 11.5h3"/>',
    "pump": '<circle cx="9" cy="11" r="6"/><path d="M9 5V2h8M9 11l4-3M9 11l4 3"/>',
    "tank": '<path d="M4 5v10c0 2 12 2 12 0V5M4 5c0 2 12 2 12 0S4 3 4 5zM4 10c0 2 12 2 12 0"/>',
    "droplet": '<path d="M10 2.5C6.5 8 5 10 5 12.5a5 5 0 0 0 10 0C15 10 13.5 8 10 2.5z"/>',
    "water_meter": '<circle cx="10" cy="10" r="7.5"/><path d="M10 5c-2 3-3 4-3 5.5a3 3 0 0 0 6 0C13 9 12 8 10 5z"/>',
    "manhole": '<circle cx="10" cy="10" r="7.5"/><path d="M10 2.5v15M2.5 10h15"/>',
    "inlet": '<rect x="3" y="4" width="14" height="12" rx="1"/><path d="M7 4v12M10 4v12M13 4v12"/>',
    "outfall": '<path d="M3 7h8v3h6M3 15q2-2 4 0t4 0 4 0"/>',
    "treatment": '<rect x="3" y="3" width="14" height="9" rx="1.5"/><path d="M3 16q2-2.5 4 0t4 0 4 0M7 3v9M13 3v9"/>',
    "well": '<ellipse cx="10" cy="6" rx="6" ry="2.5"/><path d="M4 6v9c0 3.3 12 3.3 12 0V6"/>',
    "pressure": '<circle cx="10" cy="10" r="7.5"/><path d="M10 10l3.5-3M6 6l.01 0M14 6l.01 0M10 3.5v.01"/>',
    "pipe_join": '<path d="M2 8h5v-3h6v3h5M2 12h5v3h6v-3h5"/>',
    # telecom
    "antenna": '<path d="M10 18V9M6.5 18h7M10 9l-3 9M10 9l3 9"/><circle cx="10" cy="7" r="1.5" fill="#fff"/><path d="M6 5a5 5 0 0 1 8 0M3.5 3a8 8 0 0 1 13 0"/>',
    "fiber_box": '<rect x="3" y="5" width="14" height="10" rx="1.5"/><circle cx="7" cy="10" r="1.3" fill="#fff"/><circle cx="10" cy="10" r="1.3" fill="#fff"/><circle cx="13" cy="10" r="1.3" fill="#fff"/>',
    "node": '<circle cx="10" cy="10" r="3"/><path d="M10 2v5M10 13v5M2 10h5M13 10h5"/>',
    "datacenter": '<rect x="3.5" y="3" width="13" height="4.5" rx="1"/><rect x="3.5" y="8" width="13" height="4.5" rx="1"/><rect x="3.5" y="13" width="13" height="4" rx="1"/><path d="M6 5.2h.01M6 10.2h.01M6 15h.01"/>',
    "wifi": '<path d="M2.5 8a10 10 0 0 1 15 0M5 11a6.5 6.5 0 0 1 10 0M7.6 14a3 3 0 0 1 4.8 0"/><circle cx="10" cy="16.5" r="1" fill="#fff"/>',
    "handhole": '<rect x="3" y="5" width="14" height="10" rx="2"/><path d="M7 10h6"/>',
    "splice": '<path d="M2 10h5M13 10h5"/><rect x="7" y="7" width="6" height="6" rx="1"/>',
    "router": '<rect x="3" y="10" width="14" height="6" rx="1.5"/><path d="M6 13h.01M9 13h.01M7 10 5 4M13 10l2-6"/>',
    # lighting
    "streetlight": '<path d="M5 18V6a4 4 0 0 1 4-4h5M3.5 18h3"/><path d="M12 4.5h4l-1 3h-2z" fill="#fff"/>',
    "lamp": '<path d="M7 14h6M8 17h4M10 2a5 5 0 0 0-3 9c.6.5 1 1.2 1 2h4c0-.8.4-1.500 1-2a5 5 0 0 0-3-9z"/>',
    "panel": '<rect x="3.5" y="3" width="13" height="14" rx="1"/><path d="M6.5 7h7M6.5 10h7M6.5 13h4"/>',
    "floodlight": '<path d="M3 6l9-3 4 8-9 3zM8 14l-2 4M5 18h6"/>',
    "bollard": '<rect x="7" y="3" width="6" height="12" rx="2"/><path d="M5 17h10M7 7h6"/>',
    "wall_light": '<path d="M3 3v14"/><path d="M3 10h5"/><path d="M8 7l5 1.5v3L8 13z" fill="#fff"/>',
    "uplight": '<path d="M10 17V14M7 17h6M7 14h6l2-5H5zM10 2v3M5 4l1.500 1.500M15 4l-1.500 1.500"/>',
    "sports_light": '<path d="M10 18V8M6 18h8"/><rect x="4" y="2.500" width="12" height="5" rx="1"/><path d="M7 5h.01M10 5h.01M13 5h.01"/>',
    "sun": '<circle cx="10" cy="10" r="3.500"/><path d="M10 2v2.500M10 15.500V18M2 10h2.500M15.500 10H18M4.300 4.300l1.800 1.800M13.900 13.900l1.800 1.800M4.300 15.700l1.800-1.800M13.900 6.100l1.800-1.800"/>',
    # urban maintenance
    "pothole": '<path d="M2 14h16M4 14c0-4 3-6 6-6s6 2 6 6" /><path d="M7 11l1.500 3M12 11l-1 3"/>',
    "tree": '<circle cx="10" cy="7.500" r="5"/><path d="M10 12.500V18M7 18h6M10 9.500l-2-2M10 11l2.500-2.500"/>',
    "bench": '<path d="M3 8h14M4 11h12M5 11v6M15 11v6M4 8v3M16 8v3"/>',
    "bin": '<path d="M5 6h10l-1 11H6zM3.500 6h13M8 6V3.500h4V6M8.500 9v5M11.500 9v5"/>',
    "container": '<path d="M3 7h14l-1.500 10h-11zM2.500 7 3 4h14l.5 3"/><path d="M8 11h4"/>',
    "fountain": '<path d="M3 15h14M5 15l1 3h8l1-3M10 15V7M10 7c-2-3-5-2-6-1M10 7c2-3 5-2 6-1"/>',
    "playground": '<path d="M3 3h14M6 3v11M14 3v11M4.500 14h3M12.500 14h3M3 18h14"/>',
    "sign": '<path d="M10 2.500 17.500 10 10 17.500 2.500 10z"/><path d="M10 6.500v4.500M10 13.500v.01"/>',
    "barrier": '<path d="M2 7h16v5H2zM4 12v5M16 12v5M5.500 7l-2 5M10 7l-2 5M14.500 7l-2 5"/>',
    "wrench": '<path d="M13.500 3a4 4 0 0 0-4 5.500L3 15a1.800 1.800 0 0 0 2.500 2.500l6.500-6.500A4 4 0 0 0 17.500 7l-2.500 2.500-2-.5-.5-2z"/>',
    "crack": '<path d="M3 3l5 5-2 3 4 3-2 4M8 8l5 1"/>',
    "graffiti": '<path d="M3 17 11 5l4 3-8 12zM13 3l4 3M5 14l3 2"/>',
    # mobility
    "bus": '<rect x="3.500" y="3" width="13" height="12" rx="2"/><path d="M3.500 9h13M6 15v2.500M14 15v2.500M6 12h.01M14 12h.01"/>',
    "bike": '<circle cx="5" cy="13" r="3.500"/><circle cx="15" cy="13" r="3.500"/><path d="M5 13l3.500-6h4l2.500 6M8.500 7 7.500 4.500H6M12.500 7l-.7-2.500h2"/>',
    "parking": '<rect x="3" y="3" width="14" height="14" rx="2"/><path d="M8 15V5h3a2.500 2.500 0 0 1 0 5H8"/>',
    "train": '<rect x="4" y="2.500" width="12" height="11" rx="2.500"/><path d="M4 9h12M6.500 17.500l1.500-4M13.500 17.500l-1.500-4M7 6.500h.01M13 6.500h.01"/>',
    "crosswalk": '<path d="M3 4v12M6.500 4v12M10 4v12M13.500 4v12M17 4v12"/>',
    "speed_cam": '<rect x="3" y="6" width="11" height="8" rx="1.500"/><path d="M14 8.500l3-1.500v6l-3-1.500M6 6V4h4v2"/>',
    "roundabout": '<circle cx="10" cy="10" r="5"/><path d="M10 2v3M10 15v3M2 10h3M15 10h3"/>',
    "one_way": '<path d="M3 10h13M11 5l5 5-5 5"/>',
    "taxi": '<path d="M3 12h14v4H3zM5 12l1.500-4.500h7L15 12M8.500 7.500V5.500h3v2M5.500 16v1.500M14.500 16v1.500"/>',
    "scooter": '<circle cx="5" cy="15" r="2.500"/><circle cx="16" cy="15" r="2.500"/><path d="M5 15h8l2.500-11H13M8 15"/>',
    "charge_point": '<rect x="4" y="3" width="9" height="14" rx="1.500"/><path d="M13 7h2a2 2 0 0 1 2 2v5"/><path d="M8 6l-1.500 4h3L8 14" />',
    # traffic signals
    "traffic_light": '<rect x="6" y="2" width="8" height="16" rx="3"/><circle cx="10" cy="6" r="1.500" fill="#fff"/><circle cx="10" cy="10" r="1.500"/><circle cx="10" cy="14" r="1.500"/>',
    "ped_light": '<rect x="5" y="2.500" width="10" height="15" rx="2"/><circle cx="10" cy="6" r="1.200" fill="#fff"/><path d="M10 8v4M8 14l2-2 2 2M8 9.500l2 1 2-1"/>',
    "controller": '<rect x="4" y="2.500" width="12" height="15" rx="1.500"/><circle cx="10" cy="8" r="2.500"/><path d="M7 13.500h6"/>',
    "loop_detector": '<rect x="3" y="6" width="14" height="8" rx="1"/><path d="M6 10q1.500-3 3 0t3 0 2 0"/>',
    "cctv": '<path d="M3 6h10l3 2v4l-3 2H3zM9 14v3M6 17.500h6M3 6V4"/>',
    "vms": '<rect x="2.500" y="4" width="15" height="9" rx="1.500"/><path d="M5.500 7h.01M8 7h.01M10.500 7h.01M13 7h.01M5.500 10h.01M8 10h.01M10.500 10h.01M13 10h.01M10 13v4M7 17.500h6"/>',
    "push_button": '<rect x="5" y="3" width="10" height="14" rx="2"/><circle cx="10" cy="8.500" r="2.200" fill="#fff"/><path d="M8 14h4"/>',
    "junction": '<path d="M8 2v6H2M12 2v6h6M8 18v-6H2M12 18v-6h6"/>',
    "beacon": '<path d="M6 14h8l-1-6H7zM10 2v2M4 4.500l1.500 1.500M16 4.500 14.500 6M5 17h10"/>',
    "counter": '<rect x="3" y="8" width="14" height="8" rx="1.500"/><path d="M6 12h.01M10 12h.01M14 12h.01M10 8V4M7 4h6"/>',
    # gas / waste / green / emergency
    "flame": '<path d="M10 2c1 4 5 6 5 10.500a5 5 0 0 1-10 0c0-2 1-3 2-4 .2 1.500 1 2 1.500 2C8 8.500 9 5 10 2z"/>',
    "regulator": '<circle cx="10" cy="11" r="6"/><path d="M10 11l3-3M10 5V2M7.500 2h5"/>',
    "recycle": '<path d="M16 10a6 6 0 1 1-2-4.500M16 3v3.500h-3.500"/>',
    "truck": '<path d="M2 5h10v8H2zM12 8h4l2 3v2h-6zM5 15a1.500 1.500 0 1 0 .01 0M14 15a1.500 1.500 0 1 0 .01 0"/>',
    "leaf": '<path d="M4 16C4 8 9 4 17 3c0 8-4 13-11 13zM4 16l7-7"/>',
    "flower": '<circle cx="10" cy="10" r="2" fill="#fff"/><circle cx="10" cy="4.500" r="2.500"/><circle cx="10" cy="15.500" r="2.500"/><circle cx="4.500" cy="10" r="2.500"/><circle cx="15.500" cy="10" r="2.500"/>',
    "irrigation": '<path d="M10 17V9M10 9c-1-3-4-3-5-2M10 9c1-3 4-3 5-2M5 13l-1 3M10 13v3M15 13l1 3"/>',
    "fire": '<path d="M10 2c1 4 5 6 5 10.500a5 5 0 0 1-10 0c0-2 1-3 2-4 .2 1.500 1 2 1.500 2C8 8.500 9 5 10 2z"/>',
    "cross": '<path d="M7.500 3h5v4.500H17v5h-4.500V17h-5v-4.500H3v-5h4.500z"/>',
    "shield": '<path d="M10 2 3.500 4.500V10c0 4 3 6.500 6.500 8 3.500-1.500 6.500-4 6.500-8V4.500z"/>',
    "assembly": '<circle cx="10" cy="10" r="2" fill="#fff"/><path d="M10 2v3.500M10 14.500V18M2 10h3.500M14.500 10H18M5 5l2 2M15 5l-2 2M5 15l2-2M15 15l-2-2"/>',
    "alert": '<path d="M10 2.500 18 16.500H2z"/><path d="M10 7.500v4M10 13.800v.01"/>',
    "pin_generic": '<path d="M10 18c-4-5-5.500-7-5.500-9.500a5.500 5.500 0 0 1 11 0C15.500 11 14 13 10 18z"/><circle cx="10" cy="8.500" r="2" fill="#fff"/>',
    "camera": '<rect x="2.500" y="6" width="15" height="10" rx="1.500"/><circle cx="10" cy="11" r="3"/><path d="M7 6l1-2h4l1 2"/>',
    "survey": '<path d="M6 18V2.500M6 3.500h9l-2.500 3.500L15 10.500H6"/>',
    "building": '<path d="M4 18V3h8v15M12 8h4v10M2.500 18h15M7 6h2M7 9h2M7 12h2M7 15h2"/>',
}

# ── Catalog: (id, category, EN label, ES label, glyph) ────────────────────────
_CATALOG: tuple[tuple[str, str, str, str, str], ...] = (
    # Electric
    ("el_transformer", "electric", "Transformer", "Transformador", "transformer"),
    ("el_ct", "electric", "Transformer centre (CT)", "Centro de transformación (CT)", "substation"),
    ("el_substation", "electric", "Substation", "Subestación", "substation"),
    ("el_pole", "electric", "Pole / support", "Apoyo / poste", "pole"),
    ("el_tower", "electric", "High-voltage tower", "Torre de alta tensión", "tower"),
    ("el_switch", "electric", "Switch / disconnector", "Seccionador / interruptor", "switch"),
    ("el_meter", "electric", "Energy meter", "Contador de energía", "meter"),
    ("el_cabinet", "electric", "Distribution cabinet", "Armario de distribución", "cabinet"),
    ("el_generator", "electric", "Generator", "Generador", "generator"),
    ("el_solar", "electric", "Solar PV", "Fotovoltaica", "solar"),
    ("el_ev", "electric", "EV charger", "Punto de recarga VE", "ev_charger"),
    ("el_manhole", "electric", "Electrical manhole", "Arqueta eléctrica", "manhole"),
    ("el_fault", "electric", "Fault / outage", "Avería / corte", "lightning"),
    # Water
    ("wa_valve", "water", "Valve", "Válvula", "valve"),
    ("wa_hydrant", "water", "Fire hydrant", "Hidrante", "hydrant"),
    ("wa_pump", "water", "Pumping station", "Estación de bombeo", "pump"),
    ("wa_tank", "water", "Reservoir / tank", "Depósito", "tank"),
    ("wa_meter", "water", "Water meter", "Contador de agua", "water_meter"),
    ("wa_connection", "water", "Service connection", "Acometida", "droplet"),
    ("wa_prv", "water", "Pressure reducing valve", "Válvula reductora de presión", "pressure"),
    ("wa_well", "water", "Well / borehole", "Pozo / sondeo", "well"),
    ("wa_join", "water", "Pipe joint", "Unión / empalme", "pipe_join"),
    ("wa_treatment", "water", "Water treatment (ETAP)", "Potabilizadora (ETAP)", "treatment"),
    ("wa_leak", "water", "Leak", "Fuga", "droplet"),
    # Sewer
    ("sw_manhole", "sewer", "Manhole", "Pozo de registro", "manhole"),
    ("sw_inlet", "sewer", "Storm inlet / gully", "Imbornal / sumidero", "inlet"),
    ("sw_pump", "sewer", "Sewage pumping", "Bombeo de aguas residuales", "pump"),
    ("sw_outfall", "sewer", "Outfall", "Vertido / aliviadero", "outfall"),
    ("sw_wwtp", "sewer", "Wastewater plant (EDAR)", "Depuradora (EDAR)", "treatment"),
    ("sw_tank", "sewer", "Storm tank", "Depósito de tormentas", "tank"),
    ("sw_valve", "sewer", "Gate / valve", "Compuerta / válvula", "valve"),
    ("sw_clog", "sewer", "Blockage", "Obstrucción", "alert"),
    ("sw_camera", "sewer", "CCTV inspection", "Inspección CCTV", "camera"),
    # Telecom
    ("tc_tower", "telecom", "Telecom tower", "Torre de telecomunicaciones", "antenna"),
    ("tc_cto", "telecom", "Fibre box (CTO)", "Caja de fibra (CTO)", "fiber_box"),
    ("tc_splice", "telecom", "Splice closure", "Caja de empalme", "splice"),
    ("tc_node", "telecom", "Network node", "Nodo de red", "node"),
    ("tc_cabinet", "telecom", "Street cabinet", "Armario de calle", "cabinet"),
    ("tc_datacenter", "telecom", "Data centre / POP", "Centro de datos / POP", "datacenter"),
    ("tc_wifi", "telecom", "Wi-Fi access point", "Punto de acceso Wi-Fi", "wifi"),
    ("tc_handhole", "telecom", "Handhole / chamber", "Arqueta / cámara", "handhole"),
    ("tc_pole", "telecom", "Telecom pole", "Poste de telecom", "pole"),
    ("tc_router", "telecom", "OLT / router", "OLT / router", "router"),
    # Street lighting
    ("li_column", "lighting", "Street light column", "Columna de alumbrado", "streetlight"),
    ("li_lamp", "lighting", "Luminaire", "Luminaria", "lamp"),
    ("li_panel", "lighting", "Control panel", "Cuadro de mando", "panel"),
    ("li_floodlight", "lighting", "Floodlight", "Proyector", "floodlight"),
    ("li_bollard", "lighting", "Bollard light", "Baliza / bolardo luminoso", "bollard"),
    ("li_wall", "lighting", "Wall-mounted light", "Luminaria de fachada", "wall_light"),
    ("li_uplight", "lighting", "Ground uplight", "Empotrable de suelo", "uplight"),
    ("li_sports", "lighting", "Sports field light", "Torre de iluminación deportiva", "sports_light"),
    ("li_photocell", "lighting", "Photocell / clock", "Fotocélula / reloj astronómico", "sun"),
    ("li_fault", "lighting", "Lamp out / fault", "Lámpara apagada / avería", "alert"),
    # Urban maintenance
    ("mn_pothole", "maintenance", "Pothole", "Bache", "pothole"),
    ("mn_crack", "maintenance", "Pavement crack", "Fisura de pavimento", "crack"),
    ("mn_tree", "maintenance", "Tree", "Árbol", "tree"),
    ("mn_bench", "maintenance", "Bench", "Banco", "bench"),
    ("mn_bin", "maintenance", "Litter bin", "Papelera", "bin"),
    ("mn_fountain", "maintenance", "Fountain", "Fuente", "fountain"),
    ("mn_playground", "maintenance", "Playground", "Zona infantil", "playground"),
    ("mn_sign", "maintenance", "Street sign", "Señal", "sign"),
    ("mn_barrier", "maintenance", "Barrier / works", "Valla / obra", "barrier"),
    ("mn_repair", "maintenance", "Repair order", "Orden de reparación", "wrench"),
    ("mn_graffiti", "maintenance", "Graffiti", "Pintada", "graffiti"),
    ("mn_manhole", "maintenance", "Manhole cover", "Tapa de registro", "manhole"),
    # Mobility
    ("mo_bus", "mobility", "Bus stop", "Parada de autobús", "bus"),
    ("mo_bike", "mobility", "Bike station", "Estación de bicicletas", "bike"),
    ("mo_parking", "mobility", "Parking", "Aparcamiento", "parking"),
    ("mo_train", "mobility", "Train / metro station", "Estación de tren / metro", "train"),
    ("mo_crosswalk", "mobility", "Pedestrian crossing", "Paso de peatones", "crosswalk"),
    ("mo_speed", "mobility", "Speed camera", "Radar de velocidad", "speed_cam"),
    ("mo_roundabout", "mobility", "Roundabout", "Rotonda", "roundabout"),
    ("mo_oneway", "mobility", "One-way street", "Calle de sentido único", "one_way"),
    ("mo_taxi", "mobility", "Taxi rank", "Parada de taxi", "taxi"),
    ("mo_scooter", "mobility", "Scooter / micromobility", "Patinete / micromovilidad", "scooter"),
    ("mo_charge", "mobility", "EV charging point", "Punto de recarga", "charge_point"),
    ("mo_counter", "mobility", "Traffic counter", "Aforador de tráfico", "counter"),
    # Traffic signals
    ("tf_light", "traffic", "Traffic light", "Semáforo", "traffic_light"),
    ("tf_ped", "traffic", "Pedestrian signal", "Semáforo peatonal", "ped_light"),
    ("tf_controller", "traffic", "Signal controller", "Regulador semafórico", "controller"),
    ("tf_loop", "traffic", "Loop detector", "Espira detectora", "loop_detector"),
    ("tf_cctv", "traffic", "Traffic camera", "Cámara de tráfico", "cctv"),
    ("tf_vms", "traffic", "Variable message sign", "Panel de mensaje variable", "vms"),
    ("tf_button", "traffic", "Push button", "Pulsador peatonal", "push_button"),
    ("tf_junction", "traffic", "Signalised junction", "Cruce regulado", "junction"),
    ("tf_beacon", "traffic", "Flashing beacon", "Baliza intermitente", "beacon"),
    ("tf_fault", "traffic", "Signal fault", "Avería semafórica", "alert"),
    # Gas
    ("gs_valve", "gas", "Gas valve", "Válvula de gas", "valve"),
    ("gs_regulator", "gas", "Regulator station (ERM)", "Estación reguladora (ERM)", "regulator"),
    ("gs_meter", "gas", "Gas meter", "Contador de gas", "meter"),
    ("gs_cabinet", "gas", "Regulation cabinet", "Armario de regulación", "cabinet"),
    ("gs_connection", "gas", "Gas connection", "Acometida de gas", "flame"),
    ("gs_leak", "gas", "Gas leak", "Fuga de gas", "alert"),
    ("gs_cp", "gas", "Cathodic protection", "Protección catódica", "lightning"),
    # Waste
    ("ws_container", "waste", "Waste container", "Contenedor", "container"),
    ("ws_recycling", "waste", "Recycling point", "Punto de reciclaje", "recycle"),
    ("ws_truck", "waste", "Collection route stop", "Parada de recogida", "truck"),
    ("ws_bin", "waste", "Litter bin", "Papelera", "bin"),
    ("ws_clean", "waste", "Clean point", "Punto limpio", "recycle"),
    ("ws_dump", "waste", "Illegal dumping", "Vertido ilegal", "alert"),
    # Green
    ("gr_tree", "green", "Tree", "Árbol", "tree"),
    ("gr_garden", "green", "Flower bed", "Jardinera / parterre", "flower"),
    ("gr_irrigation", "green", "Irrigation point", "Punto de riego", "irrigation"),
    ("gr_lawn", "green", "Lawn / meadow", "Césped / pradera", "leaf"),
    ("gr_playground", "green", "Playground", "Zona infantil", "playground"),
    ("gr_fountain", "green", "Fountain", "Fuente", "fountain"),
    ("gr_bench", "green", "Bench", "Banco", "bench"),
    ("gr_pruning", "green", "Pruning / hazard", "Poda / riesgo", "alert"),
    # Emergency
    ("em_hydrant", "emergency", "Fire hydrant", "Hidrante", "hydrant"),
    ("em_fire", "emergency", "Fire station", "Parque de bomberos", "fire"),
    ("em_hospital", "emergency", "Hospital / first aid", "Hospital / primeros auxilios", "cross"),
    ("em_police", "emergency", "Police", "Policía", "shield"),
    ("em_assembly", "emergency", "Assembly point", "Punto de reunión", "assembly"),
    ("em_hazard", "emergency", "Hazard", "Peligro", "alert"),
    ("em_shelter", "emergency", "Shelter", "Refugio", "building"),
    # General
    ("ge_pin", "general", "Point of interest", "Punto de interés", "pin_generic"),
    ("ge_photo", "general", "Photo point", "Punto de foto", "camera"),
    ("ge_survey", "general", "Survey point", "Punto topográfico", "survey"),
    ("ge_building", "general", "Building", "Edificio", "building"),
    ("ge_alert", "general", "Incident", "Incidencia", "alert"),
)

SYMBOLS: dict[str, Symbol] = {
    sid: Symbol(sid, cat, en, es, glyph) for sid, cat, en, es, glyph in _CATALOG
}

CATEGORIES: dict[str, tuple[str, str]] = {
    "electric": ("Electric supply", "Suministro eléctrico"),
    "water": ("Water supply", "Abastecimiento de agua"),
    "sewer": ("Sewer & drainage", "Alcantarillado y drenaje"),
    "telecom": ("Telecommunications", "Telecomunicaciones"),
    "lighting": ("Lighting", "Iluminación"),
    "maintenance": ("Urban maintenance", "Mantenimiento urbano"),
    "mobility": ("Mobility", "Movilidad"),
    "traffic": ("Traffic signals", "Semaforización"),
    "gas": ("Gas", "Gas"),
    "waste": ("Waste & cleaning", "Residuos y limpieza"),
    "green": ("Green spaces", "Zonas verdes"),
    "emergency": ("Emergency", "Emergencias"),
    "general": ("General", "General"),
}


def category_label(category: str) -> str:
    en, es = CATEGORIES.get(category, (category, category))
    return es if get_language() == "es" else en


def symbol_value(symbol_id: str) -> str:
    """Serialized ``Keypoint.icon`` value for a symbol id."""
    return SYMBOL_PREFIX + symbol_id


def symbol_entry(value: str) -> Symbol | None:
    """Return the symbol for a serialized icon value, or ``None``."""
    if not value or not value.startswith(SYMBOL_PREFIX):
        return None
    return SYMBOLS.get(value[len(SYMBOL_PREFIX):])


def symbols_in(category: str) -> list[Symbol]:
    return [s for s in SYMBOLS.values() if s.category == category]


def symbol_svg(symbol_id: str, color: str = "#2C3E50") -> bytes:
    """Return the standalone SVG for *symbol_id* on a *color* round badge."""
    sym = SYMBOLS[symbol_id]
    glyph = _GLYPHS[sym.glyph]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        f'<circle cx="16" cy="16" r="15" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>'
        '<g transform="translate(6 6)" fill="none" stroke="#ffffff" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round">{glyph}</g></svg>'
    )
    return svg.encode("utf-8")


@lru_cache(maxsize=512)
def _renderer(symbol_id: str, color: str):
    return QSvgRenderer(QByteArray(symbol_svg(symbol_id, color)))


def render_symbol(painter: "QPainter", value: str, color: str, rect: "QRectF") -> bool:
    """Draw the symbol referenced by *value* into *rect*; False if not a symbol."""
    sym = symbol_entry(value)
    if sym is None or not SVG_AVAILABLE:
        return False
    renderer = _renderer(sym.id, QColor(color).name())
    if not renderer.isValid():
        return False
    renderer.render(painter, rect)
    return True


def symbol_pixmap(symbol_id: str, color: str, size: int) -> "QPixmap":
    """Return a transparent *size*x*size* pixmap of the symbol."""
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    render_symbol(p, SYMBOL_PREFIX + symbol_id, color, QRectF(0, 0, size, size))
    p.end()
    return pix
