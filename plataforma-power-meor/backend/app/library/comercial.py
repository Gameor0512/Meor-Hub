"""Layouts comerciales 16:9 (1920 × 1080).

Base: «MEOR – The Right Ground · Versión Comercial» (14 láminas). Medidas tomadas
del PPTX: margen 96 px, capítulo en (96, 80), folio en (1796, 1000), regla
amarilla 56 × 3. Los tamaños se expresan en px (1 pt = 1.333 px).
"""

from __future__ import annotations

from .base import layout
from .dsl import SlideBuilder

TRG = "The Right Ground"
M = 96


# ---------------------------------------------------------------------------
# Portadas
# ---------------------------------------------------------------------------

@layout("comercial/portada-foto", "comercial", "portada",
        ("Portada con fotografía", "Photo cover"),
        ("Fotografía a sangre con logotipo y frase de marca.", "Full-bleed photo with logo and brand line."), source=f"{TRG} · 1")
def portada_foto(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(0, 0, 1920, 1080, s.t("Sangrado completo 1920 × 1080", "Full bleed 1920 × 1080"), scrim=0.35)
    s.logo(M, 390, 720, "meor-white")
    s.rule(M, 585, 72, 4)
    s.text(M, 629, 1100, 70, "THE RIGHT GROUND", style="eyebrow", color="white", size=56, ls=0.08, weight=700, name="Frase de marca")


@layout("comercial/portada-navy", "comercial", "portada",
        ("Portada institucional", "Corporate cover"),
        ("Fondo navy con planos diagonales del Brand Book.", "Navy background with Brand Book diagonal planes."))
def portada_navy(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.rect(1180, 0, 790, 1080, "navy-700", shape="parallelogram", name="Plano diagonal", locked=True)
    s.rect(1540, 0, 430, 1080, "navy-600", opacity=0.55, shape="parallelogram", name="Plano diagonal", locked=True)
    s.logo(M, M, 300, "meor-white")
    s.text(M, 560, 900, 28, s.t("PRESENTACIÓN CORPORATIVA", "CORPORATE PRESENTATION"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Eyebrow")
    s.text(M, 600, 1050, 250, s.t("Espacios industriales que impulsan tu operación.", "Industrial spaces that power your operation."),
           style="h1", color="white", size=73, ls=-0.02, name="Título")
    s.rule(M, 880)
    s.text(M, 905, 900, 40, s.t("Ciudad · Mes 2026", "City · Month 2026"), style="caption", color="gray-400", size=24, name="Lugar y fecha")


@layout("comercial/portada-dividida", "comercial", "portada",
        ("Portada dividida", "Split cover"),
        ("Panel navy con título y fotografía a la derecha. Ideal para propuestas.", "Navy panel with title and photo on the right. Ideal for proposals."))
def portada_dividida(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(960, 0, 960, 1080, s.t("Nave o parque · 960 × 1080", "Building or park · 960 × 1080"))
    s.logo(M, M, 260, "meor-white")
    s.text(M, 520, 800, 28, s.t("PROPUESTA COMERCIAL", "COMMERCIAL PROPOSAL"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Eyebrow")
    s.text(M, 560, 790, 260, s.t("Una nave a la medida de su operación.", "A building tailored to your operation."),
           style="h1", color="white", size=73, ls=-0.02, name="Título")
    s.rule(M, 850)
    s.text(M, 875, 760, 40, s.t("Preparado para: Cliente · Fecha", "Prepared for: Client · Date"), style="caption", color="gray-400", size=24, name="Destinatario")


# ---------------------------------------------------------------------------
# Secciones y agenda
# ---------------------------------------------------------------------------

@layout("comercial/seccion", "comercial", "seccion",
        ("Separador de sección", "Section divider"),
        ("Número de capítulo grande y título de sección.", "Large chapter number and section title."))
def seccion(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.text(M, 250, 700, 320, "01", style="numeral-xl", color="yellow-600", size=300, lh=1, ls=-0.04, name="Número de sección")
    s.rule(M, 600)
    s.text(M, 630, 1300, 180, s.t("Nombre de la sección", "Section name"), style="h1", color="white", size=73, name="Título")
    s.text(M, 830, 1000, 80, s.t("Una línea que anticipa el contenido de la sección.", "One line that previews the section."), style="lead", color="gray-400", size=26, name="Entrada")
    s.folio(dark=True)


@layout("comercial/agenda", "comercial", "seccion",
        ("Agenda", "Agenda"),
        ("Panel navy con título y lista numerada de temas.", "Navy panel with title and numbered topics."))
def agenda(s: SlideBuilder) -> None:
    s.bg = "white"
    s.rect(0, 0, 640, 1080, "navy", name="Panel navy", locked=True)
    s.text(M, 80, 500, 28, s.t("CONTENIDO", "CONTENTS"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Eyebrow")
    s.text(M, 420, 480, 120, s.t("Agenda", "Agenda"), style="display", color="white", size=96, name="Título")
    s.rule(M, 560)
    items = [s.t("Quiénes somos", "Who we are"), s.t("Entendimiento del proyecto", "Project understanding"),
             s.t("Opciones de inmueble", "Property options"), s.t("Especificaciones", "Specifications"),
             s.t("Proceso y tiempos", "Process and timeline"), s.t("Siguientes pasos", "Next steps")]
    y0, step = 170, 128
    for i, item in enumerate(items):
        y = y0 + i * step
        s.text(740, y + 30, 72, 40, f"{i + 1:02d}", style="eyebrow", color="yellow-600", size=24, ls=0.1, name=f"Número {i + 1}")
        s.text(830, y + 22, 990, 50, item, style="h3", color="navy", size=36, name=f"Tema {i + 1}")
        s.line(740, y + step - 1, 1084, 1, color="gray-200")
    s.folio(dark=False)


# ---------------------------------------------------------------------------
# Contenido
# ---------------------------------------------------------------------------

@layout("comercial/trayectoria", "comercial", "contenido",
        ("Trayectoria con tres fotografías", "Track record with three photos"),
        ("Mensaje principal a la izquierda y tres desarrollos con ubicación.", "Key message on the left and three projects with location."), source=f"{TRG} · 2")
def trayectoria(s: SlideBuilder) -> None:
    s.chapter(s.t("TRAYECTORIA", "TRACK RECORD"), dark=False)
    s.text(94, 338, 742, 190, s.t("17 años construyendo el suelo correcto.", "17 years building the right ground."), style="h1", color="navy", size=73, ls=-0.02, name="Título")
    s.rule(M, 540)
    s.text(M, 563, 659, 90, s.t("Presencia en Tijuana, Ciudad Juárez, Monterrey, Estado de México y Jalisco.",
                                "Presence in Tijuana, Ciudad Juárez, Monterrey, Estado de México and Jalisco."), style="lead", color="gray-600", size=26, name="Entrada")
    tiles = [
        (864, 0, 480, 1080, (864, 990, 372, 90), "navy", "TIJUANA, B.C.", "HubsPark Technology Campus", s.t("Desarrollo en Tijuana · 480 × 1080", "Tijuana project · 480 × 1080")),
        (1368, 0, 552, 528, (1368, 438, 382, 90), "navy", "CIUDAD JUÁREZ, CHIH.", "HubsPark Independencia", s.t("Desarrollo en Ciudad Juárez · 552 × 528", "Ciudad Juárez project · 552 × 528")),
        (1368, 552, 552, 528, (1368, 870, 541, 90), "yellow", s.t("CUAUTITLÁN, ESTADO DE MÉXICO", "CUAUTITLÁN, STATE OF MEXICO"), "Hubs San Lorenzo", s.t("Desarrollo en Estado de México · 552 × 528", "State of Mexico project · 552 × 528")),
    ]
    for x, y, w, h, (bx, by, bw, bh), box, place, park, hint in tiles:
        s.photo(x, y, w, h, hint)
        s.rect(bx, by, bw, bh, box, name="Pie de foto")
        s.text(bx + 22, by + 16, bw - 30, 28, place, style="eyebrow", color="navy" if box == "yellow" else "yellow", size=24, ls=0.14, name="Ubicación")
        s.text(bx + 22, by + 48, bw - 30, 30, park, style="caption", color="navy" if box == "yellow" else "white", size=20, name="Parque")
    s.folio(dark=True)


@layout("comercial/titulo-texto", "comercial", "contenido",
        ("Título y texto a dos columnas", "Title and text in two columns"),
        ("Mensaje grande a la izquierda y desarrollo a la derecha.", "Large message on the left and supporting text on the right."))
def titulo_texto(s: SlideBuilder) -> None:
    s.chapter(s.t("ENTENDIMIENTO", "UNDERSTANDING"), dark=False)
    s.text(M, 156, 760, 330, s.t("Su operación necesita espacio listo, flexible y bien ubicado.", "Your operation needs space that is ready, flexible and well located."),
           style="h1", color="navy", size=64, ls=-0.02, name="Título")
    s.rule(M, 520)
    s.text(1000, 170, 824, 640,
           s.t("Describa aquí el contexto del cliente: giro, superficie requerida, fecha objetivo de operación y criterios de decisión.\n"
               "Cierre con la idea central que la propuesta resuelve. Una idea por lámina.",
               "Describe the client context here: industry, required area, target start date and decision criteria.\n"
               "Close with the central idea the proposal solves. One idea per slide."),
           style="lead", color="gray-700", size=26, space=24, name="Texto")
    s.folio(dark=False)


@layout("comercial/propuesta-valor", "comercial", "contenido",
        ("Propuesta de valor", "Value proposition"),
        ("Fotografía a la izquierda, bloque amarillo con título y tres atributos.", "Photo on the left, yellow block with title and three attributes."),
        accent_exception="Bloque amarillo de The Right Ground (lámina 4) aprobado.", source=f"{TRG} · 4")
def propuesta_valor(s: SlideBuilder) -> None:
    s.photo(0, 0, 1000, 1080, s.t("Interior de nave o detalle Tilt-Up · 1000 × 1080", "Building interior or Tilt-Up detail · 1000 × 1080"))
    s.rect(1000, 0, 920, 360, "yellow", name="Bloque amarillo", locked=True)
    s.chapter(s.t("PROPUESTA DE VALOR", "VALUE PROPOSITION"), dark=False, x=1096, on_yellow=True)
    s.text(1096, 156, 750, 120, s.t("The Right Ground es más que espacio industrial.", "The Right Ground is more than industrial space."), style="h2", color="navy", size=46, ls=-0.015, name="Título")
    items = [
        (s.t("Velocidad.", "Speed."), s.t("Ubicaciones estratégicas y capacidad de ejecución alineadas con los tiempos de tu operación.", "Strategic locations and execution capacity aligned with your operation's timing.")),
        (s.t("Flexibilidad.", "Flexibility."), s.t("Espacios disponibles y desarrollos a la medida, incluido BTS, para operar hoy y crecer mañana.", "Available spaces and custom developments, including BTS, to operate today and grow tomorrow.")),
        (s.t("Servicio.", "Service."), s.t("One Hub Solution: servicios integrados disponibles para todos los clientes MEOR.", "One Hub Solution: integrated services available to every MEOR client.")),
    ]
    for i, (head, body) in enumerate(items):
        y = 450 + i * 169
        s.text(1096, y + 4, 60, 30, f"{i + 1:02d}", style="eyebrow", color="yellow-600", size=24, name=f"Número {i + 1}")
        s.text(1160, y, 730, 40, head, style="h3", color="navy", size=30, name=f"Atributo {i + 1}")
        s.text(1160, y + 43, 684, 80, body, style="body", color="gray-700", size=24, name=f"Descripción {i + 1}")
        if i < 2:
            s.line(1096, y + 142, 728, 1, color="gray-200")
    s.folio(dark=False)


@layout("comercial/tres-columnas", "comercial", "contenido",
        ("Tres beneficios con íconos", "Three benefits with icons"),
        ("Título y tres columnas con ícono, encabezado y texto.", "Title and three columns with icon, heading and text."))
def tres_columnas(s: SlideBuilder) -> None:
    s.chapter(s.t("BENEFICIOS", "BENEFITS"), dark=False)
    s.text(M, 148, 1400, 130, s.t("Cuatro mercados. Una misma especificación.", "Four markets. One specification."), style="h2", color="navy", size=46, name="Título")
    cols = [
        ("ubicacion", s.t("Ubicación estratégica", "Strategic location"), s.t("Cerca de la frontera, aduanas y corredores logísticos clave.", "Close to the border, customs and key logistics corridors.")),
        ("nave-industrial", s.t("Construcción Clase A", "Class A construction"), s.t("Naves Tilt-Up con especificaciones institucionales.", "Tilt-Up buildings with institutional specifications.")),
        ("mano-de-obra", s.t("Talento disponible", "Available talent"), s.t("Acceso a mano de obra calificada y transporte público.", "Access to skilled labor and public transportation.")),
    ]
    for i, (ic, head, body) in enumerate(cols):
        x = M + i * 592
        s.line(x, 360, 540, 1, color="gray-200")
        s.icon(x, 400, 72, ic, color="yellow")
        s.text(x, 500, 540, 44, head, style="h3", color="navy", size=30, name=f"Encabezado {i + 1}")
        s.text(x, 552, 540, 180, body, style="body", color="gray-700", size=24, name=f"Texto {i + 1}")
    s.folio(dark=False)


@layout("comercial/servicios", "comercial", "contenido",
        ("Servicios One Hub Solution", "One Hub Solution services"),
        ("Cuatro servicios con ícono, número y descripción.", "Four services with icon, number and description."), source=f"{TRG} · 6")
def servicios(s: SlideBuilder) -> None:
    s.chapter("ONE HUB SOLUTION", dark=False)
    s.text(M, 148, 1364, 60, s.t("Tu operación necesita más que una nave.", "Your operation needs more than a building."), style="h2", color="navy", size=46, name="Título")
    s.text(M, 217, 1133, 80, s.t("Servicios integrados para la instalación y operación de tu empresa, disponibles para todos los clientes MEOR, en HubsPark o en cualquier otro desarrollo.",
                                 "Integrated services for setting up and running your company, available to every MEOR client, in HubsPark or any other development."),
           style="lead", color="slate", size=26, name="Entrada")
    items = [
        ("soporte", "Business Support", s.t("Instalación, permisos, cumplimiento y orientación sobre incentivos, según alcance y mercado.", "Setup, permits, compliance and incentive guidance, depending on scope and market.")),
        ("logistica", "Smart Logistics", s.t("Movilidad de colaboradores, transporte y cadena de suministro, según el proyecto.", "Employee mobility, transportation and supply chain, depending on the project.")),
        ("seguridad", "Tenant Experience", s.t("Seguridad, amenidades y espacios para colaboradores, de acuerdo con cada desarrollo.", "Security, amenities and employee spaces, according to each development.")),
        ("comunidad", "Integrated Community", s.t("Vinculación, reclutamiento, capacitación, networking y ASG, según disponibilidad.", "Outreach, recruiting, training, networking and ESG, subject to availability.")),
    ]
    for i, (ic, head, body) in enumerate(items):
        x = M + i * 444
        s.line(x, 400, 400, 1, color="gray-200")
        s.icon(x, 436, 64, ic, color="yellow")
        s.text(x, 530, 60, 30, f"{i + 1:02d}", style="eyebrow", color="yellow-600", size=24, name=f"Número {i + 1}")
        s.text(x, 566, 400, 42, head, style="h3", color="navy", size=30, name=f"Servicio {i + 1}")
        s.text(x, 616, 400, 170, body, style="body", color="gray-700", size=22, name=f"Descripción {i + 1}")
    s.text(M, 960, 1200, 30, s.t("El alcance de cada servicio varía según el proyecto.", "The scope of each service varies by project."), style="caption", color="gray-500", size=20, name="Nota")
    s.folio(dark=False)


@layout("comercial/lista-imagen", "comercial", "contenido",
        ("Lista con etiquetas e imagen", "Labeled list with image"),
        ("Fondo navy, preguntas o criterios con etiqueta amarilla y una imagen de apoyo.", "Navy background, labeled questions or criteria and a supporting image."), source=f"{TRG} · 7")
def lista_imagen(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.chapter(s.t("INTELIGENCIA LOGÍSTICA", "LOGISTICS INTELLIGENCE"), dark=True)
    s.text(M, 156, 639, 160, s.t("La ubicación de cada nave, convertida en una ventaja comercial con datos.", "Each building's location, turned into a data-driven commercial advantage."),
           style="h2", color="white", size=44, name="Título")
    s.text(M, 332, 639, 110, s.t("Describa en una o dos líneas la iniciativa, el producto o el criterio de análisis.", "Describe the initiative, product or analysis criteria in one or two lines."),
           style="body", color="gray-300", size=24, name="Entrada")
    rows = [(s.t("TALENTO", "TALENT"), s.t("¿Consigo la gente que necesito?", "Can I find the people I need?")),
            (s.t("COSTO", "COST"), s.t("¿Cuánto cuesta operar aquí?", "What does it cost to operate here?")),
            (s.t("CONECTIVIDAD", "CONNECTIVITY"), s.t("¿Qué tan rápido muevo mi producto?", "How fast can I move my product?")),
            (s.t("RIESGO", "RISK"), s.t("¿Qué riesgos debo considerar?", "What risks should I consider?"))]
    for i, (lab, q) in enumerate(rows):
        y = 560 + i * 81
        s.line(M, y, 620, 1, color="white", opacity=0.4)
        s.text(M, y + 25, 250, 30, lab, style="eyebrow", color="yellow", size=22, ls=0.14, name=f"Etiqueta {i + 1}")
        s.text(356, y + 21, 400, 40, q, style="body", color="white", size=24, name=f"Pregunta {i + 1}")
    s.line(M, 884, 620, 1, color="white", opacity=0.4)
    s.photo(800, 80, 1024, 800, s.t("Captura o imagen de apoyo · 1024 × 800", "Screenshot or supporting image · 1024 × 800"), head=s.t("IMAGEN DE APOYO", "SUPPORTING IMAGE"))
    s.rule(800, 933)
    s.text(880, 916, 940, 44, s.t("Un reporte personalizado por nave y por giro del prospecto.", "A custom report per building and per prospect industry."), style="h3", color="white", size=30, name="Conclusión")
    s.folio(dark=True, color="gray-400")


@layout("comercial/marca-lista", "comercial", "contenido",
        ("Marca con atributos y fotografía", "Brand attributes with photo"),
        ("Cinco atributos con encabezado amarillo y fotografía a la derecha.", "Five attributes with yellow headings and a photo on the right."), source=f"{TRG} · 8")
def marca_lista(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(760, 0, 1160, 1080, s.t("Interior de nave HubsPark o muro Tilt-Up · 1160 × 1080", "HubsPark interior or Tilt-Up wall · 1160 × 1080"))
    s.chapter(s.t("HUBSPARK · UNA MARCA MEOR", "HUBSPARK · A MEOR BRAND"), dark=True)
    s.text(M, 156, 597, 110, s.t("Infraestructura diseñada para operar.", "Infrastructure designed to operate."), style="h2", color="white", size=40, name="Título")
    items = [
        (s.t("Desarrollado por MEOR", "Developed by MEOR"), s.t("HubsPark es la marca con la que MEOR desarrolla y comercializa sus parques industriales Clase A.", "HubsPark is the brand MEOR uses to develop and market its Class A industrial parks.")),
        (s.t("Ubicaciones estratégicas", "Strategic locations"), s.t("Espacios funcionales, diseñados para la eficiencia operativa.", "Functional spaces designed for operational efficiency.")),
        (s.t("Construcción Tilt-Up", "Tilt-Up construction"), s.t("Materiales duraderos y especificaciones industriales funcionales.", "Durable materials and functional industrial specifications.")),
        (s.t("Accesos y amenidades", "Access and amenities"), s.t("Accesos, servicios y amenidades de primera categoría.", "First-class access, services and amenities.")),
        (s.t("Prácticas ambientales", "Environmental practices"), s.t("Compromiso ambiental mediante prácticas responsables.", "Environmental commitment through responsible practices.")),
    ]
    for i, (head, body) in enumerate(items):
        y = 262 + i * 121
        s.line(M, y, 580, 1, color="white", opacity=0.4)
        s.text(M, y + 11, 600, 35, head, style="h3", color="yellow", size=24, name=f"Atributo {i + 1}")
        s.text(M, y + 46, 597, 70, body, style="caption", color="white", size=20, name=f"Descripción {i + 1}")
    s.line(M, 867, 580, 1, color="white", opacity=0.4)
    s.text(M, 938, 597, 66, s.t("Especificaciones por inmueble según su ficha técnica.", "Specifications per property according to its fact sheet."), style="caption", color="gray-400", size=20, name="Nota")
    s.folio(dark=True)


@layout("comercial/especificaciones", "comercial", "contenido",
        ("Especificaciones del inmueble", "Property specifications"),
        ("Doce especificaciones con ícono, etiqueta y valor.", "Twelve specifications with icon, label and value."))
def especificaciones(s: SlideBuilder) -> None:
    s.chapter(s.t("PERFIL DEL INMUEBLE", "BUILDING PROFILE"), dark=False)
    s.text(M, 148, 1300, 60, s.t("Nombre del inmueble", "Property name"), style="h2", color="navy", size=46, name="Título")
    s.text(M, 214, 1300, 40, s.t("Parque · Ciudad · Disponible a partir de mes y año", "Park · City · Available from month and year"), style="lead", color="gray-600", size=26, name="Entrada")
    specs = [
        ("superficie", s.t("SUPERFICIE", "BUILDING AREA"), "00,000 m²"), ("terreno", s.t("TERRENO", "LAND AREA"), "00,000 m²"),
        ("altura-libre", s.t("ALTURA LIBRE", "CLEAR HEIGHT"), "00 m"), ("anden-carga", s.t("ANDENES", "DOCK DOORS"), "00"),
        ("rampa", s.t("RAMPAS", "DRIVE-IN RAMPS"), "00"), ("energia", s.t("ENERGÍA DISPONIBLE", "AVAILABLE POWER"), "0,000 kVA"),
        ("oficinas", s.t("OFICINAS", "OFFICE SPACE"), s.t("00 % del área", "00 % of area")), ("piso-concreto", s.t("PISO", "FLOOR"), s.t("00 cm de espesor", "00 in. thick")),
        ("claro", s.t("CLARO ENTRE COLUMNAS", "BAY SIZE"), "00 × 00 m"), ("proteccion-incendios", s.t("PROTECCIÓN CONTRA INCENDIOS", "FIRE PROTECTION"), s.t("Sistema", "System")),
        ("estacionamiento", s.t("ESTACIONAMIENTO", "PARKING"), s.t("00 cajones", "00 spaces")), ("seguridad", s.t("SEGURIDAD", "SECURITY"), s.t("Caseta y acceso controlado", "Guard booth and controlled access")),
    ]
    for i, (ic, lab, val) in enumerate(specs):
        col, row = i % 3, i // 3
        x, y = M + col * 592, 320 + row * 160
        s.line(x, y, 560, 1, color="gray-200")
        s.icon(x, y + 30, 48, ic, color="yellow")
        s.text(x + 72, y + 30, 480, 26, lab, style="eyebrow", color="gray-600", size=17, ls=0.14, name=f"Etiqueta {i + 1}")
        s.text(x + 72, y + 62, 480, 44, val, style="h3", color="navy", size=32, name=f"Valor {i + 1}")
    s.folio(dark=False)


@layout("comercial/comparativo", "comercial", "cifras",
        ("Comparativo de opciones", "Options comparison"),
        ("Tabla con filas separadas por líneas, sin cajas.", "Rule-separated table, no boxes."))
def comparativo(s: SlideBuilder) -> None:
    s.chapter(s.t("OPCIONES", "OPTIONS"), dark=False)
    s.text(M, 148, 1500, 60, s.t("Opciones que cumplen con su requerimiento.", "Options that meet your requirement."), style="h2", color="navy", size=46, name="Título")
    head = [s.t("Concepto", "Item"), s.t("Opción A", "Option A"), s.t("Opción B", "Option B"), s.t("Opción C", "Option C")]
    rows = [
        [s.t("Superficie", "Building area"), "00,000 m²", "00,000 m²", "00,000 m²"],
        [s.t("Altura libre", "Clear height"), "00 m", "00 m", "00 m"],
        [s.t("Andenes", "Dock doors"), "00", "00", "00"],
        [s.t("Energía disponible", "Available power"), "0,000 kVA", "0,000 kVA", "0,000 kVA"],
        [s.t("Disponibilidad", "Availability"), s.t("Inmediata", "Immediate"), s.t("Mes 2027", "Month 2027"), "BTS"],
        [s.t("Renta (USD/m²/mes)", "Rent (USD/m²/month)"), "0.00", "0.00", "0.00"],
    ]
    s.table(M, 300, [540, 396, 396, 396], [head, *rows], row_h=84, size=24)
    s.text(M, 930, 1500, 30, s.t("Valores de referencia. Sujetos a negociación y disponibilidad.", "Reference values. Subject to negotiation and availability."), style="caption", color="gray-500", size=20, name="Nota")
    s.folio(dark=False)


@layout("comercial/proceso", "comercial", "contenido",
        ("Proceso o cronograma", "Process or timeline"),
        ("Cinco etapas sobre una línea de tiempo.", "Five stages on a timeline."))
def proceso(s: SlideBuilder) -> None:
    s.chapter(s.t("PROCESO", "PROCESS"), dark=False)
    s.text(M, 148, 1500, 60, s.t("Un solo punto de contacto, de la firma a la operación.", "A single point of contact, from signing to operation."), style="h2", color="navy", size=46, name="Título")
    steps = [
        (s.t("Diseño", "Design"), s.t("Programa arquitectónico y especificaciones.", "Architectural program and specifications.")),
        (s.t("Permisos", "Permits"), s.t("Licencias y trámites con autoridades.", "Licenses and permits with authorities.")),
        (s.t("Construcción", "Construction"), s.t("Obra Tilt-Up con supervisión MEOR.", "Tilt-Up construction supervised by MEOR.")),
        (s.t("Entrega", "Delivery"), s.t("Recepción del inmueble y acta de entrega.", "Handover and delivery certificate.")),
        (s.t("Operación", "Operation"), s.t("Acompañamiento con One Hub Solution.", "Ongoing support with One Hub Solution.")),
    ]
    step_w = 1728 / 5
    s.line(M + 28, 448, 1728 - step_w + 0, 2, color="gray-300", width=2, name="Línea de tiempo")
    for i, (head, body) in enumerate(steps):
        x = M + i * step_w
        s.rect(x, 420, 56, 56, "navy", shape="ellipse", name=f"Etapa {i + 1}")
        s.text(x, 420, 56, 56, f"{i + 1:02d}", style="eyebrow", color="white", size=20, align="center", valign="middle", name=f"Número {i + 1}")
        s.text(x, 510, step_w - 32, 42, head, style="h3", color="navy", size=30, name=f"Etapa {i + 1}")
        s.text(x, 560, step_w - 40, 140, body, style="body", color="gray-700", size=22, name=f"Descripción {i + 1}")
        s.text(x, 720, step_w - 40, 30, s.t("Semana 00", "Week 00"), style="eyebrow", color="yellow-600", size=17, ls=0.14, name=f"Tiempo {i + 1}")
    s.folio(dark=False)


# ---------------------------------------------------------------------------
# Cifras y datos
# ---------------------------------------------------------------------------

@layout("comercial/cifras", "comercial", "cifras",
        ("Cifra principal y seis indicadores", "Hero figure and six indicators"),
        ("Cifra hero sobre navy con fila de indicadores.", "Hero figure on navy with a row of indicators."), source=f"{TRG} · 3")
def cifras(s: SlideBuilder) -> None:
    s.bg = "navy-700"
    s.chapter(s.t("ESCALA", "SCALE"), dark=True)
    s.text(M, 260, 300, 400, "3", style="numeral-xl", color="white", size=440, lh=0.9, ls=-0.06, name="Cifra principal")
    s.text(376, 440, 900, 100, s.t("millones de m²", "million m²"), style="display", color="white", size=96, name="Unidad")
    s.text(376, 549, 900, 52, s.t("desarrollados", "developed"), style="lead", color="yellow", size=40, name="Calificador")
    stats = [("17", s.t("años de experiencia", "years of experience")), ("+100", s.t("proyectos", "projects")),
             ("+150", s.t("inversionistas", "investors")), ("99%", s.t("ocupación histórica", "historical occupancy")),
             ("+70", "tenants"), ("+65", s.t("tenants AAA", "AAA tenants"))]
    for i, (num, lab) in enumerate(stats):
        x = M + i * 294.6
        s.line(x, 646, 255, 1, color="white", opacity=0.6)
        s.text(x, 685, 280, 92, num, style="stat", color="white", size=88, ls=-0.03, name=f"Indicador {i + 1}")
        s.text(x, 783, 280, 60, lab, style="caption", color="gray-400", size=24, name=f"Etiqueta {i + 1}")
    s.folio(dark=True)


@layout("comercial/grafica", "comercial", "cifras",
        ("Gráfica con conclusión", "Chart with takeaway"),
        ("Gráfica de columnas con conclusión y fuente.", "Column chart with takeaway and source."))
def grafica(s: SlideBuilder) -> None:
    s.chapter(s.t("MERCADO", "MARKET"), dark=False)
    s.text(M, 148, 1500, 60, s.t("La conclusión de la gráfica en una línea.", "The chart takeaway in one line."), style="h2", color="navy", size=46, name="Título")
    s.text(M, 250, 700, 30, s.t("EJEMPLO · DATOS ILUSTRATIVOS", "EXAMPLE · ILLUSTRATIVE DATA"), style="eyebrow", color="yellow-600", size=17, ls=0.22, name="Aviso de datos")
    s.chart(M, 300, 1100, 620, chart_type="column", categories=["2022", "2023", "2024", "2025", "2026"],
            series=[(s.t("Serie", "Series"), [40, 55, 62, 70, 78], "navy")], name="Gráfica")
    s.rule(1290, 330)
    s.text(1290, 360, 534, 200, s.t("Explique qué significa el dato para el cliente.", "Explain what the data means for the client."), style="h3", color="navy", size=32, name="Conclusión")
    s.text(1290, 580, 534, 200, s.t("Reemplace los valores con datos verificados. La plataforma no inventa cifras.", "Replace the values with verified data. The platform does not make up figures."),
           style="body", color="gray-700", size=22, name="Texto")
    s.text(M, 950, 1100, 30, s.t("Fuente: indique la fuente de los datos.", "Source: state the data source."), style="caption", color="gray-500", size=20, name="Fuente")
    s.folio(dark=False)


# ---------------------------------------------------------------------------
# Imagen
# ---------------------------------------------------------------------------

@layout("comercial/foto-titular", "comercial", "imagen",
        ("Fotografía con titular", "Photo with headline"),
        ("Fotografía a sangre, titular grande en mayúsculas y dos columnas.", "Full-bleed photo, large uppercase headline and two columns."), source=f"{TRG} · 5")
def foto_titular(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(0, 0, 1920, 1080, s.t("Arquitectura industrial · Sangrado completo 1920 × 1080", "Industrial architecture · Full bleed 1920 × 1080"), scrim=0.55)
    s.chapter(s.t("VELOCIDAD Y FLEXIBILIDAD", "SPEED AND FLEXIBILITY"), dark=True)
    s.text(M, 500, 1300, 250, s.t("LISTO HOY.\nA TU MEDIDA.", "READY TODAY.\nBUILT FOR YOU."), style="display", color="white", size=128, lh=0.95, ls=-0.02, name="Titular")
    cols = [(s.t("Listo hoy", "Ready today"), s.t("Entrega inmediata en HubsPark El Valle y HubsPark Independencia.", "Immediate delivery at HubsPark El Valle and HubsPark Independencia.")),
            (s.t("A tu medida", "Built for you"), s.t("Desarrollos a la medida, incluido BTS, según cada plan de crecimiento.", "Custom developments, including BTS, for each growth plan."))]
    for i, (head, body) in enumerate(cols):
        x = M + i * 544
        s.line(x, 790, 496, 1, color="white")
        s.text(x, 811, 546, 36, head, style="h3", color="white", size=28, name=f"Columna {i + 1}")
        s.text(x, 852, 511, 72, body, style="body", color="gray-100", size=24, name=f"Texto {i + 1}")
    s.folio(dark=True)


@layout("comercial/imagen-completa", "comercial", "imagen",
        ("Imagen a sangre con pie", "Full-bleed image with caption"),
        ("Fotografía completa con banda navy para el pie.", "Full photo with a navy caption band."))
def imagen_completa(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(0, 0, 1920, 1080, s.t("Vista aérea del parque · 1920 × 1080", "Aerial view of the park · 1920 × 1080"))
    s.rect(0, 860, 1920, 220, "navy-deep", opacity=0.78, name="Banda del pie")
    s.text(M, 898, 1200, 28, s.t("HUBSPARK · CIUDAD", "HUBSPARK · CITY"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Eyebrow")
    s.text(M, 940, 1500, 80, s.t("Pie de foto con el dato que la imagen demuestra.", "Caption with the fact the image proves."), style="h3", color="white", size=36, name="Pie")
    s.folio(dark=True)


@layout("comercial/galeria", "comercial", "imagen",
        ("Galería de cuatro fotografías", "Four-photo gallery"),
        ("Título y cuatro fotografías en retícula.", "Title and four photos on a grid."))
def galeria(s: SlideBuilder) -> None:
    s.chapter(s.t("GALERÍA", "GALLERY"), dark=False)
    s.text(M, 148, 1500, 60, s.t("El inmueble, desde todos los ángulos.", "The property, from every angle."), style="h2", color="navy", size=46, name="Título")
    hints = [s.t("Vista aérea", "Aerial view"), s.t("Fachada con andenes", "Facade with docks"), s.t("Interior", "Interior"), s.t("Accesos", "Access")]
    for i, h in enumerate(hints):
        x = M + (i % 2) * 870
        y = 260 + (i // 2) * 360
        s.photo(x, y, 858, 348, f"{h} · 858 × 348")
    s.folio(dark=False)


# ---------------------------------------------------------------------------
# Portafolio y casos
# ---------------------------------------------------------------------------

@layout("comercial/portafolio", "comercial", "portafolio",
        ("Portafolio por mercado", "Portfolio by market"),
        ("Cinco mercados con sus parques y disponibilidad.", "Five markets with their parks and availability."), source=f"{TRG} · 9")
def portafolio(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.chapter(s.t("PORTAFOLIO MEOR", "MEOR PORTFOLIO"), dark=True)
    s.text(M, 148, 1100, 110, s.t("Una plataforma en mercados estratégicos.", "One platform across strategic markets."), style="h2", color="white", size=46, name="Título")
    avail = s.t("DISPONIBLE", "AVAILABLE")
    markets = [
        ("TIJUANA", "Baja California", ["HubsPark El Valle ·[[yellow: " + avail + "]]", "HubsPark Technology Campus", "HubsPark Northwestern", "Hubs El Florido", "Hubs Otay"]),
        ("CIUDAD JUÁREZ", "Chihuahua", ["HubsPark Independencia ·[[yellow: " + avail + "]]", "Hubs Victoria", "HubsPark Juárez"]),
        ("MONTERREY", s.t("Nuevo León", "Nuevo León"), ["HubsPark Apodaca", "Pesquería Logistic Hub"]),
        ("CUAUTITLÁN", s.t("Estado de México", "State of Mexico"), ["Hubs San Lorenzo"]),
        ("ZAPOPAN", "Jalisco", ["Zapopan Norte"]),
    ]
    for i, (city, state, parks) in enumerate(markets):
        x = M + i * 348
        s.icon(x, 320, 40, "ubicacion", color="yellow")
        s.text(x, 376, 330, 28, city, style="eyebrow", color="yellow", size=22, ls=0.14, name=f"Mercado {i + 1}")
        s.text(x, 408, 330, 28, state, style="caption", color="gray-400", size=20, name=f"Estado {i + 1}")
        s.line(x, 452, 310, 1, color="white", opacity=0.35)
        s.text(x, 474, 330, 420, "\n".join(parks), style="body", color="white", size=22, space=16, name=f"Parques {i + 1}")
    s.rule(M, 957)
    s.text(175, 948, 1300, 80, s.t("Ejemplos de nuestra experiencia. Exploramos y desarrollamos proyectos en otros mercados, según las necesidades de cada cliente.",
                                   "Examples of our experience. We explore and develop projects in other markets, according to each client's needs."),
           style="caption", color="white", size=20, name="Nota")
    s.folio(dark=True)


@layout("comercial/caso-foto", "comercial", "portafolio",
        ("Caso de éxito con render", "Case study with render"),
        ("Render a la izquierda con cliente y cifras clave a la derecha.", "Render on the left with client and key figures on the right."), source=f"{TRG} · 10")
def caso_foto(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(0, 0, 1200, 1080, s.t("Proyecto · 1200 × 1080", "Project · 1200 × 1080"), scrim=0.6, head=s.t("RENDER OFICIAL MEOR", "OFFICIAL MEOR RENDER"))
    s.text(M, 72, 900, 28, s.t("{{capitulo}}    CASO 1 DE 2", "{{capitulo}}    CASE 1 OF 2"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Capítulo")
    s.text(M, 114, 1060, 110, s.t("CASOS DE ÉXITO", "SUCCESS STORIES"), style="display", color="white", size=104, ls=-0.02, name="Titular")
    s.rect(M, 590, 300, 128, "white", name="Marco del logotipo")
    s.logo_slot(M + 16, 600, 268, 108)
    s.text(428, 591, 700, 24, s.t("CLIENTE", "CLIENT"), style="eyebrow", color="yellow", size=20, ls=0.14, name="Etiqueta cliente")
    s.text(428, 621, 700, 40, s.t("Nombre del cliente", "Client name"), style="h3", color="white", size=32, name="Cliente")
    s.text(428, 669, 700, 24, s.t("PROYECTO", "PROJECT"), style="eyebrow", color="yellow", size=20, ls=0.14, name="Etiqueta proyecto")
    s.text(428, 698, 700, 32, s.t("Parque · Ciudad", "Park · City"), style="body", color="gray-100", size=24, name="Proyecto")
    s.text(M, 750, 1010, 56, s.t("El resultado del proyecto en una línea.", "The project outcome in one line."), style="h2", color="white", size=44, name="Resultado")
    s.text(M, 828, 1010, 80, s.t("Describa qué desarrolló MEOR, para quién y bajo qué esquema.", "Describe what MEOR developed, for whom and under which structure."), style="body", color="gray-100", size=24, name="Descripción")
    s.text(1296, 156, 581, 28, s.t("GLA TOTAL", "TOTAL GLA"), style="eyebrow", color="yellow", size=24, ls=0.14, name="Etiqueta cifra")
    s.text(1296, 208, 581, 130, "00,000", style="numeral-l", color="white", size=132, ls=-0.03, name="Cifra principal")
    s.text(1296, 343, 581, 44, "m² · 000,000 ft²", style="h3", color="white", size=32, name="Unidad")
    rows = [("100%", s.t("del GLA prearrendado", "of GLA pre-leased")), (s.t("10 años", "10 years"), s.t("contrato de arrendamiento", "lease term")),
            ("00,000", s.t("m² de terreno (aprox.)", "m² of land (approx.)"))]
    for i, (val, lab) in enumerate(rows):
        y = 453 + i * 117
        s.line(1296, y, 528, 1, color="white", opacity=0.6)
        s.text(1296, y + 23, 170, 44, val, style="h3", color="white", size=36, name=f"Dato {i + 1}")
        s.text(1476, y + 30, 400, 72, lab, style="body", color="gray-300", size=24, name=f"Etiqueta {i + 1}")
    s.line(1296, 804, 528, 1, color="white", opacity=0.6)
    s.folio(dark=True, color="gray-400")


@layout("comercial/caso-cifras", "comercial", "portafolio",
        ("Caso de éxito con cifras", "Case study with figures"),
        ("Cifras grandes a la izquierda y fotografía vertical a la derecha.", "Large figures on the left and a vertical photo on the right."), source=f"{TRG} · 11")
def caso_cifras(s: SlideBuilder) -> None:
    s.text(M, 72, 900, 28, s.t("{{capitulo}}    CASO 2 DE 2", "{{capitulo}}    CASE 2 OF 2"), style="eyebrow", color="yellow-600", size=17, ls=0.22, name="Capítulo")
    s.text(M, 114, 1060, 110, s.t("CASOS DE ÉXITO", "SUCCESS STORIES"), style="display", color="navy", size=104, ls=-0.02, name="Titular")
    s.rect(M, 236, 300, 128, "white", stroke="gray-100", name="Marco del logotipo")
    s.logo_slot(M + 16, 246, 268, 108)
    s.text(428, 237, 700, 24, s.t("CLIENTE", "CLIENT"), style="eyebrow", color="gray-600", size=20, ls=0.14, name="Etiqueta cliente")
    s.text(428, 267, 700, 40, s.t("Nombre del cliente", "Client name"), style="h3", color="navy", size=32, name="Cliente")
    s.text(428, 315, 700, 24, s.t("PROYECTO", "PROJECT"), style="eyebrow", color="gray-600", size=20, ls=0.14, name="Etiqueta proyecto")
    s.text(428, 344, 700, 32, s.t("Parque · Ciudad", "Park · City"), style="body", color="gray-700", size=24, name="Proyecto")
    s.text(M, 390, 1010, 52, s.t("Una solución BTS con visión de inversión.", "A BTS solution with an investment view."), style="h2", color="navy", size=40, name="Resultado")
    s.text(M, 460, 1010, 80, s.t("Describa el proyecto, el esquema de arrendamiento y el resultado para el inversionista.", "Describe the project, the lease structure and the outcome for the investor."), style="body", color="gray-700", size=24, name="Descripción")
    for i, (lab, val, sub, rule) in enumerate([(s.t("TERRENO", "LAND"), "00,000", "m²", "yellow"), ("GLA", "00,000", "000,000 ft²", "navy")]):
        x = M + i * 528
        s.rect(x, 590, 472, 3, rule, name="Regla")
        s.text(x, 621, 519, 28, lab, style="eyebrow", color="gray-600", size=24, ls=0.14, name=f"Etiqueta {i + 1}")
        s.text(x, 659, 480, 105, val, style="numeral-l", color="navy", size=112, ls=-0.03, name=f"Cifra {i + 1}")
        s.text(x, 768, 519, 32, sub, style="body", color="slate", size=28, name=f"Unidad {i + 1}")
    small = [(s.t("10 años", "10 years"), s.t("Arrendamiento NN con inquilino investment-grade", "NN lease with investment-grade tenant")),
             ("0.0x", s.t("MOIC en 0.0 años", "MOIC in 0.0 years")), (s.t("Activo vendido", "Asset sold"), s.t("Comprador", "Buyer"))]
    for i, (val, lab) in enumerate(small):
        x = M + i * 347
        s.line(x, 830, 307, 1, color="gray-200")
        s.text(x, 851, 337, 48, val, style="h3", color="navy", size=40, name=f"Dato {i + 1}")
        s.text(x, 916, 316, 72, lab, style="body", color="gray-700", size=24, name=f"Etiqueta dato {i + 1}")
    s.photo(1200, 0, 720, 1080, s.t("Nave terminada o vista aérea · 720 × 1080", "Finished building or aerial view · 720 × 1080"))
    s.folio(dark=False, x=1032)


@layout("comercial/clientes", "comercial", "portafolio",
        ("Clientes e indicadores", "Clients and indicators"),
        ("Retícula de 20 logotipos con tres indicadores en navy.", "Grid of 20 logos with three navy indicators."), source=f"{TRG} · 12")
def clientes(s: SlideBuilder) -> None:
    s.chapter(s.t("QUIÉN CONFÍA EN MEOR", "WHO TRUSTS MEOR"), dark=False)
    s.text(M, 148, 1000, 60, s.t("Relaciones construidas a largo plazo.", "Relationships built for the long term."), style="h2", color="navy", size=46, name="Título")
    s.text(M, 222, 1000, 40, s.t("Clientes, aliados e inversionistas que han confiado en MEOR.", "Clients, partners and investors who have trusted MEOR."), style="lead", color="gray-600", size=26, name="Entrada")
    cw, ch = 345.6, 160
    stats = {(4, 0): ("+70", "tenants"), (0, 2): ("+65", s.t("tenants AAA", "AAA tenants")), (3, 3): ("+150", s.t("inversionistas", "investors"))}
    for row in range(4):
        for col in range(5):
            x, y = M + col * cw, 308 + row * ch
            if (col, row) in stats:
                num, lab = stats[(col, row)]
                s.rect(x, y, cw, ch, "navy", name="Indicador")
                s.text(x + 36, y + 30, 300, 70, num, style="stat", color="yellow", size=73, name=f"Indicador {num}")
                s.text(x + 36, y + 102, 300, 32, lab, style="body", color="white", size=24, name=f"Etiqueta {num}")
            else:
                s.rect(x, y, cw, ch, None, stroke="gray-100", name="Celda")
                s.logo_slot(x + 48, y + 40, cw - 96, ch - 80)
    s.folio(dark=False)


@layout("comercial/cita", "comercial", "portafolio",
        ("Cita o testimonio", "Quote or testimonial"),
        ("Testimonio de cliente sobre navy.", "Client testimonial on navy."))
def cita(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.text(M, 150, 200, 200, "“", style="numeral-l", color="yellow", size=240, lh=1, name="Comillas")
    s.text(M, 360, 1500, 340, s.t("Escriba aquí el testimonio del cliente, textual y autorizado.", "Write the client testimonial here, verbatim and approved."),
           style="h1", color="white", size=60, lh=1.15, name="Testimonio")
    s.rule(M, 760)
    s.text(M, 790, 900, 40, s.t("Nombre de la persona", "Person's name"), style="h3", color="white", size=30, name="Autor")
    s.text(M, 834, 900, 34, s.t("Cargo · Empresa", "Title · Company"), style="caption", color="gray-400", size=22, name="Cargo")
    s.folio(dark=True)


# ---------------------------------------------------------------------------
# Cierre y contacto
# ---------------------------------------------------------------------------

@layout("comercial/contacto", "comercial", "cierre",
        ("Equipo y contacto", "Team and contact"),
        ("Tres contactos con ícono, cargo, teléfono y correo.", "Three contacts with icon, title, phone and email."))
def contacto(s: SlideBuilder) -> None:
    s.chapter(s.t("CONTACTO", "CONTACT"), dark=False)
    s.text(M, 148, 1500, 60, s.t("Un solo punto de contacto, de la firma a la operación.", "A single point of contact, from signing to operation."), style="h2", color="navy", size=46, name="Título")
    for i in range(3):
        x = M + i * 592
        s.line(x, 360, 540, 1, color="gray-200")
        s.icon(x, 400, 56, "usuario", color="yellow")
        s.text(x, 480, 540, 42, s.t("Nombre y apellido", "Full name"), style="h3", color="navy", size=30, name=f"Nombre {i + 1}")
        s.text(x, 526, 540, 32, s.t("Cargo · Mercado", "Title · Market"), style="body", color="gray-600", size=22, name=f"Cargo {i + 1}")
        s.icon(x, 600, 32, "telefono", color="yellow")
        s.text(x + 48, 600, 480, 32, "+52 000 000 0000", style="body", color="navy", size=22, valign="middle", name=f"Teléfono {i + 1}")
        s.icon(x, 650, 32, "correo", color="yellow")
        s.text(x + 48, 650, 480, 32, "nombre@meor.com.mx", style="body", color="navy", size=22, valign="middle", name=f"Correo {i + 1}")
    s.logo(M, 960, 200, "meor-blue")
    s.folio(dark=False)


@layout("comercial/cierre", "comercial", "cierre",
        ("Cierre con contacto comercial", "Closing with sales contact"),
        ("Fotografía, logotipo, frase de cierre y contacto comercial.", "Photo, logo, closing line and sales contact."), source=f"{TRG} · 14")
def cierre(s: SlideBuilder) -> None:
    s.bg = "navy"
    s.photo(0, 0, 1920, 1080, s.t("Sangrado completo 1920 × 1080", "Full bleed 1920 × 1080"), scrim=0.45)
    s.logo(M, 300, 560, "meor-white")
    s.rule(M, 470, 72, 4)
    s.text(M, 500, 1100, 150, "LET'S FIND YOUR\nRIGHT GROUND.", style="h1", color="white", size=60, lh=1.05, ls=0.01, name="Frase de cierre")
    s.text(M, 800, 900, 28, s.t("CONTACTO COMERCIAL", "SALES CONTACT"), style="eyebrow", color="yellow", size=17, ls=0.22, name="Eyebrow")
    s.line(M, 840, 1000, 1, color="white", opacity=0.4)
    s.text(M, 864, 450, 24, s.t("TELÉFONO", "PHONE"), style="eyebrow", color="gray-400", size=17, ls=0.18, name="Etiqueta teléfono")
    s.text(M, 894, 450, 36, "+52 55 7947 4781", style="body", color="white", size=26, name="Teléfono")
    s.text(600, 864, 450, 24, s.t("CORREO", "EMAIL"), style="eyebrow", color="gray-400", size=17, ls=0.18, name="Etiqueta correo")
    s.text(600, 894, 500, 36, "comercial@meor.com.mx", style="body", color="white", size=26, name="Correo")
    s.folio(dark=True)
