"""One Pager: hoja carta vertical (816 × 1056) para inversionistas y prospectos.

Base: «MEOR Industrial Growth — Teaser Afores (dic-2026)» (2 páginas). Medidas
tomadas del PDF (612 × 792 pt → 816 × 1056 px a 96 dpi). Tipografía del Design
System: Halyard Display para titulares y cifras, Lato para el texto.

Un solo esqueleto de bandas —portada con fotografía, cifras clave, banda navy de
datos, tarjetas y cierre— que se combina en varias versiones. Reglas aplicadas:
- El amarillo se usa en cifras, palabras clave y reglas cortas; ninguna banda se
  rellena de amarillo. El «Siguiente paso» del original era una banda amarilla
  (≈ 9 % de la página); aquí va en navy con regla amarilla para respetar el 5 %.
- Íconos de contorno amarillo; logotipo blanco sobre fotografía y navy, sin recolorear.
- Las cifras y los nombres son texto de ejemplo: el revisor del Asistente los marca
  hasta que se reemplacen.
"""

from __future__ import annotations

from .base import layout
from .dsl import SlideBuilder

REF = "Teaser MEOR Industrial Growth (dic-2026)"
W = 816
M = 44  # margen lateral
CW = W - 2 * M  # ancho útil: 728


# --- Piezas del esqueleto ---------------------------------------------------------


def hero(s: SlideBuilder, h: float, hint: str, *, scrim: float = 0.55) -> None:
    """Fotografía de portada con velo navy y logotipo blanco con la frase de marca."""
    s.photo(0, 0, W, h, hint, scrim=scrim, name=s.t("Fotografía de portada", "Cover photograph"))
    s.logo(646, 34, 128, "meor-white")
    s.text(646, 64, 128, 16, "The right ground", style="caption", color="white", size=11, align="right", name="Frase de marca", locked=True)


def kpis(s: SlideBuilder, y: float, items: list[tuple[str, str]], *, dark: bool = False, accent: set[int] | None = None,
         x: float = M, w: float = CW, size: float = 28, align: str = "center") -> None:
    """Fila de cifras con etiqueta y divisores verticales."""
    n = len(items)
    cw = w / n
    for i, (value, label) in enumerate(items):
        cx = x + i * cw
        if i:
            s.line(cx, y + 2, 1, 58, color="white" if dark else "gray-300", opacity=0.3 if dark else 1, name="Divisor")
        pad = 0 if align == "center" else (0 if i == 0 else 18)
        color = "yellow" if accent and i in accent else ("white" if dark else "navy")
        s.text(cx + pad, y, cw - pad, 36, value, style="numeral-l", color=color, size=size, weight=700, align=align, name=f"Cifra {i + 1}")
        s.text(cx + pad, y + size + 12, cw - pad - 6, 30, label, style="caption", color="gray-400" if dark else "gray-600",
               size=10, lh=1.3, align=align, name=f"Etiqueta {i + 1}")


def reasons(s: SlideBuilder, y: float, *, numeral: float = 96, dark: bool = True) -> None:
    """Tres razones numeradas, como en la portada del teaser."""
    items = [
        (s.t("Ejecución rápida", "Fast execution"),
         s.t("Desarrollo en **0 años** y desinversión en **0 años**.", "Development in **0 years** and exit in **0 years**.")),
        (s.t("Incentivos alineados", "Aligned incentives"),
         s.t("**Única comisión: 0.00% anual**, solo sobre capital invertido. Lo demás es **al éxito**.",
             "**Single fee: 0.00% per year**, only on invested capital. The rest is **performance-based**.")),
        (s.t("Proyectos definidos", "Defined projects"),
         s.t("**0 proyectos identificados** en mercados primarios. No es un blind pool.",
             "**0 identified projects** in primary markets. Not a blind pool.")),
    ]
    cw = CW / 3
    for i, (title, body) in enumerate(items):
        x = M + i * (cw + 4)
        s.text(x, y, 120, numeral, str(i + 1), style="numeral-l", color="yellow", size=numeral, weight=700, lh=1, name=f"Número {i + 1}")
        s.text(x, y + numeral + 4, cw - 20, 26, title, style="h2", color="white" if dark else "navy", size=19 if numeral > 70 else 16,
               weight=700, name=f"Razón {i + 1}")
        s.text(x, y + numeral + 34, cw - 24, 58, body, style="body", color="white" if dark else "navy", size=12, lh=1.4, name=f"Detalle {i + 1}")


def portfolio(s: SlideBuilder, y: float, h: float, *, title: str | None = None, rows: int = 5) -> None:
    """Banda navy: tabla de proyectos por mercado y mapa con los mercados."""
    s.rect(0, y, W, h, "navy", name="Banda de portafolio", locked=True)
    s.text(M, y + 18, 470, 30, title or s.t("El capital ya tiene [[yellow:destino.]]", "The capital already has a [[yellow:destination.]]"),
           style="h2", color="white", size=22, weight=700, name="Título del portafolio")
    data = [[s.t("MERCADO", "MARKET"), s.t("PROYECTO", "PROJECT"), "EQUITY (US$M)"]]
    data += [[s.t("Mercado", "Market") + f" {i + 1}", s.t("Nombre del proyecto", "Project name"), "00.0"] for i in range(rows)]
    data += [["Total", s.t(f"{rows} proyectos en {rows} mercados", f"{rows} projects in {rows} markets"), "000.0"]]
    last = len(data) - 1
    row_h = min(23, (h - 70) / len(data))
    colors = {(0, c): "gray-400" for c in range(3)}
    colors[(last, 2)] = "yellow"
    s.table(M, y + 56, [118, 236, 112], data, row_h=row_h, size=11, color="white", name=s.t("Tabla de proyectos", "Project table"),
            text_colors=colors)
    mx, my, mw, mh = 540, y + 18, 236, h - 36
    s.photo(mx, my, mw, mh, s.t("Mapa de México con los mercados", "Map of Mexico with the markets") + f" {mw:.0f} × {mh:.0f}",
            fit="contain", head=s.t("MAPA", "MAP"), name=s.t("Mapa", "Map"))
    pins = [(0.06, 0.08, "Tijuana"), (0.40, 0.14, "Cd. Juárez"), (0.66, 0.42, "Monterrey"), (0.22, 0.74, "Guadalajara"), (0.56, 0.80, "Toluca")]
    for px, py, label in pins[:rows]:
        cx, cy = mx + px * mw, my + py * mh
        s.rect(cx - 5, cy - 5, 10, 10, "yellow", shape="ellipse", name=s.t("Marcador", "Pin"))
        lw = round(len(label) * 6.4 + 10)
        lx = cx + 9 if cx + 9 + lw <= mx + mw else cx - 9 - lw  # a la izquierda si no cabe
        s.text(lx, cy - 9, lw, 18, label, style="caption", color="white", size=10, weight=700, valign="middle",
               fill="navy-deep", fill_opacity=0.85, padding=3, name=s.t("Mercado en el mapa", "Map market"))


def milestone_cards(s: SlideBuilder, y: float, h: float = 150, *, title: str | None = None) -> None:
    """Titular y tres tarjetas con fotografía, hito y dos cifras."""
    s.text(M, y, CW, 30, title or s.t("Hitos recientes. Los números lo prueban.", "Recent milestones. The numbers prove it."),
           style="h2", color="navy", size=19, weight=700, name="Título de hitos")
    cw = (CW - 20) / 3
    for i in range(3):
        x, top = M + i * (cw + 10), y + 38
        s.photo(x, top, cw, h, s.t("Proyecto", "Project") + f" {cw:.0f} × {h:.0f}", scrim=0.72, name=s.t("Fotografía del hito", "Milestone photo"))
        s.text(x + 12, top + 46, cw - 24, 14, s.t("CLIENTE, CIUDAD", "CLIENT, CITY"), style="eyebrow", color="yellow", size=9.5, weight=700, ls=0.08, name=f"Hito {i + 1}")
        s.text(x + 12, top + 62, cw - 24, 34, s.t("Describa el hito en una línea.", "Describe the milestone in one line."),
               style="body", color="white", size=11.5, lh=1.3, name=f"Descripción {i + 1}")
        for j, (val, lab, col) in enumerate([("0,000 m²", s.t("vendidos", "sold"), "white"), ("US$00M", s.t("valor", "value"), "yellow")]):
            s.text(x + 12 + j * (cw / 2 - 6), top + h - 46, cw / 2 - 14, 22, val, style="numeral-l", color=col, size=16, weight=700, name=f"Cifra del hito {i + 1}.{j + 1}")
            s.text(x + 12 + j * (cw / 2 - 6), top + h - 24, cw / 2 - 14, 18, lab, style="caption", color="gray-400", size=8.5, name=f"Etiqueta del hito {i + 1}.{j + 1}")


def terms(s: SlideBuilder, y: float, *, rows: int = 4, title: str | None = None) -> float:
    """Términos en dos columnas: etiqueta en amarillo oscuro y valor."""
    if title is not False:
        s.text(M, y, CW, 30, title or s.t("Términos principales del vehículo", "Key terms of the vehicle"), style="h2", color="navy", size=19, weight=700, name="Título de términos")
        y += 38
    labels = [
        (s.t("VEHÍCULO", "VEHICLE"), s.t("Tipo de vehículo y estructura", "Vehicle type and structure")),
        (s.t("TAMAÑO Y ESTRATEGIA", "SIZE AND STRATEGY"), s.t("US$000M, industrial Clase A en mercados primarios", "US$000M, Class A industrial in primary markets")),
        (s.t("CRITERIOS POR PROYECTO", "PROJECT CRITERIA"), "YoC ≥ 0%, LTC ≤ 00%"),
        (s.t("PLAZO", "TERM"), s.t("0 + 0 años", "0 + 0 years")),
        (s.t("COMISIÓN", "FEE"), s.t("0.00% anual sobre capital invertido", "0.00% per year on invested capital")),
        (s.t("COINVERSIÓN MEOR", "MEOR CO-INVESTMENT"), s.t("0% en cada proyecto, mismos términos", "0% in each project, same terms")),
        (s.t("CASCADA", "WATERFALL"), s.t("Describa la cascada de distribución", "Describe the distribution waterfall")),
        (s.t("CALENDARIO", "CALENDAR"), s.t("Primer cierre 0T00", "First close 0Q00")),
    ][: rows * 2]
    cw = (CW - 30) / 2
    for i, (lab, val) in enumerate(labels):
        x = M + (i % 2) * (cw + 30)
        ty = y + (i // 2) * 46
        s.text(x, ty, cw, 14, lab, style="eyebrow", color="yellow-600", size=9.5, weight=700, ls=0.08, name=lab.title())
        s.text(x, ty + 16, cw, 18, val, style="body", color="navy", size=11.5, name=s.t("Valor", "Value") + f" {i + 1}")
        s.line(x, ty + 39, cw, 1, color="gray-300", name="Separador")
    return y + rows * 46


def cta(s: SlideBuilder, y: float, h: float = 96) -> None:
    """Cierre «Siguiente paso» en navy con regla amarilla y dos contactos."""
    s.rect(0, y, W, h, "navy-deep", name="Banda de cierre", locked=True)
    s.rule(M, y + 18, 40)
    s.text(M, y + 26, 280, 28, s.t("Siguiente paso", "Next step"), style="h2", color="white", size=21, weight=700, name="Siguiente paso")
    s.text(M, y + 56, 280, 32, s.t("Presentación completa y Data Room bajo NDA.", "Full presentation and Data Room under NDA."),
           style="body", color="white", size=11, lh=1.35, name="Acción")
    for i, x in enumerate((356, 586)):
        s.line(x - 18, y + 18, 1, h - 36, color="white", opacity=0.25, name="Divisor")
        s.text(x, y + 20, 200, 18, s.t("Nombre del contacto", "Contact name"), style="h3", upper=False, color="white", size=12.5, weight=700, name=f"Contacto {i + 1}")
        s.text(x, y + 38, 200, 16, s.t("Puesto", "Title"), style="caption", color="gray-400", size=10.5, name=f"Puesto {i + 1}")
        s.text(x, y + 56, 200, 16, "nombre@meor.com.mx", style="caption", color="yellow", size=10.5, weight=700, name=f"Correo {i + 1}")


def legal(s: SlideBuilder, y: float, text: str | None = None) -> None:
    s.text(M, y, CW, 1056 - y - 10, text or s.t(
        "Documento confidencial e informativo para inversionistas institucionales; no es oferta de venta ni solicitud de oferta de valores. "
        "Rendimientos objetivo en USD; las cifras son proyecciones que pueden no cumplirse y los rendimientos pasados no garantizan los futuros.",
        "Confidential and informational document for institutional investors; not an offer to sell or a solicitation of an offer to buy securities. "
        "Target returns in USD; figures are projections that may not be achieved and past returns do not guarantee future results."),
        style="caption", color="gray-600", size=7.5, lh=1.35, name="Nota legal")


def fund_intro(s: SlideBuilder, y: float) -> None:
    s.text(M + 20, y, CW - 40, 44, s.t(
        "**Nombre del fondo**: describa en una oración el monto, la estrategia y lo que ya está definido.",
        "**Fund name**: describe in one sentence the size, the strategy and what is already defined."),
        style="lead", color="navy", size=14, lh=1.45, align="center", name="Entrada")


FUND_KPIS = [
    ("US$000M", ("tamaño objetivo", "target size")),
    ("00%", ("TIR bruta objetivo en USD", "target gross IRR in USD")),
    ("0.0x", ("MOIC bruto objetivo", "target gross MOIC")),
    ("0 + 0", ("años de inversión y salida", "years of investment and exit")),
]


def _kp(s: SlideBuilder, items) -> list[tuple[str, str]]:
    return [(v, s.t(*lab)) for v, lab in items]


# --- Páginas ---------------------------------------------------------------------------


@layout("onepager/propuesta", "onepager", "onepager",
        ("Propuesta de inversión", "Investment proposal"),
        ("Página 1 del teaser: portada con tres razones, cifras objetivo, portafolio con mapa e hitos.",
         "Teaser page 1: cover with three reasons, target figures, portfolio with map and milestones."),
        source=f"{REF} · 1")
def propuesta(s: SlideBuilder) -> None:
    hero(s, 410, s.t("Imagen de portada 816 × 410", "Cover image 816 × 410"))
    s.text(M, 36, 520, 16, s.t("Fondo de desarrollo industrial en dólares", "US dollar industrial development fund"),
           style="eyebrow", upper=False, color="yellow", size=11, weight=700, name="Antetítulo")
    s.text(M, 58, 520, 116, s.t("Nuestra solución\npara [[yellow:inversionistas]]", "Our solution\nfor [[yellow:investors]]"),
           style="display", upper=False, color="white", size=46, weight=700, lh=1.04, name="Título")
    reasons(s, 196)
    fund_intro(s, 428)
    kpis(s, 484, _kp(s, FUND_KPIS))
    portfolio(s, 566, 228, title=s.t("El capital ya tiene [[yellow:destino.]]¹", "The capital already has a [[yellow:destination.]]¹"))
    milestone_cards(s, 808, 148)
    legal(s, 1004, s.t("Rendimientos objetivo en USD. (1) Portafolio propuesto, sujeto a la aprobación del fondo y al cierre de cada proyecto; cifras preliminares.",
                       "Target returns in USD. (1) Proposed portfolio, subject to fund approval and the closing of each project; preliminary figures."))


@layout("onepager/plataforma", "onepager", "onepager",
        ("Plataforma y términos", "Platform and terms"),
        ("Página 2 del teaser: trayectoria, fondo consolidado, parques, equipo, términos y siguiente paso.",
         "Teaser page 2: track record, consolidated fund, parks, team, terms and next step."),
        source=f"{REF} · 2")
def plataforma(s: SlideBuilder) -> None:
    hero(s, 234, s.t("Parque de noche 816 × 234", "Park at night 816 × 234"))
    s.text(M, 34, 580, 114, s.t("[[yellow:~000]] proyectos.\n[[yellow:+000]] inversionistas.", "[[yellow:~000]] projects.\n[[yellow:+000]] investors."),
           style="display", upper=False, color="white", size=44, weight=700, lh=1.04, name="Título")
    s.text(M, 158, 500, 30, s.t("Una sola plataforma.", "One single platform."), style="h2", color="white", size=21, weight=700, name="Subtítulo")
    kpis(s, 252, [("+00", s.t("institucionales con quienes ha transaccionado", "institutions it has transacted with")),
                  ("17+", s.t("años desarrollando", "years developing")),
                  ("+00", s.t("años con capital de terceros", "years with third-party capital")),
                  ("40+", s.t("colaboradores", "employees"))], size=26, align="left")
    s.rect(0, 338, W, 250, "navy", name="Banda de trayectoria", locked=True)
    s.text(M, 356, 400, 16, s.t("Fondo consolidado MEOR*", "MEOR consolidated fund*"), style="eyebrow", upper=False, color="yellow", size=11, weight=700, name="Antetítulo de trayectoria")
    kpis(s, 378, [("MXN 0,000M", s.t("invertidos", "invested")), ("00%", s.t("TIR bruta en USD", "gross IRR in USD")), ("0.0x", s.t("MOIC bruto", "gross MOIC"))],
         dark=True, accent={1, 2}, size=30, align="left", w=690)
    s.line(M, 460, CW, 1, color="white", opacity=0.2, name="Separador")
    for i in range(8):
        x, y = M + (i % 4) * 186, 476 + (i // 4) * 54
        s.logo_slot(x, y, 168, 42)
    s.text(M, 604, CW, 28, s.t("Equipo directivo", "Leadership team"), style="h2", color="navy", size=19, weight=700, name="Título del equipo")
    for i in range(4):
        x = M + i * 182
        if i:
            s.line(x - 12, 640, 1, 34, color="gray-300", name="Divisor")
        s.text(x, 638, 170, 18, s.t("Nombre del funcionario", "Executive name"), style="h3", upper=False, color="navy", size=12.5, weight=700, name=f"Funcionario {i + 1}")
        s.text(x, 657, 170, 16, s.t("Puesto", "Title"), style="caption", color="gray-600", size=10.5, name=f"Puesto {i + 1}")
    terms(s, 694, rows=4, title=s.t("Comisión solo sobre capital invertido y coinversión de MEOR", "Fee only on invested capital and MEOR co-investment"))
    cta(s, 916, 92)
    legal(s, 1014, s.t("* Bruto en USD a la fecha de corte. Documento confidencial e informativo para inversionistas institucionales; no es oferta de valores. "
                       "Las cifras objetivo son proyecciones que pueden no cumplirse. Términos sujetos a la documentación definitiva.",
                       "* Gross in USD as of the cut-off date. Confidential and informational document for institutional investors; not an offer of securities. "
                       "Target figures are projections that may not be achieved. Terms subject to definitive documentation."))


@layout("onepager/resumen", "onepager", "onepager",
        ("Resumen de fondo en una página", "One-page fund summary"),
        ("Versión compacta: portada con razones, cifras objetivo, portafolio, términos y siguiente paso.",
         "Compact version: cover with reasons, target figures, portfolio, terms and next step."),
        source=f"{REF} · 1 y 2")
def resumen(s: SlideBuilder) -> None:
    hero(s, 350, s.t("Imagen de portada 816 × 350", "Cover image 816 × 350"))
    s.text(M, 36, 520, 16, s.t("Fondo de desarrollo industrial en dólares", "US dollar industrial development fund"),
           style="eyebrow", upper=False, color="yellow", size=11, weight=700, name="Antetítulo")
    s.text(M, 58, 560, 60, s.t("Nuestra solución para [[yellow:inversionistas]]", "Our solution for [[yellow:investors]]"),
           style="display", upper=False, color="white", size=34, weight=700, lh=1.05, name="Título")
    reasons(s, 150, numeral=64)
    kpis(s, 368, _kp(s, FUND_KPIS), size=26)
    portfolio(s, 446, 244, title=s.t("El capital ya tiene [[yellow:destino.]]", "The capital already has a [[yellow:destination.]]"), rows=5)
    terms(s, 704, rows=3)
    cta(s, 896, 92)
    legal(s, 1000)


@layout("onepager/proyecto", "onepager", "onepager",
        ("Oportunidad de proyecto", "Project opportunity"),
        ("Un parque o nave para inversionistas: portada, cifras, descripción, especificaciones con mapa, atributos y contacto.",
         "One park or building for investors: cover, figures, description, specs with map, attributes and contact."))
def proyecto(s: SlideBuilder) -> None:
    hero(s, 400, s.t("Vista aérea del proyecto 816 × 400", "Aerial view of the project 816 × 400"))
    s.text(M, 36, 520, 16, s.t("OPORTUNIDAD DE INVERSIÓN · CIUDAD, ESTADO", "INVESTMENT OPPORTUNITY · CITY, STATE"),
           style="eyebrow", color="yellow", size=11, weight=700, ls=0.06, name="Antetítulo")
    s.text(M, 58, 560, 60, s.t("Nombre del [[yellow:proyecto]]", "Project [[yellow:name]]"), style="display", upper=False, color="white", size=42, weight=700, name="Nombre del proyecto")
    s.text(M, 314, 560, 64, s.t("Describa en dos líneas qué es el proyecto, su etapa y por qué es atractivo para un inversionista.",
                                "Describe in two lines what the project is, its stage and why it is attractive to an investor."),
           style="lead", color="white", size=14, lh=1.45, name="Descripción")
    kpis(s, 422, [("00,000 m²", s.t("superficie rentable", "leasable area")), ("US$00M", s.t("inversión total", "total investment")),
                  ("0.0%", s.t("rendimiento sobre costo", "yield on cost")), ("0T00", s.t("entrega estimada", "estimated delivery"))], size=24)
    s.rect(0, 508, W, 250, "navy", name="Banda de especificaciones", locked=True)
    s.text(M, 526, 440, 28, s.t("Especificaciones", "Specifications"), style="h2", color="white", size=21, weight=700, name="Título de especificaciones")
    rows = [[s.t("Superficie de terreno", "Land area"), "00,000 m²"], [s.t("Naves", "Buildings"), s.t("0 naves Clase A", "0 Class A buildings")],
            [s.t("Altura libre", "Clear height"), "00 m"], [s.t("Energía", "Power"), "0,000 kVA"], [s.t("Inquilino objetivo", "Target tenant"), s.t("Grado de inversión", "Investment grade")],
            [s.t("Esquema", "Scheme"), s.t("Especulativo o BTS", "Speculative or BTS")]]
    s.table(M, 566, [190, 266], rows, row_h=28, header_rows=0, size=11.5, color="white", name=s.t("Tabla de especificaciones", "Specifications table"),
            text_colors={(r, 0): "gray-400" for r in range(len(rows))})
    s.photo(540, 526, 236, 214, s.t("Mapa de ubicación 236 × 214", "Location map 236 × 214"), fit="contain", head=s.t("MAPA", "MAP"), name=s.t("Mapa", "Map"))
    s.rect(640, 620, 10, 10, "yellow", shape="ellipse", name=s.t("Marcador", "Pin"))
    attrs = [("ubicacion", s.t("Ubicación", "Location"), s.t("Distancia a frontera, autopista y aeropuerto.", "Distance to border, highway and airport.")),
             ("energia", s.t("Infraestructura", "Infrastructure"), s.t("Energía, agua y permisos disponibles.", "Power, water and permits available.")),
             ("mano-de-obra", s.t("Mercado", "Market"), s.t("Absorción, vacancia y demanda del submercado.", "Absorption, vacancy and submarket demand."))]
    cw = CW / 3
    for i, (ico, title, body) in enumerate(attrs):
        x = M + i * cw
        s.icon(x, 778, 30, ico, color="yellow", name=title)
        s.text(x + 40, 778, cw - 50, 20, title, style="h3", upper=False, color="navy", size=13, weight=700, name=f"Atributo {i + 1}")
        s.text(x + 40, 800, cw - 54, 48, body, style="body", color="navy", size=11, lh=1.35, name=f"Detalle {i + 1}")
    cta(s, 868, 96)
    legal(s, 980)


@layout("onepager/corporativo", "onepager", "onepager",
        ("MEOR en una página", "MEOR on one page"),
        ("Presentación corporativa: trayectoria, cifras, parques HubsPark, lo que hacemos, clientes y contacto.",
         "Corporate overview: track record, figures, HubsPark parks, what we do, clients and contact."),
        source=f"{REF} · 2")
def corporativo(s: SlideBuilder) -> None:
    hero(s, 300, s.t("Parque HubsPark 816 × 300", "HubsPark park 816 × 300"))
    s.text(M, 40, 600, 16, s.t("DESARROLLO INDUSTRIAL CLASE A DESDE 2006", "CLASS A INDUSTRIAL DEVELOPMENT SINCE 2006"),
           style="eyebrow", color="yellow", size=11, weight=700, ls=0.06, name="Antetítulo")
    s.text(M, 62, 600, 114, s.t("[[yellow:~000]] proyectos.\n[[yellow:+000]] inversionistas.", "[[yellow:~000]] projects.\n[[yellow:+000]] investors."),
           style="display", upper=False, color="white", size=44, weight=700, lh=1.04, name="Título")
    s.text(M, 186, 600, 56, s.t("Tijuana, Ciudad Juárez, Monterrey y Estado de México. Desarrollamos, rentamos y operamos parques industriales Clase A.",
                                "Tijuana, Ciudad Juárez, Monterrey and State of Mexico. We develop, lease and operate Class A industrial parks."),
           style="lead", color="white", size=14, lh=1.45, name="Entrada")
    kpis(s, 322, [("17+", s.t("años desarrollando", "years developing")), ("0,000,000 m²", s.t("desarrollados", "developed")),
                  ("+00", s.t("clientes multinacionales", "multinational clients")), ("40+", s.t("colaboradores", "employees"))], size=24, align="left")
    s.rect(0, 408, W, 200, "navy", name="Banda de parques", locked=True)
    s.text(M, 426, 500, 26, s.t("Nuestros parques [[yellow:HubsPark]]", "Our [[yellow:HubsPark]] parks"), style="h2", color="white", size=20, weight=700, name="Título de parques")
    for i in range(8):
        s.logo_slot(M + (i % 4) * 186, 466 + (i // 4) * 62, 168, 46)
    s.text(M, 628, CW, 28, s.t("Lo que hacemos", "What we do"), style="h2", color="navy", size=19, weight=700, name="Título de servicios")
    svc = [("nave-industrial", s.t("Desarrollo", "Development"), s.t("Naves especulativas y a la medida en mercados primarios.", "Speculative and build-to-suit buildings in primary markets.")),
           ("inversion", s.t("Inversión", "Investment"), s.t("Vehículos con capital institucional y coinversión de MEOR.", "Vehicles with institutional capital and MEOR co-investment.")),
           ("llave", "One Hub Solution", s.t("Servicios integrales al cliente durante toda la operación.", "Integrated client services throughout operations."))]
    cw = CW / 3
    for i, (ico, title, body) in enumerate(svc):
        x = M + i * cw
        s.icon(x, 668, 32, ico, color="yellow", name=title)
        s.text(x, 708, cw - 20, 20, title, style="h3", upper=False, color="navy", size=13.5, weight=700, name=f"Servicio {i + 1}")
        s.text(x, 730, cw - 24, 48, body, style="body", color="navy", size=11, lh=1.4, name=f"Detalle {i + 1}")
    s.text(M, 792, CW, 20, s.t("Confían en nosotros", "Trusted by"), style="eyebrow", color="yellow-600", size=10, weight=700, ls=0.08, name="Título de clientes")
    for i in range(5):
        s.logo_slot(M + i * 148, 816, 132, 40)
    cta(s, 880, 96)
    legal(s, 992, s.t("Cifras al cierre del periodo indicado. Documento informativo de MEOR.", "Figures as of the indicated period. MEOR informational document."))


TEMPLATES = [
    {"id": "onepager-teaser-fondo", "family": "onepager",
     "name": ("Teaser de fondo · 2 páginas", "Fund teaser · 2 pages"),
     "description": ("Las 2 páginas del teaser aprobado: propuesta con portafolio e hitos, y plataforma con términos y siguiente paso.",
                     "The 2 pages of the approved teaser: proposal with portfolio and milestones, and platform with terms and next step."),
     "layouts": ("onepager/propuesta", "onepager/plataforma")},
    {"id": "onepager-fondo", "family": "onepager",
     "name": ("Resumen de fondo · 1 página", "Fund summary · 1 page"),
     "description": ("Lo esencial del fondo en una sola hoja: razones, cifras, portafolio, términos y contacto.",
                     "The fund essentials on a single sheet: reasons, figures, portfolio, terms and contact."),
     "layouts": ("onepager/resumen",)},
    {"id": "onepager-propuesta", "family": "onepager",
     "name": ("Propuesta de inversión · 1 página", "Investment proposal · 1 page"),
     "description": ("Solo la página de propuesta: para un primer contacto con un inversionista.",
                     "Only the proposal page: for a first contact with an investor."),
     "layouts": ("onepager/propuesta",)},
    {"id": "onepager-proyecto", "family": "onepager",
     "name": ("Oportunidad de proyecto", "Project opportunity"),
     "description": ("Un parque o nave presentado a inversionistas: cifras, especificaciones, mapa y atributos.",
                     "One park or building presented to investors: figures, specs, map and attributes."),
     "layouts": ("onepager/proyecto",)},
    {"id": "onepager-corporativo", "family": "onepager",
     "name": ("MEOR en una página", "MEOR on one page"),
     "description": ("Presentación corporativa de una hoja: trayectoria, parques, servicios y clientes.",
                     "One-sheet corporate overview: track record, parks, services and clients."),
     "layouts": ("onepager/corporativo",)},
]
