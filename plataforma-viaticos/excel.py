# -*- coding: utf-8 -*-
"""Excel de comprobación de viáticos: desglosado por renglón, concepto, día e impuesto, y explicado en la hoja Guía.

Las fórmulas se escriben con su valor ya calculado: el archivo muestra los totales aunque Excel lo abra en
Vista protegida (archivos de OneDrive o de correo) y, al editar el Detalle, todo se recalcula.
"""
from __future__ import annotations

import datetime as dt
import socket
from pathlib import Path

import xlsxwriter
from xlsxwriter.utility import xl_rowcol_to_cell as celda, xl_col_to_name as col

import nucleo

NAVY, NAVY9, NAVY7 = "#142D4E", "#0C1C33", "#1F3D63"
AMARILLO, GRIS, LINEA, LINEA2, SUAVE = "#FFC400", "#AEB7C2", "#E0E1E2", "#C9D0D8", "#F4F6F9"
OK, AVISO, ERROR = "#3F7A2A", "#8A6400", "#B3261E"
FUENTE = "Arial"
MONEDA = '"$"#,##0.00;[Red]-"$"#,##0.00;"–"'
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# Detalle: (encabezado, ancho, explicación). La explicación aparece al pasar el mouse y en la hoja Guía.
COLUMNAS = [
    ("Renglón", 9, "Número consecutivo del gasto. Un comprobante puede tener varios renglones (por ejemplo, la cena y su propina)."),
    ("Comprobante", 13, "Número del comprobante del que sale el gasto. Es el mismo número con el que empieza el nombre del archivo en la carpeta «comprobantes»."),
    ("Fecha", 12, "Fecha de emisión de la factura o ticket."),
    ("Día del viaje", 12, "Qué día del viaje fue: Día 1 es la fecha de salida. «Antes» o «Después» si la factura cae fuera del periodo."),
    ("Concepto", 19, "Tipo de gasto (hospedaje, alimentos, vuelo, etc.). La hoja Guía explica qué incluye cada uno."),
    ("Proveedor", 30, "Quién emitió el comprobante."),
    ("RFC del proveedor", 16, "RFC de quien emitió la factura."),
    ("Folio", 16, "Serie y folio de la factura o número del ticket."),
    ("Tipo de IVA", 13, "IVA 16 % (general), IVA 8 % (frontera), IVA 0 % (sin IVA o exento) o No deducible."),
    ("Subtotal", 13, "Importe antes de impuestos, tal como aparece en la factura (ya sin descuentos)."),
    ("Base gravable", 13, "Importe sobre el que se calcula el IVA. Es igual al subtotal, salvo en gasolina, donde se obtiene del IVA desglosado."),
    ("IVA", 12, "IVA del renglón. Es acreditable para la empresa si el tipo es 16 % u 8 % y la factura está a su nombre."),
    ("IEPS", 11, "Impuesto especial a la gasolina: diferencia entre el subtotal y la base gravable."),
    ("ISH", 11, "Impuesto sobre hospedaje (estatal). Se cobra en las facturas de hotel."),
    ("TUA / otros", 12, "Tarifa de uso de aeropuerto y otros cargos o impuestos locales del comprobante."),
    ("Total", 14, "Lo que se pagó en el renglón: Subtotal + IVA + ISH + TUA / otros."),
    ("¿Deducible?", 12, "«Sí» si el gasto se puede deducir; «No» para propinas y gastos sin factura válida."),
    ("Folio fiscal (UUID)", 38, "Identificador único de la factura ante el SAT. Sirve para verificarla en el portal del SAT."),
    ("Cómo se leyó", 28, "XML del CFDI (exacto), texto del PDF, u OCR de Windows para PDF escaneados y fotos. «QR del SAT» indica que el total se verificó con el código QR."),
    ("Verificación", 24, "Si el total registrado cuadra con el de la factura (XML o QR del SAT), si se revisó a mano o si quedó pendiente."),
    ("Archivo", 46, "Archivo original del comprobante, dentro de la carpeta «comprobantes». Clic para abrirlo."),
    ("Observaciones", 60, "Notas de la revisión y avisos del lector de facturas."),
]
C = {nombre: i for i, (nombre, _, _) in enumerate(COLUMNAS)}

TERMINOS = [
    ("Subtotal", "Importe antes de impuestos."),
    ("Base gravable", "Importe sobre el que se calcula el IVA."),
    ("IVA acreditable", "IVA al 16 % y al 8 % de facturas a nombre de la empresa. La empresa lo puede recuperar en su declaración."),
    ("IEPS", "Impuesto especial sobre producción y servicios. En viáticos aparece en la gasolina."),
    ("ISH", "Impuesto sobre hospedaje. Lo cobra cada estado en las facturas de hotel."),
    ("TUA", "Tarifa de uso de aeropuerto. Viene en los boletos de avión y no lleva IVA."),
    ("No deducible", "Gasto que la empresa paga pero no puede deducir, como las propinas."),
    ("Folio", "Serie y número que el proveedor le da a su factura."),
    ("Folio fiscal (UUID)", "Identificador único que el SAT asigna a cada factura electrónica."),
    ("QR del SAT", "Código impreso en la factura con el RFC del emisor, el del receptor y el total exacto. La plataforma lo usa para verificar el total."),
    ("Verificado", "El total registrado coincide con el del XML o el del QR del SAT."),
    ("Anticipo", "Dinero que la empresa entregó al colaborador antes del viaje."),
    ("Diferencia", "Anticipo menos lo gastado. Positiva: el colaborador devuelve el sobrante. Negativa: la empresa le reembolsa la diferencia."),
]


def _f(wb, **kw):
    base = {"font_name": FUENTE, "font_size": 10, "font_color": "#1E2633", "valign": "vcenter"}
    base.update(kw)
    return wb.add_format(base)


def _fecha_larga(d: dt.date | None) -> str:
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}" if d else "—"


def _valor_excel(v):
    return v if v is not None else ""


def generar(comp: dict, calc: dict, ruta: Path, usuario: str = "", rfc_empresa: str = "") -> Path:
    """Escribe el Excel y devuelve su ruta."""
    comprobantes = calc["comprobantes"]
    renglones = [(c, f) for c in comprobantes for f in c.get("filas", [])]
    if not renglones:
        raise ValueError("Agrega al menos un comprobante antes de generar el Excel.")
    d1, d2 = nucleo.fecha(comp.get("del")), nucleo.fecha(comp.get("al"))

    wb = xlsxwriter.Workbook(str(ruta), {"strings_to_numbers": False, "strings_to_urls": False})
    wb.set_properties({"title": f"Comprobación de viáticos · {comp.get('colaborador')} · {comp.get('destino')}",
                       "author": usuario or "MEOR Hub", "company": "Operadora Meor, S.A. de C.V.",
                       "comments": "Generado por la plataforma Viáticos de MEOR Hub"})
    wb.set_calc_mode("auto")
    F = _formatos(wb)

    ws_res = wb.add_worksheet("Resumen")
    ws_det = wb.add_worksheet("Detalle")
    ws_con = wb.add_worksheet("Por concepto")
    ws_dia = wb.add_worksheet("Por día")
    ws_imp = wb.add_worksheet("Impuestos")
    ws_cmp = wb.add_worksheet("Comprobantes")
    ws_gui = wb.add_worksheet("Guía")
    for ws in (ws_res, ws_det, ws_con, ws_dia, ws_imp, ws_cmp, ws_gui):
        ws.hide_gridlines(2)
        ws.set_paper(1)
        ws.set_margins(left=0.4, right=0.4, top=0.6, bottom=0.6)
        ws.set_footer(f"&L&8MEOR · Comprobación de viáticos · {comp.get('colaborador', '')}&R&8Página &P de &N")
    ws_res.activate()

    rng = _detalle(ws_det, F, comp, renglones, d1, d2)
    _resumen(wb, ws_res, F, comp, calc, rng, d1, d2, usuario, rfc_empresa)
    _por_concepto(ws_con, F, comp, calc, rng)
    _por_dia(ws_dia, F, comp, calc, rng, d1, d2)
    _impuestos(ws_imp, F, comp, calc, rng)
    _comprobantes(ws_cmp, F, comp, comprobantes, rng)
    _guia(ws_gui, F, comp)
    wb.close()
    return ruta


# ---------------------------------------------------------------- formatos
def _formatos(wb) -> dict:
    borde = {"border": 1, "border_color": LINEA}
    return {
        "banda": _f(wb, bg_color=NAVY, font_color="#FFFFFF", bold=True, font_size=18, indent=1),
        "banda_sub": _f(wb, bg_color=NAVY, font_color="#C9D3E0", font_size=10, indent=1),
        "regla": _f(wb, bg_color=AMARILLO),
        "ceja": _f(wb, bold=True, font_size=9, font_color="#5B6573", indent=0),
        "titulo": _f(wb, bold=True, font_size=13, font_color=NAVY),
        "texto": _f(wb, text_wrap=True, valign="top"),
        "texto_gris": _f(wb, text_wrap=True, valign="top", font_color="#5B6573", font_size=9),
        "etiqueta": _f(wb, font_color="#5B6573", font_size=9, **borde, bg_color=SUAVE, indent=1, text_wrap=True),
        "valor": _f(wb, bold=True, **borde, indent=1, text_wrap=True),
        "valor_dinero": _f(wb, bold=True, **borde, num_format=MONEDA, align="left", indent=1),
        "kpi_etq": _f(wb, font_color="#5B6573", font_size=9, bg_color=SUAVE, top=1, left=1, right=1, border_color=LINEA, indent=1),
        "kpi_val": _f(wb, bold=True, font_size=18, font_color=NAVY, num_format=MONEDA, bg_color=SUAVE, left=1, right=1, border_color=LINEA, align="left", indent=1),
        "kpi_nota": _f(wb, font_color="#5B6573", font_size=8, bg_color=SUAVE, bottom=1, left=1, right=1, border_color=LINEA, text_wrap=True, valign="top", indent=1),
        "enc": _f(wb, bold=True, font_color="#FFFFFF", bg_color=NAVY, text_wrap=True, align="left", valign="vcenter", border=1, border_color=NAVY7),
        "enc_num": _f(wb, bold=True, font_color="#FFFFFF", bg_color=NAVY, text_wrap=True, align="right", valign="vcenter", border=1, border_color=NAVY7),
        "c": _f(wb, **borde),
        "c_wrap": _f(wb, **borde, text_wrap=True),
        "c_centro": _f(wb, **borde, align="center"),
        "c_fecha": _f(wb, **borde, num_format="dd/mm/yyyy", align="center"),
        "c_dinero": _f(wb, **borde, num_format=MONEDA),
        "c_pct": _f(wb, **borde, num_format="0.0%"),
        "c_link": _f(wb, **borde, font_color=NAVY7, underline=1),
        "c_mono": _f(wb, **borde, font_name="Consolas", font_size=9),
        "tot": _f(wb, bold=True, top=2, top_color=NAVY, bottom=1, bottom_color=LINEA, bg_color=SUAVE),
        "tot_centro": _f(wb, bold=True, top=2, top_color=NAVY, bottom=1, bottom_color=LINEA, bg_color=SUAVE, align="center"),
        "tot_dinero": _f(wb, bold=True, top=2, top_color=NAVY, bottom=1, bottom_color=LINEA, bg_color=SUAVE, num_format=MONEDA),
        "tot_pct": _f(wb, bold=True, top=2, top_color=NAVY, bottom=1, bottom_color=LINEA, bg_color=SUAVE, num_format="0.0%"),
        "ok": _f(wb, font_color=OK, bold=True),
        "aviso": _f(wb, font_color=AVISO, bold=True),
        "frase_ok": _f(wb, bold=True, font_size=12, font_color=OK, text_wrap=True, valign="top"),
        "frase_aviso": _f(wb, bold=True, font_size=12, font_color=AVISO, text_wrap=True, valign="top"),
        "firma": _f(wb, top=1, top_color="#1E2633", align="center", font_size=9, valign="top"),
        "firma_nombre": _f(wb, align="center", bold=True, valign="bottom"),
        "link": _f(wb, font_color=NAVY7, underline=1),
        "guia_t": _f(wb, bold=True, font_size=12, font_color=NAVY, bottom=2, bottom_color=AMARILLO),
        "guia_k": _f(wb, bold=True, text_wrap=True, valign="top", border=1, border_color=LINEA, bg_color=SUAVE, indent=1),
        "guia_v": _f(wb, text_wrap=True, valign="top", border=1, border_color=LINEA, indent=1),
    }


def _banda(ws, F, titulo: str, subtitulo: str, ultima_col: int) -> None:
    ws.set_row(0, 34)
    ws.set_row(1, 20)
    ws.set_row(2, 3)
    ws.merge_range(0, 0, 0, ultima_col, titulo, F["banda"])
    ws.merge_range(1, 0, 1, ultima_col, subtitulo, F["banda_sub"])
    ws.write_blank(2, 0, None, F["regla"])
    ws.write_blank(2, 1, None, F["regla"])


# ---------------------------------------------------------------- Detalle
def _detalle(ws, F, comp, renglones, d1, d2) -> dict:
    cab = 4
    _banda(ws, F, "Detalle de gastos", f"{comp.get('colaborador')} · {comp.get('destino')} · un renglón por cada gasto. "
                                        "Pasa el mouse sobre un encabezado para ver qué significa.", len(COLUMNAS) - 1)
    for i, (_, ancho, _) in enumerate(COLUMNAS):
        ws.set_column(i, i, ancho)
    primera, ultima = cab + 1, cab + len(renglones)
    total_col = C["Total"]
    columnas_tabla = []
    for nombre, _, _ in COLUMNAS:
        opciones = {"header": nombre, "header_format": F["enc_num" if nombre in ("Subtotal", "Base gravable", "IVA", "IEPS", "ISH", "TUA / otros", "Total") else "enc"]}
        columnas_tabla.append(opciones)
    sumas = {}
    for nombre in ("Subtotal", "Base gravable", "IVA", "IEPS", "ISH", "TUA / otros", "Total"):
        i = C[nombre]
        clave = {"Subtotal": "subtotal", "Base gravable": "_base", "IVA": "_iva", "IEPS": "_ieps", "ISH": "ish", "TUA / otros": "tua", "Total": "_total"}[nombre]
        sumas[nombre] = round(sum(float(f.get(clave) or 0) for _, f in renglones), 2)
        columnas_tabla[i].update(total_function="sum", total_value=sumas[nombre], format=F["c_dinero"])
    columnas_tabla[0]["total_string"] = "Total"
    ws.add_table(cab, 0, ultima + 1, len(COLUMNAS) - 1, {
        "name": "Detalle", "columns": columnas_tabla, "total_row": True, "style": "Table Style Light 1", "autofilter": True})
    ws.set_row(cab, 32)
    for i, (nombre, _, explicacion) in enumerate(COLUMNAS):
        ws.write_comment(cab, i, f"{nombre}: {explicacion}", {"x_scale": 2.2, "y_scale": 1.1, "author": "MEOR Hub"})

    for n, (c, f) in enumerate(renglones, 1):
        r = cab + n
        ff = nucleo.fecha(f.get("fecha") or c.get("fecha"))
        if ff and d1 and ff < d1:
            dia = "Antes"
        elif ff and d2 and ff > d2:
            dia = "Después"
        else:
            dia = f"Día {f['_dia']}" if f.get("_dia") else "—"
        ws.write_number(r, C["Renglón"], n, F["c_centro"])
        ws.write_number(r, C["Comprobante"], c["numero"], F["c_centro"])
        if ff:
            ws.write_datetime(r, C["Fecha"], dt.datetime.combine(ff, dt.time()), F["c_fecha"])
        else:
            ws.write_string(r, C["Fecha"], "Sin fecha", F["c_centro"])
        ws.write_string(r, C["Día del viaje"], dia, F["c_centro"])
        ws.write_string(r, C["Concepto"], f.get("concepto") or "Otros", F["c"])
        ws.write_string(r, C["Proveedor"], f.get("proveedor") or c.get("proveedor") or "", F["c"])
        ws.write_string(r, C["RFC del proveedor"], c.get("emisor_rfc") or "", F["c_mono"])
        ws.write_string(r, C["Folio"], c.get("folio") or "", F["c"])
        ws.write_string(r, C["Tipo de IVA"], f.get("tasa") or "", F["c"])
        for nombre, clave in (("Subtotal", "subtotal"), ("Base gravable", "_base"), ("IVA", "_iva"), ("IEPS", "_ieps"), ("ISH", "ish"), ("TUA / otros", "tua")):
            ws.write_number(r, C[nombre], float(f.get(clave) or 0), F["c_dinero"])
        fila = r + 1
        formula = f"={col(C['Subtotal'])}{fila}+{col(C['IVA'])}{fila}+{col(C['ISH'])}{fila}+{col(C['TUA / otros'])}{fila}"
        ws.write_formula(r, total_col, formula, F["c_dinero"], f["_total"])
        ws.write_string(r, C["¿Deducible?"], "Sí" if f.get("_deducible") else "No", F["c_centro"])
        ws.write_string(r, C["Folio fiscal (UUID)"], c.get("uuid") or "", F["c_mono"])
        ws.write_string(r, C["Cómo se leyó"], c.get("metodo") or "", F["c"])
        ws.write_string(r, C["Verificación"], _verificacion(c), F["c"])
        if c.get("archivo"):
            ws.write_url(r, C["Archivo"], "external:comprobantes\\" + c["archivo"], F["c_link"], c["archivo"], "Abrir el comprobante")
        else:
            ws.write_string(r, C["Archivo"], "", F["c"])
        ws.write_string(r, C["Observaciones"], _observaciones(c), F["c_wrap"])
    ws.freeze_panes(cab + 1, 2)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)
    ws.repeat_rows(cab)
    ws.print_area(0, 0, ultima + 1, C["¿Deducible?"])      # al imprimir: hasta «¿Deducible?»; el resto está en Comprobantes
    ws.conditional_format(primera, C["¿Deducible?"], ultima, C["¿Deducible?"],
                          {"type": "cell", "criteria": "==", "value": '"No"', "format": F["aviso"]})
    ws.conditional_format(primera, C["Verificación"], ultima, C["Verificación"],
                          {"type": "text", "criteria": "begins with", "value": "Pendiente", "format": F["aviso"]})
    ws.conditional_format(primera, C["Verificación"], ultima, C["Verificación"],
                          {"type": "text", "criteria": "begins with", "value": "Cuadra", "format": F["ok"]})

    def rango(nombre):
        return f"Detalle!${col(C[nombre])}${primera + 1}:${col(C[nombre])}${ultima + 1}"
    return {"rango": rango, "primera": primera, "ultima": ultima, "sumas": sumas}


def _verificacion(c: dict) -> str:
    if c.get("_verificado"):
        return "Cuadra con el XML" if c.get("fuente_total") == "XML" else "Cuadra con el QR del SAT"
    if c.get("revisado"):
        return "Revisado a mano"
    return "Pendiente de revisar"


def _observaciones(c: dict) -> str:
    partes = []
    if c.get("nota"):
        partes.append(c["nota"])
    partes += c.get("_incidencias") or []
    if c.get("revisado") and c.get("_incidencias"):
        partes.insert(0, "Revisado y confirmado en la plataforma.")
    return " ".join(partes)


# ---------------------------------------------------------------- Resumen
def _resumen(wb, ws, F, comp, calc, rng, d1, d2, usuario, rfc_empresa) -> None:
    R = rng["rango"]
    ws.set_column(0, 0, 2)
    ws.set_column(1, 8, 15.5)
    ws.set_column(9, 9, 2)
    hoy = dt.date.today()
    ws.set_row(0, 34)
    ws.set_row(1, 20)
    ws.set_row(2, 3)
    ws.merge_range(0, 1, 0, 8, "Comprobación de viáticos", F["banda"])
    ws.merge_range(1, 1, 1, 8, f"Operadora Meor, S.A. de C.V. · Generada el {_fecha_larga(hoy)}", F["banda_sub"])
    ws.write_blank(0, 0, None, F["banda"])
    ws.write_blank(1, 0, None, F["banda_sub"])
    ws.write_blank(2, 1, None, F["regla"])

    ws.write_string(4, 1, "DATOS DEL VIAJE", F["ceja"])
    dias = calc.get("dias")
    periodo = f"{_fecha_larga(d1)} al {_fecha_larga(d2)}" + (f" ({dias} día{'s' if dias != 1 else ''})" if dias else "")
    pares = [
        ("Colaborador", comp.get("colaborador") or "—", "Destino", comp.get("destino") or "—"),
        ("Periodo", periodo, "Motivo del viaje", comp.get("motivo") or "—"),
        ("Proyecto o inmueble", comp.get("proyecto") or "—", "Anticipo entregado", calc["anticipo"]),
        ("Comprobantes", f"{len(calc['comprobantes'])} · {calc['verificados']} verificados con XML o QR del SAT",
         "Elaboró", usuario or "—"),
    ]
    for i, (k1, v1, k2, v2) in enumerate(pares):
        r = 5 + i
        ws.set_row(r, 30)
        ws.write_string(r, 1, k1, F["etiqueta"])
        ws.merge_range(r, 2, r, 4, v1, F["valor"])
        ws.write_string(r, 5, k2, F["etiqueta"])
        if isinstance(v2, (int, float)):
            ws.merge_range(r, 6, r, 8, "", F["valor_dinero"])
            ws.write_number(r, 6, v2, F["valor_dinero"])
        else:
            ws.merge_range(r, 6, r, 8, v2 if v2 is not None else "Sin anticipo", F["valor"])

    # Indicadores
    ws.write_string(10, 1, "RESULTADO", F["ceja"])
    ws.set_row(11, 18)
    ws.set_row(12, 30)
    ws.set_row(13, 30)
    kpis = [
        ("Total comprobado", f"=SUM({R('Total')})", calc["total"], "Todo lo que se pagó en el viaje, con impuestos."),
        ("Deducible", f'=SUMIFS({R("Total")},{R("¿Deducible?")},"Sí")', calc["deducible"], "Gastos con factura que la empresa puede deducir."),
        ("No deducible", f'=SUMIFS({R("Total")},{R("¿Deducible?")},"No")', calc["no_deducible"], "Propinas y gastos sin factura válida."),
        ("IVA acreditable", f'=SUMIFS({R("IVA")},{R("Tipo de IVA")},"IVA 16%")+SUMIFS({R("IVA")},{R("Tipo de IVA")},"IVA 8%")',
         calc["iva_acreditable"], "IVA al 16 % y 8 % que la empresa puede recuperar."),
    ]
    for i, (etq, formula, valor, nota) in enumerate(kpis):
        c0 = 1 + i * 2
        ws.merge_range(11, c0, 11, c0 + 1, etq, F["kpi_etq"])
        ws.merge_range(12, c0, 12, c0 + 1, "", F["kpi_val"])
        ws.write_formula(12, c0, formula, F["kpi_val"], valor)
        ws.merge_range(13, c0, 13, c0 + 1, nota, F["kpi_nota"])
    celda_total = celda(12, 1, row_abs=True, col_abs=True)

    # Anticipo contra lo gastado
    ws.write_string(15, 1, "ANTICIPO CONTRA LO GASTADO", F["ceja"])
    ws.set_row(16, 30)
    anticipo = calc["anticipo"]
    ws.write_string(16, 1, "Anticipo", F["etiqueta"])
    ws.write(16, 2, anticipo if anticipo is not None else 0, F["valor_dinero"])
    ws.write_string(16, 3, "Gastado", F["etiqueta"])
    ws.write_formula(16, 4, f"={celda_total}", F["valor_dinero"], calc["total"])
    ws.write_string(16, 5, "Diferencia", F["etiqueta"])
    dif = (anticipo or 0) - calc["total"]
    ws.write_formula(16, 6, "=C17-E17", F["valor_dinero"], round(dif, 2))
    ws.set_row(17, 34)
    if anticipo is None:
        frase, fmt = f"No se registró anticipo: la empresa reembolsa al colaborador el total de ${calc['total']:,.2f}.", F["frase_aviso"]
    elif abs(dif) < 0.005:
        frase, fmt = "El gasto cuadra exactamente con el anticipo. No hay nada que devolver ni que reembolsar.", F["frase_ok"]
    elif dif > 0:
        frase, fmt = f"Sobraron ${dif:,.2f} del anticipo: el colaborador los devuelve a la empresa.", F["frase_ok"]
    else:
        frase, fmt = f"Se gastaron ${-dif:,.2f} más que el anticipo: la empresa los reembolsa al colaborador.", F["frase_aviso"]
    ws.merge_range(17, 1, 17, 8, frase, fmt)

    # En qué se gastó
    ws.write_string(19, 1, "EN QUÉ SE GASTÓ", F["ceja"])
    enc = ["Concepto", "Comprobantes", "Subtotal", "IVA", "ISH, TUA e IEPS", "No deducible", "Total", "% del total"]
    ws.set_row(20, 30)
    for i, e in enumerate(enc):
        ws.write_string(20, 1 + i, e, F["enc" if i < 2 else "enc_num"])
    conceptos = sorted(calc["por_concepto"], key=lambda x: -x["total"])
    r0 = 21
    for i, pc in enumerate(conceptos):
        r = r0 + i
        k = celda(r, 1)
        ws.write_string(r, 1, pc["concepto"], F["c"])
        ws.write_number(r, 2, pc["comprobantes"], F["c_centro"])
        ws.write_formula(r, 3, f"=SUMIFS({R('Subtotal')},{R('Concepto')},{k})", F["c_dinero"], pc["subtotal"])
        ws.write_formula(r, 4, f"=SUMIFS({R('IVA')},{R('Concepto')},{k})", F["c_dinero"], pc["iva"])
        ws.write_formula(r, 5, f"=SUMIFS({R('ISH')},{R('Concepto')},{k})+SUMIFS({R('TUA / otros')},{R('Concepto')},{k})",
                         F["c_dinero"], round(pc["ish"] + pc["tua"], 2))
        ws.write_formula(r, 6, f'=SUMIFS({R("Total")},{R("Concepto")},{k},{R("¿Deducible?")},"No")', F["c_dinero"], pc["no_deducible"])
        ws.write_formula(r, 7, f"=SUMIFS({R('Total')},{R('Concepto')},{k})", F["c_dinero"], pc["total"])
        ws.write_formula(r, 8, f"=IF({celda_total}=0,0,{celda(r, 7)}/{celda_total})", F["c_pct"], pc["porcentaje"])
    rt = r0 + len(conceptos)
    ws.write_string(rt, 1, "Total", F["tot"])
    ws.write_number(rt, 2, len(calc["comprobantes"]), F["tot_centro"])
    for c in range(3, 8):
        ws.write_formula(rt, c, f"=SUM({celda(r0, c)}:{celda(rt - 1, c)})", F["tot_dinero"],
                         round(sum([pc["subtotal"], pc["iva"], pc["ish"] + pc["tua"], pc["no_deducible"], pc["total"]][c - 3] for pc in conceptos), 2))
    ws.write_formula(rt, 8, f"=IF({celda_total}=0,0,{celda(rt, 7)}/{celda_total})", F["tot_pct"], 1 if calc["total"] else 0)
    if conceptos:
        ws.conditional_format(r0, 8, rt - 1, 8, {"type": "data_bar", "bar_color": NAVY, "bar_solid": True, "min_type": "num", "min_value": 0,
                                                  "max_type": "num", "max_value": 1, "bar_border_color": NAVY})
        grafica = wb.add_chart({"type": "bar"})
        grafica.add_series({
            "name": "Total por concepto",
            "categories": ["Resumen", r0, 1, rt - 1, 1], "values": ["Resumen", r0, 7, rt - 1, 7],
            "fill": {"color": NAVY}, "border": {"none": True}, "gap": 60,
            "data_labels": {"value": True, "num_format": '"$"#,##0', "font": {"name": FUENTE, "size": 9, "color": "#1E2633"}},
        })
        grafica.set_title({"name": "Total por concepto", "name_font": {"name": FUENTE, "size": 11, "bold": True, "color": NAVY}})
        grafica.set_legend({"none": True})
        # En una gráfica de barras horizontales, x es el eje de importes y y el de conceptos.
        grafica.set_x_axis({"visible": False, "major_gridlines": {"visible": False}, "min": 0})
        grafica.set_y_axis({"reverse": True, "num_font": {"name": FUENTE, "size": 9, "color": "#1E2633"}, "line": {"color": LINEA2},
                            "major_tick_mark": "none"})
        grafica.set_chartarea({"border": {"color": LINEA}})
        grafica.set_size({"width": 860, "height": 60 + 34 * max(len(conceptos), 2)})
        ws.insert_chart(rt + 2, 1, grafica, {"x_offset": 2, "y_offset": 4})
    filas_grafica = int((60 + 34 * max(len(conceptos), 2)) / 20) + 3

    # Revisión y firmas
    rr = rt + 2 + filas_grafica
    ws.write_string(rr, 1, "ESTADO DE LA REVISIÓN", F["ceja"])
    revisados = sum(1 for c in calc["comprobantes"] if c.get("revisado") and not c.get("_verificado"))
    estado = [
        ("Comprobantes", len(calc["comprobantes"]), None),
        ("Verificados con XML o QR del SAT", calc["verificados"], F["ok"]),
        ("Revisados y confirmados a mano", revisados, None),
        ("Pendientes de revisar", calc["pendientes"], F["aviso"] if calc["pendientes"] else F["ok"]),
    ]
    for i, (k, v, fmt) in enumerate(estado):
        ws.merge_range(rr + 1 + i, 1, rr + 1 + i, 4, k, F["etiqueta"])
        ws.write_number(rr + 1 + i, 5, v, fmt or F["valor"])
    if rfc_empresa:
        ws.merge_range(rr + 5, 1, rr + 5, 8, f"Las facturas deben estar a nombre del RFC {rfc_empresa}. Las que no, aparecen señaladas en la hoja Comprobantes.", F["texto_gris"])

    rf = rr + 8
    ws.write_string(rf, 1, "FIRMAS", F["ceja"])
    ws.set_row(rf + 1, 46)
    for i, (rol, nombre) in enumerate((("Elaboró", usuario or ""), ("Revisó", ""), ("Autorizó", ""))):
        c0 = 1 + i * 3
        ws.merge_range(rf + 1, c0, rf + 1, c0 + 1, nombre, F["firma_nombre"])
        ws.merge_range(rf + 2, c0, rf + 2, c0 + 1, rol, F["firma"])
    ws.merge_range(rf + 4, 1, rf + 4, 8, "", F["link"])
    ws.write_url(rf + 4, 1, "internal:'Guía'!A1", F["link"], "¿Cómo leer este archivo? Consulta la hoja Guía")
    ws.set_row(rf + 5, 26)
    ws.merge_range(rf + 5, 1, rf + 5, 8, f"Generado por la plataforma Viáticos de MEOR Hub en {socket.gethostname()}. "
                                         "Para corregir un dato, edítalo en la plataforma y vuelve a generar el Excel.", F["texto_gris"])
    ws.fit_to_pages(1, 0)
    ws.print_area(0, 0, rf + 6, 9)


# ---------------------------------------------------------------- Por concepto
def _por_concepto(ws, F, comp, calc, rng) -> None:
    R = rng["rango"]
    _banda(ws, F, "Gasto por concepto", "Cuánto se gastó en cada tipo de gasto y qué incluye cada uno.", 10)
    anchos = [20, 52, 13, 14, 13, 12, 12, 13, 14, 15, 11]
    for i, a in enumerate(anchos):
        ws.set_column(i, i, a)
    enc = ["Concepto", "Qué incluye", "Comprobantes", "Subtotal", "IVA", "IEPS", "ISH", "TUA / otros", "No deducible", "Total", "% del total"]
    ws.set_row(4, 30)
    for i, e in enumerate(enc):
        ws.write_string(4, i, e, F["enc" if i < 3 else "enc_num"])
    conceptos = sorted(calc["por_concepto"], key=lambda x: -x["total"])
    tot = f"SUM({R('Total')})"
    for i, pc in enumerate(conceptos):
        r = 5 + i
        k = celda(r, 0)
        ws.set_row(r, 30)
        ws.write_string(r, 0, pc["concepto"], F["c"])
        ws.write_string(r, 1, pc["descripcion"], F["c_wrap"])
        ws.write_number(r, 2, pc["comprobantes"], F["c_centro"])
        for c, nombre, clave in ((3, "Subtotal", "subtotal"), (4, "IVA", "iva"), (5, "IEPS", "ieps"), (6, "ISH", "ish"), (7, "TUA / otros", "tua"), (9, "Total", "total")):
            ws.write_formula(r, c, f"=SUMIFS({R(nombre)},{R('Concepto')},{k})", F["c_dinero"], pc[clave])
        ws.write_formula(r, 8, f'=SUMIFS({R("Total")},{R("Concepto")},{k},{R("¿Deducible?")},"No")', F["c_dinero"], pc["no_deducible"])
        ws.write_formula(r, 10, f"=IF({tot}=0,0,{celda(r, 9)}/{tot})", F["c_pct"], pc["porcentaje"])
    rt = 5 + len(conceptos)
    ws.write_string(rt, 0, "Total", F["tot"])
    ws.write_blank(rt, 1, None, F["tot"])
    ws.write_number(rt, 2, len(calc["comprobantes"]), F["tot_centro"])
    claves = {3: "subtotal", 4: "iva", 5: "ieps", 6: "ish", 7: "tua", 8: "no_deducible", 9: "total"}
    for c, clave in claves.items():
        ws.write_formula(rt, c, f"=SUM({celda(5, c)}:{celda(rt - 1, c)})", F["tot_dinero"], round(sum(pc[clave] for pc in conceptos), 2))
    ws.write_formula(rt, 10, f"=IF({tot}=0,0,{celda(rt, 9)}/{tot})", F["tot_pct"], 1 if calc["total"] else 0)
    if conceptos:
        ws.conditional_format(5, 10, rt - 1, 10, {"type": "data_bar", "bar_color": NAVY, "bar_solid": True, "min_type": "num", "min_value": 0,
                                                   "max_type": "num", "max_value": 1})
    ws.write_string(rt + 2, 0, "Un comprobante puede aparecer en dos conceptos si se dividió (por ejemplo, hospedaje y alimentos en la misma factura de hotel).", F["texto_gris"])
    ws.freeze_panes(5, 1)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)


# ---------------------------------------------------------------- Por día
def _por_dia(ws, F, comp, calc, rng, d1, d2) -> None:
    R = rng["rango"]
    conceptos = [pc["concepto"] for pc in sorted(calc["por_concepto"], key=lambda x: -x["total"])]
    ultima = 2 + len(conceptos)
    _banda(ws, F, "Gasto por día", "El gasto de cada día del viaje, por concepto. Los días sin gasto aparecen en cero.", max(ultima, 4))
    ws.set_column(0, 0, 13)
    ws.set_column(1, 1, 14)
    ws.set_column(2, ultima, 15)
    ws.set_row(4, 30)
    for i, e in enumerate(["Fecha", "Día del viaje"] + conceptos + ["Total del día"]):
        ws.write_string(4, i, e, F["enc" if i < 2 else "enc_num"])
    fechas = []
    if d1 and d2:
        dia = d1
        while dia <= d2 and len(fechas) < 120:
            fechas.append(dia)
            dia += dt.timedelta(days=1)
    for k in calc["por_dia"]:
        f = nucleo.fecha(k)
        if f and f not in fechas:
            fechas.append(f)
    fechas.sort()
    r = 5
    for f in fechas:
        etiqueta = "Antes del viaje" if d1 and f < d1 else ("Después del viaje" if d2 and f > d2 else f"Día {(f - d1).days + 1}" if d1 else "")
        ws.write_datetime(r, 0, dt.datetime.combine(f, dt.time()), F["c_fecha"])
        ws.write_string(r, 1, etiqueta, F["c"])
        valores = calc["por_dia"].get(f.isoformat(), {})
        for j, k in enumerate(conceptos):
            ws.write_formula(r, 2 + j, f"=SUMIFS({R('Total')},{R('Fecha')},{celda(r, 0)},{R('Concepto')},{celda(4, 2 + j, row_abs=True)})",
                             F["c_dinero"], valores.get(k, 0.0))
        ws.write_formula(r, ultima, f"=SUM({celda(r, 2)}:{celda(r, ultima - 1)})", F["tot_dinero"], round(sum(valores.values()), 2))
        r += 1
    if "Sin fecha" in calc["por_dia"]:
        ws.write_string(r, 0, "Sin fecha", F["c_centro"])
        ws.write_string(r, 1, "Revisar", F["c"])
        valores = calc["por_dia"]["Sin fecha"]
        for j, k in enumerate(conceptos):
            ws.write_number(r, 2 + j, valores.get(k, 0.0), F["c_dinero"])
        ws.write_formula(r, ultima, f"=SUM({celda(r, 2)}:{celda(r, ultima - 1)})", F["tot_dinero"], round(sum(valores.values()), 2))
        r += 1
    ws.write_string(r, 0, "Total", F["tot"])
    ws.write_blank(r, 1, None, F["tot"])
    for j in range(len(conceptos) + 1):
        c = 2 + j
        valor = calc["total"] if j == len(conceptos) else next(pc["total"] for pc in calc["por_concepto"] if pc["concepto"] == conceptos[j])
        ws.write_formula(r, c, f"=SUM({celda(5, c)}:{celda(r - 1, c)})", F["tot_dinero"], valor)
    if r > 5 and conceptos:
        ws.conditional_format(5, 2, r - 1, ultima - 1, {"type": "2_color_scale", "min_color": "#FFFFFF", "max_color": "#C9D6E6"})
    ws.freeze_panes(5, 2)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)


# ---------------------------------------------------------------- Impuestos
def _impuestos(ws, F, comp, calc, rng) -> None:
    R = rng["rango"]
    d = calc["desglose"]
    _banda(ws, F, "Desglose de impuestos", "Bases, IVA acreditable y otros impuestos del viaje. Es el bloque que usa contabilidad.", 3)
    ws.set_column(0, 0, 30)
    ws.set_column(1, 1, 16)
    ws.set_column(2, 2, 56)
    ws.set_column(3, 3, 40)
    ws.set_row(4, 30)
    for i, e in enumerate(["Rubro", "Importe", "Qué es", "Tratamiento"]):
        ws.write_string(4, i, e, F["enc_num" if i == 1 else "enc"])
    tasa, nd = R("Tipo de IVA"), '"<>No deducible"'
    filas = [
        ("Base gravada al 16 %", f'=SUMIFS({R("Base gravable")},{tasa},"IVA 16%")', d["base16"],
         "Suma de las bases de los gastos con IVA al 16 %.", "Deducible."),
        ("IVA al 16 %", f'=SUMIFS({R("IVA")},{tasa},"IVA 16%")', d["iva16"],
         "IVA trasladado en las facturas con tasa general.", "IVA acreditable si la factura está a nombre de la empresa."),
        ("Base gravada al 8 %", f'=SUMIFS({R("Base gravable")},{tasa},"IVA 8%")', d["base8"],
         "Suma de las bases de los gastos en la región fronteriza.", "Deducible."),
        ("IVA al 8 %", f'=SUMIFS({R("IVA")},{tasa},"IVA 8%")', d["iva8"],
         "IVA trasladado con el estímulo fiscal de la frontera.", "IVA acreditable si la factura está a nombre de la empresa."),
        ("Tasa 0 % y exentos", f'=SUMIFS({R("Base gravable")},{tasa},"IVA 0%")', d["tasa0"],
         "Gastos sin IVA: tasa 0 %, exentos o no objeto del impuesto.", "Deducible, sin IVA que acreditar."),
        ("IEPS (gasolina)", f"=SUMIFS({R('IEPS')},{tasa},{nd})", d["ieps"],
         "Impuesto especial incluido en el precio de la gasolina.", "Forma parte del costo deducible."),
        ("ISH (hospedaje)", f"=SUMIFS({R('ISH')},{tasa},{nd})", d["ish"],
         "Impuesto estatal sobre hospedaje cobrado por los hoteles.", "Deducible como parte del hospedaje."),
        ("TUA y otros cargos", f"=SUMIFS({R('TUA / otros')},{tasa},{nd})", d["tua"],
         "Tarifa de uso de aeropuerto y otros cargos locales.", "Deducible, sin IVA."),
        ("No deducible", f'=SUMIFS({R("Total")},{tasa},"No deducible")', d["no_deducible"],
         "Propinas y gastos sin factura válida, con todo e impuestos.", "No deducible. Se paga, pero no se deduce."),
    ]
    for i, (k, formula, valor, que, trat) in enumerate(filas):
        r = 5 + i
        ws.set_row(r, 30)
        ws.write_string(r, 0, k, F["c"])
        ws.write_formula(r, 1, formula, F["c_dinero"], valor)
        ws.write_string(r, 2, que, F["c_wrap"])
        ws.write_string(r, 3, trat, F["c_wrap"])
    rt = 5 + len(filas)
    ws.write_string(rt, 0, "Total del desglose", F["tot"])
    ws.write_formula(rt, 1, f"=SUM(B6:B{rt})", F["tot_dinero"], d["total"])
    ws.write_string(rt, 2, "Debe ser igual al total del Detalle.", F["tot"])
    ws.write_blank(rt, 3, None, F["tot"])
    ws.write_string(rt + 1, 0, "Total del Detalle", F["c"])
    ws.write_formula(rt + 1, 1, f"=SUM({R('Total')})", F["c_dinero"], calc["total"])
    cuadra = abs(d["total"] - calc["total"]) < 0.01
    ws.write_formula(rt + 2, 0, f'=IF(ROUND(B{rt + 1}-B{rt + 2},2)=0,"Cuadra: el desglose y el detalle suman lo mismo.","No cuadra: revisa los renglones sin tipo de IVA.")',
                     F["ok"] if cuadra else F["aviso"],
                     "Cuadra: el desglose y el detalle suman lo mismo." if cuadra else "No cuadra: revisa los renglones sin tipo de IVA.")
    ws.write_string(rt + 4, 0, "IVA acreditable total", F["etiqueta"])
    ws.write_formula(rt + 4, 1, "=B7+B9", F["valor_dinero"], calc["iva_acreditable"])
    ws.fit_to_pages(1, 0)


# ---------------------------------------------------------------- Comprobantes
def _comprobantes(ws, F, comp, comprobantes, rng) -> None:
    R = rng["rango"]
    enc = [("Nº", 6), ("Fecha", 12), ("Proveedor", 30), ("RFC del proveedor", 16), ("Folio", 16), ("Folio fiscal (UUID)", 38),
           ("Total de la factura", 15), ("Total registrado", 15), ("Diferencia", 12), ("Fuente del total", 15),
           ("Cómo se leyó", 28), ("Estado", 22), ("Pendientes y notas", 60), ("Archivo", 46), ("Archivos adicionales", 40)]
    _banda(ws, F, "Comprobantes", "Un renglón por factura o ticket: su total, cómo se leyó y si quedó verificado.", len(enc) - 1)
    ws.set_row(4, 30)
    for i, (e, a) in enumerate(enc):
        ws.set_column(i, i, a)
        ws.write_string(4, i, e, F["enc_num" if e in ("Total de la factura", "Total registrado", "Diferencia") else "enc"])
    for i, c in enumerate(comprobantes):
        r = 5 + i
        ws.write_number(r, 0, c["numero"], F["c_centro"])
        ff = nucleo.fecha(c.get("fecha"))
        if ff:
            ws.write_datetime(r, 1, dt.datetime.combine(ff, dt.time()), F["c_fecha"])
        else:
            ws.write_string(r, 1, "Sin fecha", F["c_centro"])
        ws.write_string(r, 2, c.get("proveedor") or "", F["c"])
        ws.write_string(r, 3, c.get("emisor_rfc") or "", F["c_mono"])
        ws.write_string(r, 4, c.get("folio") or "", F["c"])
        ws.write_string(r, 5, c.get("uuid") or "", F["c_mono"])
        if c.get("total_factura"):
            ws.write_number(r, 6, c["total_factura"], F["c_dinero"])
        else:
            ws.write_string(r, 6, "No disponible", F["c"])
        ws.write_formula(r, 7, f"=SUMIFS({R('Total')},{R('Comprobante')},{celda(r, 0)})", F["c_dinero"], c["_total"])
        if c.get("_diferencia") is not None:
            ws.write_number(r, 8, c["_diferencia"], F["c_dinero"])
        else:
            ws.write_string(r, 8, "", F["c"])
        ws.write_string(r, 9, {"XML": "XML del CFDI", "QR del SAT": "QR del SAT", "impreso": "Impreso en el documento"}.get(c.get("fuente_total"), "Calculado"), F["c"])
        ws.write_string(r, 10, c.get("metodo") or "", F["c"])
        ws.write_string(r, 11, _verificacion(c), F["c"])
        ws.write_string(r, 12, _observaciones(c), F["c_wrap"])
        if c.get("archivo"):
            ws.write_url(r, 13, "external:comprobantes\\" + c["archivo"], F["c_link"], c["archivo"], "Abrir el comprobante")
        else:
            ws.write_string(r, 13, "", F["c"])
        ws.write_string(r, 14, ", ".join(c.get("adjuntos") or []), F["c"])
    ultima = 4 + len(comprobantes)
    ws.write_comment(4, 8, "Diferencia: total de la factura menos lo registrado. Las propinas se pagan aparte de la factura, "
                           "por eso no cuentan como diferencia.", {"x_scale": 2.2, "author": "MEOR Hub"})
    ws.conditional_format(5, 11, ultima, 11, {"type": "text", "criteria": "begins with", "value": "Pendiente", "format": F["aviso"]})
    ws.conditional_format(5, 11, ultima, 11, {"type": "text", "criteria": "begins with", "value": "Cuadra", "format": F["ok"]})
    ws.autofilter(4, 0, ultima, len(enc) - 1)
    ws.print_area(0, 0, ultima, 12)
    ws.freeze_panes(5, 3)
    ws.set_landscape()
    ws.fit_to_pages(1, 0)


# ---------------------------------------------------------------- Guía
def _guia(ws, F, comp) -> None:
    _banda(ws, F, "Cómo leer este archivo", "Qué contiene cada hoja, qué significa cada columna y de dónde sale cada importe.", 2)
    ws.set_column(0, 0, 2)
    ws.set_column(1, 1, 30)
    ws.set_column(2, 2, 100)
    r = 4
    intro = (f"Este archivo es la comprobación de gastos del viaje de {comp.get('colaborador')} a {comp.get('destino')}. "
             "Lo generó la plataforma Viáticos de MEOR Hub a partir de los comprobantes que se subieron (XML, PDF o fotos). "
             "Cada importe está ligado al comprobante de donde salió: el número de comprobante del Detalle es el mismo con el que "
             "empieza el nombre del archivo en la carpeta «comprobantes».")
    ws.set_row(r, 48)
    ws.merge_range(r, 1, r, 2, intro, F["texto"])
    r += 2

    def seccion(titulo, pares, alto=None):
        nonlocal r
        ws.merge_range(r, 1, r, 2, titulo, F["guia_t"])
        ws.set_row(r, 22)
        r += 1
        for k, v in pares:
            lineas = max(1, len(v) // 95 + 1)
            ws.set_row(r, alto or (16 * lineas + 6))
            ws.write_string(r, 1, k, F["guia_k"])
            ws.write_string(r, 2, v, F["guia_v"])
            r += 1
        r += 1

    seccion("Las hojas", [
        ("Resumen", "Lo esencial en una página: datos del viaje, total comprobado, deducible y no deducible, IVA acreditable, anticipo contra lo gastado, gasto por concepto y firmas."),
        ("Detalle", "Un renglón por cada gasto. Es la base de todas las demás hojas: si cambias un importe aquí, los totales del resto del libro se recalculan."),
        ("Por concepto", "Cuánto se gastó en cada concepto (hospedaje, alimentos, vuelo…) y qué incluye cada uno."),
        ("Por día", "El gasto de cada día del viaje, por concepto. Los días sin gasto aparecen en cero."),
        ("Impuestos", "Desglose fiscal: bases al 16 % y 8 %, IVA acreditable, tasa 0 %, IEPS, ISH, TUA y lo no deducible. Comprueba que cuadre con el Detalle."),
        ("Comprobantes", "Un renglón por factura o ticket: total de la factura contra lo registrado, cómo se leyó, si quedó verificado y el enlace al archivo."),
        ("Guía", "Esta hoja."),
    ])
    seccion("Columnas del Detalle", [(n, e) for n, _, e in COLUMNAS])
    seccion("Conceptos", [(k, v) for k, v in nucleo.DESCRIPCION_CONCEPTO.items()])
    seccion("Tipos de IVA", [(k, v) for k, v in nucleo.DESCRIPCION_TASA.items()])
    seccion("Términos", TERMINOS)
    seccion("Cómo se leyó cada comprobante", [
        ("XML del CFDI", "Lectura directa de la factura electrónica. Es exacta."),
        ("PDF con texto", "Se leen las palabras del PDF y su posición. Si trae el QR del SAT, el total se verifica con él."),
        ("PDF escaneado y fotos", "OCR de Windows, en el propio equipo y sin enviar los archivos a internet. Si trae el QR del SAT, el total se verifica con él; si no, quedó revisado a mano."),
        ("XML y PDF de la misma factura", "Se usa el XML y el PDF se guarda junto a él (columna «Archivos adicionales» de la hoja Comprobantes)."),
    ])
    seccion("Reglas de cálculo", [
        ("Total de cada renglón", "Subtotal + IVA + ISH + TUA / otros. El IVA se calcula con la tasa del renglón sobre el subtotal."),
        ("Gasolina", "La factura trae el IVA desglosado. La base gravable es IVA ÷ tasa y la diferencia con el subtotal es IEPS."),
        ("Propinas", "Se registran en un renglón aparte, como no deducibles."),
        ("Fecha", "Se usa la fecha de emisión del comprobante. «Día del viaje» cuenta desde la fecha de salida."),
        ("Anticipo y diferencia", "Diferencia = anticipo − total comprobado. Si es positiva, el colaborador devuelve el sobrante; si es negativa, la empresa le reembolsa."),
        ("Correcciones", "Lo ideal es corregir en la plataforma y volver a generar el Excel, para que los archivos, los nombres y el resumen queden iguales."),
    ])
    ws.fit_to_pages(1, 0)


def nombre_excel(comp: dict) -> str:
    d1 = nucleo.fecha(comp.get("del"))
    mes = f"{MESES[d1.month - 1][:3]} {d1.year}" if d1 else ""
    return nucleo.nombre_archivo_seguro(f"Comprobación de viáticos - {comp.get('colaborador')} - {comp.get('destino')} - {mes}", 140) + ".xlsx"
