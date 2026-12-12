# -*- coding: utf-8 -*-
"""Lectura, validación y escritura del Excel de control de agua de un proyecto.

Sirve para cualquier proyecto cuyo libro tenga las hojas Captura y Parametros con el formato del control de agua
(el de San Lorenzo o el que genera plantilla_agua.py): los medidores salen del propio libro, no del código.

- Lee el catálogo de medidores y los umbrales de la hoja Parametros, y las lecturas de la hoja Captura.
- Valida con las mismas reglas que las fórmulas del libro (hoja Calculo, columna "Alerta"):
  lectura menor a la anterior, consumo fuera de ±umbral del promedio histórico del medidor (y por más de los m³
  mínimos), sin lectura, y bimestre repetido.
- Escribe SOLO las celdas de lectura del bimestre (hoja Captura) editando el XML de esa hoja. El resto
  del archivo (gráficas, comentarios, fórmulas, formato, metadatos de SharePoint) se copia byte por byte, porque
  reescribir el libro con openpyxl perdería las gráficas. Antes de escribir deja un respaldo.
"""
from __future__ import annotations

import datetime as dt
import io
import os
import re
import shutil
import unicodedata
import zipfile
from pathlib import Path

CLAVES_SAN_LORENZO = ["N1", "N2", "N3A", "N3B", "N4", "N4WC", "N4LL", "MACRO"]
MAX_MEDIDORES = 40
BIMESTRES = ["Ene-Feb", "Mar-Abr", "May-Jun", "Jul-Ago", "Sep-Oct", "Nov-Dic"]
LECTURA_MAXIMA = 10_000_000


class ErrorExcel(Exception):
    """Problema con el archivo que la persona puede resolver (mensaje listo para mostrar)."""


def _norm(texto) -> str:
    texto = str(texto or "").strip().lower()
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def _letra(n: int) -> str:
    """Número de columna (1 = A) a letra de Excel."""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _numero(valor):
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return valor
    return None


# ------------------------------------------------------------------ lectura
def leer(ruta: Path) -> dict:
    """Todo lo que la plataforma necesita del libro, sin modificarlo."""
    import openpyxl

    ruta = Path(ruta)
    if not ruta.is_file():
        raise ErrorExcel(f"No encuentro el archivo {ruta.name}. Revisa la ruta en Configuración.")
    try:
        wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    except Exception as error:  # noqa: BLE001
        raise ErrorExcel(f"No se pudo abrir {ruta.name} como Excel ({type(error).__name__}).") from None
    try:
        for hoja in ("Captura", "Parametros"):
            if hoja not in wb.sheetnames:
                raise ErrorExcel(f"El archivo no tiene la hoja «{hoja}». Elige el Excel de control de agua del proyecto.")
        par = [list(f) + [None] * 13 for f in wb["Parametros"].iter_rows(min_row=1, max_row=200, max_col=13, values_only=True)]
        cap = [list(f) + [None] * (MAX_MEDIDORES + 4)
               for f in wb["Captura"].iter_rows(min_row=1, max_row=60, max_col=MAX_MEDIDORES + 4, values_only=True)]
    finally:
        wb.close()

    def parametro(etiqueta, defecto):
        for f in par:
            if _norm(f[1]).startswith(etiqueta):
                return _numero(f[2]) if _numero(f[2]) is not None else defecto
        return defecto

    # Captura: la primera tabla con encabezado "Bimestre | <clave> | <clave> ..." son las lecturas; la segunda, las
    # iniciales manuales (medidor cambiado). Las claves del encabezado definen los medidores y sus columnas.
    tablas = [i for i, f in enumerate(cap) if _norm(f[1]) == "bimestre" and str(f[2] or "").strip()]
    if len(tablas) < 2:
        raise ErrorExcel("La hoja Captura no tiene el formato esperado (tabla de lecturas y de lecturas iniciales).")
    claves, columnas, col_costo = [], {}, None
    for j in range(2, len(cap[tablas[0]])):
        texto = str(cap[tablas[0]][j] or "").strip()
        if not texto:
            break
        if "costo" in _norm(texto) or "pipa" in _norm(texto) or _norm(texto) in ("capturadas", "estatus"):
            break
        claves.append(texto.upper())
        columnas[texto.upper()] = _letra(j + 1)
    for j in range(2 + len(claves), len(cap[tablas[0]])):
        if "costo" in _norm(cap[tablas[0]][j]):
            col_costo = j
            break
    if col_costo is None and claves == CLAVES_SAN_LORENZO:
        col_costo = 10      # San Lorenzo: columna K, costo de pipas (fórmula)
    if not claves:
        raise ErrorExcel("La hoja Captura no tiene claves de medidor en el encabezado de lecturas.")
    if len(set(claves)) != len(claves):
        raise ErrorExcel("La hoja Captura repite una clave de medidor en el encabezado.")

    medidores = []
    for f in par:
        clave = str(f[1] or "").strip().upper()
        if clave in claves and not any(m["clave"] == clave for m in medidores):
            medidores.append({"clave": clave, "nombre": str(f[2] or clave), "nave": str(f[3] or ""),
                              "inquilino": str(f[4] or ""), "tratamiento": str(f[5] or ""),
                              "referencia": _numero(f[11]) or 0})
    faltan_par = [c for c in claves if not any(m["clave"] == c for m in medidores)]
    if faltan_par:
        raise ErrorExcel(f"La hoja Parametros no tiene los medidores {', '.join(faltan_par)} de la hoja Captura.")
    medidores.sort(key=lambda m: claves.index(m["clave"]))

    def tabla(inicio, con_costo):
        filas = {}
        for i in range(inicio + 1, min(inicio + 12, len(cap))):
            f = cap[i]
            nombre = str(f[1] or "").strip()
            if not nombre:
                break
            filas[nombre] = {
                "fila": i + 1,
                "lecturas": {c: _numero(f[2 + k]) for k, c in enumerate(claves)},
                **({"costo_pipas": _numero(f[col_costo]) if col_costo is not None else None} if con_costo else {}),
            }
        return filas

    lecturas, manuales = tabla(tablas[0], True), tabla(tablas[1], False)
    cierre = next((n for n in lecturas if _norm(n).startswith("cierre")), None)
    faltan = [b for b in BIMESTRES if b not in lecturas]
    if cierre is None or faltan:
        raise ErrorExcel("La hoja Captura no tiene la fila de cierre del año anterior o algún bimestre "
                         f"({', '.join(faltan) or 'Cierre'}).")
    return {
        "archivo": str(ruta),
        "anio": int(parametro("ano", 0) or 0),
        "proyecto": _proyecto(par, ruta),
        "claves": claves,
        "columnas": columnas,
        "umbral": float(parametro("umbral de desviacion", 0.3)),
        "minimo_m3": float(parametro("minimo m", 15)),
        "medidores": medidores,
        "cierre": {"nombre": cierre, **lecturas[cierre]},
        "bimestres": {b: {**lecturas[b], "iniciales": manuales.get(b, {}).get("lecturas", {})} for b in BIMESTRES},
    }


def _proyecto(par, ruta: Path) -> str:
    """Nombre del proyecto: celda «Proyecto» de Parametros o, si no está, el nombre del archivo sin
    «Control Agua» ni el año."""
    for f in par:
        if _norm(f[1]).startswith("proyecto") and str(f[2] or "").strip():
            return str(f[2]).strip()
    nombre = re.sub(r"(?i)^control\s+(de\s+)?agua\s*", "", Path(ruta).stem)
    nombre = re.sub(r"\s*\b(19|20)\d{2}\b.*$", "", nombre).strip(" -_")
    return nombre or Path(ruta).stem


# ------------------------------------------------------------------ validación
def _activo(bim: dict, clave: str) -> bool:
    """Igual que «Lectura válida» de Calculo: bimestre con costo de pipas y lectura capturada.
    Si el libro nunca se recalculó (costo vacío) basta con que haya lectura."""
    costo = bim.get("costo_pipas")
    return bim["lecturas"].get(clave) is not None and (costo is None or costo > 0)


def revisar(datos: dict, bimestre: str, nuevas: dict) -> dict:
    """Estado de cada medidor para `bimestre` con las lecturas `nuevas` (clave -> número o None).

    Devuelve filas por medidor y un resumen: errores (impiden guardar), avisos (piden confirmación)."""
    if bimestre not in BIMESTRES:
        raise ErrorExcel(f"Bimestre desconocido: {bimestre}")
    k = BIMESTRES.index(bimestre)
    previos = [datos["bimestres"][b] for b in BIMESTRES[:k]]
    actual = datos["bimestres"][bimestre]
    filas, errores, avisos = [], [], []
    for m in datos["medidores"]:
        c = m["clave"]
        # Lectura inicial: la manual del bimestre (medidor cambiado) o la última lectura conocida.
        inicial = actual["iniciales"].get(c)
        origen = "manual"
        if inicial is None:
            inicial, origen = datos["cierre"]["lecturas"].get(c), "cierre"
            for b, bim in zip(BIMESTRES[:k], previos):
                if bim["lecturas"].get(c) is not None:
                    inicial, origen = bim["lecturas"][c], b
        final = nuevas.get(c)
        base_hist = [bim["lecturas"][c] - _inicial_de(datos, b, c) for b, bim in zip(BIMESTRES[:k], previos)
                     if _activo(bim, c) and _inicial_de(datos, b, c) is not None]
        base = sum(base_hist) / len(base_hist) if base_hist else m["referencia"]
        fila = {"clave": c, "nombre": m["nombre"], "inquilino": m["inquilino"], "inicial": inicial,
                "origen_inicial": origen, "final": final, "consumo": None, "base": round(base, 1),
                "estado": "sin", "mensaje": "Sin lectura", "anterior_en_excel": actual["lecturas"].get(c)}
        if final is not None:
            if not isinstance(final, (int, float)) or final < 0 or final > LECTURA_MAXIMA:
                fila.update(estado="error", mensaje="Lectura no válida")
            elif inicial is None:
                fila.update(estado="aviso", mensaje="No hay lectura anterior para comparar")
            else:
                consumo = final - inicial
                fila["consumo"] = consumo
                if consumo < 0:
                    fila.update(estado="error", mensaje=f"Menor a la lectura anterior ({_miles(inicial)})")
                elif base > 0 and abs(consumo / base - 1) > datos["umbral"] and abs(consumo - base) > datos["minimo_m3"]:
                    alto = consumo > base
                    fila.update(estado="aviso", mensaje=f"Consumo {'alto' if alto else 'bajo'}: promedio {_miles(base, 1)} m³")
                else:
                    fila.update(estado="ok", mensaje="Dentro del rango")
        filas.append(fila)
        if fila["estado"] == "error":
            errores.append(f"{m['nombre']}: {fila['mensaje']}")
        elif fila["estado"] == "aviso":
            avisos.append(f"{m['nombre']}: {fila['mensaje']}")

    capturadas = [f for f in filas if f["final"] is not None]
    if not capturadas:
        errores.append("No hay ninguna lectura capturada.")
    elif len(capturadas) < len(datos["medidores"]):
        avisos.append(f"Faltan {len(datos['medidores']) - len(capturadas)} lectura(s); el bimestre quedará incompleto.")
    if k > 0 and capturadas:
        anterior = previos[-1]["lecturas"]
        if all(anterior.get(f["clave"]) == f["final"] for f in capturadas):
            errores.append(f"Las lecturas son iguales a las de {BIMESTRES[k - 1]}: parece una captura repetida.")
    reemplaza = [f["nombre"] for f in capturadas
                 if f["anterior_en_excel"] is not None and f["anterior_en_excel"] != f["final"]]
    if reemplaza:
        avisos.append(f"Se reemplazan lecturas que ya estaban en el Excel: {', '.join(reemplaza)}.")
    consumo = sum(f["consumo"] for f in filas if isinstance(f["consumo"], (int, float)) and f["consumo"] > 0)
    return {"bimestre": bimestre, "filas": filas, "errores": errores, "avisos": avisos,
            "capturadas": len(capturadas), "consumo_total": consumo, "costo_pipas": actual.get("costo_pipas")}


def _inicial_de(datos: dict, bimestre: str, clave: str):
    k = BIMESTRES.index(bimestre)
    manual = datos["bimestres"][bimestre]["iniciales"].get(clave)
    if manual is not None:
        return manual
    valor = datos["cierre"]["lecturas"].get(clave)
    for b in BIMESTRES[:k]:
        if datos["bimestres"][b]["lecturas"].get(clave) is not None:
            valor = datos["bimestres"][b]["lecturas"][clave]
    return valor


def _miles(n, decimales=0) -> str:
    return f"{n:,.{decimales}f}"


def resumen_bimestres(datos: dict) -> list[dict]:
    """Estado de captura por bimestre, como la columna «Estatus de captura» del libro."""
    salida = []
    for b in BIMESTRES:
        bim = datos["bimestres"][b]
        n = sum(1 for v in bim["lecturas"].values() if v is not None)
        estado = "completo" if n == len(datos["medidores"]) else ("pendiente" if n == 0 else "incompleto")
        salida.append({"bimestre": b, "capturadas": n, "estado": estado, "costo_pipas": bim.get("costo_pipas")})
    return salida


# ------------------------------------------------------------------ escritura
def _ruta_hoja(z: zipfile.ZipFile, nombre: str) -> str:
    libro = z.read("xl/workbook.xml").decode("utf-8")
    m = re.search(r'<sheet\b[^>]*\bname="' + re.escape(nombre) + r'"[^>]*/>', libro)
    if not m:
        raise ErrorExcel(f"El archivo no tiene la hoja «{nombre}».")
    rid = re.search(r'\br:id="([^"]+)"', m.group(0)).group(1)
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    rel = next(r for r in re.findall(r"<Relationship\b[^>]*>", rels) if f'Id="{rid}"' in r)
    destino = re.search(r'Target="([^"]+)"', rel).group(1)
    return destino.lstrip("/") if destino.startswith("/") else "xl/" + destino


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n


def _fijar_celda(hoja: str, ref: str, valor) -> str:
    """Pone un número en la celda `ref` del XML de la hoja, conservando su estilo."""
    fila = re.match(r"[A-Z]+(\d+)", ref).group(1)
    m = re.search(r'<row\b[^>]*\br="' + fila + r'"[^>]*?(?:/>|>(.*?)</row>)', hoja, re.S)
    if not m:
        raise ErrorExcel(f"No encontré la fila {fila} de la hoja Captura.")
    texto_v = repr(float(valor)) if isinstance(valor, float) and not float(valor).is_integer() else str(int(valor))
    contenido = m.group(1) or ""
    c = re.search(r'<c\b[^>]*\br="' + ref + r'"[^>]*?(?:/>|>.*?</c>)', contenido, re.S)
    if c:
        estilo = re.search(r'\bs="(\d+)"', c.group(0))
        if "<f" in c.group(0):
            raise ErrorExcel(f"La celda {ref} tiene una fórmula; no se sobrescribe.")
        nueva = f'<c r="{ref}"{f" s={chr(34)}{estilo.group(1)}{chr(34)}" if estilo else ""} t="n"><v>{texto_v}</v></c>'
        contenido = contenido[:c.start()] + nueva + contenido[c.end():]
    else:
        nueva = f'<c r="{ref}" t="n"><v>{texto_v}</v></c>'
        despues = next((x for x in re.finditer(r'<c\b[^>]*\br="([A-Z]+)\d+"', contenido) if _col(x.group(1)) > _col(ref)), None)
        pos = despues.start() if despues else len(contenido)
        contenido = contenido[:pos] + nueva + contenido[pos:]
    apertura = re.match(r"<row\b[^>]*?(?=/?>)", m.group(0)).group(0)
    return hoja[:m.start()] + apertura + ">" + contenido + "</row>" + hoja[m.end():]


def _recalcular_al_abrir(libro: str) -> str:
    """Pide a Excel recalcular todo al abrir, para que consumo, $/m³ y reparto reflejen la captura."""
    m = re.search(r"<calcPr\b[^>]*?/?>", libro)
    if not m:
        return libro.replace("</workbook>", '<calcPr fullCalcOnLoad="1"/></workbook>')
    etiqueta = m.group(0)
    if "fullCalcOnLoad" in etiqueta:
        nueva = re.sub(r'fullCalcOnLoad="[^"]*"', 'fullCalcOnLoad="1"', etiqueta)
    else:
        nueva = etiqueta.replace("<calcPr", '<calcPr fullCalcOnLoad="1"', 1)
    return libro[:m.start()] + nueva + libro[m.end():]


def escribir(ruta: Path, bimestre: str, lecturas: dict, carpeta_respaldos: Path) -> dict:
    """Escribe las lecturas no vacías del bimestre en la hoja Captura. Devuelve el respaldo creado."""
    ruta = Path(ruta)
    datos = leer(ruta)
    fila = datos["bimestres"][bimestre]["fila"]
    columnas = datos["columnas"]
    cambios = {f"{columnas[c]}{fila}": v for c, v in lecturas.items() if c in columnas and v is not None}
    if not cambios:
        raise ErrorExcel("No hay lecturas que guardar.")
    original = ruta.read_bytes()
    carpeta_respaldos.mkdir(parents=True, exist_ok=True)
    respaldo = carpeta_respaldos / f"{ruta.stem} {dt.datetime.now():%Y-%m-%d %H%M%S}{ruta.suffix}"
    respaldo.write_bytes(original)

    with zipfile.ZipFile(io.BytesIO(original)) as z:
        nombre_hoja = _ruta_hoja(z, "Captura")
        hoja = z.read(nombre_hoja).decode("utf-8")
        for ref, valor in cambios.items():
            hoja = _fijar_celda(hoja, ref, valor)
        libro = _recalcular_al_abrir(z.read("xl/workbook.xml").decode("utf-8"))
        salida = io.BytesIO()
        with zipfile.ZipFile(salida, "w") as nuevo:
            for info in z.infolist():
                if info.filename == nombre_hoja:
                    datos_b = hoja.encode("utf-8")
                elif info.filename == "xl/workbook.xml":
                    datos_b = libro.encode("utf-8")
                else:
                    datos_b = z.read(info.filename)
                nuevo.writestr(info, datos_b, compress_type=info.compress_type)
    contenido = salida.getvalue()
    _verificar(original, contenido, nombre_hoja, cambios)

    temporal = ruta.with_name(f".~{ruta.name}.{os.getpid()}.tmp")
    try:
        temporal.write_bytes(contenido)
        os.replace(temporal, ruta)
    except PermissionError:
        temporal.unlink(missing_ok=True)
        raise ErrorExcel("No se pudo guardar: el Excel está abierto en otro programa o OneDrive lo está "
                         "sincronizando. Ciérralo y vuelve a intentar; no se modificó nada.") from None
    return {"respaldo": str(respaldo), "celdas": cambios}


def _verificar(original: bytes, nuevo: bytes, nombre_hoja: str, cambios: dict) -> None:
    """Comprueba antes de reemplazar: mismas partes, solo cambian la hoja Captura y workbook.xml, y las celdas
    tienen el valor esperado al leerlas con openpyxl."""
    import openpyxl

    with zipfile.ZipFile(io.BytesIO(original)) as a, zipfile.ZipFile(io.BytesIO(nuevo)) as b:
        if a.namelist() != b.namelist():
            raise ErrorExcel("Verificación fallida: cambió la lista de partes del archivo. No se guardó nada.")
        for n in a.namelist():
            if n not in (nombre_hoja, "xl/workbook.xml") and a.read(n) != b.read(n):
                raise ErrorExcel(f"Verificación fallida: cambió {n}. No se guardó nada.")
    wb = openpyxl.load_workbook(io.BytesIO(nuevo))
    try:
        ws = wb["Captura"]
        for ref, valor in cambios.items():
            if ws[ref].value is None or float(ws[ref].value) != float(valor):
                raise ErrorExcel(f"Verificación fallida en {ref}. No se guardó nada.")
    finally:
        wb.close()


# ------------------------------------------------------------------ evidencia
def guardar_foto(carpeta: Path, anio: int, bimestre: str, clave: str, nombre_medidor: str,
                 contenido: bytes, extension: str) -> Path:
    """Guarda la foto como evidencia: <carpeta>/<año> <bimestre>/<clave> - <medidor>.<ext>. No sobrescribe."""
    extension = extension.lower() if extension.lower() in (".jpg", ".jpeg", ".png", ".webp", ".heic") else ".jpg"
    destino = Path(carpeta) / f"{anio} {bimestre}"
    destino.mkdir(parents=True, exist_ok=True)
    limpio = re.sub(r'[<>:"/\\|?*]+', " ", nombre_medidor).strip()
    ruta = destino / f"{clave} - {limpio}{extension}"
    n = 2
    while ruta.exists():
        ruta = destino / f"{clave} - {limpio} ({n}){extension}"
        n += 1
    ruta.write_bytes(contenido)
    return ruta


def copiar_seguro(origen: Path, destino: Path) -> None:
    shutil.copy2(origen, destino)
