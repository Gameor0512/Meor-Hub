# -*- coding: utf-8 -*-
"""
Lectura y escritura de Base_de_datos_proveedores.xlsx para la interfaz.
Conserva el formato del archivo (titulo, encabezados, anchos, filtro) y hace
un respaldo antes de cada guardado.
"""

import csv
import re
import shutil
import unicodedata
from copy import copy
from datetime import datetime
from pathlib import Path

CAMPOS = ["fiso", "nombre", "rfc", "telefono", "correo"]
TITULOS = {"fiso": "FISO", "nombre": "Nombre / Razón social", "rfc": "RFC",
           "telefono": "Teléfono", "correo": "Correo electrónico"}
RFC_VALIDO = re.compile(r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$")
DOMINIOS_PUBLICOS = {"gmail.com", "yahoo.com", "yahoo.com.mx", "hotmail.com", "hotmail.es",
                     "outlook.com", "outlook.es", "live.com", "live.com.mx", "icloud.com",
                     "prodigy.net.mx", "msn.com", "aol.com"}
DOMINIO_INTERNO = "meor.com.mx"


def normalizar(texto) -> str:
    texto = str(texto or "").lower().strip()
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def correos_de(texto) -> list:
    """Correos de un texto (comas, punto y coma, espacios o saltos de linea), en minusculas
    y sin repetidos."""
    return list(dict.fromkeys(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", str(texto or "").lower())))


def dominio(correo: str) -> str:
    return correo.split("@")[-1].lower() if "@" in correo else ""


def _como_texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def _ubicar_columnas(ws):
    """Fila de encabezados y numero de columna de cada campo."""
    for fila in range(1, min(ws.max_row, 30) + 1):
        textos = {c.column: normalizar(c.value) for c in ws[fila] if c.value is not None}
        if any("rfc" in t for t in textos.values()):
            columnas = {}
            for col, t in textos.items():
                if "fiso" in t or "fideicomiso" in t:
                    columnas["fiso"] = col
                elif "nombre" in t or "razon" in t:
                    columnas["nombre"] = col
                elif "rfc" in t:
                    columnas["rfc"] = col
                elif "tel" in t:
                    columnas["telefono"] = col
                elif "correo" in t or "email" in t or "mail" in t:
                    columnas["correo"] = col
            return fila, columnas
    raise ValueError("No encontre la fila de encabezados (debe tener una columna 'RFC').")


def leer(ruta: Path) -> list:
    import openpyxl
    libro = openpyxl.load_workbook(ruta, data_only=True)
    ws = libro.worksheets[0]
    fila_enc, columnas = _ubicar_columnas(ws)
    registros = []
    for fila in range(fila_enc + 1, ws.max_row + 1):
        registro = {campo: _como_texto(ws.cell(fila, col).value) for campo, col in columnas.items()}
        for campo in CAMPOS:
            registro.setdefault(campo, "")
        if any(registro.values()):
            registros.append(registro)
    return registros


def guardar(ruta: Path, registros: list) -> Path:
    """Guarda los registros en el Excel conservando su formato. Devuelve la ruta del respaldo."""
    import openpyxl
    respaldo = None
    if ruta.exists():
        carpeta = ruta.parent / "_sistema" / "respaldos_excel"
        carpeta.mkdir(parents=True, exist_ok=True)
        respaldo = carpeta / f"{ruta.stem}_{datetime.now():%Y%m%d_%H%M%S}{ruta.suffix}"
        shutil.copy2(ruta, respaldo)
        libro = openpyxl.load_workbook(ruta)
        ws = libro.worksheets[0]
        fila_enc, columnas = _ubicar_columnas(ws)
    else:
        libro = openpyxl.Workbook()
        ws = libro.active
        ws.title = "Proveedores"
        ws["A1"] = "Base de datos de proveedores"
        fila_enc = 4
        columnas = {campo: i + 1 for i, campo in enumerate(CAMPOS)}
        for campo, col in columnas.items():
            ws.cell(fila_enc, col, TITULOS[campo])

    # Estilo de la primera fila de datos, para aplicarlo a todas
    estilos = {}
    for campo, col in columnas.items():
        celda = ws.cell(fila_enc + 1, col)
        estilos[col] = (copy(celda.font), copy(celda.border), copy(celda.fill),
                        copy(celda.alignment), celda.number_format)

    if ws.max_row > fila_enc:
        ws.delete_rows(fila_enc + 1, ws.max_row - fila_enc)

    for i, registro in enumerate(registros):
        fila = fila_enc + 1 + i
        for campo, col in columnas.items():
            valor = (registro.get(campo) or "").strip()
            if campo == "telefono" and valor.isdigit() and len(valor) <= 15:
                valor = int(valor)
            celda = ws.cell(fila, col, valor if valor != "" else None)
            fuente, borde, relleno, alineacion, formato = estilos[col]
            celda.font, celda.border, celda.fill, celda.alignment = fuente, borde, relleno, alineacion
            celda.number_format = formato

    if ws.auto_filter.ref:
        ultima_col = openpyxl.utils.get_column_letter(max(columnas.values()))
        primera_col = openpyxl.utils.get_column_letter(min(columnas.values()))
        ws.auto_filter.ref = f"{primera_col}{fila_enc}:{ultima_col}{fila_enc + max(len(registros), 1)}"
    libro.save(ruta)
    return respaldo


def validar(registro: dict, registros: list, indice_editado=None) -> list:
    """Avisos (no bloquean) sobre el registro."""
    avisos = []
    rfc = registro.get("rfc", "").upper()
    if rfc and not RFC_VALIDO.match(rfc):
        avisos.append(f"El RFC '{rfc}' no tiene el formato normal (12 o 13 caracteres, ej. ABC010203XY1).")
    for i, otro in enumerate(registros):
        if i == indice_editado:
            continue
        if rfc and otro.get("rfc", "").upper() == rfc and otro.get("fiso") == registro.get("fiso"):
            avisos.append(f"Ese RFC ya esta registrado con el mismo FISO ({otro.get('nombre')}).")
            break
    for correo in correos_de(registro.get("correo")):
        for i, otro in enumerate(registros):
            if i != indice_editado and correo in correos_de(otro.get("correo")):
                avisos.append(f"El correo {correo} ya esta en: {otro.get('nombre')}.")
                break
    return avisos


def _datos_factura(ruta_xml: str):
    try:
        texto = Path(ruta_xml).read_bytes()[:200000].decode("utf-8", errors="ignore")
    except Exception:
        return "", ""
    emisor = re.search(r"<(?:\w+:)?Emisor\b[^>]*>", texto)
    if not emisor:
        return "", ""
    rfc = re.search(r'Rfc="([^"]*)"', emisor.group(0))
    nombre = re.search(r'Nombre="([^"]*)"', emisor.group(0))
    return (rfc.group(1).strip().upper() if rfc else ""), (nombre.group(1).strip() if nombre else "")


def sin_registrar(carpeta: Path, registros: list) -> list:
    """Correos de catalogo.csv (archivos ya descargados) que no estan en la base de datos."""
    catalogo = carpeta / "catalogo.csv"
    if not catalogo.exists():
        return []
    bd_correos, bd_dominios, bd_rfc = set(), set(), {}
    for r in registros:
        for c in correos_de(r.get("correo")):
            bd_correos.add(c)
            if dominio(c) not in DOMINIOS_PUBLICOS:
                bd_dominios.add(dominio(c))
        if r.get("rfc"):
            bd_rfc.setdefault(r["rfc"].upper(), r.get("nombre", ""))

    grupos = {}
    with open(catalogo, encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            correo = (fila.get("contraparte") or "").lower().strip()
            if "@" not in correo or dominio(correo) == DOMINIO_INTERNO:
                continue
            g = grupos.setdefault(correo, {"empresa": "", "archivos": 0, "xmls": []})
            g["archivos"] += 1
            g["empresa"] = fila.get("empresa") or g["empresa"]
            ruta = fila.get("ruta") or ""
            if ruta.lower().endswith(".xml") and Path(ruta).exists():
                g["xmls"].append(ruta)

    resultado = []
    for correo, g in sorted(grupos.items()):
        dom = dominio(correo)
        if correo in bd_correos or (dom not in DOMINIOS_PUBLICOS and dom in bd_dominios):
            continue
        rfc = nombre_factura = ""
        for xml in g["xmls"][:5]:
            rfc, nombre_factura = _datos_factura(xml)
            if rfc:
                break
        resultado.append({
            "correo": correo,
            "nombre": nombre_factura or (g["empresa"] if g["empresa"] != correo else ""),
            "rfc": rfc,
            "archivos": g["archivos"],
            "registrado_como": bd_rfc.get(rfc, ""),
        })
    return resultado


# ==================== FUSIONAR FICHAS (mismo proveedor) ====================

def _igual(campo, a, b) -> bool:
    if campo == "telefono":
        return re.sub(r"\D", "", str(a)) == re.sub(r"\D", "", str(b))
    return normalizar(a).rstrip(".") == normalizar(b).rstrip(".")


def filas_de_ficha(registros: list, rfc: str = "", correos=()) -> list:
    """Indices de las filas del mismo proveedor: por RFC; si no hay RFC, por correo."""
    rfc = (rfc or "").strip().upper()
    if rfc:
        filas = [i for i, r in enumerate(registros) if (r.get("rfc") or "").upper() == rfc]
        if filas:
            return filas
    correos = set(correos)
    filas = [i for i, r in enumerate(registros) if correos & set(correos_de(r.get("correo")))]
    if filas and registros[filas[0]].get("rfc"):
        return filas_de_ficha(registros, registros[filas[0]]["rfc"])
    return filas


def planear_fusion(registros: list, nuevo: dict) -> dict:
    """Que pasaria al guardar 'nuevo': ficha nueva, o actualizar la existente (mismo RFC)
    agregando correos y completando vacios. Los datos que contradicen se devuelven
    en 'conflictos' para que el usuario decida."""
    correos_nuevos = correos_de(nuevo.get("correo"))
    filas = filas_de_ficha(registros, nuevo.get("rfc"), correos_nuevos)
    if not filas:
        return {"accion": "nuevo"}
    fiso = (nuevo.get("fiso") or "").strip()
    destino = next((i for i in filas if (registros[i].get("fiso") or "").strip() == fiso), None) \
        if fiso else filas[0]
    accion = "actualizar" if destino is not None else "nuevo_fiso"
    referencia = registros[destino if destino is not None else filas[0]]
    existentes = []
    for i in filas:
        existentes += correos_de(registros[i].get("correo"))
    agregar = [c for c in correos_nuevos if c not in existentes]
    completar, conflictos = {}, []
    for campo in ("nombre", "rfc", "telefono"):
        valor_nuevo = (nuevo.get(campo) or "").strip()
        actual = (referencia.get(campo) or "").strip()
        if not valor_nuevo:
            continue
        if not actual:
            completar[campo] = valor_nuevo
        elif not _igual(campo, actual, valor_nuevo):
            conflictos.append((campo, actual, valor_nuevo))
    return {"accion": accion, "filas": filas, "destino": destino, "referencia": referencia,
            "fiso": fiso, "agregar_correos": agregar, "completar": completar, "conflictos": conflictos}


def aplicar_fusion(registros: list, nuevo: dict, plan: dict, reemplazar=()) -> int:
    """Aplica el plan. 'reemplazar' = campos en conflicto donde gana el dato nuevo.
    Devuelve el indice de la fila afectada."""
    if plan["accion"] == "nuevo":
        nuevo = dict(nuevo)
        nuevo["correo"] = ", ".join(correos_de(nuevo.get("correo"))) or nuevo.get("correo", "")
        registros.append(nuevo)
        return len(registros) - 1
    cambios = dict(plan["completar"])
    for campo, _actual, valor in plan["conflictos"]:
        if campo in reemplazar:
            cambios[campo] = valor
    if plan["accion"] == "nuevo_fiso":
        ref = plan["referencia"]
        fila = {"fiso": plan["fiso"], "nombre": ref.get("nombre", ""), "rfc": ref.get("rfc", ""),
                "telefono": ref.get("telefono", ""), "correo": ""}
        fila.update(cambios)
        fila["correo"] = ", ".join(plan["agregar_correos"])
        registros.append(fila)
        return len(registros) - 1
    fila = registros[plan["destino"]]
    fila.update(cambios)
    if plan["agregar_correos"]:
        fila["correo"] = ", ".join(correos_de(fila.get("correo")) + plan["agregar_correos"])
    return plan["destino"]
