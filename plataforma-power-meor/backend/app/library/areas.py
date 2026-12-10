"""Áreas que colaboran en el reporte mensual a inversionistas.

El color de cada área es de la paleta Meor Cultura (Brand Book, p. 35) y solo
se usa en la interfaz para identificar de quién es cada lámina; las láminas
conservan la identidad corporativa navy y amarillo.
"""

AREAS: list[dict] = [
    {"id": "generales", "num": "00", "es": "Generales", "en": "Overview", "color": "token:cultura-verde",
     "desc": ("Datos del proyecto, contenido e índice.", "Project data, contents and index.")},
    {"id": "regulatorio", "num": "01", "es": "Regulatorio", "en": "Regulatory", "color": "token:cultura-morado",
     "desc": ("Permisos, infraestructura eléctrica e hidrosanitaria, derechos de vía.", "Permits, power and water infrastructure, rights of way.")},
    {"id": "desarrollo", "num": "02", "es": "Desarrollo y Property", "en": "Development and Property", "color": "token:cultura-aqua",
     "desc": ("Ruta crítica, avances de obra, mantenimiento y reporte fotográfico.", "Critical path, construction progress, maintenance and photos.")},
    {"id": "financiero", "num": "03", "es": "Estatus financiero", "en": "Financial status", "color": "token:cultura-azul",
     "desc": ("Devolución de IVA, estados financieros y avance de proyecto.", "VAT refund, financial statements and project progress.")},
    {"id": "comercial", "num": "04", "es": "Comercial", "en": "Leasing", "color": "token:cultura-salmon",
     "desc": ("Estatus comercial, estrategia, canales, competidores y transacciones.", "Leasing status, strategy, channels, competitors and transactions.")},
    {"id": "riesgo", "num": "05", "es": "Matriz de riesgo", "en": "Risk matrix", "color": "token:cultura-rojo",
     "desc": ("Riesgos por área, impacto y mitigación.", "Risks by area, impact and mitigation.")},
]
AREA_BY_ID = {a["id"]: a for a in AREAS}
