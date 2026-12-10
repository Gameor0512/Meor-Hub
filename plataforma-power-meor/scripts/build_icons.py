"""Genera el set de íconos MEOR (brand/icons).

Reglas del set (tomadas de la referencia aprobada: fábrica sobre engrane, rayo, carretera):
  - Retícula 48 × 48, área viva 4–44.
  - Solo contorno: fill="none", stroke="currentColor".
  - Trazo 2 en la retícula; puntas y uniones redondeadas.
  - Contorno siempre amarillo #FFCC03, sobre fondo claro u oscuro (decisión de MEOR, 2 dic 2026).

Uso: python scripts/build_icons.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "brand" / "icons"
STROKE = 2


def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def pol(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def circle(cx: float, cy: float, r: float) -> str:
    return f"M{f(cx - r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0z"


def half_gear(cx: float, cy: float, r_tip: float, r_root: float, teeth_deg: list[float], half_w_tip: float = 7, half_w_root: float = 11) -> str:
    """Medio engrane (mitad inferior) con dientes centrados en los ángulos dados (0° = derecha, 90° = abajo)."""
    pts: list[str] = []
    x0, y0 = pol(cx, cy, r_tip, 0)
    pts.append(f"M{f(x0)} {f(cy)}")
    angle = 0.0
    on_tip = True  # empezamos en medio diente (0°)
    for t in teeth_deg:
        if t == 0:
            # medio diente inicial: punta de 0 a +half_w_tip, baja a raíz
            x, y = pol(cx, cy, r_tip, half_w_tip)
            pts.append(f"A{f(r_tip)} {f(r_tip)} 0 0 1 {f(x)} {f(y)}")
            x, y = pol(cx, cy, r_root, half_w_root)
            pts.append(f"L{f(x)} {f(y)}")
            angle = half_w_root
            on_tip = False
            continue
        if t == 180:
            x, y = pol(cx, cy, r_root, 180 - half_w_root)
            pts.append(f"A{f(r_root)} {f(r_root)} 0 0 1 {f(x)} {f(y)}")
            x, y = pol(cx, cy, r_tip, 180 - half_w_tip)
            pts.append(f"L{f(x)} {f(y)}")
            x, y = pol(cx, cy, r_tip, 180)
            pts.append(f"A{f(r_tip)} {f(r_tip)} 0 0 1 {f(x)} {f(y)}")
            continue
        # raíz hasta el inicio del diente
        x, y = pol(cx, cy, r_root, t - half_w_root)
        pts.append(f"A{f(r_root)} {f(r_root)} 0 0 1 {f(x)} {f(y)}")
        x, y = pol(cx, cy, r_tip, t - half_w_tip)
        pts.append(f"L{f(x)} {f(y)}")
        x, y = pol(cx, cy, r_tip, t + half_w_tip)
        pts.append(f"A{f(r_tip)} {f(r_tip)} 0 0 1 {f(x)} {f(y)}")
        x, y = pol(cx, cy, r_root, t + half_w_root)
        pts.append(f"L{f(x)} {f(y)}")
    pts.append("Z")
    return "".join(pts)


def star(cx: float, cy: float, ro: float, ri: float) -> str:
    pts = []
    for i in range(10):
        r = ro if i % 2 == 0 else ri
        x, y = pol(cx, cy, r, -90 + i * 36)
        pts.append(f"{'M' if i == 0 else 'L'}{f(x)} {f(y)}")
    return "".join(pts) + "Z"


def network() -> list[str]:
    c = (24, 24)
    nodes = [(9, 11), (39, 11), (9, 37), (39, 37)]
    paths = [circle(*c, 5.5)]
    for nx, ny in nodes:
        paths.append(circle(nx, ny, 3.5))
        dx, dy = nx - c[0], ny - c[1]
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        x1, y1 = c[0] + ux * 5.5, c[1] + uy * 5.5
        x2, y2 = nx - ux * 3.5, ny - uy * 3.5
        paths.append(f"M{f(x1)} {f(y1)}L{f(x2)} {f(y2)}")
    return paths


def column_grid() -> list[str]:
    p = [10, 24, 38]
    out = []
    for x in p:
        for y in p:
            out.append(f"M{x - 2.5} {y - 2.5}h5v5h-5z")
    for a in p:
        for i in range(2):
            out.append(f"M{p[i] + 2.5} {a}H{p[i + 1] - 2.5}")
            out.append(f"M{a} {p[i] + 2.5}V{p[i + 1] - 2.5}")
    return out


def tower() -> list[str]:
    def leg_x(y: float, left: bool) -> float:
        # patas de (20,8)→(14,44) y (28,8)→(34,44)
        t = (y - 8) / 36
        return 20 - 6 * t if left else 28 + 6 * t

    y1, y2 = 24, 35
    l1, r1, l2, r2 = leg_x(y1, True), leg_x(y1, False), leg_x(y2, True), leg_x(y2, False)
    return [
        "M20 8 14 44",
        "M28 8 34 44",
        "M20 8h8",
        "M8 14h32",
        "M10 14v4",
        "M38 14v4",
        f"M{f(l1)} {y1}H{f(r1)}",
        f"M{f(l2)} {y2}H{f(r2)}",
        f"M{f(l1)} {y1}L{f(r2)} {y2}",
        f"M{f(r1)} {y1}L{f(l2)} {y2}",
    ]


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------
# Cada ícono: id, etiquetas es/en, categoría, palabras clave, trazos (y transformación opcional).

ICONS: list[dict] = [
    # --- Inmueble ----------------------------------------------------------
    {"id": "nave-industrial", "es": "Nave industrial", "en": "Industrial building", "cat": "inmueble",
     "kw": ["nave", "warehouse", "bodega", "edificio", "gla"],
     "d": ["M4 42h40", "M7 42V20l17-10 17 10v22", "M12 42V31h9v11", "M12 35.5h9", "M27 42V31h9v11", "M27 35.5h9"]},
    {"id": "fabrica-engrane", "es": "Manufactura", "en": "Manufacturing", "cat": "inmueble",
     "kw": ["fábrica", "industria", "operación", "engrane", "factory"],
     "d": ["M11 16V4h4v12", "M15 16V9l7 3.5V9l7 3.5V9l7 3.5V16", "M8 16h32v3H8z",
           half_gear(24, 25, 17, 13.5, [0, 45, 90, 135, 180]), "M17 25a7 7 0 0 0 14 0"]},
    {"id": "anden-carga", "es": "Andenes de carga", "en": "Dock doors", "cat": "inmueble",
     "kw": ["andén", "dock", "puerta", "cortina", "carga"],
     "d": ["M4 42h40", "M8 42V8h32v34", "M14 42V16h20v26", "M14 23h20", "M14 30h20", "M11 36v5", "M37 36v5"]},
    {"id": "rampa", "es": "Rampa", "en": "Drive-in ramp", "cat": "inmueble",
     "kw": ["rampa", "drive-in", "acceso", "ramp"],
     "d": ["M4 42h40", "M42 42V12", "M6 42l22-12h14", "M30 30V18h12"]},
    {"id": "altura-libre", "es": "Altura libre", "en": "Clear height", "cat": "inmueble",
     "kw": ["altura", "clear height", "libre", "metros"],
     "d": ["M6 6h36", "M6 42h36", "M24 12v24", "M19 16l5-5 5 5", "M19 32l5 5 5-5"]},
    {"id": "superficie", "es": "Superficie", "en": "Area", "cat": "inmueble",
     "kw": ["m²", "área", "superficie", "sf", "gla"],
     "d": ["M14 14h28v28H14z", "M14 6h28", "M14 4v4", "M42 4v4", "M6 14v28", "M4 14h4", "M4 42h4"]},
    {"id": "terreno", "es": "Terreno", "en": "Land", "cat": "inmueble",
     "kw": ["terreno", "land", "predio", "lote"],
     "d": ["M8 15 22 8l18 8-4 24-24 2z", circle(8, 15, 2.5), circle(22, 8, 2.5), circle(40, 16, 2.5), circle(36, 40, 2.5), circle(12, 42, 2.5)]},
    {"id": "piso-concreto", "es": "Piso de concreto", "en": "Concrete floor", "cat": "inmueble",
     "kw": ["piso", "losa", "concreto", "floor", "slab"],
     "d": ["M4 28l20-10 20 10-20 10z", "M4 28v6l20 10 20-10v-6", "M24 38v6"]},
    {"id": "techo-tragaluz", "es": "Techo con tragaluces", "en": "Roof with skylights", "cat": "inmueble",
     "kw": ["techo", "roof", "tragaluz", "skylight", "luz natural"],
     "d": [circle(24, 13, 4.5), "M24 3v2", "M14 13h2", "M32 13h2", "M17 6l1.4 1.4", "M31 6l-1.4 1.4",
           "M4 42l20-14 20 14", "M11 37.1V42", "M37 37.1V42"]},
    {"id": "muros", "es": "Muros", "en": "Walls", "cat": "inmueble",
     "kw": ["muro", "block", "panel", "wall", "tilt-up"],
     "d": ["M6 10h36v28H6z", "M6 19.33h36", "M6 28.67h36", "M18 10v9.33", "M30 10v9.33",
           "M12 19.33v9.34", "M24 19.33v9.34", "M36 19.33v9.34", "M18 28.67V38", "M30 28.67V38"]},
    {"id": "estructura", "es": "Estructura", "en": "Structure", "cat": "inmueble",
     "kw": ["estructura", "acero", "armadura", "steel", "truss"],
     "d": ["M6 34h36", "M6 18h36", "M6 18v16", "M42 18v16", "M6 34l9-16 9 16 9-16 9 16", "M10 34v8", "M38 34v8"]},
    {"id": "grua", "es": "Grúa viajera", "en": "Overhead crane", "cat": "inmueble",
     "kw": ["grúa", "crane", "puente grúa", "carga"],
     "d": ["M4 10h40", "M8 10v32", "M40 10v32", "M19 10v6h10v-6", "M24 16v13", "M24 29a4 4 0 1 1-4 4"]},
    {"id": "oficinas", "es": "Oficinas", "en": "Offices", "cat": "inmueble",
     "kw": ["oficinas", "office", "mezzanine"],
     "d": ["M6 42h36", "M12 42V6h24v36", "M18 12h4v4h-4z", "M26 12h4v4h-4z", "M18 20h4v4h-4z", "M26 20h4v4h-4z",
           "M18 28h4v4h-4z", "M26 28h4v4h-4z", "M21 42v-5h6v5"]},
    {"id": "claro", "es": "Claro entre columnas", "en": "Bay size", "cat": "inmueble",
     "kw": ["claro", "bay", "columnas", "crujía", "modulación"],
     "d": column_grid()},
    {"id": "estacionamiento", "es": "Estacionamiento", "en": "Parking", "cat": "inmueble",
     "kw": ["estacionamiento", "parking", "cajones"],
     "d": ["M8 8h32v32H8z", "M19 34V14h7a6 6 0 0 1 0 12h-7"]},
    {"id": "seguridad", "es": "Seguridad", "en": "Security", "cat": "inmueble",
     "kw": ["seguridad", "caseta", "vigilancia", "security"],
     "d": ["M24 4l16 6v12c0 10-7 17-16 22C15 39 8 32 8 22V10z", "M17 23l5 5 9-10"]},
    {"id": "proteccion-incendios", "es": "Protección contra incendios", "en": "Fire protection", "cat": "inmueble",
     "kw": ["incendio", "extintor", "fire", "hidrante", "rociadores"],
     "d": ["M17 42V22a6 6 0 0 1 12 0v20z", "M21 16v-4h4v4", "M18 12h10", "M25 12h6a5 5 0 0 1 5 5v7", "M17 30h12"]},

    # --- Infraestructura -----------------------------------------------------
    {"id": "energia", "es": "Energía", "en": "Power", "cat": "infraestructura",
     "kw": ["energía", "kva", "electricidad", "power", "rayo"],
     "d": ["M27 4 11 27h12l-3 17 17-24H25l2-16z"]},
    {"id": "subestacion", "es": "Subestación", "en": "Substation", "cat": "infraestructura",
     "kw": ["subestación", "torre", "alta tensión", "substation"],
     "d": tower()},
    {"id": "agua", "es": "Agua", "en": "Water", "cat": "infraestructura",
     "kw": ["agua", "water", "suministro"],
     "d": ["M24 5c-7 10-12 16-12 23a12 12 0 0 0 24 0c0-7-5-13-12-23z", "M18.5 30a5.5 5.5 0 0 0 5.5 5.5"]},
    {"id": "drenaje", "es": "Drenaje", "en": "Sewer", "cat": "infraestructura",
     "kw": ["drenaje", "sewer", "tubería", "servicios"],
     "d": ["M6 12h20a10 10 0 0 1 10 10v10", "M6 20h20a2 2 0 0 1 2 2v10", "M4 9v14", "M25 32h14",
           "M32 37c-1.5 2-2.5 3.2-2.5 4.5a2.5 2.5 0 0 0 5 0c0-1.3-1-2.5-2.5-4.5z"]},
    {"id": "gas", "es": "Gas natural", "en": "Natural gas", "cat": "infraestructura",
     "kw": ["gas", "flama", "combustible"],
     "d": ["M24 4c2 8 12 12 12 24a12 12 0 0 1-24 0c0-6 3-9 6-12 0 4 2 6 4 7 0-7 0-13 2-19z",
           "M24 44a5 5 0 0 1-5-5c0-3 3-5 5-8 2 3 5 5 5 8a5 5 0 0 1-5 5z"]},
    {"id": "telecom", "es": "Telecomunicaciones", "en": "Telecom", "cat": "infraestructura",
     "kw": ["fibra", "internet", "telecom", "conectividad"],
     "d": [circle(24, 21, 2.5), "M24 23.5V42", "M17 42h14", "M18.5 15.5a8 8 0 0 0 0 11", "M29.5 15.5a8 8 0 0 1 0 11",
           "M13 10a15.5 15.5 0 0 0 0 22", "M35 10a15.5 15.5 0 0 1 0 22"]},

    # --- Ubicación -------------------------------------------------------------
    {"id": "carretera", "es": "Carretera", "en": "Highway", "cat": "ubicacion",
     "kw": ["carretera", "autopista", "highway", "vialidad"],
     "d": ["M16 6 11 42", "M32 6l5 36", "M24 7v4", "M24 16v4", "M24 25v4", "M24 34v6"]},
    {"id": "ubicacion", "es": "Ubicación", "en": "Location", "cat": "ubicacion",
     "kw": ["ubicación", "location", "pin", "mapa"],
     "d": ["M24 44s14-12 14-24a14 14 0 0 0-28 0c0 12 14 24 14 24z", circle(24, 20, 5)]},
    {"id": "frontera", "es": "Cruce fronterizo", "en": "Border crossing", "cat": "ubicacion",
     "kw": ["frontera", "border", "garita", "aduana", "cruce"],
     "d": ["M8 44h8", "M12 44V16", "M12 18h30v6H12z", "M20 24l4-6", "M28 24l4-6", "M36 24l4-6"]},
    {"id": "aeropuerto", "es": "Aeropuerto", "en": "Airport", "cat": "ubicacion",
     "kw": ["aeropuerto", "airport", "avión", "carga aérea"],
     "d": ["M24 4c2 0 3 3 3 6v8l15 9v4l-15-4v9l5 4v3l-8-2-8 2v-3l5-4v-9L6 31v-4l15-9v-8c0-3 1-6 3-6z"],
     "transform": "rotate(45 24 24)"},
    {"id": "puerto", "es": "Puerto marítimo", "en": "Seaport", "cat": "ubicacion",
     "kw": ["puerto", "port", "barco", "marítimo"],
     "d": ["M4 28h40l-5 10H9z", "M12 28V18h12v10", "M16 18v-6h4v6", "M28 28v-6h10v6", "M33 22v6",
           "M6 44c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 5 2 2.5-2 5-2 2.5 2 5 2"]},
    {"id": "ferrocarril", "es": "Ferrocarril", "en": "Railroad", "cat": "ubicacion",
     "kw": ["tren", "ferrocarril", "rail", "spur"],
     "d": ["M12 6h24a4 4 0 0 1 4 4v22a4 4 0 0 1-4 4H12a4 4 0 0 1-4-4V10a4 4 0 0 1 4-4z", "M8 21h32", "M14 12h20",
           circle(16, 28.5, 2), circle(32, 28.5, 2), "M16 36l-6 8", "M32 36l6 8", "M13 40h22"]},
    {"id": "mano-de-obra", "es": "Mano de obra", "en": "Labor", "cat": "ubicacion",
     "kw": ["talento", "personal", "labor", "empleo", "gente"],
     "d": [circle(18, 15, 6), "M6 40v-3a10 10 0 0 1 10-10h4a10 10 0 0 1 10 10v3", circle(33, 17, 5), "M33 27h1a9 9 0 0 1 9 9v4"]},
    {"id": "cluster", "es": "Clúster consolidado", "en": "Established cluster", "cat": "ubicacion",
     "kw": ["clúster", "cluster", "líder", "podio"],
     "d": ["M4 42h40", "M7 42V32h11v10", "M18 42V24h12v18", "M30 42V35h11v7", star(24, 12, 6.5, 2.8)]},
    {"id": "tiempo", "es": "Tiempo de traslado", "en": "Travel time", "cat": "ubicacion",
     "kw": ["tiempo", "minutos", "reloj", "time"],
     "d": [circle(24, 24, 18), "M24 13v11l7 5"]},
    {"id": "mapa", "es": "Mapa", "en": "Map", "cat": "ubicacion",
     "kw": ["mapa", "map", "zona", "submercado"],
     "d": ["M4 10l12-4 16 6 12-4v30l-12 4-16-6-12 4z", "M16 6v30", "M32 12v30"]},
    {"id": "camion", "es": "Autotransporte", "en": "Trucking", "cat": "ubicacion",
     "kw": ["camión", "truck", "transporte", "tráiler"],
     "d": ["M4 34V12h26v22", "M30 34V20h8l6 8v6", "M4 34h4", "M16 34h16", "M40 34h4", circle(12, 38, 4), circle(36, 38, 4)]},
    {"id": "global", "es": "Mercados", "en": "Markets", "cat": "ubicacion",
     "kw": ["global", "mercados", "internacional", "mundo"],
     "d": [circle(24, 24, 18), "M6 24h36", "M24 6c-6 5-8 11-8 18s2 13 8 18c6-5 8-11 8-18s-2-13-8-18z"]},

    # --- One Hub Solution ------------------------------------------------------
    {"id": "permisos", "es": "Permisos", "en": "Permits", "cat": "one-hub",
     "kw": ["permisos", "licencias", "cumplimiento", "permits", "trámites"],
     "d": ["M12 4h16l10 10v30H12z", "M28 4v10h10", "M18 28l5 5 9-10"]},
    {"id": "logistica", "es": "Logística", "en": "Logistics", "cat": "one-hub",
     "kw": ["logística", "cajas", "cadena de suministro", "smart logistics"],
     "d": ["M6 26h16v16H6z", "M26 26h16v16H26z", "M16 10h16v16H16z", "M14 26v5", "M34 26v5", "M24 10v5"]},
    {"id": "comunidad", "es": "Comunidad", "en": "Community", "cat": "one-hub",
     "kw": ["comunidad", "red", "networking", "integrated community"],
     "d": network()},
    {"id": "soporte", "es": "Soporte", "en": "Support", "cat": "one-hub",
     "kw": ["soporte", "atención", "business support", "servicio"],
     "d": ["M9 26v-2a15 15 0 0 1 30 0v2", "M6 26h6v12H6z", "M36 26h6v12h-6z", "M39 38v2a4 4 0 0 1-4 4h-7"]},
    {"id": "contrato", "es": "Contrato", "en": "Lease", "cat": "one-hub",
     "kw": ["contrato", "arrendamiento", "lease", "firma"],
     "d": ["M38 20v-8l-8-8H10v40h14", "M30 4v8h8", "M16 16h14", "M16 22h14", "M16 28h8",
           "M28 40l10-10 4 4-10 10h-4z", "M14 38c2-3 4-3 5 0s3 2 4 0"]},
    {"id": "inversion", "es": "Inversión", "en": "Investment", "cat": "one-hub",
     "kw": ["inversión", "rendimiento", "crecimiento", "moic", "investment"],
     "d": ["M6 6v36h36", "M12 32l8-8 6 6 12-14", "M32 16h6v6"]},
    {"id": "llave", "es": "Entrega inmediata", "en": "Ready to occupy", "cat": "one-hub",
     "kw": ["llave", "entrega", "listo hoy", "disponible", "key"],
     "d": [circle(16, 32, 8), "M21.7 26.3 40 8", "M34 14l4 4", "M29 19l3 3"]},
    {"id": "bts", "es": "A la medida (BTS)", "en": "Build to suit", "cat": "one-hub",
     "kw": ["bts", "a la medida", "proyecto", "diseño", "build to suit"],
     "d": ["M8 40V10l30 30z", "M14 34V24l10 10z", "M8 16h4", "M8 22h4", "M8 28h4", "M30 18l10-10 4 4-10 10-5 1z"]},
    {"id": "calendario", "es": "Disponibilidad", "en": "Availability", "cat": "one-hub",
     "kw": ["fecha", "disponible", "calendario", "availability"],
     "d": ["M6 10h36v32H6z", "M6 18h36", "M16 6v8", "M32 6v8", "M18 30l4 4 8-8"]},

    # --- ASG -------------------------------------------------------------------
    {"id": "panel-solar", "es": "Energía solar", "en": "Solar power", "cat": "asg",
     "kw": ["solar", "panel", "renovable", "asg"],
     "d": ["M10 10h28l6 20H4z", "M7 20h34", "M19.33 10l-2 20", "M28.67 10l2 20", "M24 30v10", "M16 42h16"]},
    {"id": "sustentabilidad", "es": "Sustentabilidad", "en": "Sustainability", "cat": "asg",
     "kw": ["hoja", "verde", "asg", "esg", "ambiental"],
     "d": ["M40 8C20 8 8 18 8 32c0 4 1 6 2 8 2-1 4-2 8-2 14 0 22-12 22-30z", "M10 40c6-10 14-18 24-24"]},

    # --- Contacto ----------------------------------------------------------------
    {"id": "usuario", "es": "Contacto", "en": "Contact", "cat": "contacto",
     "kw": ["usuario", "persona", "contacto", "broker"],
     "d": [circle(24, 16, 8), "M8 42v-2a12 12 0 0 1 12-12h8a12 12 0 0 1 12 12v2"]},
    {"id": "telefono", "es": "Teléfono", "en": "Phone", "cat": "contacto",
     "kw": ["teléfono", "celular", "phone", "llamar"],
     "d": ["M14 4h20v40H14z", "M14 10h20", "M14 36h20", "M22 40h4"]},
    {"id": "correo", "es": "Correo", "en": "Email", "cat": "contacto",
     "kw": ["correo", "email", "mail"],
     "d": ["M4 10h40v28H4z", "M4 10l20 16 20-16"]},
]

CATEGORIES = {
    "inmueble": {"es": "Inmueble", "en": "Building"},
    "infraestructura": {"es": "Infraestructura", "en": "Infrastructure"},
    "ubicacion": {"es": "Ubicación", "en": "Location"},
    "one-hub": {"es": "One Hub Solution", "en": "One Hub Solution"},
    "asg": {"es": "ASG", "en": "ESG"},
    "contacto": {"es": "Contacto", "en": "Contact"},
}


def svg(icon: dict, stroke: float = STROKE) -> str:
    paths = "".join(f'<path d="{d}"/>' for d in icon["d"])
    if icon.get("transform"):
        paths = f'<g transform="{icon["transform"]}">{paths}</g>'
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48" '
        f'fill="none" stroke="currentColor" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">'
        f"{paths}</svg>\n"
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ids = [i["id"] for i in ICONS]
    assert len(ids) == len(set(ids)), "ids repetidos"
    manifest = {
        "version": 1,
        "grid": 48,
        "strokeWidth": STROKE,
        "rules": {
            "style": "Solo contorno, puntas y uniones redondeadas, sin relleno.",
            "colorOnDark": "token:yellow",
            "colorOnLight": "token:yellow",
        },
        "categories": CATEGORIES,
        "icons": [],
    }
    for icon in ICONS:
        (OUT / f"{icon['id']}.svg").write_text(svg(icon), encoding="utf-8")
        manifest["icons"].append({
            "id": icon["id"],
            "label": {"es": icon["es"], "en": icon["en"]},
            "category": icon["cat"],
            "keywords": icon["kw"],
            "paths": icon["d"],
            "transform": icon.get("transform"),
        })
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(ICONS)} íconos -> {OUT}")


if __name__ == "__main__":
    main()
