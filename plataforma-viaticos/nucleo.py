# -*- coding: utf-8 -*-
"""Núcleo de Viáticos MEOR: comprobaciones de viaje, lectura de comprobantes y cálculos.

La lectura usa el mismo motor que "Control de viáticos" (ocr.py, facturas.py, calculo.py, copiados sin cambios):
XML del CFDI exacto; PDF con texto o escaneado y fotos con el OCR de Windows; total verificado con el QR del SAT.

Cada comprobación vive en su propia carpeta dentro de la carpeta de trabajo:
    <carpeta de trabajo>/<AAAA-MM-DD Colaborador - Destino>/
        comprobacion.json          datos del viaje y de cada comprobante
        comprobantes/              archivos originales (se renombran al generar el Excel)
        Comprobación de viáticos - ... .xlsx
"""
from __future__ import annotations

import ctypes
import datetime as dt
import json
import os
import re
import shutil
import threading
import unicodedata
import uuid as _uuid
from pathlib import Path

import calculo
import facturas as fx
import ocr

VERSION = "1.0"
TASA16, TASA8 = 0.16, 0.08
TASAS = list(calculo.TASAS)                 # IVA 16%, IVA 8%, IVA 0%, No deducible
CONCEPTOS = ["Hospedaje", "Alimentos", "Vuelo", "Transporte terrestre", "Taxi / Uber", "Renta de auto", "Gasolina",
             "Casetas / Peajes", "Estacionamiento", "Mensajería", "Papelería", "Otros"]
DESCRIPCION_CONCEPTO = {
    "Hospedaje": "Noches de hotel o alojamiento. Incluye el ISH, el impuesto estatal sobre hospedaje.",
    "Alimentos": "Desayunos, comidas, cenas y cafés durante el viaje. Las propinas se registran aparte como no deducibles.",
    "Vuelo": "Boletos de avión. Incluye la TUA (tarifa de uso de aeropuerto) y otros cargos del boleto.",
    "Transporte terrestre": "Autobuses y traslados por carretera.",
    "Taxi / Uber": "Traslados en taxi o por plataforma (Uber, DiDi, Cabify).",
    "Renta de auto": "Renta de vehículo durante el viaje.",
    "Gasolina": "Combustible. La factura trae el IVA desglosado; la diferencia entre el subtotal y la base es IEPS.",
    "Casetas / Peajes": "Cuotas de autopista, TAG o IAVE.",
    "Estacionamiento": "Estacionamientos y valet parking.",
    "Mensajería": "Envíos y paquetería relacionados con el viaje.",
    "Papelería": "Copias, impresiones y artículos de oficina.",
    "Otros": "Gastos que no corresponden a ningún concepto anterior.",
}
DESCRIPCION_TASA = {
    "IVA 16%": "Tasa general de IVA. El IVA es acreditable para la empresa.",
    "IVA 8%": "Tasa de la región fronteriza. El IVA es acreditable para la empresa.",
    "IVA 0%": "Sin IVA: tasa 0 %, exento o no objeto (por ejemplo, la TUA o algunos alimentos).",
    "No deducible": "Gasto que no se puede deducir, como las propinas o un comprobante sin factura.",
}
INFORMATIVOS = ("Concepto «", "El archivo ", "Importes convertidos")   # avisos del lector que no exigen revisión


# ---------------------------------------------------------------- utilidades
def ahora() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def fecha(texto) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(texto)[:10]) if texto else None
    except ValueError:
        return None


def numero(valor) -> float | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    try:
        return float(str(valor).replace(",", "").replace("$", "").strip())
    except ValueError:
        return None


def nombre_archivo_seguro(nombre: str, largo: int = 120) -> str:
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(nombre or "")).strip(" .")
    nombre = re.sub(r"\s+", " ", nombre)
    return (nombre or "archivo")[:largo].strip(" .")


def ruta_libre(carpeta: Path, nombre: str) -> Path:
    destino = carpeta / nombre
    base, ext, n = destino.stem, destino.suffix, 2
    while destino.exists():
        destino = carpeta / f"{base} ({n}){ext}"
        n += 1
    return destino


def carpeta_documentos() -> Path:
    """Carpeta Documentos real de Windows (respeta la redirección a OneDrive)."""
    try:
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        g = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            ruta = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            return Path(ruta)
    except Exception:
        pass
    return Path.home() / "Documents"


def clave_proveedor(nombre) -> str:
    """Nombre comparable: mayúsculas, sin acentos ni razón social (igual que Control de viáticos)."""
    texto = unicodedata.normalize("NFKD", str(nombre or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c)).upper()
    texto = " ".join(re.sub(r"[^A-Z0-9 ]+", " ", texto).split())
    texto = re.sub(r"\b(S ?A ?P ?I|S ?A ?B|S ?A|S ?C|S ?DE ?R ?L)( DE)?( C ?V)?\s*$", "", texto.strip())
    return " ".join(texto.split())


def escribir_json(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporal, ruta)


def leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8-sig"))
    except Exception:
        return defecto


# ---------------------------------------------------------------- concepto aprendido por proveedor
class Catalogo:
    """Recuerda el concepto que se usó para cada proveedor (por RFC y por nombre)."""

    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self._candado = threading.Lock()

    def aprender(self, renglones: list[dict], rfc: str = "") -> None:
        with self._candado:
            datos, cambios = leer_json(self.ruta, {}), 0
            for r in renglones:
                concepto = (r.get("concepto") or "").strip()
                proveedor = r.get("proveedor") or ""
                if not concepto or concepto == "Otros" or r.get("tasa") == "No deducible" or proveedor.lower().startswith("propina"):
                    continue
                for clave in (f"rfc:{rfc.upper()}" if rfc else "", f"nombre:{clave_proveedor(proveedor)}" if clave_proveedor(proveedor) else ""):
                    if clave and datos.get(clave, {}).get("concepto") != concepto:
                        datos[clave] = {"concepto": concepto, "proveedor": proveedor, "actualizado": dt.date.today().isoformat()}
                        cambios += 1
            if cambios:
                escribir_json(self.ruta, datos)

    def aplicar(self, propuesta: dict) -> None:
        datos = leer_json(self.ruta, {})
        concepto = None
        for clave in (f"rfc:{(propuesta.get('emisor_rfc') or '').upper()}" if propuesta.get("emisor_rfc") else "",
                      f"nombre:{clave_proveedor(propuesta.get('emisor'))}" if propuesta.get("emisor") else ""):
            if clave and clave in datos:
                concepto = datos[clave]["concepto"]
                break
        if not concepto or concepto not in CONCEPTOS:
            return
        principales = [x for x in propuesta["filas"] if x.get("tasa") != "No deducible"]
        cambio = False
        for fila in principales:
            if fila.get("concepto") != concepto and (len(principales) == 1 or fila.get("concepto") in (None, "", "Otros")):
                fila["concepto"] = concepto
                cambio = True
        if cambio:
            propuesta["avisos"].insert(0, f"Concepto «{concepto}» según capturas anteriores de este proveedor.")


# ---------------------------------------------------------------- lectura de un lote (mismo flujo que procesar_archivos)
def leer_lote(rutas: list[Path], progreso=lambda nombre, i, n: None) -> dict:
    """Lee archivos de comprobantes. El PDF que acompaña a su XML (mismo nombre o mismo folio fiscal) no se duplica."""
    errores, facturas_xml, pendientes = [], [], []
    total, hechos = len(rutas), 0
    for ruta in rutas:
        nombre, extension = ruta.name, ruta.suffix.lower()
        if extension not in fx.EXTENSIONES:
            errores.append({"archivo": nombre, "error": "Formato no admitido. Usa XML, PDF, JPG o PNG."})
            hechos += 1
        elif ruta.stat().st_size > fx.TAMANO_MAXIMO:
            errores.append({"archivo": nombre, "error": "El archivo supera 20 MB."})
            hechos += 1
        elif extension == ".xml":
            progreso(nombre, hechos, total)
            try:
                facturas_xml.append(fx.leer_cfdi(ruta.read_bytes(), nombre))
            except fx.ErrorFactura as error:
                errores.append({"archivo": nombre, "error": str(error).split(": ", 1)[-1]})
            hechos += 1
        else:
            pendientes.append(ruta)

    por_uuid = {f.uuid: f for f in facturas_xml if f.uuid}
    por_nombre = {Path(f.archivo).stem.lower(): f for f in facturas_xml}
    leidas: list = []
    ocr_listo, detalle_ocr = ocr.ocr_disponible()
    for ruta in pendientes:
        nombre, extension = ruta.name, ruta.suffix.lower()
        progreso(nombre, hechos, total)
        hechos += 1
        pareja = por_nombre.get(ruta.stem.lower())
        if pareja is None:
            contenido = ruta.read_bytes()
            try:
                if extension == ".pdf":
                    doc, origen = ocr.leer_pdf(contenido), "pdf"
                elif ocr_listo:
                    doc, origen = ocr.leer_imagen(contenido), "imagen"
                else:
                    leidas.append(fx._factura_manual(nombre, "imagen", f"{detalle_ocr} Captura los datos del comprobante."))
                    continue
            except Exception as error:  # noqa: BLE001
                if isinstance(error, RuntimeError):
                    leidas.append(fx._factura_manual(nombre, "pdf", f"{error} Captura los datos del comprobante."))
                else:
                    errores.append({"archivo": nombre, "error": "No se pudo abrir: el archivo está dañado, protegido o no es un comprobante."})
                continue
            factura = fx.extraer_de_documento(doc, nombre, origen)
            pareja = por_uuid.get(factura.uuid) if factura.uuid else None
            if pareja is None:
                leidas.append(factura)
                continue
        pareja.avisos.append(f"El archivo {nombre} es la representación impresa de este XML; se guarda junto con él.")
        pareja.adjuntos.append(nombre)
    propuestas = [fx.proponer_renglones(f, CONCEPTOS, TASA16, TASA8) for f in facturas_xml + leidas]
    progreso("", total, total)
    return {"propuestas": propuestas, "errores": errores}


# ---------------------------------------------------------------- cálculo de una comprobación
def _incidencias(c: dict, viaje: dict, rfc_empresa: str) -> list[str]:
    """Lo que hay que revisar en un comprobante, calculado en vivo (se corrige al editar)."""
    pendientes = []
    f = fecha(c.get("fecha"))
    if not f:
        pendientes.append("Falta la fecha.")
    if not (c.get("folio") or "").strip():
        pendientes.append("Falta el folio.")
    if not (c.get("proveedor") or "").strip():
        pendientes.append("Falta el proveedor.")
    if c.get("_total", 0) <= 0:
        pendientes.append("El total es $0.00.")
    tf = c.get("total_factura")
    if tf and c.get("_diferencia") is not None and abs(c["_diferencia"]) > 0.10:
        pendientes.append(f"El total registrado (${c['_total']:,.2f}) no coincide con el de la factura (${tf:,.2f}).")
    if c.get("origen") == "imagen" and c.get("fuente_total") not in ("XML", "QR del SAT"):
        pendientes.append("Se leyó de una foto con OCR: confirma los importes contra la imagen.")
    d1, d2 = fecha(viaje.get("del")), fecha(viaje.get("al"))
    if f and d1 and d2 and not (d1 - dt.timedelta(days=3) <= f <= d2 + dt.timedelta(days=15)):
        pendientes.append("La fecha está lejos del periodo del viaje.")
    if rfc_empresa and c.get("receptor_rfc") and c["receptor_rfc"].upper() != rfc_empresa.upper():
        pendientes.append(f"Está a nombre del RFC {c['receptor_rfc']}, no de la empresa ({rfc_empresa}).")
    if c.get("duplicado"):
        pendientes.append(c["duplicado"])
    for aviso in c.get("avisos") or []:
        if not aviso.startswith(INFORMATIVOS) and aviso not in pendientes and not c.get("editado"):
            pendientes.append(aviso)
    return pendientes


def calcular(comp: dict, rfc_empresa: str = "") -> dict:
    """Totales, desgloses y estado de cada comprobante. Lo usan la interfaz y el Excel."""
    viaje = comp
    d1 = fecha(viaje.get("del"))
    comprobantes = sorted(comp.get("comprobantes", []), key=lambda c: (c.get("fecha") or "9999", c.get("agregado") or ""))
    todas, por_concepto, por_dia = [], {}, {}
    pendientes = 0
    for n, c in enumerate(comprobantes, 1):
        c["numero"] = n
        total_c = 0.0
        for fila in c.get("filas", []):
            r = calculo.calcular_fila(fila, TASA16, TASA8)
            fila["_base"], fila["_iva"], fila["_ieps"], fila["_total"] = (calculo.redondear(r[k]) for k in ("base", "iva", "ieps", "total"))
            total_c += r["total"]
            fila["_deducible"] = fila.get("tasa") != "No deducible"
            ff = fecha(fila.get("fecha") or c.get("fecha"))
            fila["_dia"] = ((ff - d1).days + 1) if ff and d1 else None
            todas.append((c, fila))
            k = fila.get("concepto") or "Otros"
            pc = por_concepto.setdefault(k, {"concepto": k, "comprobantes": set(), "subtotal": 0.0, "iva": 0.0, "ish": 0.0,
                                              "tua": 0.0, "ieps": 0.0, "no_deducible": 0.0, "total": 0.0})
            pc["comprobantes"].add(c["id"])
            pc["subtotal"] += calculo.num(fila.get("subtotal"))
            pc["iva"] += fila["_iva"]
            pc["ish"] += calculo.num(fila.get("ish"))
            pc["tua"] += calculo.num(fila.get("tua"))
            pc["ieps"] += fila["_ieps"]
            pc["total"] += fila["_total"]
            if not fila["_deducible"]:
                pc["no_deducible"] += fila["_total"]
            dia = (ff.isoformat() if ff else "Sin fecha")
            por_dia.setdefault(dia, {}).setdefault(k, 0.0)
            por_dia[dia][k] += fila["_total"]
        c["_total"] = calculo.redondear(total_c)
        c["_diferencia"] = None
        if c.get("total_factura"):
            # La propina se paga aparte de la factura: el total cuadra con ella o sin ella.
            sin_propina = sum(f["_total"] for f in c.get("filas", []) if not (f.get("proveedor") or "").lower().startswith("propina"))
            c["_diferencia"] = min((calculo.redondear(c["total_factura"] - x) for x in (total_c, sin_propina)), key=abs)
        c["_verificado"] = c.get("fuente_total") in ("XML", "QR del SAT") and (c["_diferencia"] is None or abs(c["_diferencia"]) <= 0.10)
        c["_incidencias"] = _incidencias(c, viaje, rfc_empresa)
        c["_estado"] = "listo" if (c.get("revisado") or not c["_incidencias"]) else "revisar"
        if c["_estado"] == "revisar":
            pendientes += 1
    desglose = calculo.desglose_viaje([f for _, f in todas], TASA16, TASA8)
    total = calculo.redondear(sum(f["_total"] for _, f in todas))
    no_deducible = calculo.redondear(sum(f["_total"] for _, f in todas if not f["_deducible"]))
    anticipo = numero(viaje.get("anticipo"))
    conceptos = []
    for k in CONCEPTOS + sorted(set(por_concepto) - set(CONCEPTOS)):
        if k in por_concepto:
            pc = por_concepto[k]
            conceptos.append({**{x: (calculo.redondear(v) if isinstance(v, float) else v) for x, v in pc.items()},
                              "comprobantes": len(pc["comprobantes"]), "porcentaje": (pc["total"] / total) if total else 0.0,
                              "descripcion": DESCRIPCION_CONCEPTO.get(k, "")})
    dias = (fecha(viaje.get("al")) - d1).days + 1 if d1 and fecha(viaje.get("al")) else None
    return {
        "comprobantes": comprobantes,
        "total": total,
        "deducible": calculo.redondear(total - no_deducible),
        "no_deducible": no_deducible,
        "iva_acreditable": calculo.redondear(desglose["iva16"] + desglose["iva8"]),
        "desglose": desglose,
        "por_concepto": conceptos,
        "por_dia": {k: {c: calculo.redondear(v) for c, v in d.items()} for k, d in sorted(por_dia.items())},
        "anticipo": anticipo,
        "diferencia": calculo.redondear(anticipo - total) if anticipo is not None else None,
        "pendientes": pendientes,
        "verificados": sum(1 for c in comprobantes if c["_verificado"]),
        "dias": dias,
        "renglones": len(todas),
    }


def para_cliente(comp: dict, rfc_empresa: str) -> dict:
    """Comprobación completa con sus cálculos, lista para la interfaz."""
    calc = calcular(comp, rfc_empresa)
    salida = {k: v for k, v in comp.items() if k != "comprobantes"}
    salida["comprobantes"] = calc.pop("comprobantes")
    salida["calculo"] = calc
    return salida


# ---------------------------------------------------------------- almacén de comprobaciones
class Almacen:
    def __init__(self, raiz: Path, rfc_empresa: str = ""):
        self.raiz = Path(raiz)
        self.rfc_empresa = rfc_empresa
        self.candado = threading.RLock()
        self.catalogo = Catalogo(self.raiz / "_sistema" / "catalogo_proveedores.json")

    # --- rutas
    def carpeta(self, cid: str) -> Path:
        cid = str(cid or "")
        if not cid or cid.startswith((".", "_")) or any(x in cid for x in ("/", "\\", "..", ":")):
            raise KeyError("Comprobación no válida.")
        carpeta = self.raiz / cid
        if not (carpeta / "comprobacion.json").is_file():
            raise KeyError("No encuentro esa comprobación.")
        return carpeta

    def cargar(self, cid: str) -> dict:
        datos = leer_json(self.carpeta(cid) / "comprobacion.json", None)
        if datos is None:
            raise KeyError("No se pudo leer la comprobación.")
        datos["id"] = cid
        return datos

    def guardar(self, comp: dict) -> None:
        comp["actualizada"] = ahora()
        limpio = dict(comp)
        limpio["comprobantes"] = [{k: v for k, v in c.items() if not k.startswith("_") and k != "numero"} | {
            "filas": [{k: v for k, v in f.items() if not k.startswith("_")} for f in c.get("filas", [])]} for c in comp.get("comprobantes", [])]
        escribir_json(self.carpeta(comp["id"]) / "comprobacion.json", limpio)

    # --- consultas
    def listar(self) -> list[dict]:
        salida = []
        if not self.raiz.is_dir():
            return salida
        for carpeta in self.raiz.iterdir():
            if carpeta.name.startswith(("_", ".")) or not (carpeta / "comprobacion.json").is_file():
                continue
            try:
                comp = self.cargar(carpeta.name)
                calc = calcular(comp, self.rfc_empresa)
                salida.append({"id": carpeta.name, "colaborador": comp.get("colaborador", ""), "destino": comp.get("destino", ""),
                               "del": comp.get("del"), "al": comp.get("al"), "anticipo": calc["anticipo"], "total": calc["total"],
                               "comprobantes": len(calc["comprobantes"]), "pendientes": calc["pendientes"],
                               "excel": comp.get("excel"), "actualizada": comp.get("actualizada", "")})
            except Exception:
                continue
        return sorted(salida, key=lambda x: x["actualizada"], reverse=True)

    def colaboradores(self) -> list[str]:
        return sorted({x["colaborador"] for x in self.listar() if x["colaborador"]})

    # --- cambios del viaje
    def crear(self, datos: dict) -> str:
        datos = limpiar_viaje(datos)
        d1 = fecha(datos.get("del")) or dt.date.today()
        base = nombre_archivo_seguro(f"{d1:%Y-%m-%d} {datos['colaborador']} - {datos['destino']}", 90)
        with self.candado:
            self.raiz.mkdir(parents=True, exist_ok=True)
            carpeta = ruta_libre(self.raiz, base)
            (carpeta / "comprobantes").mkdir(parents=True)
            comp = {**datos, "id": carpeta.name, "creada": ahora(), "comprobantes": [], "version": VERSION}
            escribir_json(carpeta / "comprobacion.json", comp)
            return carpeta.name

    def actualizar_viaje(self, cid: str, datos: dict) -> dict:
        with self.candado:
            comp = self.cargar(cid)
            comp.update(limpiar_viaje(datos))
            self.guardar(comp)
            return comp

    def archivar(self, cid: str) -> None:
        """No se borra nada: la carpeta pasa a _eliminadas."""
        with self.candado:
            carpeta = self.carpeta(cid)
            papelera = self.raiz / "_eliminadas"
            papelera.mkdir(exist_ok=True)
            shutil.move(str(carpeta), str(ruta_libre(papelera, carpeta.name)))

    # --- comprobantes
    def entrada(self, cid: str) -> Path:
        carpeta = self.carpeta(cid) / "comprobantes" / "_entrada"
        carpeta.mkdir(parents=True, exist_ok=True)
        return carpeta

    def recibir(self, cid: str, nombre: str, contenido: bytes) -> str:
        nombre = nombre_archivo_seguro(Path(nombre).name)
        if Path(nombre).suffix.lower() not in fx.EXTENSIONES:
            raise ValueError(f"{nombre}: formato no admitido. Usa XML, PDF, JPG o PNG.")
        if len(contenido) > fx.TAMANO_MAXIMO:
            raise ValueError(f"{nombre}: el archivo supera 20 MB.")
        destino = ruta_libre(self.entrada(cid), nombre)
        destino.write_bytes(contenido)
        return destino.name

    def incorporar(self, cid: str, archivos: list[str], progreso=lambda nombre, i, n: None) -> dict:
        """Lee los archivos recibidos y los agrega como comprobantes (evita duplicados por folio fiscal)."""
        entrada = self.entrada(cid)
        rutas = [entrada / Path(a).name for a in archivos if (entrada / Path(a).name).is_file()]
        resultado = leer_lote(rutas, progreso)
        with self.candado:
            comp = self.cargar(cid)
            destino = self.carpeta(cid) / "comprobantes"
            otros = self._otros_folios(cid)
            nuevos, unidos = 0, 0
            for p in resultado["propuestas"]:
                self.catalogo.aplicar(p)
                archivo = self._mover(entrada / p["archivo"], destino)
                adjuntos = [self._mover(entrada / a, destino) for a in p.get("adjuntos", [])]
                existente = next((c for c in comp["comprobantes"] if p.get("uuid") and c.get("uuid") == p["uuid"]), None)
                if existente is not None and (existente["origen"] == "xml") != (p["origen"] == "xml"):
                    # Mismo folio fiscal: el XML manda y el PDF o la foto se guarda como su representación impresa.
                    if p["origen"] == "xml":
                        previos = [existente.get("archivo")] + list(existente.get("adjuntos") or [])
                        conservar = {k: existente[k] for k in ("id", "agregado")}
                        existente.clear()
                        existente.update(_comprobante(p, archivo, adjuntos + previos))
                        existente.update(conservar)
                    else:
                        existente.setdefault("adjuntos", []).extend([archivo] + adjuntos)
                    unidos += 1
                    continue
                nuevo = _comprobante(p, archivo, adjuntos)
                clave = (clave_proveedor(nuevo["proveedor"]), (nuevo.get("folio") or "").upper())
                propio = next((c for c in comp["comprobantes"] if (p.get("uuid") and c.get("uuid") == p["uuid"])
                               or (clave[1] and (clave_proveedor(c.get("proveedor")), (c.get("folio") or "").upper()) == clave)), None)
                if propio is not None:
                    nuevo["duplicado"] = "Este comprobante ya está en este viaje (mismo folio). Elimínalo si está repetido."
                elif clave[1] and clave in otros:
                    nuevo["duplicado"] = f"Este comprobante ya está en la comprobación «{otros[clave]}». Revisa que no se cobre dos veces."
                comp["comprobantes"].append(nuevo)
                nuevos += 1
            self.guardar(comp)
            for error in resultado["errores"]:          # lo que no se pudo leer no se queda en la carpeta del viaje
                rechazado = entrada / error["archivo"]
                if rechazado.is_file():
                    rechazados = self.carpeta(cid) / "comprobantes" / "_no_leidos"
                    rechazados.mkdir(exist_ok=True)
                    shutil.move(str(rechazado), str(ruta_libre(rechazados, rechazado.name)))
            try:
                entrada.rmdir()
            except OSError:
                pass
        return {"nuevos": nuevos, "unidos": unidos, "errores": resultado["errores"]}

    @staticmethod
    def _mover(origen: Path, carpeta: Path) -> str:
        if not origen.exists():
            return ""
        destino = ruta_libre(carpeta, origen.name)
        shutil.move(str(origen), str(destino))
        return destino.name

    def _otros_folios(self, cid: str) -> dict:
        salida = {}
        for carpeta in self.raiz.iterdir() if self.raiz.is_dir() else []:
            if carpeta.name == cid or carpeta.name.startswith(("_", ".")):
                continue
            comp = leer_json(carpeta / "comprobacion.json", None)
            for c in (comp or {}).get("comprobantes", []):
                if c.get("folio"):
                    salida[(clave_proveedor(c.get("proveedor")), c["folio"].upper())] = carpeta.name
        return salida

    def editar_comprobante(self, cid: str, comp_id: str, datos: dict) -> dict:
        with self.candado:
            comp = self.cargar(cid)
            c = next((x for x in comp["comprobantes"] if x["id"] == comp_id), None)
            if c is None:
                raise KeyError("No encuentro ese comprobante.")
            for campo in ("proveedor", "emisor_rfc", "folio", "fecha"):
                if campo in datos:
                    c[campo] = str(datos[campo] or "").strip()
            if "nota" in datos:
                c["nota"] = str(datos["nota"] or "").strip()[:300]
            if "filas" in datos:
                filas = []
                for f in datos["filas"] or []:
                    concepto = f.get("concepto") if f.get("concepto") in CONCEPTOS else "Otros"
                    tasa = f.get("tasa") if f.get("tasa") in TASAS else "IVA 16%"
                    filas.append({
                        "fecha": c["fecha"] or None, "concepto": concepto, "tasa": tasa,
                        "proveedor": (f"Propina ({c['proveedor']})" if (f.get("proveedor") or "").lower().startswith("propina")
                                      else c["proveedor"]),
                        "folio": c["folio"], "subtotal": numero(f.get("subtotal")) or 0.0,
                        "iva_factura": numero(f.get("iva_factura")) if concepto == "Gasolina" else None,
                        "ish": numero(f.get("ish")), "tua": numero(f.get("tua")),
                    })
                c["filas"] = filas or c["filas"]
            else:
                for f in c["filas"]:
                    f["fecha"], f["folio"] = c["fecha"] or None, c["folio"]
                    if not (f.get("proveedor") or "").lower().startswith("propina"):
                        f["proveedor"] = c["proveedor"]
            c["editado"] = True
            c["revisado"] = bool(datos.get("revisado", True))
            if datos.get("no_es_duplicado"):
                c.pop("duplicado", None)
            self.catalogo.aprender(c["filas"], c.get("emisor_rfc", ""))
            self.guardar(comp)
            return comp

    def eliminar_comprobante(self, cid: str, comp_id: str) -> None:
        with self.candado:
            comp = self.cargar(cid)
            c = next((x for x in comp["comprobantes"] if x["id"] == comp_id), None)
            if c is None:
                return
            carpeta = self.carpeta(cid) / "comprobantes"
            quitados = carpeta / "_quitados"
            quitados.mkdir(exist_ok=True)
            for nombre in [c.get("archivo")] + list(c.get("adjuntos") or []):
                if nombre and (carpeta / nombre).exists():
                    shutil.move(str(carpeta / nombre), str(ruta_libre(quitados, nombre)))
            comp["comprobantes"] = [x for x in comp["comprobantes"] if x["id"] != comp_id]
            self.guardar(comp)

    def ruta_archivo(self, cid: str, comp_id: str, cual: str = "") -> Path:
        comp = self.cargar(cid)
        c = next((x for x in comp["comprobantes"] if x["id"] == comp_id), None)
        if c is None:
            raise KeyError("No encuentro ese comprobante.")
        nombres = [c.get("archivo")] + list(c.get("adjuntos") or [])
        nombre = cual if cual in nombres else _vista_preferida(nombres)
        ruta = self.carpeta(cid) / "comprobantes" / (nombre or "")
        if not nombre or not ruta.is_file():
            raise KeyError("No encuentro el archivo.")
        return ruta

    def renombrar_archivos(self, comp: dict, calc: dict) -> None:
        """Al generar el Excel, cada archivo toma el nombre «NN - fecha - concepto - proveedor» que se cita en el Excel."""
        carpeta = self.carpeta(comp["id"]) / "comprobantes"
        for c in calc["comprobantes"]:
            concepto = (c["filas"][0].get("concepto") if c.get("filas") else "") or "Otros"
            base = nombre_archivo_seguro(f"{c['numero']:02d} - {c.get('fecha') or 'sin fecha'} - {concepto} - {c.get('proveedor') or 'Proveedor'}", 100)
            nuevos = []
            for nombre in [c.get("archivo")] + list(c.get("adjuntos") or []):
                origen = carpeta / (nombre or "")
                if not nombre or not origen.is_file():
                    nuevos.append(nombre)
                    continue
                deseado = base + origen.suffix.lower()
                if nombre == deseado:
                    nuevos.append(nombre)
                    continue
                destino = ruta_libre(carpeta, deseado)
                try:
                    os.replace(origen, destino)
                    nuevos.append(destino.name)
                except OSError:                   # abierto en otro programa: conserva su nombre y se renombra la próxima vez
                    nuevos.append(nombre)
            c["archivo"], c["adjuntos"] = nuevos[0], [n for n in nuevos[1:] if n]


def _vista_preferida(nombres: list[str]) -> str:
    """Para ver el comprobante se prefiere el PDF o la foto sobre el XML."""
    for extensiones in ((".pdf",), tuple(fx.EXTENSIONES_IMAGEN), (".xml",)):
        for n in nombres:
            if n and Path(n).suffix.lower() in extensiones:
                return n
    return nombres[0] if nombres else ""


def _comprobante(p: dict, archivo: str, adjuntos: list[str]) -> dict:
    proveedor = fx.nombre_legible(p.get("emisor") or "") or (p["filas"][0].get("proveedor") if p.get("filas") else "")
    return {
        "id": "c" + _uuid.uuid4().hex[:10],
        "archivo": archivo, "adjuntos": [a for a in adjuntos if a], "original": p.get("archivo"),
        "origen": p.get("origen"), "metodo": p.get("metodo"),
        "proveedor": proveedor, "emisor_rfc": p.get("emisor_rfc", ""), "receptor_rfc": p.get("receptor_rfc", ""),
        "fecha": p.get("fecha") or "", "folio": p.get("folio") or "", "uuid": p.get("uuid") or "",
        "total_factura": p.get("total_factura"), "fuente_total": p.get("fuente_total") or "",
        "avisos": list(p.get("avisos") or []), "filas": p.get("filas") or [],
        "revisado": False, "agregado": ahora(),
    }


def limpiar_viaje(datos: dict) -> dict:
    colaborador = " ".join(str(datos.get("colaborador") or "").split())[:60]
    destino = " ".join(str(datos.get("destino") or "").split())[:60]
    if not colaborador:
        raise ValueError("Escribe el nombre de quien viajó.")
    if not destino:
        raise ValueError("Escribe el destino del viaje.")
    d1, d2 = fecha(datos.get("del")), fecha(datos.get("al"))
    if not d1 or not d2:
        raise ValueError("Elige las fechas de inicio y fin del viaje.")
    if d2 < d1:
        raise ValueError("La fecha de regreso es anterior a la de salida.")
    anticipo = numero(datos.get("anticipo"))
    if anticipo is not None and anticipo < 0:
        raise ValueError("El anticipo no puede ser negativo.")
    return {"colaborador": colaborador, "destino": destino, "del": d1.isoformat(), "al": d2.isoformat(), "anticipo": anticipo,
            "motivo": " ".join(str(datos.get("motivo") or "").split())[:160],
            "proyecto": " ".join(str(datos.get("proyecto") or "").split())[:80]}
