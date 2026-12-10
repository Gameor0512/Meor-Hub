"""Lectura local de facturas en PDF o foto, sin servicios externos.

- PDF con texto: se usan las palabras del PDF con su posición (lectura exacta).
- PDF escaneado o foto: OCR de Windows en español (Windows.Media.Ocr).
- Código QR del SAT: folio fiscal, RFC emisor, RFC receptor y total exacto.

El resultado es un `Documento` con renglones visuales (palabras agrupadas por
altura en la página, con la inclinación corregida), que es lo que necesita el
lector de facturas para encontrar cada importe junto a su etiqueta.
"""
from __future__ import annotations

import asyncio
import io
import re
import threading
from dataclasses import dataclass, field

DPI_OCR = 250
DPI_QR = 200
PAGINAS_MAXIMAS = 4
LADO_MINIMO = 1600
LADO_MAXIMO = 4000


@dataclass
class Palabra:
    texto: str
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def yc(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def alto(self) -> float:
        return max(self.y1 - self.y0, 1.0)


@dataclass
class Renglon:
    palabras: list[Palabra]

    @property
    def y0(self) -> float:
        return min(p.y0 for p in self.palabras)

    @property
    def y1(self) -> float:
        return max(p.y1 for p in self.palabras)

    @property
    def yc(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def alto(self) -> float:
        return sorted(p.alto for p in self.palabras)[len(self.palabras) // 2]

    @property
    def texto(self) -> str:
        return " ".join(p.texto for p in self.palabras)

    def segmentos(self, factor: float = 1.6) -> list["Renglon"]:
        """Divide el renglón donde hay un espacio grande: columnas distintas de la página."""
        partes, actual = [], [self.palabras[0]]
        for anterior, palabra in zip(self.palabras, self.palabras[1:]):
            if palabra.x0 - anterior.x1 > factor * max(anterior.alto, palabra.alto):
                partes.append(Renglon(actual))
                actual = []
            actual.append(palabra)
        partes.append(Renglon(actual))
        return partes


@dataclass
class Documento:
    renglones: list[Renglon] = field(default_factory=list)
    metodo: str = ""
    qr: dict = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "\n".join(r.texto for r in self.renglones)


# ------------------------------------------------------------ OCR de Windows

_estado_ocr: dict = {}
_candado_ocr = threading.Lock()


def idiomas_ocr() -> list[str]:
    """Idiomas con OCR instalados en Windows."""
    from winrt.windows.media.ocr import OcrEngine

    return [i.language_tag for i in OcrEngine.available_recognizer_languages]


def ocr_disponible() -> tuple[bool, str]:
    """(disponible, descripción). Se calcula una sola vez.

    Prefiere español (cualquier variante); si el equipo no lo tiene, usa el idioma
    del perfil o inglés, que leen bien las cifras, y lo avisa.
    """
    with _candado_ocr:
        if not _estado_ocr:
            try:
                from winrt.windows.globalization import Language
                from winrt.windows.media.ocr import OcrEngine

                disponibles = idiomas_ocr()
                elegido = next((i for i in disponibles if i.lower() == "es-mx"), None)                     or next((i for i in disponibles if i.lower().startswith("es")), None)
                aviso = ""
                if elegido is None:
                    motor = OcrEngine.try_create_from_user_profile_languages()
                    elegido = motor.recognizer_language.language_tag if motor else (disponibles[0] if disponibles else None)
                    aviso = " Instale el paquete de OCR de Español para mejorar la lectura de acentos."
                if elegido is None or OcrEngine.try_create_from_language(Language(elegido)) is None:
                    _estado_ocr.update(ok=False, detalle=(
                        "Windows no tiene ningún idioma con OCR instalado. Ejecute diagnostico.bat para ver cómo instalarlo."))
                else:
                    _estado_ocr.update(ok=True, detalle=f"OCR de Windows ({elegido}){' · ' + aviso.strip() if aviso else ''}", idioma=elegido)
            except Exception as error:  # noqa: BLE001 - paquetes winrt ausentes o Windows sin OCR
                _estado_ocr.update(ok=False, detalle=f"OCR de Windows no disponible ({type(error).__name__}). Ejecute instalar_viaticos.bat.")
        return _estado_ocr["ok"], _estado_ocr["detalle"]


async def _reconocer(png: bytes):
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
    decodificador = await BitmapDecoder.create_async(flujo)
    imagen = await decodificador.get_software_bitmap_async()
    motor = OcrEngine.try_create_from_language(Language(_estado_ocr["idioma"]))
    return await motor.recognize_async(imagen)


def _corregir_inclinacion(lineas: list[list[Palabra]]) -> None:
    """Endereza las coordenadas de una foto o escaneo ligeramente girado.

    Calcula la pendiente de cada línea de texto larga y aplica la mediana a todas
    las palabras, para que una etiqueta y su importe queden en el mismo renglón.
    """
    pendientes = []
    for linea in lineas:
        if len(linea) < 2 or linea[-1].x1 - linea[0].x0 < 6 * linea[0].alto:
            continue
        xs, ys = [p.xc for p in linea], [p.yc for p in linea]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        varianza = sum((x - mx) ** 2 for x in xs)
        if varianza:
            pendientes.append(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / varianza)
    if len(pendientes) < 2:
        return
    pendiente = sorted(pendientes)[len(pendientes) // 2]
    if abs(pendiente) < 0.003 or abs(pendiente) > 0.2:
        return
    for linea in lineas:
        for p in linea:
            ajuste = pendiente * p.xc
            p.y0 -= ajuste
            p.y1 -= ajuste


def ocr_png(png: bytes, desplazamiento_y: float = 0.0) -> list[Palabra]:
    """OCR de una imagen PNG. Corre en un hilo propio para no chocar con el ciclo async del servidor."""
    ok, detalle = ocr_disponible()
    if not ok:
        raise RuntimeError(detalle)
    salida: dict = {}

    def trabajo():
        try:
            resultado = asyncio.run(_reconocer(png))
            lineas = []
            for linea in resultado.lines:
                lineas.append([
                    Palabra(w.text, w.bounding_rect.x, w.bounding_rect.y,
                            w.bounding_rect.x + w.bounding_rect.width, w.bounding_rect.y + w.bounding_rect.height)
                    for w in linea.words
                ])
            _corregir_inclinacion(lineas)
            salida["palabras"] = [p for linea in lineas for p in linea]
        except Exception as error:  # noqa: BLE001
            salida["error"] = error

    hilo = threading.Thread(target=trabajo, daemon=True)
    hilo.start()
    hilo.join(timeout=60)
    if "error" in salida:
        raise RuntimeError(f"El OCR falló: {salida['error']}")
    palabras = salida.get("palabras", [])
    for p in palabras:
        p.y0 += desplazamiento_y
        p.y1 += desplazamiento_y
    return palabras


# --------------------------------------------------------------- código QR

_RFC_QR = r"((?:&amp;|[A-Za-zÑñ&]){3,4}[0-9]{6}[A-Za-z0-9]{3})"
RE_QR = {
    "uuid": re.compile(r"[?&]id=([0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12})"),
    "re": re.compile(r"[?&](?:amp;)?re=" + _RFC_QR),
    "rr": re.compile(r"[?&](?:amp;)?rr=" + _RFC_QR),
    "tt": re.compile(r"[?&](?:amp;)?tt=([0-9]+(?:\.[0-9]+)?)"),
}


def leer_qr(imagen) -> dict:
    """Busca el QR de verificación del SAT en una imagen PIL y devuelve sus datos."""
    try:
        import zxingcpp
    except ImportError:
        return {}
    try:
        codigos = zxingcpp.read_barcodes(imagen, formats=zxingcpp.BarcodeFormat.QRCode)
    except Exception:  # noqa: BLE001
        return {}
    for codigo in codigos:
        texto = codigo.text
        if "re=" not in texto or "tt=" not in texto:
            continue
        datos = {}
        for clave, patron in RE_QR.items():
            m = patron.search(texto)
            if m:
                datos[clave] = float(m.group(1)) if clave == "tt" else m.group(1).replace("&amp;", "&").upper()
        if datos.get("tt") is not None:
            return datos
    return {}


# --------------------------------------------------------- armado de renglones


def agrupar_renglones(palabras: list[Palabra]) -> list[Renglon]:
    """Agrupa palabras que están a la misma altura, aunque estén lejos entre sí."""
    renglones: list[Renglon] = []
    for palabra in sorted(palabras, key=lambda p: (p.yc, p.x0)):
        if not palabra.texto.strip():
            continue
        for renglon in reversed(renglones[-8:]):
            if abs(renglon.yc - palabra.yc) <= 0.5 * max(renglon.alto, palabra.alto):
                renglon.palabras.append(palabra)
                break
        else:
            renglones.append(Renglon([palabra]))
    for renglon in renglones:
        renglon.palabras.sort(key=lambda p: p.x0)
    return sorted(renglones, key=lambda r: r.y0)


def _preparar_imagen(imagen):
    """Endereza por EXIF y lleva la imagen a un tamaño adecuado para el OCR."""
    from PIL import Image, ImageOps

    imagen = ImageOps.exif_transpose(imagen).convert("RGB")
    lado = max(imagen.size)
    if lado > LADO_MAXIMO:
        imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    elif lado < LADO_MINIMO:
        escala = LADO_MINIMO / lado
        imagen = imagen.resize((round(imagen.width * escala), round(imagen.height * escala)), Image.LANCZOS)
    # Escala de grises con contraste: recupera cifras tenues de tickets térmicos y fotos.
    return ImageOps.autocontrast(imagen.convert("L"), cutoff=1).convert("RGB")


def _png(imagen) -> bytes:
    salida = io.BytesIO()
    imagen.save(salida, format="PNG")
    return salida.getvalue()


def _ocr_imagen(imagen, doc: Documento, desplazamiento_y: float = 0.0) -> list[Palabra]:
    imagen = _preparar_imagen(imagen)
    if not doc.qr:
        doc.qr = leer_qr(imagen)
    return ocr_png(_png(imagen), desplazamiento_y)


def leer_imagen(contenido: bytes) -> Documento:
    from PIL import Image

    doc = Documento(metodo=ocr_disponible()[1])
    try:
        imagen = Image.open(io.BytesIO(contenido))
    except Exception:  # noqa: BLE001
        raise ValueError("la imagen no se pudo abrir") from None
    doc.renglones = agrupar_renglones(_ocr_imagen(imagen, doc))
    return doc


def _imagen_de_pagina(pdf, pagina):
    """Si la página es un escaneo (una imagen que la cubre), devuelve esa imagen sin renderizar."""
    from PIL import Image

    area_pagina = pagina.rect.width * pagina.rect.height
    for info in pagina.get_images(full=True):
        try:
            rectangulos = pagina.get_image_rects(info[0])
        except Exception:  # noqa: BLE001
            continue
        if rectangulos and rectangulos[0].width * rectangulos[0].height >= 0.6 * area_pagina:
            datos = pdf.extract_image(info[0])
            if datos and datos.get("image"):
                return Image.open(io.BytesIO(datos["image"]))
    return None


def leer_pdf(contenido: bytes) -> Documento:
    import pymupdf
    from PIL import Image

    doc = Documento()
    palabras: list[Palabra] = []
    usados = set()
    with pymupdf.open(stream=contenido, filetype="pdf") as pdf:
        for numero in range(min(PAGINAS_MAXIMAS, pdf.page_count)):
            pagina = pdf[numero]
            desplazamiento = numero * 100000.0  # mantiene separadas las páginas
            propias = [Palabra(w[4], w[0], w[1] + desplazamiento, w[2], w[3] + desplazamiento) for w in pagina.get_text("words")]
            if len(propias) >= 12:
                palabras.extend(propias)
                usados.add("Texto del PDF")
                if not doc.qr:
                    doc.qr = _qr_de_pagina(pdf, pagina, Image)
                continue
            escaneo = _imagen_de_pagina(pdf, pagina)
            if escaneo is None:
                escaneo = Image.open(io.BytesIO(pagina.get_pixmap(dpi=DPI_OCR).tobytes("png")))
            palabras.extend(_ocr_imagen(escaneo, doc, desplazamiento))
            usados.add(ocr_disponible()[1])
    doc.renglones = agrupar_renglones(palabras)
    doc.metodo = " + ".join(sorted(usados)) or "PDF"
    return doc


def _qr_de_pagina(pdf, pagina, Image) -> dict:
    """Primero prueba con las imágenes incrustadas (rápido); si no, renderiza la página."""
    import pymupdf

    for info in pagina.get_images(full=True)[:12]:
        try:
            pix = pymupdf.Pixmap(pdf, info[0])
            if pix.width < 60 or pix.width > 3000 or abs(pix.width - pix.height) > 0.2 * pix.width:
                continue
            if pix.n - pix.alpha >= 4:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            datos = leer_qr(Image.open(io.BytesIO(pix.tobytes("png"))))
            if datos:
                return datos
        except Exception:  # noqa: BLE001
            continue
    imagen = pagina.get_pixmap(dpi=DPI_QR)
    return leer_qr(Image.open(io.BytesIO(imagen.tobytes("png"))))
