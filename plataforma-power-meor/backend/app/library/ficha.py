"""Páginas de ficha técnica, carta vertical (816 × 1056).

Base: «Hubs El Florido III 2026» (3 páginas). Medidas convertidas del PDF
(1 pt = 1.3714 px a 96 dpi sobre 612 × 792 pt). Tipografía Lato.
"""

from __future__ import annotations

from .base import layout
from .dsl import SlideBuilder

REF = "Hubs El Florido III"
W = 816
STRIPS = "Franjas amarillas de la ficha técnica aprobada (Hubs El Florido III)."


def header_strip(s: SlideBuilder) -> None:
    s.rect(0, 0, W, 31, "yellow", name="Franja superior", locked=True)
    s.text(470, 9, 310, 16, s.t("TIJUANA, BAJA CALIFORNIA", "TIJUANA, BAJA CALIFORNIA"), style="eyebrow", color="navy-deep",
           size=11, weight=900, ls=0.04, align="right", name="Ciudad")


def footer(s: SlideBuilder) -> None:
    s.rect(0, 922, W, 108, "navy-deep", name="Pie navy", locked=True)
    s.logo(76, 958, 140, "meor-white")
    s.line(256, 940, 1, 72, color="gray-500", locked=True, name="Separador")
    s.line(534, 940, 1, 72, color="gray-500", locked=True, name="Separador")
    for i, x in enumerate((300, 562)):
        s.icon(x, 958, 28, "usuario", color="yellow", name="Contacto")
        s.text(x + 38, 956, 200, 60, s.t("Nombre del contacto", "Contact name") + "\n+52 000 000 0000\nnombre@meor.com.mx",
               style="caption", color="white", size=12, lh=1.3, name=f"Contacto {i + 1}")
    s.rect(0, 1030, W, 26, "yellow", name="Franja amarilla", locked=True)


def page_title(s: SlideBuilder, text: str, *, dark: bool = False, y: float = 70) -> None:
    color = "white" if dark else "navy-deep"
    s.text(56, y, 700, 50, text, style="display", color=color, size=36, weight=900, upper=True, name="Título")
    s.line(59, y + 64, 190, 2, color=color, width=2, name="Línea del título")


# ---------------------------------------------------------------------------

@layout("ficha/portada", "ficha", "ficha",
        ("Portada de ficha", "Fact sheet cover"),
        ("Fotografía aérea, nombre del inmueble, cifra principal, descripción y contactos.", "Aerial photo, property name, key figure, description and contacts."),
        source=f"{REF} · 1")
def portada(s: SlideBuilder) -> None:
    s.photo(0, 0, W, 715, s.t("Vista aérea 816 × 715", "Aerial view 816 × 715"))
    s.rect(460, 41, 322, 151, "navy-deep", opacity=0.72, name="Marco del nombre")
    s.text(478, 58, 290, 96, "HUBS EL FLORIDO III", style="display", color="white", size=30, weight=900, lh=1.05, ls=0.04, name="Nombre del inmueble")
    s.text(478, 160, 290, 20, s.t("TIJUANA, BAJA CALIFORNIA", "TIJUANA, BAJA CALIFORNIA"), style="eyebrow", color="white", size=10, weight=900, name="Ciudad")
    s.rect(-46, 600, 686, 115, "navy-deep", shape="parallelogram", name="Banda de cifra")
    s.text(56, 628, 280, 56, "119,878 SF", style="numeral-l", color="yellow", size=36, weight=900, valign="middle", name="Cifra principal")
    s.line(362, 620, 1, 72, color="gray-500", name="Divisor")
    s.text(390, 624, 220, 64, s.t("DISPONIBLE\nENERO 2027", "AVAILABLE\nJANUARY 2027"), style="h2", color="white", size=24, weight=400, lh=1.15, valign="middle", name="Disponibilidad")
    s.text(40, 738, 736, 160,
           s.t("Nave industrial dentro del parque, en el clúster con mayor absorción industrial del mercado. Indique la energía disponible y el porcentaje de oficinas.\n"
               "Describa la ubicación: submercado, distancia a la frontera, conectividad y acceso a mano de obra y transporte.",
               "Industrial building within the park, in the cluster with the highest industrial absorption in the market. State available power and office percentage.\n"
               "Describe the location: submarket, distance to the border, connectivity and access to labor and transportation."),
           style="lead", color="navy-deep", size=15, lh=1.55, space=14, name="Descripción")
    footer(s)


@layout("ficha/portada-terreno", "ficha", "ficha",
        ("Portada de terreno o BTS", "Land or BTS cover"),
        ("Variante de portada para terrenos y proyectos a la medida.", "Cover variant for land and build-to-suit projects."))
def portada_terreno(s: SlideBuilder) -> None:
    s.photo(0, 0, W, 715, s.t("Vista aérea del terreno 816 × 715", "Aerial view of the land 816 × 715"))
    s.rect(36, 41, 360, 151, "navy-deep", opacity=0.72, name="Marco del nombre")
    s.text(54, 58, 330, 96, s.t("NOMBRE DEL PROYECTO", "PROJECT NAME"), style="display", color="white", size=28, weight=900, lh=1.05, ls=0.04, name="Nombre del proyecto")
    s.text(54, 160, 330, 20, s.t("CIUDAD, ESTADO", "CITY, STATE"), style="eyebrow", color="white", size=10, weight=900, name="Ciudad")
    s.rect(-46, 600, 686, 115, "navy-deep", shape="parallelogram", name="Banda de cifra")
    s.text(56, 628, 280, 56, "00,000 m²", style="numeral-l", color="yellow", size=36, weight=900, valign="middle", name="Cifra principal")
    s.line(362, 620, 1, 72, color="gray-500", name="Divisor")
    s.text(390, 624, 220, 64, s.t("BUILD TO SUIT\nTERRENO DISPONIBLE", "BUILD TO SUIT\nLAND AVAILABLE"), style="h2", color="white", size=20, weight=400, lh=1.2, valign="middle", name="Esquema")
    s.text(40, 738, 736, 160,
           s.t("Terreno para desarrollo industrial a la medida. Indique superficie, uso de suelo, servicios disponibles y tiempo estimado de entrega.",
               "Land for build-to-suit industrial development. State area, zoning, available utilities and estimated delivery time."),
           style="lead", color="navy-deep", size=15, lh=1.55, name="Descripción")
    footer(s)


@layout("ficha/perfil", "ficha", "ficha",
        ("Perfil del inmueble", "Building profile"),
        ("Descripción, tabla de especificaciones sobre navy y plano del inmueble.", "Description, spec table on navy and building plan."),
        accent_exception=STRIPS, source=f"{REF} · 2")
def perfil(s: SlideBuilder) -> None:
    header_strip(s)
    page_title(s, s.t("Perfil del inmueble", "Building profile"), y=72)
    s.text(56, 154, 704, 110,
           s.t("Describa la superficie rentable, el submercado, la energía disponible, las oficinas y las características que aceleran el inicio de operaciones.",
               "Describe the leasable area, submarket, available power, offices and the features that speed up the start of operations."),
           style="lead", color="navy-deep", size=15, lh=1.55, name="Descripción")
    s.rect(0, 281, W, 354, "navy-deep", name="Panel de especificaciones", locked=True)
    left = [(s.t("Superficie", "Building area"), "00,000 SF / 00,000 m²", 303), (s.t("Terreno", "Land area"), "00,000 SF / 00,000 m²", 336),
            (s.t("Oficinas", "Office space"), s.t("00 % del área, en 2 niveles", "Over 00% of GLA, on two levels"), 368),
            (s.t("Altura libre", "Clear height"), "00 ft – 00 ft (0.00 m – 0.00 m)", 399), (s.t("Techo", "Roof"), s.t("Lámina KR-18 con tragaluces", "KR-18 metal roof with skylights"), 432),
            (s.t("Muros", "Walls"), s.t("Block de concreto y panel aislado", "Concrete block and insulated panel"), 464),
            (s.t("Estructura", "Structure"), s.t("Acero, preparada para grúa viajera", "Steel, overhead crane-ready"), 510),
            (s.t("Seguridad", "Security"), s.t("Caseta de vigilancia y portón motorizado", "Guard booth and motorized gate"), 570)]
    right = [(s.t("Andenes", "Dock doors"), "0", 303), (s.t("Niveladores", "Dock levelers"), "0 (00,000 lb)", 336), (s.t("Rampas", "Drive-in ramp"), "0", 368),
             (s.t("Piso de concreto", "Concrete floor"), s.t("00 cm", "0 in. thick"), 399), (s.t("Claro", "Bay size"), "00 ft × 00 ft", 432),
             (s.t("Protección contra incendios", "Fire protection system"), s.t("Gabinetes y bomba diésel", "Hose cabinets and diesel pump"), 464),
             (s.t("Servicios", "Utilities"), s.t("Agua y drenaje", "Water and sewer"), 510), (s.t("Estacionamiento", "Parking"), s.t("00 cajones", "00 spaces"), 539)]
    for i, (lab, val, y) in enumerate(left):
        s.text(38, y, 140, 34, lab, style="caption", color="white", size=12, weight=700, name=f"Etiqueta {i + 1}")
        s.text(182, y, 230, 40, val, style="caption", color="white", size=12, name=f"Valor {i + 1}")
    for i, (lab, val, y) in enumerate(right):
        s.text(452, y, 118, 34, lab, style="caption", color="white", size=12, weight=700, name=f"Etiqueta {i + 9}")
        s.text(573, y, 210, 40, val, style="caption", color="white", size=12, name=f"Valor {i + 9}")
    s.rect(446, 566, 336, 24, "yellow", name="Resalte", locked=True)
    s.text(452, 570, 118, 18, s.t("kVA disponibles", "Available kVA"), style="caption", color="navy-deep", size=12, weight=700, name="Etiqueta resaltada")
    s.text(573, 570, 200, 18, "0,000 kVA", style="caption", color="navy-deep", size=12, name="Valor resaltado")
    s.text(452, 603, 330, 20, s.t("DISPONIBLE A PARTIR DEL 1 DE ENERO DE 2027", "AVAILABLE JANUARY 1, 2027"), style="eyebrow", color="yellow", size=12, weight=900, name="Disponibilidad")
    s.rect(0, 640, 50, 416, "yellow", name="Banda del plano", locked=True)
    s.text(-45, 820, 140, 40, s.t("PLANO", "LAYOUT"), style="display", color="navy-deep", size=26, weight=900, align="center", valign="middle", rotation=-90, name="Etiqueta del plano")
    s.photo(70, 650, 720, 396, s.t("Plano del inmueble", "Building plan"), fit="contain", head=s.t("PLANO", "PLAN"), name=s.t("Plano", "Plan"))


@layout("ficha/ventajas", "ficha", "ficha",
        ("Ventajas de ubicación", "Location advantages"),
        ("Cuatro ventajas con ícono sobre navy y galería de cuatro fotografías.", "Four advantages with icons on navy and a four-photo gallery."),
        accent_exception=STRIPS, source=f"{REF} · 3")
def ventajas(s: SlideBuilder) -> None:
    header_strip(s)
    s.rect(0, 31, W, 435, "navy-deep", name="Panel de ventajas", locked=True)
    page_title(s, s.t("Ventajas de ubicación", "Location advantages"), dark=True, y=58)
    items = [("ubicacion", s.t("UBICACIÓN ESTRATÉGICA", "STRATEGIC LOCATION"), s.t("00 minutos de la frontera con EE. UU.", "00 minutes from the U.S. border")),
             ("aeropuerto", s.t("ACCESO A AEROPUERTO", "CROSS-BORDER AIRPORT ACCESS"), s.t("00 km del aeropuerto internacional", "00 km from the international airport")),
             ("mano-de-obra", s.t("MANO DE OBRA DISPONIBLE", "ABUNDANT LABOR AVAILABILITY"), s.t("Zonas habitacionales cercanas con transporte público", "Nearby residential areas with public transportation")),
             ("cluster", s.t("CLÚSTER CONSOLIDADO", "ESTABLISHED CLUSTER"), s.t("Clúster diverso y estable", "Diverse and stable cluster"))]
    for i, (ic, head, body) in enumerate(items):
        cx = 233 if i % 2 == 0 else 624
        y = 165 if i < 2 else 316
        s.icon(cx - 22, y, 44, ic, color="yellow")
        s.text(cx - 175, y + 62, 350, 20, head, style="eyebrow", color="yellow", size=13, weight=900, align="center", name=f"Ventaja {i + 1}")
        s.text(cx - 175, y + 84, 350, 40, body, style="caption", color="white", size=11, align="center", name=f"Detalle {i + 1}")
    for i in range(4):
        x = 41 if i % 2 == 0 else 414
        y = 484 if i < 2 else 700
        s.photo(x, y, 361, 203, s.t(f"Fotografía {i + 1} · 361 × 203", f"Photo {i + 1} · 361 × 203"))
    footer(s)


@layout("ficha/plan-maestro", "ficha", "ficha",
        ("Plan maestro", "Master plan"),
        ("Plano de conjunto con leyenda de naves.", "Site plan with building legend."), accent_exception=STRIPS)
def plan_maestro(s: SlideBuilder) -> None:
    header_strip(s)
    page_title(s, s.t("Plan maestro", "Master plan"))
    s.photo(36, 160, 744, 560, s.t("Plano de conjunto", "Site plan"), fit="contain", head=s.t("PLANO", "PLAN"), name=s.t("Plano de conjunto", "Site plan"))
    for col in range(2):
        lines = [s.t(f"**Nave {col * 3 + i + 1}** · 00,000 m² · Disponible", f"**Building {col * 3 + i + 1}** · 00,000 SF · Available") for i in range(3)]
        s.icon(56 + col * 372, 748, 24, "nave-industrial", color="yellow")
        s.text(92 + col * 372, 746, 320, 120, "\n".join(lines), style="caption", color="navy-deep", size=13, lh=1.4, space=8, name=f"Leyenda {col + 1}")
    footer(s)


@layout("ficha/ubicacion", "ficha", "ficha",
        ("Ubicación y distancias", "Location and distances"),
        ("Mapa y seis distancias clave con íconos.", "Map and six key distances with icons."), accent_exception=STRIPS)
def ubicacion(s: SlideBuilder) -> None:
    header_strip(s)
    page_title(s, s.t("Ubicación", "Location"))
    s.photo(36, 160, 744, 420, s.t("Mapa de ubicación 744 × 420", "Location map 744 × 420"), head=s.t("MAPA", "MAP"), name=s.t("Mapa", "Map"))
    items = [("frontera", s.t("Garita", "Border crossing")), ("aeropuerto", s.t("Aeropuerto", "Airport")), ("carretera", s.t("Autopista", "Highway")),
             ("puerto", s.t("Puerto", "Seaport")), ("ferrocarril", s.t("Ferrocarril", "Railroad")), ("mano-de-obra", s.t("Zona habitacional", "Residential area"))]
    for i, (ic, lab) in enumerate(items):
        x = 40 + (i % 2) * 380
        y = 612 + (i // 2) * 96
        s.line(x, y, 340, 1, color="gray-200")
        s.icon(x, y + 22, 36, ic, color="yellow")
        s.text(x + 52, y + 20, 280, 20, lab.upper(), style="eyebrow", color="navy-deep", size=12, weight=900, name=f"Destino {i + 1}")
        s.text(x + 52, y + 44, 280, 22, "00 km · 00 min", style="caption", color="gray-700", size=13, name=f"Distancia {i + 1}")
    footer(s)


@layout("ficha/naves-disponibles", "ficha", "ficha",
        ("Naves disponibles en el parque", "Available buildings in the park"),
        ("Tabla de naves sobre navy y fotografía del parque.", "Building table on navy and park photo."), accent_exception=STRIPS)
def naves_disponibles(s: SlideBuilder) -> None:
    header_strip(s)
    page_title(s, s.t("Naves disponibles", "Available buildings"))
    s.text(56, 154, 704, 60, s.t("Inventario del parque a la fecha de esta ficha. Sujeto a disponibilidad.", "Park inventory as of this fact sheet. Subject to availability."),
           style="lead", color="navy-deep", size=15, name="Descripción")
    s.rect(0, 230, W, 420, "navy-deep", name="Panel de inventario", locked=True)
    cols = [(40, s.t("NAVE", "BUILDING")), (200, s.t("SUPERFICIE", "AREA")), (380, s.t("ALTURA LIBRE", "CLEAR HEIGHT")), (530, s.t("ANDENES", "DOCKS")), (640, s.t("DISPONIBLE", "AVAILABLE"))]
    for x, lab in cols:
        s.text(x, 256, 160, 18, lab, style="eyebrow", color="yellow", size=11, weight=900, name=f"Columna {lab}")
    for r in range(6):
        y = 296 + r * 56
        s.line(40, y - 8, 736, 1, color="white", opacity=0.2)
        vals = [s.t(f"Nave {r + 1}", f"Building {r + 1}"), "00,000 m²", "00 m", "00", s.t("Mes 2027", "Month 2027")]
        for (x, _), v in zip(cols, vals):
            s.text(x, y + 6, 150, 22, v, style="caption", color="white", size=13, name="Celda")
    s.photo(36, 668, 744, 236, s.t("Vista del parque 744 × 236", "Park view 744 × 236"))
    footer(s)


@layout("ficha/contacto", "ficha", "ficha",
        ("Contacto", "Contact"),
        ("Página navy de cierre con frase de marca y contactos.", "Navy closing page with brand line and contacts."))
def contacto(s: SlideBuilder) -> None:
    s.bg = "navy-deep"
    s.logo(76, 120, 300, "meor-white")
    s.text(76, 300, 660, 120, "LET'S FIND YOUR\nRIGHT GROUND.", style="display", color="white", size=44, weight=900, lh=1.05, name="Frase de cierre")
    s.rule(76, 440)
    for i in range(2):
        y = 520 + i * 150
        s.icon(76, y, 36, "usuario", color="yellow")
        s.text(128, y, 560, 28, s.t("Nombre del contacto", "Contact name"), style="h2", color="white", size=20, weight=700, name=f"Contacto {i + 1}")
        s.text(128, y + 34, 560, 60, "+52 000 000 0000\nnombre@meor.com.mx", style="caption", color="gray-400", size=15, lh=1.5, name=f"Datos {i + 1}")
    s.text(76, 900, 660, 24, "meor.com.mx", style="eyebrow", color="white", size=13, weight=700, ls=0.12, name="Sitio")
    s.rect(0, 1030, W, 26, "yellow", name="Franja amarilla", locked=True)
