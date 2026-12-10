"""Extracción de los datos de facturas que pide la plantilla de viáticos.

Todo se procesa en el equipo, sin servicios externos:
1. XML del CFDI: lectura exacta.
2. PDF o foto: lector especializado en facturas mexicanas sobre el texto del PDF
   o el OCR de Windows, verificado contra el total del código QR del SAT.

Ambas rutas producen una `Factura` normalizada, y `proponer_renglones` la
convierte en renglones con los campos del Excel: fecha, concepto, proveedor,
folio, tasa de IVA, subtotal, IVA (gasolina), ISH y TUA / otros.
"""
from __future__ import annotations

import itertools
import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import ocr
from calculo import calcular_fila, redondear

TAMANO_MAXIMO = 20 * 1024 * 1024
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
EXTENSIONES = {".xml", ".pdf", *EXTENSIONES_IMAGEN}


class ErrorFactura(Exception):
    """Error con un mensaje listo para mostrarse al usuario."""


@dataclass
class Concepto:
    descripcion: str = ""
    clave: str = ""
    importe: float = 0.0         # antes de impuestos y ya sin descuento
    tasa_iva: str = "no_objeto"  # "16" | "8" | "0" | "exento" | "no_objeto"
    iva: float = 0.0
    ieps: float = 0.0
    categoria: str = ""          # si ya se conoce, evita volver a clasificar


@dataclass
class Factura:
    archivo: str
    origen: str   # "xml" | "pdf" | "imagen"
    metodo: str   # cómo se leyó, para mostrarlo al usuario
    emisor_nombre: str = ""
    emisor_rfc: str = ""
    receptor_nombre: str = ""
    receptor_rfc: str = ""
    fecha: date | None = None
    serie: str = ""
    folio: str = ""
    uuid: str = ""
    moneda: str = "MXN"
    tipo_cambio: float = 1.0
    subtotal: float = 0.0
    descuento: float = 0.0
    total: float = 0.0
    fuente_total: str = ""
    conceptos: list[Concepto] = field(default_factory=list)
    ish: float = 0.0
    otros_locales: float = 0.0
    tua_complemento: float = 0.0
    tua_y_otros: float = 0.0
    propina: float = 0.0
    retenciones: float = 0.0
    avisos: list[str] = field(default_factory=list)
    adjuntos: list[str] = field(default_factory=list)  # PDF que acompañan al XML


# ---------------------------------------------------------- categorización

# (concepto, palabras en la descripción, prefijos de ClaveProdServ del SAT, palabras en el nombre del emisor)
REGLAS = [
    ("Hospedaje",
     ["HOSPEDAJE", "HABITACION", "ALOJAMIENTO", "NOCHE DE HOTEL", "TARIFA HAB"],
     ["9011"],
     ["HOTEL", "HOTELES", "INN", "SUITES", "RESORT", "MOTEL", "HOSTAL", "POSADA", "CITY EXPRESS",
      "FIESTA AMERICANA", "MARRIOTT", "HILTON", "HOLIDAY", "AIRBNB", "CAMINO REAL", "NH "]),
    ("Gasolina",
     ["GASOLINA", "MAGNA", "DIESEL", "COMBUSTIBLE"],
     ["151015", "151017"],
     ["GASOLINERA", "GASOLINERAS", "COMBUSTIBLE", "ESTACION DE SERVICIO", "SERVICIO GASOLINERO",
      "PETRO", "OXXO GAS", "G500", "FOSELL", "PEMEX", "HIDROSINA", "REPSOL", "MOBIL", "BP "]),
    ("Vuelo",
     ["VUELO", "BOLETO AEREO", "TARIFA AEREA", "TRANSPORTE AEREO", "PASAJE AEREO", "AEROLINEA"],
     ["781115"],
     ["AEROMEXICO", "AEROVIAS", "VOLARIS", "VUELA COMPANIA DE AVIACION", "AEROENLACES", "VIVA AEROBUS",
      "AVIACION", "AIRLINES", "AEROLINEA", "AEROLINEAS", "MAGNICHARTERS", "AEROMAR"]),
    ("Alimentos",
     ["ALIMENTO", "ALIMENTOS", "CONSUMO", "RESTAURANT", "COMIDA", "BEBIDA", "DESAYUNO", "CENA",
      "ROOM SERVICE", "CAFE", "BUFFET", "PLATILLO", "REFRESCO", "AGUA EMBOTELLADA"],
     ["9010", "50"],
     ["RESTAURANT", "RESTAURANTE", "RESTAURANTES", "CAFE", "CAFETERIA", "STARBUCKS", "CAFE SIRENA",
      "SANBORNS", "VIPS", "TOKS", "ALSEA", "ITALIANNIS", "TACOS", "TAQUERIA", "COCINA", "MARISCOS",
      "BISTRO", "GRILL", "BAR", "OXXO", "SEVEN ELEVEN", "7 ELEVEN", "COFFEE", "ESPRESSO", "TAQUEARTE"]),
    ("Taxi / Uber",
     ["UBER", "DIDI", "CABIFY", "TAXI"],
     [],
     ["UBER", "DIDI", "CABIFY", "TAXI", "TAXIS", "SITIO"]),
    ("Transporte terrestre",
     ["AUTOBUS", "OMNIBUS", "BOLETO DE AUTOBUS", "CAMION"],
     [],
     ["AUTOBUSES", "ADO", "ETN", "OMNIBUS", "PRIMERA PLUS", "ESTRELLA BLANCA", "ESTRELLA ROJA",
      "FUTURA", "TURISTAR", "TUFESA", "AUTOVIAS", "PULLMAN"]),
    ("Renta de auto",
     ["RENTA DE AUTO", "RENTA DE VEHICULO", "RENTA DE AUTOMOVIL", "ARRENDAMIENTO DE AUTO",
      "ARRENDAMIENTO DE VEHICULO", "CAR RENTAL", "RENTA AUTO"],
     [],
     ["HERTZ", "AVIS", "BUDGET", "EUROPCAR", "NATIONAL CAR", "ALAMO", "SIXT", "THRIFTY",
      "ENTERPRISE RENT", "MEX RENT", "RENT A CAR"]),
    ("Casetas / Peajes",
     ["PEAJE", "CASETA", "CUOTA DE AUTOPISTA", "AUTOPISTA", "TELEPEAJE", "IAVE", "TAG"],
     [],
     ["CAPUFE", "AUTOPISTA", "AUTOPISTAS", "CARRETERA", "CARRETERAS", "VIADUCTO", "LIBRAMIENTO",
      "PASE", "IAVE", "TELEVIA", "CAMINOS Y PUENTES"]),
    ("Estacionamiento",
     ["ESTACIONAMIENTO", "PARKING", "PENSION VEHICULAR", "VALET"],
     ["781817"],
     ["ESTACIONAMIENTO", "ESTACIONAMIENTOS", "PARKING"]),
    ("Mensajería",
     ["MENSAJERIA", "PAQUETERIA", "COURIER", "GUIA PREPAGADA"],
     ["781022", "781021"],
     ["DHL", "FEDEX", "ESTAFETA", "REDPACK", "UPS", "PAQUETEXPRESS", "99 MINUTOS", "SENDEX"]),
    ("Papelería",
     ["PAPELERIA", "TONER", "CARTUCHO", "CUADERNO", "ARTICULOS DE OFICINA", "COPIAS", "ENGARGOLADO"],
     ["4412", "4410", "4411", "1411"],
     ["OFFICE DEPOT", "OFFICEMAX", "LUMEN", "PAPELERIA"]),
]

PATRON_ISH = ["ISH", "IMPUESTO SOBRE HOSPEDAJE", "IMPUESTO AL HOSPEDAJE", "IMPUESTO DE HOSPEDAJE",
              "IMP HOSPEDAJE", "IMPUESTO HOSPEDAJE", "IMP S HOSPEDAJE"]
PATRON_TUA = ["TUA", "TARIFA DE USO DE AEROPUERTO", "USO DE AEROPUERTO", "DERECHO DE USO DE AEROPUERTO",
              "CARGOS DE AEROPUERTO", "IMPUESTO AEROPORTUARIO"]
PATRON_PROPINA = ["PROPINA", "PROPINAS"]


def _sin_acentos(texto) -> str:
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).upper()


def _normalizar(texto) -> str:
    return " " + re.sub(r"[^A-Z0-9&]+", " ", _sin_acentos(texto)).strip() + " "


def _contiene(texto_normalizado: str, palabras: list[str]) -> bool:
    for palabra in palabras:
        clave = palabra.strip()
        if len(clave) <= 4:
            if f" {clave} " in texto_normalizado:
                return True
        elif f" {clave}" in texto_normalizado:  # admite plurales: HOTEL -> HOTELES
            return True
    return False


def categorizar(descripcion: str = "", clave: str = "", emisor: str = "") -> str:
    texto = _normalizar(descripcion)
    if texto.strip():
        for concepto, palabras, _, _ in REGLAS:
            if _contiene(texto, palabras):
                return concepto
    clave = re.sub(r"\D", "", str(clave or ""))
    if clave:
        for concepto, _, prefijos, _ in REGLAS:
            if any(clave.startswith(p) for p in prefijos):
                return concepto
    nombre = _normalizar(emisor)
    if nombre.strip():
        for concepto, _, _, palabras in REGLAS:
            if _contiene(nombre, palabras):
                return concepto
    return "Otros"


def categorizar_por_claves_impresas(texto: str) -> str:
    """Concepto según la ClaveProdServ del SAT impresa en la factura (8 cifras sueltas).

    Solo usa prefijos de 4+ cifras y descarta números que parecen fecha (14112025) o parte de un UUID.
    """
    for clave in re.findall(r"(?<![\w-])(\d{8})(?![\w-])", texto):
        dia, mes = int(clave[:2]), int(clave[2:4])
        if 1 <= dia <= 31 and 1 <= mes <= 12 and clave[4:6] == "20":
            continue
        for concepto, _, prefijos, _ in REGLAS:
            if any(len(p) >= 4 and clave.startswith(p) for p in prefijos):
                return concepto
    return "Otros"


# ------------------------------------------------------------ utilidades


def _num(valor) -> float:
    if valor in (None, ""):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    try:
        return float(str(valor).replace(",", "").replace("$", "").strip())
    except ValueError:
        return 0.0


def _fecha(texto) -> date | None:
    if not texto:
        return None
    texto = str(texto).strip()
    for formato, largo in (("%Y-%m-%dT%H:%M:%S", 19), ("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto[:largo], formato).date()
        except ValueError:
            pass
    return None


def _tasa(valor: float) -> str:
    if valor > 1:
        valor /= 100
    if valor >= 0.12:
        return "16"
    if valor > 0:
        return "8"
    return "0"


def _local(etiqueta: str) -> str:
    return etiqueta.rsplit("}", 1)[-1]


def _atributos(nodo) -> dict:
    return {k.rsplit("}", 1)[-1].lower(): v for k, v in nodo.attrib.items()}


PALABRAS_MENORES = {"de", "del", "la", "las", "los", "el", "y", "e", "en", "a", "para", "por", "con"}
SIGLAS = {"sa", "cv", "sapi", "sab", "sc", "rl", "srl", "ac", "sas", "sofom", "enr", "s", "de"}


def nombre_legible(nombre: str) -> str:
    """Convierte 'HOTEL GALERIAS DE AGUASCALIENTES' en 'Hotel Galerias de Aguascalientes'."""
    nombre = " ".join(str(nombre or "").split())
    if not nombre or nombre != nombre.upper() or not any(c.isalpha() for c in nombre):
        return nombre[:80]
    palabras = []
    for i, palabra in enumerate(nombre.split(" ")):
        minuscula = palabra.lower()
        limpia = minuscula.replace(".", "").replace(",", "")
        if i > 0 and minuscula in PALABRAS_MENORES:
            palabras.append(minuscula)
        elif limpia in SIGLAS and i > 0:
            palabras.append(palabra)
        else:
            palabras.append(minuscula[:1].upper() + minuscula[1:])
    return " ".join(palabras)[:80]


# ------------------------------------------------------------ CFDI (XML)


def leer_cfdi(contenido: bytes, archivo: str) -> Factura:
    try:
        raiz = ET.fromstring(contenido)
    except ET.ParseError as error:
        raise ErrorFactura(f"{archivo}: el XML no se pudo leer ({error}).") from None
    if _local(raiz.tag) != "Comprobante":
        raise ErrorFactura(f"{archivo}: el XML no es un CFDI (no tiene el nodo Comprobante).")

    a = _atributos(raiz)
    f = Factura(archivo=archivo, origen="xml", metodo=f"CFDI {a.get('version', '')} (XML)".replace("  ", " "))
    f.serie, f.folio = a.get("serie", "").strip(), a.get("folio", "").strip()
    f.fecha = _fecha(a.get("fecha"))
    f.subtotal, f.descuento, f.total = _num(a.get("subtotal")), _num(a.get("descuento")), _num(a.get("total"))
    f.fuente_total = "XML"
    f.moneda = (a.get("moneda") or "MXN").upper()
    f.tipo_cambio = _num(a.get("tipocambio")) or 1.0
    tipo = (a.get("tipodecomprobante") or "I").upper()
    if tipo in ("P", "N", "T", "PAGO", "NOMINA", "TRASLADO"):
        raise ErrorFactura(f"{archivo}: el CFDI es de tipo {tipo} (pago, nómina o traslado), no una factura de gasto.")
    if tipo in ("E", "EGRESO"):
        f.avisos.append("El CFDI es de egreso (nota de crédito). Revise si debe restarse en lugar de sumarse.")

    traslados_comprobante = []
    conceptos_con_iva = False
    for hijo in raiz:
        nombre = _local(hijo.tag)
        if nombre == "Emisor":
            ea = _atributos(hijo)
            f.emisor_rfc, f.emisor_nombre = ea.get("rfc", ""), ea.get("nombre", "")
        elif nombre == "Receptor":
            ra = _atributos(hijo)
            f.receptor_rfc, f.receptor_nombre = ra.get("rfc", ""), ra.get("nombre", "")
        elif nombre == "Conceptos":
            for nodo in hijo:
                if _local(nodo.tag) != "Concepto":
                    continue
                concepto, con_iva = _leer_concepto(nodo)
                conceptos_con_iva |= con_iva
                f.conceptos.append(concepto)
        elif nombre == "Impuestos":
            ia = _atributos(hijo)
            f.retenciones = _num(ia.get("totalimpuestosretenidos"))
            for nodo in hijo.iter():
                if _local(nodo.tag) == "Traslado":
                    traslados_comprobante.append(_atributos(nodo))
        elif nombre == "Complemento":
            _leer_complementos(hijo, f)

    if not conceptos_con_iva and traslados_comprobante:
        _repartir_impuestos(f, traslados_comprobante)
    if not f.conceptos:
        f.conceptos.append(Concepto(descripcion="", importe=f.subtotal - f.descuento, tasa_iva="0"))
    return f


def _leer_concepto(nodo) -> tuple[Concepto, bool]:
    a = _atributos(nodo)
    concepto = Concepto(
        descripcion=a.get("descripcion", ""),
        clave=a.get("claveprodserv", ""),
        importe=_num(a.get("importe")) - _num(a.get("descuento")),
    )
    con_iva = False
    for traslado in nodo.iter():
        if _local(traslado.tag) != "Traslado":
            continue
        t = _atributos(traslado)
        impuesto = t.get("impuesto", "").upper()
        if impuesto in ("002", "IVA"):
            con_iva = True
            if t.get("tipofactor", "").lower() == "exento":
                concepto.tasa_iva = "exento"
            else:
                concepto.tasa_iva = _tasa(_num(t.get("tasaocuota") or t.get("tasa")))
            concepto.iva += _num(t.get("importe"))
        elif impuesto in ("003", "IEPS"):
            concepto.ieps += _num(t.get("importe"))
    return concepto, con_iva


def _repartir_impuestos(f: Factura, traslados: list[dict]) -> None:
    """CFDI 3.2 o sin impuestos por concepto: reparte los traslados del comprobante."""
    iva = [t for t in traslados if t.get("impuesto", "").upper() in ("002", "IVA")]
    ieps = sum(_num(t.get("importe")) for t in traslados if t.get("impuesto", "").upper() in ("003", "IEPS"))
    base = sum(c.importe for c in f.conceptos) or 1.0
    if iva:
        tasa = _tasa(_num(iva[0].get("tasaocuota") or iva[0].get("tasa")))
        total_iva = sum(_num(t.get("importe")) for t in iva)
        for c in f.conceptos:
            c.tasa_iva = tasa
            c.iva = total_iva * c.importe / base
        if len({_tasa(_num(t.get("tasaocuota") or t.get("tasa"))) for t in iva}) > 1:
            f.avisos.append("La factura trae varias tasas de IVA sin desglose por concepto. Revise la tasa de cada renglón.")
    for c in f.conceptos:
        c.ieps += ieps * c.importe / base


def _leer_complementos(complemento, f: Factura) -> None:
    for nodo in complemento.iter():
        nombre = _local(nodo.tag)
        a = _atributos(nodo)
        if nombre == "TimbreFiscalDigital":
            f.uuid = a.get("uuid", "").upper()
        elif nombre == "TrasladosLocales":
            impuesto = _normalizar(a.get("imploctrasladado", ""))
            importe = _num(a.get("importe"))
            if _contiene(impuesto, ["ISH", "HOSPEDAJE", "HOSP"]):
                f.ish += importe
            else:
                f.otros_locales += importe
        elif nombre == "RetencionesLocales":
            f.retenciones += _num(a.get("importe"))
        elif nombre == "Aerolineas":
            f.tua_complemento += _num(a.get("tua"))
        elif nombre == "OtrosCargos":
            f.tua_complemento += _num(a.get("totalcargos"))


# ------------------------------------- lector especializado de PDF y fotos

# Etiquetas de cada campo, sobre el texto normalizado (mayúsculas, sin acentos ni signos).
ETIQUETAS = {
    "subtotal": [r"\bSUB ?TOTAL\b", r"\bTARIFA\b(?! DE USO)"],
    "descuento": [r"\bDESCUENTOS?\b"],
    "iva": [r"\bI ?V ?A\b", r"\bIMPUESTO AL VALOR AGREGADO\b", r"\bIMPUESTOS? TRASLADADOS?\b"],
    "ieps": [r"\bI ?E ?P ?S\b"],
    "ish": [r"\bI ?S ?H\b", r"\bIMP(?:UESTO)?S? (?:SOBRE |AL |DE |S )?HOSPEDAJE\b", r"\bIMPUESTOS? LOCAL(?:ES)?\b",
            r"\bIMPUESTO ESTATAL\b"],
    "tua": [r"\bT ?U ?A\b", r"\bUSO DE AEROPUERTO\b"],
    "propina": [r"\bPROPINAS?\b", r"\bSERVICIO VOLUNTARIO\b"],
    "retenciones": [r"\bRETEN(?:CION|CIONES|IDO|IDOS)\b"],
    "total": [r"(?<!SUB )\bTOTAL\b"],
}
# Renglones donde la etiqueta aparece pero el importe no corresponde al campo.
EXCLUSIONES = {
    "iva": r"RETEN",
    "ish": r"RETEN",
    "total": r"SUB ?TOTAL|IMPUESTO|\bI ?V ?A\b|RETEN|TRASLAD|DESCUENTO|ARTICULO|PIEZA|LETRA|PAGINA|PRODUCTOS",
}
OPCIONALES = ("descuento", "iva", "ieps", "ish", "tua", "propina", "retenciones")

RE_IMPORTE = [
    (re.compile(r"^\d{1,3}(?:,\d{3})+\.\d{2}$"), lambda t: t.replace(",", "")),
    (re.compile(r"^\d+\.\d{2}$"), lambda t: t),
    (re.compile(r"^\d{1,3}(?:\.\d{3})+,\d{2}$"), lambda t: t.replace(".", "").replace(",", ".")),
    (re.compile(r"^\d+,\d{2}$"), lambda t: t.replace(",", ".")),
]
# Lecturas equivocadas frecuentes del OCR en cifras (los ceros con punto o diagonal de los tickets).
CONFUSIONES_OCR = str.maketrans({"O": "0", "o": "0", "D": "0", "Q": "0", "e": "0", "E": "0", "@": "0", "ê": "0", "Ê": "0",
                                 "a": "0", "l": "1", "I": "1", "|": "1", "i": "1", "S": "5", "s": "5", "B": "8"})
RE_CERO_ENTRE_CIFRAS = re.compile(r"(?<=\d)[eEoOQD@êÊ](?=[\d/.:-])|(?<=[/.:-])[eEoOQD@êÊ](?=\d)")
RE_UUID = re.compile(r"\b[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\b", re.IGNORECASE)
RE_RFC = re.compile(r"\b([A-ZÑ&]{3,4})([0-9OIlSB]{6})([A-Z0-9]{3})\b")
MESES = {"ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8, "AUG": 8,
         "SEP": 9, "SET": 9, "OCT": 10, "NOV": 11, "DIC": 12, "DEC": 12, "JAN": 1}
TEXTO_GENERICO = re.compile(
    r"FACTURA|CFDI|COMPROBANTE|REPRESENTACION|IMPRESA|PAGINA|TICKET|RECIBO|NOTA DE VENTA|ORIGINAL|COPIA|"
    r"FISCAL|VERSION|REGIMEN|DOMICILIO|LUGAR|EXPEDICION|FECHA|SERIE|FOLIO|CLIENTE|RECEPTOR|USO CFDI|"
    r"CODIGO POSTAL|\bC P\b|CALLE|\bCOL\b|\bTEL\b|BIENVENID|GRACIAS|\bRFC\b|SUCURSAL|CAJA|CAJERO|"
    r"CLAVE|DESCRIPCION|CANTIDAD|\bCANT\b|UNIDAD|IMPORTE|VALOR UNITARIO|PRECIO|SUBTOTAL|\bTOTAL\b|SELLO|CERTIFICADO|"
    r"\bINGRESO\b|\bEGRESO\b|\bTIPO\b|EXPORTACION|ORDEN DE COMPRA")
# Renglones de domicilio: nunca son el nombre del emisor.
DIRECCION = re.compile(
    r"\b(CARRETERA|KM|CALLE|AV|AVE|AVENIDA|BLVD|BOULEVARD|CALZ|CALZADA|COLONIA|COL|INT|EXT|ESQ|PISO|LOCAL|MZ|LT|"
    r"MANZANA|LOTE|NUM|S N|C P|CP|DELEGACION|ALCALDIA|MUNICIPIO)\b|\b\d{5}\b")


def _normal(texto) -> str:
    return re.sub(r"[^A-Z0-9&]+", " ", _sin_acentos(texto)).strip()


def _indexar(renglon) -> tuple[str, list[int]]:
    """Texto normalizado del renglón y, por cada carácter, el índice de la palabra de origen."""
    partes, mapa = [], []
    for i, palabra in enumerate(renglon.palabras):
        n = _normal(palabra.texto)
        if not n:
            continue
        if partes:
            partes.append(" ")
            mapa.append(i)
        partes.append(n)
        mapa.extend([i] * len(n))
    return "".join(partes), mapa


def _importe(texto: str) -> float | None:
    if "%" in texto:
        return None
    t = texto.replace("$", "").replace("MXN", "").replace("M.N.", "").strip(" *:;()[]-+=")
    if sum(c.isdigit() for c in t) < 2:
        return None
    for candidato in (t, t.translate(CONFUSIONES_OCR)):
        for patron, convertir in RE_IMPORTE:
            if patron.match(candidato):
                return float(convertir(candidato))
    return None


def _importes_desde(palabras, inicio: int) -> list[float]:
    """Importes en las palabras a partir de `inicio`; une '143' + '.' + '38' cuando el OCR las separa."""
    valores, i = [], inicio
    while i < len(palabras) and len(valores) < 3:
        valor, usadas = _importe(palabras[i].texto), 1
        for extra in (2, 3):
            if valor is not None or i + extra > len(palabras):
                break
            valor, usadas = _importe("".join(p.texto for p in palabras[i:i + extra])), extra
        if valor is not None:
            valores.append(valor)
            i += usadas
        else:
            i += 1
    return valores


def _candidatos(renglones) -> dict[str, list[float]]:
    """Importes que aparecen junto a cada etiqueta, del final del documento hacia el inicio."""
    candidatos = {campo: [] for campo in ETIQUETAS}
    indexados = [_indexar(r) for r in renglones]
    for k in range(len(renglones) - 1, -1, -1):
        texto, mapa = indexados[k]
        if not texto:
            continue
        for campo, patrones in ETIQUETAS.items():
            if campo in EXCLUSIONES and re.search(EXCLUSIONES[campo], texto):
                continue
            for patron in patrones:
                m = re.search(patron, texto)
                if not m:
                    continue
                fin = mapa[m.end() - 1]
                valores = _importes_desde(renglones[k].palabras, fin + 1)
                if not valores:
                    # Etiqueta arriba e importe abajo (formatos en recuadros).
                    etiqueta = renglones[k].palabras[fin]
                    for siguiente in renglones[k + 1:k + 3]:
                        if siguiente.y0 - renglones[k].y1 > 2.5 * renglones[k].alto:
                            break
                        cercanas = [p for p in siguiente.palabras if p.x1 >= etiqueta.x0 - 2 * etiqueta.alto]
                        valores = _importes_desde(cercanas, 0)[:1]
                        if valores:
                            break
                for valor in valores:
                    if valor not in candidatos[campo]:
                        candidatos[campo].append(valor)
                break
    return candidatos


def _iva_coherente(c: dict) -> bool:
    base = c["subtotal"] - c["descuento"]
    return c["iva"] > 0 and any(abs(c["iva"] - redondear(base * tasa)) <= 0.02 for tasa in (0.16, 0.08))


def _resolver_importes(candidatos: dict, total: float | None, total_exacto: bool = False) -> tuple[dict, float | None, list[str]]:
    """Elige la combinación de importes que cuadra con el total.

    `total_exacto` indica que el total viene del QR del SAT y no puede estar mal leído.
    """
    avisos = []
    opciones = {"subtotal": candidatos["subtotal"][:4]}
    for campo in OPCIONALES:
        opciones[campo] = [0.0] + candidatos[campo][:3]

    def suma(c):
        return c["subtotal"] - c["descuento"] + c["iva"] + c["ieps"] + c["ish"] + c["tua"] + c["propina"] - c["retenciones"]

    def plausible(c):
        base = c["subtotal"] - c["descuento"]
        if base <= 0 or c["descuento"] > c["subtotal"]:
            return False
        if c["iva"] and not 0.03 <= c["iva"] / base <= 0.175:
            return False
        return not (c["ish"] and c["ish"] > 0.07 * base) and not (c["propina"] and c["propina"] > 0.35 * base)

    campos = ["subtotal", *OPCIONALES]
    if total is None:
        elegido = {c: (opciones[c][1] if c != "subtotal" and len(opciones[c]) > 1 else (opciones[c][0] if opciones[c] else 0.0)) for c in campos}
        if not candidatos["subtotal"]:
            return elegido, None, ["No se encontraron el subtotal ni el total. Capture los importes."]
        total = suma(elegido)
        return elegido, total, ["No se encontró el total impreso; se calculó con los importes leídos. Revíselos."]

    mejor, mejor_clave = None, None
    if opciones["subtotal"]:
        for valores in itertools.product(*(opciones[c] for c in campos)):
            combo = dict(zip(campos, valores))
            if not plausible(combo):
                continue
            clave = (round(abs(suma(combo) - total), 2), -sum(1 for v in valores if v))
            if mejor_clave is None or clave < mejor_clave:
                mejor, mejor_clave = combo, clave

    if mejor is not None and mejor_clave[0] > 0.05 and not total_exacto and _iva_coherente(mejor):
        # Subtotal e IVA son coherentes entre sí: lo más probable es que el OCR leyó mal el total.
        suma_importes = redondear(suma(mejor))
        avisos.append(f"El total impreso (${total:,.2f}) no coincide con la suma de sus importes (${suma_importes:,.2f}); "
                      "se usó la suma. Verifique contra el archivo.")
        return mejor, suma_importes, avisos

    if mejor is None or mejor_clave[0] > 0.05:
        # Sin subtotal que cuadre: se deduce del total y de los impuestos leídos.
        deducido, deducida = None, None
        for valores in itertools.product(*(opciones[c] for c in OPCIONALES)):
            combo = dict(zip(OPCIONALES, valores))
            combo["subtotal"] = total + combo["descuento"] - combo["iva"] - combo["ieps"] - combo["ish"] - combo["tua"] - combo["propina"] + combo["retenciones"]
            if not plausible(combo):
                continue
            base = combo["subtotal"] - combo["descuento"]
            razon = combo["iva"] / base if base else 0
            clave = (round(min(abs(razon - 0.16), abs(razon - 0.08), 0.05 if razon == 0 else 1), 3), -sum(1 for v in valores if v))
            if deducida is None or clave < deducida:
                deducido, deducida = combo, clave
        if deducido is not None and (mejor is None or deducida[0] <= 0.01):
            deducido["subtotal"] = redondear(deducido["subtotal"])
            avisos.append("El subtotal se calculó a partir del total y de los impuestos leídos.")
            return deducido, total, avisos
        if mejor is None:
            return {c: (opciones[c][0] if c == "subtotal" and opciones[c] else 0.0) for c in campos} | {"subtotal": total}, total, [
                "No se pudo desglosar la factura; se registró el total como subtotal. Revise tasa e importes."]
        avisos.append(f"Los importes leídos no cuadran con el total por ${mejor_clave[0]:,.2f}. Revíselos contra el archivo.")
    return mejor, total, avisos


def _fecha_en(texto: str) -> date | None:
    t = _sin_acentos(texto)
    for _ in range(2):  # "2E26" -> "2026", "1E/" -> "10/"
        t = RE_CERO_ENTRE_CIFRAS.sub("0", t)
    t = re.sub(r"(?<![0-9])2[B8](?=[0-9]{2}(?![0-9]))", "20", t)  # año "2B26" -> "2026"
    patrones = [
        (r"(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})", lambda g: (int(g[0]), int(g[1]), int(g[2]))),
        (r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b", lambda g: (int(g[2]), int(g[1]), int(g[0]))),
        (r"\b(\d{1,2})[\s/.-]*(?:DE\s+)?([A-Z0]{3,10})\.?[\s/.-]*(?:DE\s+|DEL\s+)?(20\d{2})\b",
         lambda g: (int(g[2]), MESES.get(g[1][:3].replace("0", "O"), 0), int(g[0]))),
        (r"\b(\d{1,2})/(\d{1,2})/(\d{2})\b", lambda g: (2000 + int(g[2]), int(g[1]), int(g[0]))),
    ]
    for patron, convertir in patrones:
        for m in re.finditer(patron, t):
            anio, mes, dia = convertir(m.groups())
            if mes > 12 and dia <= 12:
                mes, dia = dia, mes
            try:
                return date(anio, mes, dia)
            except ValueError:
                continue
    return None


def _buscar_fecha(renglones) -> date | None:
    for preferida in (r"FECHA (?:Y HORA )?(?:DE )?(?:EMISION|EXPEDICION)", r"\bFECHA\b(?!.*(TIMBRADO|CERTIFICACION|VENCIMIENTO|PAGO|NACIMIENTO))"):
        for k, renglon in enumerate(renglones):
            texto = _normal(renglon.texto)
            if re.search(preferida, texto):
                for candidato in [renglon] + renglones[k + 1:k + 2]:
                    fecha = _fecha_en(candidato.texto)
                    if fecha:
                        return fecha
    for renglon in renglones:
        fecha = _fecha_en(renglon.texto)
        if fecha and 2000 <= fecha.year <= 2100:
            return fecha
    return None


def _token_despues(renglon, mapa_fin: int, valido, saltar=("NO", "NUM", "NUMERO", "DE", "Y", "FOLIO", "SERIE", "INTERNO", "#")) -> str:
    """Primer dato después de una etiqueta; también lo toma si el OCR lo pegó a ella ('Serie:C')."""
    propia = renglon.palabras[mapa_fin].texto
    textos = [propia.split(":", 1)[1]] if ":" in propia else []
    textos += [p.texto for p in renglon.palabras[mapa_fin + 1:mapa_fin + 6]]
    for texto in textos:
        token = texto.strip(" :#.,;()").upper()
        if not token or _normal(token) in saltar:
            continue
        token = RE_CERO_ENTRE_CIFRAS.sub("0", token)
        return token if valido(token) else ""
    return ""


def _valor_junto_a(renglon, patron: str) -> str:
    """Texto que acompaña a una etiqueta: lo que sigue en su misma columna o, si no hay, la columna de al lado.

    Cubre "Folio: A-1", "Folio Interno ‖ RILE - 166" y "INGRESO ‖ F16711".
    """
    segmentos = renglon.segmentos()
    for i, segmento in enumerate(segmentos):
        texto, mapa = _indexar(segmento)
        m = re.search(patron, texto)
        if not m:
            continue
        valor = " ".join(p.texto for p in segmento.palabras[mapa[m.end() - 1] + 1:])
        valor = re.sub(r"^(?:INTERNO|NO\.?|N[UÚ]M(?:ERO)?\.?|#|:)\s*", "", valor.strip(" :#"), flags=re.IGNORECASE).strip(" :#")
        if not valor and i + 1 < len(segmentos):
            valor = segmentos[i + 1].texto.strip(" :#")
        return valor
    return ""


def _buscar_folio(renglones) -> tuple[str, str]:
    serie = folio = ""
    es_folio = lambda t: bool(re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,24}", t)) and any(c.isdigit() for c in t)  # noqa: E731
    es_serie = lambda t: bool(re.fullmatch(r"[A-Z0-9]{1,10}", t)) and t not in {"CSD", "SAT", "DEL", "CERTIFICADO"}  # noqa: E731

    def limpiar_folio(valor: str) -> str:
        valor = RE_CERO_ENTRE_CIFRAS.sub("0", re.sub(r"\s*-\s*", "-", valor.upper()))  # "RILE - 166" -> "RILE-166"
        token = valor.split()[0] if valor.split() else ""
        return token if es_folio(token) else ""

    for renglon in renglones:
        texto, mapa = _indexar(renglon)
        if not serie:
            m = re.search(r"\bSERIE\b(?! DEL?\b)(?! CSD)(?! CERTIFICADO)(?! Y FOLIO)", texto)
            if m:
                serie = _token_despues(renglon, mapa[m.end() - 1], es_serie)
        if not folio:
            for patron in (r"\bFOLIO\b(?! FISCAL)", r"\bNO ?(?:DE )?FACTURA\b", r"\bFACTURA NO\b", r"\bNO ?(?:DE )?TICKET\b",
                           r"\bTICKET\b", r"\bFACTURA\b"):
                if re.search(patron, texto):
                    folio = limpiar_folio(_valor_junto_a(renglon, patron))
                    if folio:
                        break
    if not folio:
        # Formato "INGRESO ‖ F16711": el tipo de comprobante junto al folio, en el encabezado.
        for renglon in renglones[:12]:
            if re.search(r"\bINGRESO\b", _normal(renglon.texto)):
                folio = limpiar_folio(_valor_junto_a(renglon, r"\bINGRESO\b"))
                if folio:
                    break
    if serie and folio and (folio == serie or folio.startswith(serie)):
        serie = ""
    return serie, folio


def _rfcs(texto: str) -> list[str]:
    encontrados = []
    for letras, fecha, homoclave in RE_RFC.findall(_sin_acentos(texto).replace("Ñ", "N")):
        fecha = fecha.translate(CONFUSIONES_OCR)
        if not (1 <= int(fecha[2:4]) <= 12 and 1 <= int(fecha[4:6]) <= 31):
            continue
        rfc = letras + fecha + homoclave
        if rfc not in encontrados:
            encontrados.append(rfc)
    return encontrados


def _buscar_emisor(renglones, rfc_emisor: str) -> str:
    def limpiar(texto: str) -> str:
        # Lo que sigue al nombre en el mismo bloque: RFC, régimen o el título del documento.
        texto = re.split(r"\bR\.?F\.?C\.?\b|\bR[eé]gimen\b|\bFACTURA\b|\bCFDI\b|\bCOMPROBANTE\b|\bTICKET\b|\bRECIBO\b|\bNOTA DE VENTA\b",
                         texto, flags=re.IGNORECASE)[0]
        return texto.strip(" :-|,.")

    def parece_nombre(texto: str) -> bool:
        letras = sum(c.isalpha() for c in texto)
        normal = _normal(texto)
        return (letras >= 5 and letras / max(len(texto.replace(" ", "")), 1) > 0.6
                and not TEXTO_GENERICO.search(normal) and not DIRECCION.search(normal))

    # Se trabaja por columnas: un renglón de la página puede mezclar el emisor con el folio o la fecha.
    columnas = [r.segmentos() for r in renglones[:60]]

    def debajo(k: int, segmento):
        if k + 1 >= len(columnas):
            return None
        return next((s for s in columnas[k + 1] if s.palabras[0].x0 < segmento.palabras[-1].x1 and s.palabras[-1].x1 > segmento.palabras[0].x0), None)

    en_receptor = False  # dentro del bloque del receptor, "Nombre:" es el de la empresa, no el del emisor
    etiqueta = r"\bRAZON SOCIAL\b|\bNOMBRE (?:DEL )?EMISOR\b|^EMISOR\b|^NOMBRE\b"
    for k, segmentos in enumerate(columnas[:40]):
        inicio = _normal(segmentos[0].texto)
        if re.match(r"(RECEPTOR|CLIENTE|DATOS DEL CLIENTE|FACTURAR A)\b", inicio):
            en_receptor = True
        elif re.match(r"EMISOR\b", inicio):
            en_receptor = False
        for segmento in segmentos:
            texto, mapa = _indexar(segmento)
            if en_receptor or re.search(r"RECEPTOR|CLIENTE", texto) or not re.search(etiqueta, texto):
                continue
            m = re.search(etiqueta, texto)
            candidato = limpiar(" ".join(p.texto for p in segmento.palabras[mapa[m.end() - 1] + 1:]))
            if not parece_nombre(candidato):
                siguiente = segmentos[segmentos.index(segmento) + 1] if segmento is not segmentos[-1] else None
                if siguiente is not None and parece_nombre(limpiar(siguiente.texto)):
                    candidato = limpiar(siguiente.texto)  # "Nombre: ‖ EL MUSEO DEL PASTOR"
                elif debajo(k, segmento) is not None:
                    candidato = limpiar(debajo(k, segmento).texto)
            if parece_nombre(candidato):
                return candidato[:80]
    if rfc_emisor:
        for k, segmentos in enumerate(columnas):
            for segmento in segmentos:
                if rfc_emisor not in _rfcs(segmento.texto):
                    continue
                antes = limpiar(segmento.texto)
                if parece_nombre(antes):
                    return antes[:80]
                for previos in reversed(columnas[max(0, k - 5):k]):
                    for previo in previos:
                        if abs(previo.palabras[0].x0 - segmento.palabras[0].x0) <= 3 * segmento.alto and parece_nombre(previo.texto):
                            return limpiar(previo.texto)[:80]
    for segmentos in columnas[:12]:
        for segmento in segmentos:
            if parece_nombre(limpiar(segmento.texto)):
                return limpiar(segmento.texto)[:80]
    return ""


def extraer_de_documento(doc: "ocr.Documento", archivo: str, origen: str) -> Factura:
    """Lector especializado: saca de un PDF o una foto los campos de la plantilla."""
    f = Factura(archivo=archivo, origen=origen, metodo=doc.metodo)
    f.avisos.extend(doc.avisos)
    renglones = doc.renglones
    texto = doc.texto
    if len(texto.strip()) < 20:
        f.avisos.append("No se pudo leer texto en el archivo. Capture los datos.")
        f.conceptos.append(Concepto(tasa_iva="16"))
        return f

    qr = doc.qr or {}
    rfcs = _rfcs(texto)
    f.emisor_rfc = qr.get("re") or (rfcs[0] if rfcs else "")
    f.receptor_rfc = qr.get("rr") or next((r for r in rfcs if r != f.emisor_rfc), "")
    uuid = RE_UUID.search(texto)
    f.uuid = qr.get("uuid") or (uuid.group(0).upper() if uuid else "")
    f.emisor_nombre = _buscar_emisor(renglones, f.emisor_rfc)
    f.fecha = _buscar_fecha(renglones)
    f.serie, f.folio = _buscar_folio(renglones)

    candidatos = _candidatos(renglones)
    total = qr.get("tt")
    if total:
        f.fuente_total = "QR del SAT"
        f.metodo += " · QR del SAT"
    elif candidatos["total"]:
        total = max(candidatos["total"])
        f.fuente_total = "impreso"
    importes, total, avisos = _resolver_importes(candidatos, total, total_exacto=f.fuente_total == "QR del SAT")
    f.avisos.extend(avisos)
    f.total = total or 0.0
    f.subtotal, f.descuento = importes["subtotal"], importes["descuento"]
    f.ish, f.tua_y_otros, f.propina, f.retenciones = importes["ish"], importes["tua"], importes["propina"], importes["retenciones"]

    base = f.subtotal - f.descuento
    tasa = _tasa(importes["iva"] / base) if base > 0 and importes["iva"] else "0"
    # La clave del SAT impresa en la factura (ClaveProdServ) es la pista más confiable del concepto.
    categoria = categorizar_por_claves_impresas(texto[:8000])
    if categoria == "Otros":
        categoria = categorizar(emisor=f.emisor_nombre)
    if categoria == "Otros":
        categoria = categorizar(descripcion=texto[:6000])
    if categoria == "Otros":  # nombre comercial en el encabezado (p. ej. una aerolínea)
        categoria = categorizar(emisor=" ".join(r.texto for r in renglones[:8]))
    f.conceptos.append(Concepto(importe=base, tasa_iva=tasa, iva=importes["iva"], ieps=importes["ieps"], categoria=categoria))
    if tasa == "0" and base > 0:
        f.avisos.append("No se encontró IVA desglosado; se registró como IVA 0%. Si el comprobante incluye IVA, corrija la tasa.")
    if not f.emisor_nombre:
        f.avisos.append("No se identificó el nombre del proveedor.")
    return f


# ----------------------------------------------- de factura a renglones


def _convertir_moneda(f: Factura) -> None:
    if f.moneda in ("MXN", "XXX", "") or f.tipo_cambio in (0, 1):
        if f.moneda not in ("MXN", "XXX", ""):
            f.avisos.append(f"La factura está en {f.moneda} y no trae tipo de cambio. Capture los importes en pesos.")
        return
    tc = f.tipo_cambio
    for atributo in ("subtotal", "descuento", "total", "ish", "otros_locales", "tua_complemento", "tua_y_otros", "propina", "retenciones"):
        setattr(f, atributo, getattr(f, atributo) * tc)
    for c in f.conceptos:
        c.importe, c.iva, c.ieps = c.importe * tc, c.iva * tc, c.ieps * tc
    f.avisos.append(f"Importes convertidos de {f.moneda} a pesos con el tipo de cambio de la factura ({tc}).")


def proponer_renglones(f: Factura, catalogo: list[str], tasa16: float, tasa8: float) -> dict:
    """Convierte una factura en renglones de la plantilla y verifica que cuadren con su total."""
    _convertir_moneda(f)
    avisos = list(f.avisos)
    valido = lambda c: c if (not catalogo or c in catalogo) else ("Otros" if "Otros" in catalogo else None)  # noqa: E731
    categoria_emisor = categorizar(emisor=f.emisor_nombre)
    proveedor = nombre_legible(f.emisor_nombre)
    if f.serie and f.folio:
        folio = f"{f.serie}-{f.folio}"
    else:
        folio = f.folio or f.serie
    if not folio and f.uuid:
        folio = f.uuid.split("-")[0]
        avisos.append("La factura no trae serie ni folio; se usó el inicio del folio fiscal (UUID).")

    grupos: dict[tuple[str, str], dict] = {}
    ish, tua, otros, propina = f.ish, f.tua_y_otros, f.otros_locales, f.propina
    for c in f.conceptos:
        texto = _normalizar(c.descripcion)
        bruto = c.importe + c.iva + c.ieps
        if _contiene(texto, PATRON_ISH) and len(texto) < 80:
            ish += bruto
            continue
        if _contiene(texto, PATRON_TUA) and len(texto) < 120:
            tua += bruto
            continue
        if _contiene(texto, PATRON_PROPINA) and len(texto) < 80:
            propina += bruto
            continue
        categoria = c.categoria or categorizar(c.descripcion, c.clave)
        if categoria == "Otros":
            categoria = categoria_emisor
        if c.tasa_iva == "no_objeto":
            if categoria == "Vuelo":
                tua += c.importe + c.ieps
                continue
            tasa = "IVA 0%"
        else:
            tasa = {"16": "IVA 16%", "8": "IVA 8%"}.get(c.tasa_iva, "IVA 0%")
        grupo = grupos.setdefault((categoria, tasa), {"importe": 0.0, "iva": 0.0, "ieps": 0.0})
        grupo["importe"] += c.importe
        grupo["iva"] += c.iva
        grupo["ieps"] += c.ieps

    renglon = lambda concepto, tasa, subtotal: {  # noqa: E731
        "fecha": f.fecha.isoformat() if f.fecha else None, "concepto": valido(concepto), "proveedor": proveedor,
        "folio": folio, "tasa": tasa, "subtotal": redondear(subtotal), "iva_factura": None, "ish": None, "tua": None,
    }
    filas = []
    for (categoria, tasa), g in grupos.items():
        if categoria == "Gasolina":
            fila = renglon(categoria, tasa, g["importe"] + g["ieps"])
            fila["iva_factura"] = redondear(g["iva"]) if g["iva"] else None
        else:
            fila = renglon(categoria, tasa, g["importe"])
            if g["ieps"]:
                otros += g["ieps"]
                avisos.append("La factura trae IEPS en conceptos que no son gasolina; se sumó en TUA / otros.")
        filas.append(fila)

    if otros and ish == 0 and any(x["concepto"] == "Hospedaje" for x in filas):
        ish, otros = otros, 0.0
    if not filas and (ish or tua or otros):
        filas.append(renglon(categoria_emisor, "IVA 0%", 0))
    if ish:
        destino = next((x for x in filas if x["concepto"] == "Hospedaje"), filas[0])
        destino["ish"] = redondear((destino["ish"] or 0) + ish)
    if tua or otros:
        destino = next((x for x in filas if x["concepto"] == "Vuelo"), filas[0])
        destino["tua"] = redondear((destino["tua"] or 0) + tua + otros)
    if propina:
        concepto = "Alimentos" if any(x["concepto"] == "Alimentos" for x in filas) or categoria_emisor == "Alimentos" else categoria_emisor
        fila = renglon(concepto, "No deducible", propina)
        fila["proveedor"] = f"Propina ({proveedor})" if proveedor else "Propina"
        filas.append(fila)
    if not filas:
        filas.append(renglon(categoria_emisor, "IVA 16%", 0))

    def total_calculado():
        return sum(calcular_fila(x, tasa16, tasa8)["total"] for x in filas)

    referencia = f.total + f.retenciones
    diferencia = redondear(referencia - total_calculado()) if f.total else None
    if diferencia and diferencia > 0.05:
        vuelo = next((x for x in filas if x["concepto"] == "Vuelo"), None)
        if vuelo is not None:
            vuelo["tua"] = redondear((vuelo["tua"] or 0) + diferencia)
            avisos.append(f"Se asignaron ${diferencia:,.2f} a TUA / otros para cuadrar con el total del boleto.")
            diferencia = redondear(referencia - total_calculado())
    if f.retenciones:
        avisos.append(f"La factura tiene retenciones por ${f.retenciones:,.2f}; la plantilla no las resta.")
    if diferencia is not None and abs(diferencia) > 0.10:
        avisos.append(
            f"El total calculado (${total_calculado():,.2f}) no coincide con el total de la factura "
            f"(${f.total:,.2f}). Revise tasas e importes."
        )
    if not f.fecha:
        avisos.append("No se encontró la fecha de la factura.")

    return {
        "archivo": f.archivo,
        "origen": f.origen,
        "metodo": f.metodo,
        "emisor": f.emisor_nombre,
        "emisor_rfc": f.emisor_rfc,
        "receptor": f.receptor_nombre,
        "receptor_rfc": f.receptor_rfc,
        "fecha": f.fecha.isoformat() if f.fecha else None,
        "folio": folio,
        "uuid": f.uuid,
        "total_factura": redondear(f.total) if f.total else None,
        "fuente_total": f.fuente_total,
        "total_calculado": redondear(total_calculado()),
        "diferencia": diferencia,
        "avisos": avisos,
        "filas": filas,
        "adjuntos": list(f.adjuntos),
    }


# --------------------------------------------------------- procesamiento


def _factura_manual(nombre: str, origen: str, motivo: str) -> Factura:
    factura = Factura(archivo=nombre, origen=origen, metodo="Captura manual", conceptos=[Concepto(tasa_iva="16")])
    factura.avisos.append(motivo)
    return factura


def procesar_archivos(archivos: list[tuple[str, bytes]], catalogo: list[str], tasa16: float, tasa8: float) -> dict:
    """Lee un lote de archivos. El PDF que acompaña a su XML (mismo nombre o mismo folio fiscal) no se duplica."""
    errores, adjuntos = [], []
    facturas_xml: list[Factura] = []
    pendientes = []

    for nombre, contenido in archivos:
        extension = Path(nombre).suffix.lower()
        if extension not in EXTENSIONES:
            errores.append(f"{nombre}: formato no admitido. Use XML, PDF, JPG o PNG.")
        elif len(contenido) > TAMANO_MAXIMO:
            errores.append(f"{nombre}: el archivo supera 20 MB.")
        elif extension == ".xml":
            try:
                facturas_xml.append(leer_cfdi(contenido, nombre))
            except ErrorFactura as error:
                errores.append(str(error))
        else:
            pendientes.append((nombre, contenido, extension))

    por_uuid = {f.uuid: f for f in facturas_xml if f.uuid}
    por_nombre = {Path(f.archivo).stem.lower(): f for f in facturas_xml}
    leidas: list[Factura] = []
    ocr_listo, detalle_ocr = ocr.ocr_disponible()

    for nombre, contenido, extension in pendientes:
        pareja = por_nombre.get(Path(nombre).stem.lower())
        if pareja is None:
            try:
                if extension == ".pdf":
                    doc = ocr.leer_pdf(contenido)
                    origen = "pdf"
                elif ocr_listo:
                    doc = ocr.leer_imagen(contenido)
                    origen = "imagen"
                else:
                    leidas.append(_factura_manual(nombre, "imagen", f"{detalle_ocr} Capture los datos del comprobante."))
                    continue
            except Exception as error:  # noqa: BLE001
                if type(error).__module__.startswith(("pymupdf", "fitz", "PIL")) or type(error).__name__ in ("FileDataError", "UnidentifiedImageError"):
                    errores.append(f"{nombre}: no se pudo abrir; el archivo está dañado, protegido o no es una factura.")
                elif isinstance(error, RuntimeError):  # OCR no disponible para un PDF escaneado
                    leidas.append(_factura_manual(nombre, "pdf", f"{error} Capture los datos del comprobante."))
                else:
                    errores.append(f"{nombre}: no se pudo abrir ({type(error).__name__}).")
                continue
            factura = extraer_de_documento(doc, nombre, origen)
            pareja = por_uuid.get(factura.uuid) if factura.uuid else None
            if pareja is None:
                leidas.append(factura)
                continue
        pareja.avisos.append(f"El archivo {nombre} es la representación impresa de este XML; se guardará junto con él.")
        pareja.adjuntos.append(nombre)
        adjuntos.append(nombre)

    resultado = [proponer_renglones(f, catalogo, tasa16, tasa8) for f in facturas_xml + leidas]
    return {"facturas": resultado, "errores": errores, "adjuntos": adjuntos}
