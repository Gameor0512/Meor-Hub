# -*- coding: utf-8 -*-
"""Identifica el medidor por la etiqueta que el administrador escribe sobre la foto ("Nave 3A 30/06/2026").

Usa el OCR de Windows, en el equipo. No lee la lectura del contador: el OCR no puede con los rodillos
(0 de 30 en la prueba de docs/arquitectura/03). Si el OCR no está instalado o la etiqueta no se entiende,
devuelve None y la persona elige el medidor de la lista.
"""
from __future__ import annotations

import asyncio
import io
import re
import threading
import unicodedata

_estado: dict = {}
_candado = threading.Lock()


def disponible() -> bool:
    with _candado:
        if "ok" not in _estado:
            try:
                from winrt.windows.media.ocr import OcrEngine

                idiomas = [i.language_tag for i in OcrEngine.available_recognizer_languages]
                _estado["idioma"] = next((i for i in idiomas if i.lower().startswith("es")), idiomas[0] if idiomas else None)
                _estado["ok"] = _estado["idioma"] is not None
            except Exception:  # noqa: BLE001 - winrt ausente o Windows sin OCR
                _estado["ok"] = False
        return _estado["ok"]


async def _reconocer(png: bytes) -> str:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    flujo = InMemoryRandomAccessStream()
    escritor = DataWriter(flujo)
    escritor.write_bytes(png)
    await escritor.store_async()
    await escritor.flush_async()
    escritor.detach_stream()
    flujo.seek(0)
    imagen = await (await BitmapDecoder.create_async(flujo)).get_software_bitmap_async()
    motor = OcrEngine.try_create_from_language(Language(_estado["idioma"]))
    resultado = await motor.recognize_async(imagen)
    return "\n".join(linea.text for linea in resultado.lines)


def texto_de(contenido: bytes) -> str:
    """Texto de la foto con el OCR de Windows ('' si no se pudo)."""
    if not disponible():
        return ""
    try:
        from PIL import Image, ImageOps

        imagen = ImageOps.exif_transpose(Image.open(io.BytesIO(contenido))).convert("RGB")
        imagen.thumbnail((2000, 2000))
        salida = io.BytesIO()
        imagen.save(salida, format="PNG")
        png = salida.getvalue()
    except Exception:  # noqa: BLE001
        return ""
    resultado: dict = {}

    def trabajo():
        try:
            resultado["texto"] = asyncio.run(_reconocer(png))
        except Exception:  # noqa: BLE001
            resultado["texto"] = ""

    hilo = threading.Thread(target=trabajo, daemon=True)
    hilo.start()
    hilo.join(timeout=30)
    return resultado.get("texto", "")


def _norm(texto: str) -> str:
    texto = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto)


SAN_LORENZO = {"N1", "N2", "N3A", "N3B", "N4", "N4WC", "N4LL", "MACRO"}


def medidor_de_texto(texto: str, medidores: list[dict] | None = None) -> str | None:
    """Clave del medidor según la etiqueta, o None si no es claro.

    Con los medidores de San Lorenzo (o sin catálogo) usa las reglas afinadas con sus fotos; en otro proyecto busca
    en la etiqueta la clave, el nombre o la nave/área de cada medidor del catálogo y solo asigna si hay uno."""
    if medidores and {m["clave"] for m in medidores} != SAN_LORENZO:
        return _medidor_generico(texto, medidores)
    t = _norm(texto)
    if re.search(r"areas? comun|macro|parque general", t):
        return "MACRO"
    if re.search(r"\bw\.?\s?c\b|\dwc\b", t):
        return "N4WC"  # el unico medidor de WC es el de la Nave 4
    encontrados = set()
    # "8" junto al 3 es una B mal leida ("Nave 38" = Nave 3B)
    for m in re.finditer(r"nave\s*0?([1-4])\s*['´`]?\s*([ab8](?![0-9]))?\s*(nuev[oa]|llave|oficinas?)?", t):
        n, letra, extra = m.group(1), (m.group(2) or "").replace("8", "b"), m.group(3) or ""
        if n == "3" and letra:
            encontrados.add("N3" + letra.upper())
        elif n == "4" and (extra.startswith("nuev") or extra == "llave"):
            encontrados.add("N4LL")
        elif n in ("1", "2"):
            encontrados.add("N" + n)
        elif n == "4":
            encontrados.add("N4")
    return encontrados.pop() if len(encontrados) == 1 else None


def _medidor_generico(texto: str, medidores: list[dict]) -> str | None:
    t = " " + re.sub(r"[^a-z0-9]+", " ", _norm(texto)) + " "
    if not t.strip():
        return None
    puntos = {}
    for m in medidores:
        mejor = 0
        for alias, peso in ((m.get("nombre", ""), 3), (m.get("nave", ""), 2), (m.get("clave", ""), 1)):
            a = re.sub(r"[^a-z0-9]+", " ", _norm(alias)).strip()
            if a and f" {a} " in t:
                mejor = max(mejor, peso * 100 + len(a))   # a igual tipo de coincidencia, gana la más larga
        if mejor:
            puntos[m["clave"]] = mejor
    if not puntos:
        return None
    orden = sorted(puntos.items(), key=lambda kv: kv[1], reverse=True)
    if len(orden) > 1 and orden[0][1] == orden[1][1]:
        return None
    return orden[0][0]


def identificar(contenido: bytes, medidores: list[dict] | None = None) -> dict:
    texto = texto_de(contenido)
    return {"clave": medidor_de_texto(texto, medidores) if texto else None, "texto": texto[:200], "ocr": disponible()}
