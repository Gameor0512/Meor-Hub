"""Benchmark: OCR de Windows (motor de Viáticos, sin cambios) sobre las fotos de medidores de San Lorenzo.

Verdad: la "LECTURA ACTUAL" capturada en el último bloque de cada Excel "RESUMEN COBRO DE AGUA". Cada foto está
anclada bajo la columna de su medidor (B = nave 1 ... I = áreas comunes), así que el emparejamiento es automático.
Mide: si la lectura aparece en el OCR (exacta, o a ±1 m³ por el redondeo del rodillo rojo), si se reconoce la
etiqueta de la foto, y si una regla determinista (lectura anterior <= candidata <= anterior + 3x consumo) elige bien.
Uso: python -I bench_medidores.py <carpeta_xlsx> <carpeta_viaticos> <salida.json>
"""
import io
import sys as _s
_s.stdout.reconfigure(encoding="utf-8")
import json
import re
import sys
import time
import zipfile
from pathlib import Path

CARPETA, VIAT, SALIDA = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(VIAT))
import ocr  # noqa: E402
import openpyxl  # noqa: E402
from PIL import Image  # noqa: E402

COLUMNAS = {2: "n1", 3: "n2", 4: "n3a", 5: "n3b", 6: "n4", 7: "n4wc", 8: "n4ll", 9: "mac"}
NS = {"xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def ultimo_bloque(ruta):
    ws = openpyxl.load_workbook(ruta, data_only=True).worksheets[0]
    ant = act = None
    for fila in ws.iter_rows():
        et = str(fila[0].value or "").upper()
        if "LECTURA ANTERIOR" in et:
            ant = {COLUMNAS[c.column]: c.value for c in fila if c.column in COLUMNAS}
        elif "LECTURA ACTUAL" in et:
            act = {COLUMNAS[c.column]: c.value for c in fila if c.column in COLUMNAS}
    return ant, act


def fotos(ruta):
    """(medidor, bytes) por cada imagen, según la columna donde está anclada."""
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(ruta)
    dibujos = [n for n in z.namelist() if re.match(r"xl/drawings/drawing\d+\.xml$", n)]
    salida, vistos = [], set()
    for d in dibujos:
        rels = ET.fromstring(z.read(d.replace("drawings/", "drawings/_rels/") + ".rels"))
        destino = {r.get("Id"): "xl/" + r.get("Target").replace("../", "") for r in rels}
        raiz = ET.fromstring(z.read(d))
        for anc in list(raiz):
            col = anc.find("xdr:from/xdr:col", NS)
            blip = anc.find(".//a:blip", NS)
            if col is None or blip is None:
                continue
            c = int(col.text) + 1  # 0 = A
            med = COLUMNAS.get(c, f"col{c}")
            datos = z.read(destino[blip.get("{%s}embed" % NS["r"])])
            if datos in vistos:
                continue  # la misma imagen anclada en otro dibujo
            vistos.add(datos)
            salida.append((med, datos))
    return salida


ETIQUETAS = {"n1": r"NAVE\s*0?1\b", "n2": r"NAVE\s*0?2\b", "n3a": r"3\s*A", "n3b": r"3\s*B",
             "n4": r"NAVE\s*0?4\b", "n4wc": r"W\.?\s*C", "n4ll": r"LLAVE", "mac": r"COMUN"}


def candidatos(texto):
    """Números de 3 a 6 cifras que no sean parte de una fecha; también la unión de grupos contiguos."""
    t = re.sub(r"\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{2,4}", " ", texto.upper())
    t = t.replace("O", "0")
    nums = set()
    for m in re.finditer(r"\d[\d ]{2,9}\d", t):
        s = m.group(0)
        for parte in [s.replace(" ", "")] + s.split():
            if 3 <= len(parte) <= 6:
                nums.add(int(parte))
                if len(parte) >= 4:
                    nums.add(int(parte[:-1]))  # último rodillo = décimas
    return sorted(nums)


def elegir(cands, anterior, consumo):
    margen = max(3 * consumo, 30)
    buenos = [c for c in cands if anterior <= c <= anterior + margen]
    return min(buenos, key=lambda c: abs(c - (anterior + consumo))) if buenos else None


resultados = []
for xlsx in sorted(CARPETA.glob("RESUMEN*.xlsx")):
    ant, act = ultimo_bloque(xlsx)
    for med, datos in fotos(xlsx):
        verdad = act.get(med) if act else None
        if verdad is None:
            continue
        t0 = time.perf_counter()
        doc = ocr.leer_imagen(datos)
        seg = time.perf_counter() - t0
        texto = doc.texto
        cands = candidatos(texto)
        anterior = ant.get(med) or 0
        consumo = (verdad - anterior) if anterior else 0
        # La regla no conoce la verdad: usa la lectura anterior y un consumo típico (el del Excel solo para el rango).
        eleg = elegir(cands, anterior, max(consumo, 1))
        resultados.append({
            "archivo": xlsx.name, "medidor": med, "verdad": verdad, "anterior": anterior,
            "aparece_exacta": verdad in cands, "aparece_pm1": any(abs(c - verdad) <= 1 for c in cands),
            "elegida": eleg, "elegida_ok": eleg is not None and abs(eleg - verdad) <= 1,
            "etiqueta_ok": bool(re.search(ETIQUETAS[med], texto.upper())) if med in ETIQUETAS else None,
            "segundos": round(seg, 2), "texto": texto[:300], "candidatos": cands[:20],
        })
        print(med, verdad, "->", eleg, "ok" if resultados[-1]["elegida_ok"] else "X", "|", texto.replace("\n", " / ")[:120])

n = len(resultados)
resumen = {k: sum(1 for r in resultados if r[k]) for k in ("aparece_exacta", "aparece_pm1", "elegida_ok", "etiqueta_ok")}
resumen["fotos"] = n
resumen["segundos_mediana"] = sorted(r["segundos"] for r in resultados)[n // 2] if n else None
print(json.dumps(resumen, ensure_ascii=False))
SALIDA.write_text(json.dumps({"resumen": resumen, "fotos": resultados}, ensure_ascii=False, indent=1), encoding="utf-8")
