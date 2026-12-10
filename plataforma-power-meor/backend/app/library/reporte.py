"""Reporte mensual a inversionistas · 16:9 (1920 × 1080).

Base: «AXA Seguros – MEOR · Reporte mensual Octubre 2026» (33 láminas). Es un
documento colaborativo: cada lámina pertenece a un área (Regulatorio,
Desarrollo y Property, Estatus financiero, Comercial, Matriz de riesgo) que la
llena y marca su avance. Colores del reporte: navy digital #142D4E, amarillo y
paneles claros #EEF1F5. Tipografía Lato.
"""

from __future__ import annotations

from .areas import AREA_BY_ID, AREAS
from .base import layout
from .dsl import SlideBuilder

REF = "Reporte mensual AXA – MEOR"
NAVY = "navy-digital"
PANEL = "gray-panel"
M = 72
W = 1920


def _area_label(s: SlideBuilder, area: str) -> str:
    a = AREA_BY_ID[area]
    return s.t(a["es"], a["en"])


def pin(s: SlideBuilder) -> None:
    """El pin amarillo del isotipo cierra cada lámina, como en el reporte."""
    s.logo(1838, 994, 32, "isotipo")


def header(s: SlideBuilder, area: str, title: str, subtitle: str | None = None) -> None:
    a = AREA_BY_ID[area]
    s.text(M, 58, 60, 26, a["num"], style="eyebrow", color="yellow-600", size=17, ls=0.22, name="Número de área")
    s.text(M + 58, 58, 900, 26, _area_label(s, area), style="eyebrow", color=NAVY, size=17, ls=0.22, upper=True, name="Área")
    s.text(M, 92, 1600, 62, title, style="h2", color=NAVY, size=44, weight=700, name="Título")
    if subtitle:
        s.text(M, 152, 1600, 34, subtitle, style="caption", color="gray-600", size=22, name="Subtítulo")
    pin(s)


def callout(s: SlideBuilder, x: float, y: float, w: float, h: float, title: str, body: str, *, size: float = 19) -> None:
    s.rect(x, y, w, h, PANEL, name="Panel")
    s.rect(x, y, 6, h, "yellow", name="Regla del panel")
    s.text(x + 30, y + 18, w - 50, 32, title, style="h3", color=NAVY, size=22, weight=700, name="Título del panel")
    s.text(x + 30, y + 56, w - 50, h - 70, body, style="body", color="gray-700", size=size, lh=1.45, space=6, name="Texto del panel")


def band(s: SlideBuilder, x: float, y: float, w: float, text: str) -> None:
    s.rect(x, y, w, 40, NAVY, name="Banda")
    s.text(x + 18, y, w - 36, 40, text, style="eyebrow", color="white", size=18, weight=700, valign="middle", name="Título de banda")


# ---------------------------------------------------------------------------
# Estructura
# ---------------------------------------------------------------------------

@layout("reporte/portada", "reporte", "reporte-estructura", ("Portada del reporte", "Report cover"),
        ("Fotografía del parque, nombre del proyecto, cliente y periodo.", "Park photo, project name, client and period."),
        source=f"{REF} · 1", area="generales")
def portada(s: SlideBuilder) -> None:
    s.bg = NAVY
    s.photo(0, 0, W, 1080, s.t("Vista del parque · 1920 × 1080", "Park view · 1920 × 1080"), scrim=0.45)
    s.logo(M, 56, 220, "meor-white")
    s.text(M, 560, 1300, 230, "HUBSPARK\nEL VALLE", style="display", color="white", size=120, weight=700, lh=0.95, ls=0.06, name="Proyecto")
    s.rule(M, 830)
    s.text(M, 856, 1500, 36, s.t("[[yellow:Cliente – MEOR]] · Reporte mensual · Mes 2026", "[[yellow:Client – MEOR]] · Monthly report · Month 2026"),
           style="lead", color="white", size=26, name="Cliente y periodo")


@layout("reporte/generales", "reporte", "reporte-estructura", ("Generales del proyecto", "Project overview"),
        ("Plano o mapa, y tres bloques de cifras: terreno, construcción y rendimiento.", "Map and three figure blocks: land, construction and returns."),
        source=f"{REF} · 2", area="generales", accent_exception="Bloque amarillo de la lámina de generales del reporte aprobado.")
def generales(s: SlideBuilder) -> None:
    s.photo(0, 0, 860, 1080, s.t("Mapa de ubicación del parque · 860 × 1080", "Park location map · 860 × 1080"), head=s.t("MAPA", "MAP"))
    s.rect(860, 0, 1060, 290, "yellow", name="Bloque amarillo", locked=True)
    s.text(940, 70, 900, 26, s.t("00   GENERALES", "00   OVERVIEW"), style="eyebrow", color=NAVY, size=17, ls=0.22, name="Área")
    s.text(940, 110, 900, 80, "HubsPark El Valle", style="h1", color=NAVY, size=56, weight=700, name="Proyecto")
    blocks = [
        (s.t("Terreno y superficie", "Land and area"), [("0.0 MM", s.t("Adquisición de terreno", "Land acquisition")), ("~00,000 m²", "GLA"), ("000,000 m²", s.t("Para construcción del parque", "For park construction"))]),
        (s.t("Construcción", "Construction"), [(s.t("Mes 2023", "Month 2023"), s.t("Inicio de construcción", "Construction start")), (s.t("Mes 2028", "Month 2028"), s.t("Fin de construcción", "Construction end"))]),
        (s.t("Rendimiento e inversión", "Returns and investment"), [("~00%", "TIR"), ("~0.0x", "MOIC"), ("~US$00 mm", s.t("Inversión fondeada por capital y deuda", "Investment funded by equity and debt"))]),
    ]
    for i, (title, kpis) in enumerate(blocks):
        y = 340 + i * 240
        s.text(940, y, 60, 30, f"{i + 1:02d}", style="eyebrow", color="yellow-600", size=20, name="Número")
        s.text(1000, y - 4, 800, 38, title, style="h3", color=NAVY, size=28, weight=700, name="Bloque")
        for k, (val, lab) in enumerate(kpis):
            x = 1000 + k * 280
            s.text(x, y + 56, 270, 46, val, style="stat", color=NAVY, size=36, weight=700, name="Cifra")
            s.text(x, y + 104, 260, 60, lab, style="caption", color="gray-600", size=18, name="Etiqueta")
        if i < 2:
            s.line(940, y + 200, 900, 1, color="gray-200")
    pin(s)


@layout("reporte/contenido", "reporte", "reporte-estructura", ("Contenido del reporte", "Report contents"),
        ("Índice de las cinco áreas en tarjetas navy.", "Index of the five areas on navy cards."), source=f"{REF} · 3", area="generales")
def contenido(s: SlideBuilder) -> None:
    s.text(M, 58, 900, 26, s.t("CONTENIDO", "CONTENTS"), style="eyebrow", color=NAVY, size=17, ls=0.22, name="Eyebrow")
    s.text(M, 92, 1500, 62, s.t("Contenido del reporte", "Report contents"), style="h2", color=NAVY, size=44, weight=700, name="Título")
    s.text(M, 152, 1500, 34, s.t("Reporte mensual · Mes 2026", "Monthly report · Month 2026"), style="caption", color="gray-600", size=22, name="Subtítulo")
    for i, a in enumerate(AREAS[1:]):
        col, row = i % 3, i // 3
        x, y = M + 120 + col * 560, 290 + row * 330
        s.rect(x, y, 520, 290, NAVY, name="Tarjeta")
        s.rect(x, y, 520, 8, "yellow", name="Filete", locked=True)
        s.text(x + 40, y + 50, 300, 90, a["num"][1:].rjust(2, "0"), style="numeral-l", color="yellow", size=76, weight=900, name="Número")
        s.text(x + 40, y + 190, 440, 70, s.t(a["es"], a["en"]), style="h3", color="white", size=30, weight=700, name="Área")
    pin(s)


def _separador(area: str):
    a = AREA_BY_ID[area]

    def build(s: SlideBuilder) -> None:
        s.bg = NAVY
        for r in range(5):
            for c in range(9):
                s.rect(1460 + c * 46, 70 + r * 46, 6, 6, "white", opacity=0.18, shape="ellipse", name="Retícula de puntos", locked=True)
        s.text(M, 150, 900, 330, a["num"][1:].rjust(2, "0"), style="numeral-xl", color="yellow", size=300, weight=900, lh=1, name="Número")
        s.rule(M, 760)
        s.text(M, 790, 1300, 90, s.t(a["es"], a["en"]), style="h1", color="white", size=64, weight=700, name="Área")
        pin(s)

    layout(f"reporte/separador-{area}", "reporte", "reporte-estructura",
           (f"Separador · {a['es']}", f"Divider · {a['en']}"),
           (f"Abre la sección de {a['es']}.", f"Opens the {a['en']} section."), source=f"{REF} · separadores", area=area)(build)


for _a in AREAS[1:]:
    _separador(_a["id"])


@layout("reporte/cierre", "reporte", "reporte-estructura", ("Cierre del reporte", "Report closing"),
        ("Fotografía, «Reporte mensual» y datos del proyecto.", "Photo, «Monthly report» and project data."), source=f"{REF} · 33", area="generales")
def cierre(s: SlideBuilder) -> None:
    s.bg = NAVY
    s.photo(0, 0, W, 1080, s.t("Vista del parque · 1920 × 1080", "Park view · 1920 × 1080"), scrim=0.5)
    s.logo(M, 60, 200, "meor-white")
    s.text(M, 170, 1100, 220, s.t("REPORTE\nMENSUAL", "MONTHLY\nREPORT"), style="display", color="white", size=110, weight=900, lh=0.95, name="Título")
    s.line(M, 900, 1776, 1, color="white", opacity=0.4)
    for i, txt in enumerate(["HubsPark El Valle", s.t("Cliente – MEOR", "Client – MEOR"), s.t("Mes 2026", "Month 2026")]):
        s.text(M + i * 600, 930, 560, 36, txt, style="body", color="white", size=24, align="left" if i == 0 else ("center" if i == 1 else "right"), name="Dato")


# ---------------------------------------------------------------------------
# Contenido por área
# ---------------------------------------------------------------------------

@layout("reporte/paneles", "reporte", "reporte-contenido", ("Paneles con avances", "Progress panels"),
        ("Hasta tres paneles con regla amarilla, viñetas y una tabla de avance.", "Up to three panels with yellow rule, bullets and a progress table."),
        source=f"{REF} · 5", area="regulatorio")
def paneles(s: SlideBuilder) -> None:
    header(s, "regulatorio", s.t("Infraestructura eléctrica e hidrosanitaria", "Power and water infrastructure"))
    callout(s, M, 220, 1776, 110, s.t("Energía provisional (000 kVA)", "Temporary power (000 kVA)"), s.t("• Contrato: concluido y operando.", "• Contract: completed and operating."))
    s.rect(M, 350, 1776, 400, PANEL, name="Panel")
    s.rect(M, 350, 6, 400, "yellow", name="Regla del panel")
    s.text(M + 30, 368, 1700, 32, s.t("Subestación", "Substation"), style="h3", color=NAVY, size=22, weight=700, name="Título del panel")
    s.text(M + 30, 406, 1700, 150, s.t("• Subdivisión: describa el estatus y el siguiente paso.\n• Línea de transmisión: avance de obra y permisos.\n• Camino a subestación: proyecto y convenio de acceso.",
                                       "• Subdivision: describe status and next step.\n• Transmission line: progress and permits.\n• Substation access: project and access agreement."),
           style="body", color="gray-700", size=19, lh=1.45, space=6, name="Texto del panel")
    s.table(M + 30, 570, [286, 286, 286, 286, 286, 286],
            [[s.t("Subestación A", "Substation A"), "", s.t("Subestación B", "Substation B"), "", s.t("Línea", "Line"), ""],
             [s.t("Ingeniería", "Engineering"), s.t("Construcción", "Construction")] * 3,
             ["000%", "00%", "000%", "00%", "000%", "00%"]],
            row_h=50, size=17, color=NAVY, head_fill=NAVY, header_rows=1, name="Avance")
    callout(s, M, 770, 1776, 190, s.t("Hidrosanitaria", "Water and sewer"), s.t("• Describa el avance de la obra de conexión y los pagos pendientes.", "• Describe progress on the connection works and pending payments."))


@layout("reporte/imagen-doble", "reporte", "reporte-contenido", ("Plano y fotografía", "Plan and photo"),
        ("Plano a la izquierda y fotografía aérea grande a la derecha.", "Plan on the left and large aerial photo on the right."),
        source=f"{REF} · 6", area="regulatorio")
def imagen_doble(s: SlideBuilder) -> None:
    header(s, "regulatorio", s.t("Derechos de vía", "Rights of way"), s.t("Infraestructura eléctrica", "Power infrastructure"))
    s.photo(M, 220, 520, 760, s.t("Plano · 520 × 760", "Plan · 520 × 760"), fit="contain", head=s.t("PLANO", "PLAN"))
    s.photo(640, 220, 1208, 760, s.t("Vista aérea con trazo · 1208 × 760", "Aerial view with route · 1208 × 760"))


@layout("reporte/ruta-critica", "reporte", "reporte-datos", ("Ruta crítica", "Critical path"),
        ("Tabla tipo Gantt con procesos, duración y meses.", "Gantt-style table with processes, duration and months."), source=f"{REF} · 8", area="desarrollo")
def ruta_critica(s: SlideBuilder) -> None:
    header(s, "desarrollo", s.t("Ruta crítica", "Critical path"), s.t("Infraestructura eléctrica", "Power infrastructure"))
    meses = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"] if s.lang == "es" else ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    procesos = [s.t(x, y) for x, y in [("Diseño de la línea", "Line design"), ("Permisos", "Permits"), ("Pilotes", "Piles"), ("Postes", "Poles"),
                                        ("Tendido de cable", "Cabling"), ("Subestación", "Substation"), ("Pruebas", "Testing"), ("Puesta en marcha", "Start-up")]]
    rows = [[s.t("Proceso", "Process"), s.t("Duración", "Duration"), *meses]]
    fills = {}
    for i, pr in enumerate(procesos):
        rows.append([pr, s.t("0 meses", "0 months"), *([""] * 12)])
        for m in range(i, min(i + 3, 12)):
            fills[(i + 1, 2 + m)] = "yellow"
    s.table(M, 220, [420, 160] + [99.7] * 12, rows, row_h=78, size=17, color=NAVY, head_fill=NAVY, fills=fills, name="Ruta crítica")


@layout("reporte/texto-foto", "reporte", "reporte-contenido", ("Avances con fotografía", "Progress with photo"),
        ("Viñetas de avance a la izquierda y fotografía grande.", "Progress bullets on the left and a large photo."), source=f"{REF} · 9", area="desarrollo")
def texto_foto(s: SlideBuilder) -> None:
    header(s, "desarrollo", s.t("Avances", "Progress"))
    s.rect(M, 380, 6, 200, "yellow", name="Regla")
    s.text(M + 30, 380, 560, 300, s.t("• Línea de transmisión: describa el avance del mes.\n• Indique hitos alcanzados y los siguientes.",
                                      "• Transmission line: describe this month's progress.\n• State milestones reached and next ones."),
           style="body", color="gray-700", size=21, lh=1.5, space=10, name="Avances")
    s.photo(720, 220, 1128, 760, s.t("Fotografía de obra · 1128 × 760", "Site photo · 1128 × 760"))


@layout("reporte/galeria", "reporte", "reporte-contenido", ("Reporte fotográfico", "Photo report"),
        ("Cuatro fotografías con pies amarillos.", "Four photos with yellow captions."), source=f"{REF} · 10–12", area="desarrollo",
        accent_exception="Pies de foto amarillos del reporte fotográfico aprobado.")
def galeria(s: SlideBuilder) -> None:
    header(s, "desarrollo", s.t("Reporte fotográfico", "Photo report"))
    for i in range(4):
        x = M + (i % 2) * 896
        y = 210 + (i // 2) * 400
        s.photo(x, y, 880, 340, s.t(f"Fotografía {i + 1} · 880 × 340", f"Photo {i + 1} · 880 × 340"))
        s.rect(x, y + 340, 880, 44, "yellow", name="Pie")
        s.text(x + 16, y + 340, 848, 44, s.t("Pie de foto: qué se ve y cuándo.", "Caption: what is shown and when."),
               style="caption", color=NAVY, size=18, weight=700, valign="middle", name="Pie de foto")


@layout("reporte/actualizaciones", "reporte", "reporte-contenido", ("Actualizaciones: completado y seguimiento", "Updates: done and follow-up"),
        ("Dos tarjetas con lista de pendientes cerrados y en seguimiento.", "Two cards listing closed and ongoing items."), source=f"{REF} · 11", area="desarrollo")
def actualizaciones(s: SlideBuilder) -> None:
    header(s, "desarrollo", s.t("Actualizaciones", "Updates"))
    cards = [("calendario", s.t("Completado", "Completed"), [s.t("Seguridad 24/7: elementos y patrulla en sitio.", "24/7 security: guards and patrol on site."),
                                                            s.t("Sistema contra incendios: mantenimiento realizado.", "Fire system: maintenance completed."),
                                                            s.t("Siniestro: reembolso depositado por la aseguradora.", "Claim: reimbursement paid by the insurer.")]),
             ("tiempo", s.t("Seguimiento", "Follow-up"), [s.t("Garantías del sistema contra incendios.", "Fire system warranties."),
                                                          s.t("Reemplazo de luminarias: en proceso.", "Light fixture replacement: in progress."),
                                                          s.t("Mantenimiento preventivo de cubierta.", "Preventive roof maintenance.")])]
    for k, (ic, title, items) in enumerate(cards):
        x = M + k * 896
        s.rect(x, 220, 860, 760, PANEL, name="Tarjeta")
        s.icon(x + 36, 252, 44, ic, color="yellow")
        s.text(x + 96, 254, 700, 40, title, style="h3", color=NAVY, size=28, weight=700, name="Título de tarjeta")
        for j, it in enumerate(items):
            y = 350 + j * 150
            s.icon(x + 40, y, 36, "permisos" if k == 0 else "soporte", color="yellow")
            s.text(x + 100, y - 2, 720, 110, it, style="body", color="gray-700", size=20, lh=1.4, name="Punto")
            s.line(x + 40, y + 118, 780, 1, color="gray-200")


@layout("reporte/seguimiento", "reporte", "reporte-datos", ("Seguimiento con indicadores", "Tracker with indicators"),
        ("Cuatro indicadores y tabla Etapa · Detalle · Estatus · Responsable.", "Four indicators and Stage · Detail · Status · Owner table."),
        source=f"{REF} · 14", area="financiero")
def seguimiento(s: SlideBuilder) -> None:
    header(s, "financiero", s.t("Devolución de IVA", "VAT refund"), s.t("Seguimiento", "Tracking"))
    kpis = [(s.t("Periodo preoperativo", "Pre-operating period"), "Feb 23 – Jul 24"), (s.t("Saldo a solicitar", "Balance to claim"), "$00.0 MDP"),
            (s.t("Presentación de solicitud", "Filing date"), s.t("Día 0 de mes", "Month 0")), (s.t("Periodo operativo", "Operating period"), "$00.0 MDP")]
    for i, (lab, val) in enumerate(kpis):
        x = M + i * 448
        s.rect(x, 212, 420, 92, "white", stroke="yellow", stroke_w=2, name="Indicador")
        s.text(x, 222, 420, 30, lab, style="caption", color="gray-600", size=17, align="center", name="Etiqueta")
        s.text(x, 252, 420, 40, val, style="h3", color=NAVY, size=26, weight=700, align="center", name="Valor")
    estatus = [s.t("✔ Completado", "✔ Completed")] * 4 + [s.t("— En proceso", "— In progress")] + [s.t("• Pendiente", "• Pending")] * 3
    etapas = [s.t(x, y) for x, y in [("Identificación del periodo", "Period identification"), ("Revisión de papel de trabajo", "Workpaper review"),
                                       ("Integración de documentación", "Document integration"), ("Aviso al SAT", "Notice to SAT"),
                                       ("Solicitud de devolución", "Refund request"), ("Resolución / devolución", "Resolution / refund"),
                                       ("Periodo operativo", "Operating period"), ("Siguientes pasos", "Next steps")]]
    rows = [[s.t("Etapa", "Stage"), s.t("Detalle", "Detail"), s.t("Estatus", "Status"), s.t("Responsable", "Owner")]]
    rows += [[e, s.t("Describa el detalle de la etapa.", "Describe the stage detail."), estatus[i], s.t("Responsable", "Owner")] for i, e in enumerate(etapas)]
    s.table(M, 330, [420, 896, 240, 220], rows, row_h=70, size=17, color=NAVY, head_fill=NAVY, fills={(5, 2): "yellow"}, name="Seguimiento")
    s.text(M, 980, 1600, 30, s.t("¹ Notas y aclaraciones del área.", "¹ Notes from the area."), style="caption", color="gray-500", size=16, name="Nota")


@layout("reporte/saldos", "reporte", "reporte-datos", ("Resumen de saldos", "Balance summary"),
        ("Dos periodos con cifra principal, datos de apoyo y barra de total.", "Two periods with key figure, supporting data and total bar."),
        source=f"{REF} · 16", area="financiero", accent_exception="Barra amarilla de total del resumen de saldos aprobado.")
def saldos(s: SlideBuilder) -> None:
    header(s, "financiero", s.t("Devolución de IVA", "VAT refund"), s.t("Resumen de saldos", "Balance summary"))
    for k, per in enumerate([s.t("Periodo preoperativo", "Pre-operating period"), s.t("Periodo operativo", "Operating period")]):
        x = M + k * 896
        s.text(x, 214, 860, 36, per, style="h3", color=NAVY, size=26, weight=700, name="Periodo")
        s.rect(x, 262, 860, 250, NAVY, name="Tarjeta navy")
        s.text(x + 40, 292, 780, 30, s.t("Saldo a favor acumulado", "Accumulated balance"), style="caption", color="white", size=19, name="Etiqueta")
        s.text(x + 40, 330, 780, 110, "$00.0 MDP", style="numeral-l", color="yellow", size=88, weight=900, name="Cifra")
        s.text(x + 40, 450, 780, 30, s.t("Al cierre de mes 2026", "As of month-end 2026"), style="caption", color="gray-400", size=18, name="Fecha")
        for j, (lab, val) in enumerate([(s.t("Periodo", "Period"), "Mes 2023 – Mes 2024"), (s.t("Mes con mayor IVA", "Highest VAT month"), "$0.0 MDP")]):
            xx = x + j * 440
            s.rect(xx, 540, 420, 180, "white", stroke="yellow", stroke_w=2, name="Dato")
            s.text(xx + 28, 566, 370, 28, lab, style="caption", color="gray-600", size=18, name="Etiqueta")
            s.text(xx + 28, 604, 370, 44, val, style="h3", color=NAVY, size=28, weight=700, name="Valor")
    s.rect(M, 760, 1776, 110, "yellow", name="Barra de total", locked=True)
    s.text(M + 40, 760, 1700, 110, s.t("Saldo total a favor   [[navy-digital:$00.0 MDP]]   Mes 2023 – Mes 2026",
                                       "Total balance   [[navy-digital:$00.0 MDP]]   Month 2023 – Month 2026"),
           style="h3", color=NAVY, size=30, weight=700, valign="middle", name="Total")


@layout("reporte/estado-financiero", "reporte", "reporte-datos", ("Estado financiero", "Financial statement"),
        ("Tabla con periodo actual, anterior y variaciones; totales resaltados.", "Table with current, prior period and variances; highlighted totals."),
        source=f"{REF} · 20–21", area="financiero")
def estado_financiero(s: SlideBuilder) -> None:
    header(s, "financiero", s.t("Estado de situación financiera", "Balance sheet"), s.t("Al día de mes de 2026", "As of month 0, 2026"))
    conceptos = [s.t(x, y) for x, y in [("Efectivo", "Cash"), ("Cuentas por cobrar", "Receivables"), ("IVA por recuperar", "VAT receivable"),
                                         ("Activo circulante", "Current assets"), ("Propiedades de inversión", "Investment properties"),
                                         ("Activo total", "Total assets"), ("Pasivo", "Liabilities"), ("Capital contable", "Equity"),
                                         ("Pasivo y capital", "Liabilities and equity")]]
    totales = {4, 6, 9}
    rows = [[s.t("Concepto", "Item"), s.t("Periodo actual", "Current period"), s.t("Periodo anterior", "Prior period"),
             s.t("Variación $", "Change $"), s.t("Variación %", "Change %")]]
    rows += [[c, "0,000", "0,000", "000", "0.0%"] for c in conceptos]
    fills = {(r, c): NAVY for r in totales for c in range(5)}
    tcol = {(r, c): "white" for r in totales for c in range(5)}
    s.table(M, 220, [640, 284, 284, 284, 284], rows, row_h=72, size=19, color=NAVY, head_fill=NAVY, fills=fills, text_colors=tcol, name="Estado financiero")
    s.text(M, 960, 1600, 30, s.t("Cifras en miles de pesos. Fuente: estados financieros del fideicomiso.", "Figures in thousands of pesos. Source: trust financial statements."),
           style="caption", color="gray-500", size=16, name="Fuente")


@layout("reporte/captura", "reporte", "reporte-datos", ("Captura de documento", "Document capture"),
        ("Imagen grande de un estado o programa (Excel, Project) con título.", "Large image of a statement or schedule (Excel, Project) with title."),
        source=f"{REF} · 18–19", area="financiero")
def captura(s: SlideBuilder) -> None:
    header(s, "financiero", s.t("Avance de proyecto", "Project progress"), s.t("Al día de mes de 2026", "As of month 0, 2026"))
    s.photo(M, 210, 1776, 790, s.t("Captura del documento · 1776 × 790", "Document capture · 1776 × 790"), fit="contain", head=s.t("CAPTURA", "CAPTURE"))


@layout("reporte/estatus-comercial", "reporte", "reporte-datos", ("Estatus comercial", "Leasing status"),
        ("Resumen con viñetas y tabla de prospectos y siguientes pasos.", "Bullet summary and table of prospects and next steps."),
        source=f"{REF} · 23", area="comercial")
def estatus_comercial(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Estatus comercial", "Leasing status"))
    callout(s, M, 210, 1776, 150, s.t("Seguimiento (al día de mes)", "Follow-up (as of month 0)"),
            s.t("• 0 RFPs activos: propuestas enviadas esperando siguientes pasos.\n• Refuerzo de estrategia con shelters, prospectos y foros.",
                "• 0 active RFPs: proposals sent awaiting next steps.\n• Strategy reinforced with shelters, prospects and forums."), size=18)
    rows = [[s.t("Empresa", "Company"), "GLA (m²)", s.t("Recepción", "Received"), s.t("Actualización", "Updated"), s.t("Descripción", "Description"), s.t("Siguientes pasos", "Next steps")]]
    rows += [[s.t(f"Confidencial {i + 1}", f"Confidential {i + 1}"), "00,000", "00/00/26", "00/00/26",
              s.t("Describa la necesidad del prospecto.", "Describe the prospect's need."), s.t("Acción y fecha.", "Action and date.")] for i in range(7)]
    s.table(M, 390, [250, 160, 170, 190, 556, 450], rows, row_h=72, size=16, color=NAVY, head_fill=NAVY, name="Prospectos")


@layout("reporte/estrategia", "reporte", "reporte-contenido", ("Estrategia de comercialización", "Leasing strategy"),
        ("Presencia en el ecosistema con logotipos, promoción directa y ventajas.", "Ecosystem presence with logos, direct promotion and advantages."),
        source=f"{REF} · 24", area="comercial")
def estrategia(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Estrategia de comercialización", "Leasing strategy"))
    band(s, M, 210, 1776, s.t("Presencia en el ecosistema industrial", "Presence in the industrial ecosystem"))
    for i in range(4):
        x = M + i * 448
        s.logo_slot(x + 20, 270, 400, 130)
        s.text(x, 408, 440, 30, s.t("Cámara, foro o evento", "Chamber, forum or event"), style="caption", color="gray-700", size=17, align="center", name="Pie")
    band(s, M, 470, 860, s.t("Promoción directa", "Direct promotion"))
    for j, (ic, t1) in enumerate([("usuario", s.t("Brokers uno a uno", "One-on-one brokers")), ("telefono", s.t("Llamadas a prospectos", "Prospect calls")),
                                  ("correo", s.t("Envíos y difusión digital", "Mailings and digital")), ("comunidad", s.t("LinkedIn y redes", "LinkedIn and social"))]):
        y = 540 + j * 100
        s.icon(M + 20, y, 40, ic, color="yellow")
        s.text(M + 80, y, 760, 40, t1, style="h3", color=NAVY, size=21, weight=700, name="Canal")
        s.text(M + 80, y + 38, 760, 30, s.t("Detalle de la acción.", "Action detail."), style="caption", color="gray-600", size=17, name="Detalle")
    band(s, 988, 470, 860, s.t("Ventajas competitivas de la nave", "Building competitive advantages"))
    for j, (ic, t1) in enumerate([("energia", s.t("Alta capacidad eléctrica", "High power capacity")), ("seguridad", s.t("Seguridad 24/7", "24/7 security")),
                                  ("camion", s.t("Transporte público", "Public transportation")), ("oficinas", s.t("Desarrollador institucional", "Institutional developer")),
                                  ("nave-industrial", s.t("Nave Clase A", "Class A building")), ("superficie", s.t("Expansión a nave 2", "Expansion to building 2"))]):
        x = 1008 + (j % 2) * 420
        y = 540 + (j // 2) * 120
        s.icon(x, y, 40, ic, color="yellow")
        s.text(x + 56, y + 4, 350, 60, t1, style="body", color=NAVY, size=19, name="Ventaja")


@layout("reporte/proceso-comercial", "reporte", "reporte-contenido", ("Proceso de comercialización", "Leasing process"),
        ("Seis pasos numerados, rango de negociación y competidores.", "Six numbered steps, negotiation range and competitors."),
        source=f"{REF} · 25", area="comercial")
def proceso_comercial(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Proceso de comercialización y mercado", "Leasing process and market"))
    band(s, M, 210, 1776, s.t("Comercialización end to end", "End-to-end leasing"))
    pasos = [s.t(x, y) for x, y in [("Promoción", "Promotion"), ("Calificación", "Qualification"), ("Visita y RFP", "Tour and RFP"),
                                     ("Propuesta / LOI", "Proposal / LOI"), ("Contrato", "Lease"), ("Entrega", "Delivery")]]
    for i, p in enumerate(pasos):
        x = M + i * 296
        s.rect(x + 10, 280, 48, 48, "yellow", shape="ellipse", name="Paso")
        s.text(x + 10, 280, 48, 48, str(i + 1), style="eyebrow", color=NAVY, size=20, weight=900, align="center", valign="middle", name="Número")
        s.text(x + 10, 342, 270, 32, p, style="h3", color=NAVY, size=20, weight=700, name="Paso")
        s.text(x + 10, 374, 270, 70, s.t("Qué se hace en esta etapa.", "What happens in this stage."), style="caption", color="gray-600", size=16, name="Detalle")
    band(s, M, 480, 700, s.t("Precio de salida y rango de negociación", "Asking price and negotiation range"))
    for k in range(2):
        s.rect(M + k * 360, 540, 340, 150, NAVY, name="Precio")
        s.text(M + k * 360 + 30, 570, 300, 60, "USD 0.00", style="stat", color="white", size=40, weight=900, name="Precio")
        s.text(M + k * 360 + 30, 630, 300, 30, s.t("/m²/mes", "/m²/month"), style="caption", color="gray-400", size=17, name="Unidad")
    callout(s, M, 720, 700, 240, s.t("Condiciones", "Terms"), s.t("• Esquema NNN + CAM.\n• Mejoras al inmueble según el inquilino.\n• Negociación por superficie.",
                                                                 "• NNN + CAM structure.\n• Tenant improvements as needed.\n• Negotiation by size."), size=18)
    band(s, 820, 480, 1028, s.t("Principales competidores", "Main competitors"))
    rows = [[s.t("Desarrollador", "Developer"), "m²", "kVA", "kVA/10 m²"]] + [[s.t(f"Competidor {i + 1}", f"Competitor {i + 1}"), "00,000", "0,000", "0.00"] for i in range(6)]
    s.table(820, 530, [400, 210, 210, 208], rows, row_h=60, size=17, color=NAVY, fills={(1, c): "yellow" for c in range(4)}, name="Competidores")


@layout("reporte/canales", "reporte", "reporte-contenido", ("Canales de comercialización", "Leasing channels"),
        ("Retícula de logotipos de brokers y shelters.", "Grid of broker and shelter logos."), source=f"{REF} · 26", area="comercial")
def canales(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Canales de comercialización del proyecto", "Project leasing channels"))
    band(s, M, 210, 1776, s.t("Brokers y shelters que comercializan el proyecto", "Brokers and shelters leasing the project"))
    s.text(M, 280, 600, 28, "BROKERS", style="eyebrow", color=NAVY, size=17, ls=0.18, name="Grupo")
    s.text(1520, 280, 300, 28, "SHELTERS", style="eyebrow", color=NAVY, size=17, ls=0.18, name="Grupo")
    for i in range(10):
        x = M + (i % 5) * 284
        y = 330 + (i // 5) * 300
        s.logo_slot(x, y, 250, 200)
        s.text(x, y + 210, 250, 30, s.t("Nombre del broker", "Broker name"), style="caption", color="gray-700", size=16, align="center", name="Nombre")
    for j in range(2):
        y = 330 + j * 300
        s.logo_slot(1520, y, 250, 200)
        s.text(1520, y + 210, 250, 30, s.t("Nombre del shelter", "Shelter name"), style="caption", color="gray-700", size=16, align="center", name="Nombre")


@layout("reporte/competidores", "reporte", "reporte-datos", ("Competidores en el submercado", "Submarket competitors"),
        ("Tabla de competidores con resaltado y mapa de ubicación.", "Competitor table with highlight and location map."), source=f"{REF} · 27", area="comercial")
def competidores(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Competidores en el submercado", "Submarket competitors"), s.t("Disponibilidad energética", "Power availability"))
    callout(s, M, 200, 1776, 90, s.t("Conclusión", "Takeaway"), s.t("El parque mantiene ventaja competitiva por tamaño de nave y disponibilidad energética.",
                                                                     "The park keeps a competitive edge in building size and power availability."), size=17)
    rows = [["#", s.t("Desarrollador", "Developer"), "m²", "kVA", "kVA/10 m²"]] + [[str(i + 1), s.t(f"Competidor {i + 1}", f"Competitor {i + 1}"), "00,000", "0,000", "0.00"] for i in range(10)]
    s.table(M, 320, [70, 400, 180, 180, 170], rows, row_h=58, size=16, color=NAVY, head_fill=NAVY, fills={(1, c): "yellow" for c in range(5)}, name="Competidores")
    s.photo(1100, 320, 748, 638, s.t("Mapa de competidores · 748 × 638", "Competitor map · 748 × 638"), head=s.t("MAPA", "MAP"))


@layout("reporte/transacciones", "reporte", "reporte-datos", ("Transacciones del mercado", "Market transactions"),
        ("Tabla densa de transacciones de arrendamiento comparables.", "Dense table of comparable lease transactions."), source=f"{REF} · 28–30", area="comercial")
def transacciones(s: SlideBuilder) -> None:
    header(s, "comercial", s.t("Transacciones de arrendamiento cerradas", "Closed lease transactions"), s.t("Ciudad, trimestre 2026", "City, quarter 2026"))
    head = ["#", s.t("Inquilino", "Tenant"), s.t("Desarrollador", "Developer"), s.t("Parque", "Park"), s.t("Zona", "Zone"), "Broker",
            s.t("Industria", "Industry"), s.t("Clase", "Class"), s.t("Superficie (ft²)", "Area (ft²)"), s.t("Renta USD/ft²", "Rent USD/ft²")]
    rows = [head] + [[str(i + 1), s.t("Inquilino", "Tenant"), s.t("Desarrollador", "Developer"), s.t("Parque", "Park"), s.t("Zona", "Zone"), "Broker",
                      s.t("Industria", "Industry"), "A", "000,000", "0.00"] for i in range(11)]
    s.table(M, 210, [60, 230, 230, 230, 150, 180, 220, 110, 190, 176], rows, row_h=60, size=15, color=NAVY, head_fill=NAVY, name="Transacciones")
    s.text(M, 950, 1600, 30, s.t("Fuente: indique la fuente del mercado (p. ej., CBRE, trimestre).", "Source: state the market source (e.g., CBRE, quarter)."),
           style="caption", color="gray-500", size=16, name="Fuente")


@layout("reporte/matriz-riesgo", "reporte", "reporte-datos", ("Matriz de riesgo", "Risk matrix"),
        ("Riesgos por área con impacto bajo, medio o alto y mitigación.", "Risks by area with low, medium or high impact and mitigation."),
        source=f"{REF} · 32", area="riesgo")
def matriz_riesgo(s: SlideBuilder) -> None:
    header(s, "riesgo", s.t("Riesgos por área y mitigación", "Risks by area and mitigation"))
    rows = [["#", s.t("Área", "Area"), s.t("Actividad", "Activity"), s.t("Riesgo", "Risk"), s.t("Impacto", "Impact"), s.t("Mitigación", "Mitigation")]]
    niveles = [s.t("MEDIO", "MEDIUM"), s.t("BAJO", "LOW"), s.t("ALTO", "HIGH"), s.t("MEDIO", "MEDIUM"), s.t("BAJO", "LOW"), s.t("ALTO", "HIGH"), s.t("MEDIO", "MEDIUM")]
    areas = ["Asset M.", s.t("Desarrollo", "Development"), s.t("Regulatorio", "Regulatory"), s.t("Comercial", "Leasing"), "Asset M.", s.t("Desarrollo", "Development"), s.t("Comercial", "Leasing")]
    fills, tcol = {}, {}
    for i, n in enumerate(niveles):
        rows.append([str(i + 1), areas[i], s.t("Actividad", "Activity"), s.t("Describa el riesgo.", "Describe the risk."), n, s.t("Describa la mitigación.", "Describe the mitigation.")])
        if n in ("MEDIO", "MEDIUM"):
            fills[(i + 1, 4)] = "yellow"
        elif n in ("ALTO", "HIGH"):
            fills[(i + 1, 4)] = NAVY
            tcol[(i + 1, 4)] = "white"
    s.table(M, 210, [60, 200, 260, 460, 160, 636], rows, row_h=86, size=16, color=NAVY, head_fill=NAVY, fills=fills, text_colors=tcol, name="Matriz de riesgo")
    for k, (lab, color, tc) in enumerate([(s.t("BAJO", "LOW"), "white", NAVY), (s.t("MEDIO", "MEDIUM"), "yellow", NAVY), (s.t("ALTO", "HIGH"), NAVY, "white")]):
        x = M + 120 + k * 170
        s.text(M, 940, 110, 40, s.t("Riesgo", "Risk"), style="eyebrow", color=NAVY, size=16, weight=700, valign="middle", name="Leyenda")
        s.rect(x, 940, 150, 40, color, stroke="gray-300", name="Nivel")
        s.text(x, 940, 150, 40, lab, style="eyebrow", color=tc, size=15, weight=700, align="center", valign="middle", name="Nivel")


# ---------------------------------------------------------------------------
# Plantillas (esqueletos)
# ---------------------------------------------------------------------------

TEMPLATES = [
    {"id": "reporte-mensual", "family": "reporte",
     "name": ("Reporte mensual a inversionistas", "Monthly investor report"),
     "description": ("Las cinco áreas con sus láminas, listo para que cada área llene las suyas.", "All five areas with their slides, ready for each area to fill in."),
     "layouts": ("reporte/portada", "reporte/generales", "reporte/contenido",
                 "reporte/separador-regulatorio", "reporte/paneles", "reporte/imagen-doble",
                 "reporte/separador-desarrollo", "reporte/ruta-critica", "reporte/texto-foto", "reporte/galeria", "reporte/actualizaciones",
                 "reporte/separador-financiero", "reporte/seguimiento", "reporte/saldos", "reporte/estado-financiero", "reporte/captura",
                 "reporte/separador-comercial", "reporte/estatus-comercial", "reporte/estrategia", "reporte/proceso-comercial",
                 "reporte/canales", "reporte/competidores", "reporte/transacciones",
                 "reporte/separador-riesgo", "reporte/matriz-riesgo", "reporte/cierre")},
    {"id": "reporte-breve", "family": "reporte",
     "name": ("Reporte breve por área", "Short report by area"),
     "description": ("Portada, índice y una lámina por área para meses con pocos cambios.", "Cover, index and one slide per area for quiet months."),
     "layouts": ("reporte/portada", "reporte/contenido", ("reporte/paneles", "regulatorio"), ("reporte/actualizaciones", "desarrollo"),
                 ("reporte/saldos", "financiero"), ("reporte/estatus-comercial", "comercial"), "reporte/matriz-riesgo", "reporte/cierre")},
    {"id": "reporte-comercial", "family": "reporte",
     "name": ("Estatus comercial", "Leasing status"),
     "description": ("Solo el área Comercial: estatus, estrategia, proceso, canales y mercado.", "Leasing area only: status, strategy, process, channels and market."),
     "layouts": ("reporte/portada", "reporte/estatus-comercial", "reporte/estrategia", "reporte/proceso-comercial",
                 "reporte/canales", "reporte/competidores", "reporte/transacciones", "reporte/cierre")},
    {"id": "reporte-portada", "family": "reporte",
     "name": ("Solo portada e índice", "Cover and index only"),
     "description": ("Para construir el reporte lámina por lámina.", "To build the report slide by slide."),
     "layouts": ("reporte/portada", "reporte/contenido")},
]
