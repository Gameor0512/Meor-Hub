"""Benchmark: OCR de Windows (motor de Viáticos) contra texto nativo del PDF en recibos de agua reales.

Verdad: campos extraídos del texto nativo del PDF (lectura exacta). Prueba: los mismos campos extraídos del OCR
de Windows sobre la página renderizada, en tres calidades. Mide exactitud por campo, CER del texto y segundos.
Uso: python -I bench_agua.py <carpeta_docs> <carpeta_viaticos> <salida.json>
"""
import io
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

DOCS, VIAT, SALIDA = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(VIAT))
import ocr  # noqa: E402  (plataforma-viaticos/ocr.py, sin cambios)
import facturas  # noqa: E402
ULTIMAS = {}
import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

MES = r"(?:ENE|FEB|MAR|ABR|MAY|JUN|JUL|AGO|SEP|OCT|NOV|DIC)"
FECHA = rf"\d{{1,2}}\s?/\s?{MES}\s?/\s?\d{{4}}"
MONTO = r"\$?\s?\d{1,3}(?:,\d{3})*\.\d{2}"


def norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", t).strip()


def tras_etiqueta(filas, etiqueta, patron, max_filas=3):
    """Primer valor con `patron` en la fila de la etiqueta (después de ella) o en las siguientes."""
    for i, f in enumerate(filas):
        k = f.find(etiqueta)
        if k < 0:
            continue
        for j, g in enumerate([f[k + len(etiqueta):]] + filas[i + 1:i + 1 + max_filas]):
            m = re.search(patron, g)
            if m:
                return re.sub(r"[\s$]", "", m.group(0))
    return None


def reglas_ocr(fila):
    """Correcciones deterministas de confusiones típicas del OCR en cifras y etiquetas."""
    f = re.sub(r"(?<=[\d,.])[OQ](?=[\dOQ]|\b)", "0", fila)
    f = re.sub(r"(?<=[\d,.])[OQ]", "0", f)
    f = re.sub(r"(\d{1,3}) (\d{3}\.\d{2})\b", r"\1,\2", f)
    f = re.sub(r"(\d{1,3})\.(\d{3}\.\d{2})\b", r"\1,\2", f)
    f = re.sub(r"\bTOTAL A PAGA\b", "TOTAL A PAGAR", f)
    f = re.sub(r"(\d) (\d)", r"\1\2", f) if re.search(r"\d{4} \d{5}DV", f) else f
    return f


def campos(texto, proveedor, reglas=False):
    filas = [norm(r) for r in texto.split("\n")]
    if reglas:
        filas = [reglas_ocr(f) for f in filas]
    todo = " | ".join(filas)
    c = {}
    if proveedor == "cespm":
        m = re.search(r"\b\d{2}-\d{3}-\d{4}-\d{2}\b", todo); c["cuenta"] = m and m.group(0)
        c["total_a_pagar"] = tras_etiqueta(filas, "TOTAL A PAGAR", MONTO)
        c["fecha_limite"] = tras_etiqueta(filas, "FECHA LIMITE DE PAGO", FECHA)
        m = re.search(rf"({FECHA})\s?-\s?({FECHA})", todo); c["periodo"] = m and re.sub(r"\s", "", m.group(0))
        m = re.search(r"\b[A-Z]{2}-\d{3}-\d{3}\b", todo); c["medidor"] = m and m.group(0)
        m = re.search(r"\b\d{8}\b", " ".join(f for f in filas if not re.search(r"\|\|", f))); c["no_recibo"] = None
        m = re.search(r"\b[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\b", todo); c["uuid"] = m and m.group(0)
    else:  # sadm
        m = re.search(r"\b\d{9}DV\d\b", todo.replace(" ", "")); c["contrato"] = m and m.group(0)
        c["total_a_pagar"] = tras_etiqueta(filas, "TOTAL A PAGAR", MONTO)
        c["vencimiento"] = tras_etiqueta(filas, "VENCIMIENTO", FECHA)
        c["mes_facturado"] = tras_etiqueta(filas, "MES FACTURADO", rf"{MES}\s?/\s?\d{{4}}")
        ds = re.findall(FECHA, todo); c["periodo_inicio"] = None
        m = re.search(r"\b[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\b", todo); c["uuid"] = m and m.group(0)
    return {k: (re.sub(r"\s", "", v) if isinstance(v, str) else v) for k, v in c.items() if k not in ("no_recibo", "periodo_inicio")}


def limpio(t):
    """Quita sello, cadena original y códigos de barras (texto aleatorio que no se usa)."""
    return "\n".join(l for l in t.split("\n") if "||" not in l and not re.search(r"[A-Za-z0-9+/=]{28,}", l))


def cer(ref, hip):
    """Distancia de edición por caracteres / largo de la referencia (sobre texto normalizado sin espacios)."""
    a, b = re.sub(r"\s", "", norm(ref)), re.sub(r"\s", "", norm(hip))
    a, b = a[:6000], b[:6000]
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / max(len(a), 1)


def variante(img, nombre):
    if nombre == "250dpi":
        return img
    if nombre == "150dpi":
        return img.resize((img.width * 150 // 250, img.height * 150 // 250), Image.LANCZOS)
    # "foto": 120 dpi, giro de 2.5 grados, JPEG de baja calidad
    p = img.resize((img.width * 120 // 250, img.height * 120 // 250), Image.LANCZOS).rotate(2.5, expand=True, fillcolor="white")
    b = io.BytesIO(); p.convert("RGB").save(b, "JPEG", quality=35)
    return Image.open(io.BytesIO(b.getvalue()))


def ocr_texto(img):
    doc = ocr.Documento()
    t0 = time.perf_counter()
    palabras = ocr._ocr_imagen(img, doc)
    ULTIMAS["p"] = palabras
    return "\n".join(r.texto for r in ocr.agrupar_renglones(palabras)), time.perf_counter() - t0


print("OCR:", ocr.ocr_disponible())
res = []
for f in sorted(DOCS.glob("*.pdf")):
    prov = f.name.split("_")[0]
    if prov not in ("cespm", "sadm"):
        continue
    contenido = f.read_bytes()
    t0 = time.perf_counter(); nativo = ocr.leer_pdf(contenido); t_nat = time.perf_counter() - t0
    verdad = campos(nativo.texto, prov)
    with pymupdf.open(stream=contenido, filetype="pdf") as pdf:
        base = Image.open(io.BytesIO(pdf[0].get_pixmap(dpi=250).tobytes("png")))
    fila = {"doc": f.name, "proveedor": prov, "seg_nativo": round(t_nat, 3), "verdad": verdad, "variantes": {}}
    for v in ("250dpi", "150dpi", "foto"):
        texto, seg = ocr_texto(variante(base, v))
        obt, obr = campos(texto, prov), campos(texto, prov, reglas=True)
        d = ocr.Documento(renglones=ocr.agrupar_renglones(ULTIMAS["p"]))
        try:
            fv = facturas.extraer_de_documento(d, f.name, "ocr"); tot_v = round(fv.total, 2) if fv.total else None
        except Exception as e:  # noqa: BLE001
            tot_v = None
        verdad_tot = float(verdad["total_a_pagar"].replace(",", "")) if verdad.get("total_a_pagar") else None
        fila["variantes"][v] = {"seg": round(seg, 2), "cer": round(cer(limpio(nativo.texto), limpio(texto)), 4),
                                "total_viaticos": {"verdad": verdad_tot, "ocr": tot_v, "ok": verdad_tot is not None and tot_v == verdad_tot},
                                "campos": {k: {"verdad": verdad[k], "ocr": obt.get(k), "ok": verdad[k] is not None and obt.get(k) == verdad[k]} for k in verdad},
                                "campos_reglas": {k: {"verdad": verdad[k], "ocr": obr.get(k), "ok": verdad[k] is not None and obr.get(k) == verdad[k]} for k in verdad}}
    res.append(fila)
    print(f.name, {v: (d["cer"], sum(c["ok"] for c in d["campos"].values()), sum(c["ok"] for c in d["campos_reglas"].values()), d["total_viaticos"]["ok"], d["seg"]) for v, d in fila["variantes"].items()})

# Fotos reales (sin verdad conocida): solo texto y tiempo
fotos = {}
for f in sorted(DOCS.glob("foto_*")):
    img = Image.open(f)
    texto, seg = ocr_texto(img)
    fotos[f.name] = {"seg": round(seg, 2), "tamano": img.size, "palabras": len(texto.split()), "texto": texto[:3000]}
    print(f.name, img.size, len(texto.split()), "palabras", round(seg, 2), "s")
SALIDA.write_text(json.dumps({"docs": res, "fotos": fotos}, ensure_ascii=False, indent=1), encoding="utf-8")
