# -*- coding: utf-8 -*-
"""Genera el Excel de control de agua de un proyecto nuevo.

El libro tiene el mismo formato que lee excel_agua.py (hojas Captura y Parametros) y calcula en la hoja Calculo
el consumo y la alerta de cada medidor con las mismas reglas que valida la plataforma:
- lectura inicial: la manual del bimestre (medidor cambiado) o la última lectura conocida;
- promedio: el de los bimestres anteriores con lectura, o el de referencia de Parametros;
- alerta: consumo negativo es error; fuera de ±umbral del promedio y por más de los m³ mínimos, «Revisar».

La facturación (tarifas, reparto por inquilino, pipas) no se genera: depende de cada proyecto y se agrega en el
libro; la plataforma solo escribe las lecturas en la hoja Captura.
"""
from __future__ import annotations

import re
from pathlib import Path

BIMESTRES = ["Ene-Feb", "Mar-Abr", "May-Jun", "Jul-Ago", "Sep-Oct", "Nov-Dic"]
NAVY, NAVY_900, AMARILLO, GRIS = "142D4E", "0C1C33", "FFC400", "E0E1E2"
FILA_ENC, FILA_CIERRE = 5, 6                 # Captura: encabezado y cierre del año anterior
FILA_MAN_ENC = 16                            # Captura: encabezado de lecturas iniciales manuales
FILA_PAR_ENC = 18                            # Parametros: encabezado del catálogo de medidores


class ErrorPlantilla(Exception):
    """Dato del proyecto que la persona debe corregir (mensaje listo para mostrar)."""


def _letra(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def validar(proyecto: str, anio: int, medidores: list[dict]) -> list[dict]:
    proyecto = (proyecto or "").strip()
    if not proyecto:
        raise ErrorPlantilla("Escribe el nombre del proyecto.")
    try:
        anio = int(str(anio).strip())
    except ValueError:
        anio = 0
    if not (2000 <= anio <= 2100):
        raise ErrorPlantilla("El año no es válido.")
    limpios, vistos = [], set()
    for i, m in enumerate(medidores or [], 1):
        clave = re.sub(r"\s+", "", str(m.get("clave") or "")).upper()
        nombre = str(m.get("nombre") or "").strip()
        if not clave and not nombre:
            continue
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,11}", clave):
            raise ErrorPlantilla(f"Medidor {i}: la clave debe tener de 1 a 12 letras o números, sin espacios.")
        if clave in vistos:
            raise ErrorPlantilla(f"La clave {clave} está repetida.")
        if clave in ("BIMESTRE", "CAPTURADAS", "ESTATUS", "PROYECTO", "AÑO", "ANO") or "COSTO" in clave or "PIPA" in clave:
            raise ErrorPlantilla(f"La clave {clave} no se puede usar.")
        vistos.add(clave)

        def num(campo):
            v = m.get(campo)
            if v in (None, ""):
                return None
            try:
                n = float(str(v).replace(",", ""))
            except ValueError:
                raise ErrorPlantilla(f"Medidor {clave}: «{campo}» no es un número.") from None
            if n < 0:
                raise ErrorPlantilla(f"Medidor {clave}: «{campo}» no puede ser negativo.")
            return int(n) if n.is_integer() else n

        limpios.append({"clave": clave, "nombre": nombre or clave, "area": str(m.get("area") or "").strip(),
                        "inquilino": str(m.get("inquilino") or "").strip(),
                        "cierre": num("cierre"), "referencia": num("referencia") or 0})
    if not limpios:
        raise ErrorPlantilla("Agrega al menos un medidor.")
    if len(limpios) > 40:
        raise ErrorPlantilla("El control admite hasta 40 medidores.")
    return limpios


def crear(ruta: Path, proyecto: str, anio: int, medidores: list[dict], umbral: float = 0.3,
          minimo_m3: float = 15) -> Path:
    """Crea el libro en `ruta` (no sobrescribe). Devuelve la ruta creada."""
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    medidores = validar(proyecto, anio, medidores)
    if not (0 < float(umbral) < 5):
        raise ErrorPlantilla("El umbral debe estar entre 1 % y 500 %.")
    if float(minimo_m3) < 0:
        raise ErrorPlantilla("El mínimo de m³ no puede ser negativo.")
    ruta = Path(ruta)
    if ruta.suffix.lower() != ".xlsx":
        ruta = ruta.with_suffix(".xlsx")
    if ruta.exists():
        raise ErrorPlantilla(f"Ya existe {ruta.name} en esa carpeta; elige otra o cambia el nombre.")
    n = len(medidores)
    proyecto = proyecto.strip()

    titulo = Font(name="Arial", size=16, bold=True, color=NAVY)
    sub = Font(name="Arial", size=10, color="5B5F73")
    enc_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    enc_fill = PatternFill("solid", fgColor=NAVY)
    cierre_fill = PatternFill("solid", fgColor="F4F4F5")
    captura_fill = PatternFill("solid", fgColor="FFFBEA")
    linea = Side(style="thin", color=GRIS)
    borde = Border(left=linea, right=linea, top=linea, bottom=linea)
    centro = Alignment(horizontal="center", vertical="center", wrap_text=True)
    miles = "#,##0"

    wb = Workbook()
    ini = wb.active
    ini.title = "Inicio"
    cap = wb.create_sheet("Captura")
    cal = wb.create_sheet("Calculo")
    par = wb.create_sheet("Parametros")

    # ---------------- Inicio
    ini["B2"] = f"Control de agua · {proyecto} · {anio}"
    ini["B2"].font = titulo
    textos = [
        "Libro generado por MEOR Hub (Lecturas de agua).",
        "1. Captura: lecturas de cada medidor al cierre del bimestre, en m³ completos. La plataforma las escribe aquí.",
        "2. Calculo: consumo por medidor y bimestre, promedio y alerta (OK, Revisar, Error). No se edita.",
        "3. Parametros: catálogo de medidores, umbral de desviación y mínimo de m³ para las alertas.",
        "Si se cambia un medidor, escribe su lectura inicial en la tabla de lecturas iniciales de la hoja Captura.",
        "La facturación (tarifas y reparto por inquilino) se agrega en hojas nuevas según el proyecto.",
    ]
    for i, t in enumerate(textos, 4):
        ini[f"B{i}"] = t
        ini[f"B{i}"].font = sub if i == 4 else Font(name="Arial", size=11)
    ini.column_dimensions["A"].width = 3
    ini.column_dimensions["B"].width = 110
    ini.sheet_view.showGridLines = False

    # ---------------- Parametros
    par["B2"] = "Parámetros del control de agua"
    par["B2"].font = titulo
    for fila, etiqueta, valor, formato in [(4, "Proyecto", proyecto, None), (6, "Año", int(anio), "0"),
                                           (8, "Umbral de desviación", float(umbral), "0%"),
                                           (10, "Mínimo m³", float(minimo_m3), miles)]:
        par[f"B{fila}"] = etiqueta
        par[f"B{fila}"].font = Font(name="Arial", size=10, bold=True)
        par[f"C{fila}"] = valor
        par[f"C{fila}"].border = borde
        par[f"C{fila}"].fill = captura_fill
        if formato:
            par[f"C{fila}"].number_format = formato
    par["D8"] = "Alerta si el consumo se aleja del promedio más que este porcentaje…"
    par["D10"] = "…y por más de estos m³."
    for c in ("D8", "D10"):
        par[c].font = sub
    encabezados = {"B": "Clave", "C": "Nombre", "D": "Nave o área", "E": "Inquilino", "F": "Tratamiento",
                   "L": "Promedio de referencia (m³)"}
    for col, texto in encabezados.items():
        celda = par[f"{col}{FILA_PAR_ENC}"]
        celda.value, celda.font, celda.fill, celda.alignment, celda.border = texto, enc_font, enc_fill, centro, borde
    for k, m in enumerate(medidores):
        f = FILA_PAR_ENC + 1 + k
        for col, valor in (("B", m["clave"]), ("C", m["nombre"]), ("D", m["area"]), ("E", m["inquilino"]),
                           ("L", m["referencia"])):
            par[f"{col}{f}"] = valor
            par[f"{col}{f}"].border = borde
        par[f"L{f}"].number_format = miles
    for col, ancho in {"A": 3, "B": 24, "C": 30, "D": 18, "E": 28, "F": 16, "L": 18}.items():
        par.column_dimensions[col].width = ancho
    par.sheet_view.showGridLines = False

    # ---------------- Captura
    ultima = _letra(2 + n)                    # columna del último medidor
    col_capt = _letra(3 + n)
    cap["B2"] = f"Captura de lecturas · {proyecto} · {anio}"
    cap["B2"].font = titulo
    cap["B3"] = "Lecturas al cierre de cada bimestre, en m³ completos. La plataforma Lecturas de agua escribe aquí."
    cap["B3"].font = sub

    def encabezado(fila, extra=None):
        cap[f"B{fila}"] = "Bimestre"
        for k, m in enumerate(medidores):
            cap[f"{_letra(3 + k)}{fila}"] = m["clave"]
        if extra:
            cap[f"{col_capt}{fila}"] = extra
        for j in range(2, 3 + n + (1 if extra else 0)):
            c = cap[f"{_letra(j)}{fila}"]
            c.font, c.fill, c.alignment, c.border = enc_font, enc_fill, centro, borde

    encabezado(FILA_ENC, "Capturadas")
    cap[f"B{FILA_CIERRE}"] = f"Cierre {int(anio) - 1}"
    for k, m in enumerate(medidores):
        c = cap[f"{_letra(3 + k)}{FILA_CIERRE}"]
        c.value, c.number_format, c.fill, c.border = m["cierre"], miles, cierre_fill, borde
    cap[f"B{FILA_CIERRE}"].border = borde
    for i, b in enumerate(BIMESTRES):
        f = FILA_CIERRE + 1 + i
        cap[f"B{f}"] = b
        cap[f"B{f}"].border = borde
        for k in range(n):
            c = cap[f"{_letra(3 + k)}{f}"]
            c.number_format, c.fill, c.border = miles, captura_fill, borde
        cap[f"{col_capt}{f}"] = f"=COUNT(C{f}:{ultima}{f})&\" de {n}\""
        cap[f"{col_capt}{f}"].alignment = centro
        cap[f"{col_capt}{f}"].border = borde
    fila_man_titulo = FILA_MAN_ENC - 1
    cap[f"B{fila_man_titulo}"] = "Lecturas iniciales manuales: solo si se cambió el medidor en ese bimestre"
    cap[f"B{fila_man_titulo}"].font = Font(name="Arial", size=11, bold=True, color=NAVY)
    encabezado(FILA_MAN_ENC)
    for i, b in enumerate(BIMESTRES):
        f = FILA_MAN_ENC + 1 + i
        cap[f"B{f}"] = b
        cap[f"B{f}"].border = borde
        for k in range(n):
            c = cap[f"{_letra(3 + k)}{f}"]
            c.number_format, c.border = miles, borde
    entero = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                            error="Escribe la lectura en m³ completos, sin decimales.", errorTitle="Lectura no válida")
    cap.add_data_validation(entero)
    entero.add(f"C{FILA_CIERRE}:{ultima}{FILA_CIERRE + 6}")
    entero.add(f"C{FILA_MAN_ENC + 1}:{ultima}{FILA_MAN_ENC + 6}")
    cap.column_dimensions["A"].width = 3
    cap.column_dimensions["B"].width = 16
    for k in range(n + 1):
        cap.column_dimensions[_letra(3 + k)].width = 12
    cap.freeze_panes = f"C{FILA_ENC + 1}"
    cap.sheet_view.showGridLines = False

    # ---------------- Calculo
    cal["B2"] = f"Consumo y alertas · {proyecto} · {anio}"
    cal["B2"].font = titulo
    cal["B3"] = "Se calcula solo a partir de Captura y Parametros; no se edita."
    cal["B3"].font = sub
    f_cons_enc, f_alert_enc = 5, 14
    for fila, texto in ((f_cons_enc - 1, "Consumo del bimestre (m³)"), (f_alert_enc - 1, "Alerta")):
        cal[f"B{fila}"] = texto
        cal[f"B{fila}"].font = Font(name="Arial", size=11, bold=True, color=NAVY)
    total_col = _letra(3 + n)
    for fila in (f_cons_enc, f_alert_enc):
        cal[f"B{fila}"] = "Bimestre"
        for k, m in enumerate(medidores):
            cal[f"{_letra(3 + k)}{fila}"] = m["clave"]
        if fila == f_cons_enc:
            cal[f"{total_col}{fila}"] = "Total"
        for j in range(2, 3 + n + (1 if fila == f_cons_enc else 0)):
            c = cal[f"{_letra(j)}{fila}"]
            c.font, c.fill, c.alignment, c.border = enc_font, enc_fill, centro, borde
    for i, b in enumerate(BIMESTRES):
        fc, fa = f_cons_enc + 1 + i, f_alert_enc + 1 + i
        r_cap, r_man = FILA_CIERRE + 1 + i, FILA_MAN_ENC + 1 + i
        cal[f"B{fc}"] = b
        cal[f"B{fa}"] = b
        for k, m in enumerate(medidores):
            L = _letra(3 + k)
            fin = f"Captura!{L}{r_cap}"
            man = f"Captura!{L}{r_man}"
            rango = f"Captura!{L}${FILA_CIERRE}:{L}{r_cap - 1}"
            inicial = f'IF({man}<>"",{man},LOOKUP(2,1/({rango}<>""),{rango}))'
            cal[f"{L}{fc}"] = f'=IFERROR(IF({fin}="","",{fin}-{inicial}),"")'
            cal[f"{L}{fc}"].number_format = miles
            cal[f"{L}{fc}"].border = borde
            ref = f"Parametros!$L${FILA_PAR_ENC + 1 + k}"
            base = f"IFERROR(AVERAGE({L}${f_cons_enc + 1}:{L}{fc - 1}),{ref})" if i else ref
            cons = f"{L}{fc}"
            cal[f"{L}{fa}"] = (f'=IF({cons}="","Sin lectura",IF({cons}<0,"Error",IF(AND({base}>0,'
                               f'ABS({cons}/{base}-1)>Parametros!$C$8,ABS({cons}-{base})>Parametros!$C$10),'
                               f'"Revisar","OK")))')
            cal[f"{L}{fa}"].alignment = centro
            cal[f"{L}{fa}"].border = borde
        cal[f"{total_col}{fc}"] = f"=SUM(C{fc}:{ultima}{fc})"
        cal[f"{total_col}{fc}"].number_format = miles
        cal[f"{total_col}{fc}"].font = Font(name="Arial", size=10, bold=True)
        for col in ("B",):
            cal[f"{col}{fc}"].border = borde
            cal[f"{col}{fa}"].border = borde
    cal.column_dimensions["A"].width = 3
    cal.column_dimensions["B"].width = 16
    for k in range(n + 1):
        cal.column_dimensions[_letra(3 + k)].width = 12
    cal.sheet_view.showGridLines = False

    grafica = BarChart()
    grafica.type = "col"
    grafica.title = "Consumo total por bimestre (m³)"
    grafica.y_axis.title = "m³"
    grafica.add_data(Reference(cal, min_col=3 + n, min_row=f_cons_enc, max_row=f_cons_enc + 6), titles_from_data=True)
    grafica.set_categories(Reference(cal, min_col=2, min_row=f_cons_enc + 1, max_row=f_cons_enc + 6))
    grafica.legend = None
    grafica.height, grafica.width = 7.5, 16
    grafica.series[0].graphicalProperties.solidFill = NAVY
    cal.add_chart(grafica, f"B{f_alert_enc + 9}")

    wb.calculation.fullCalcOnLoad = True
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta
