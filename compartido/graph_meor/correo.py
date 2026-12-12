"""Descarga de adjuntos de Outlook con Graph (permiso delegado Mail.Read / Mail.Read.Shared).

Reemplaza la conexión COM con Outlook clásico: funciona en la web, sin Outlook instalado y con el Outlook nuevo.
Solo lee lo que la persona ya puede ver en su buzón o en los buzones compartidos que tiene asignados.
"""
from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field
from typing import Iterator

from .cliente import ClienteGraph, segmento

CAMPOS = "id,subject,from,receivedDateTime,hasAttachments,internetMessageId"


@dataclass
class Adjunto:
    nombre: str
    tipo: str
    tamano: int
    contenido: bytes
    huella: str


@dataclass
class Correo:
    id: str
    asunto: str
    remitente: str
    fecha: dt.datetime
    adjuntos: list[Adjunto] = field(default_factory=list)


def _buzon(buzon: str | None) -> str:
    return f"/users/{segmento(buzon)}" if buzon else "/me"


def _iso(fecha: dt.date | dt.datetime) -> str:
    if not isinstance(fecha, dt.datetime):
        fecha = dt.datetime.combine(fecha, dt.time())
    if fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=dt.timezone.utc)
    return fecha.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def correos_con_adjuntos(cliente: ClienteGraph, desde: dt.date, hasta: dt.date | None = None,
                         remitentes: list[str] | None = None, buzon: str | None = None,
                         maximo: int = 2000) -> Iterator[dict]:
    """Correos con adjuntos en el periodo, del más reciente al más antiguo.

    `remitentes` acepta direcciones completas o dominios («@proveedor.com»); el filtro por remitente se aplica
    aquí para admitir dominios. receivedDateTime va primero en $filter porque también está en $orderby.
    """
    filtro = f"receivedDateTime ge {_iso(desde)}"
    if hasta:
        filtro += f" and receivedDateTime lt {_iso(hasta + dt.timedelta(days=1))}"
    filtro += " and hasAttachments eq true"
    ruta = (f"{_buzon(buzon)}/messages?$filter={segmento(filtro)}&$orderby=receivedDateTime%20desc"
            f"&$select={CAMPOS}&$top=50")
    reglas = [r.strip().lower() for r in (remitentes or []) if r.strip()]
    for m in cliente.paginas(ruta, maximo=maximo):
        correo = ((m.get("from") or {}).get("emailAddress") or {}).get("address", "").lower()
        if reglas and not any(correo == r or (r.startswith("@") and correo.endswith(r)) for r in reglas):
            continue
        yield m


def adjuntos_de(cliente: ClienteGraph, mensaje_id: str, buzon: str | None = None,
                vistos: set[str] | None = None, incluir_en_linea: bool = False) -> list[Adjunto]:
    """Archivos adjuntos de un correo. Omite imágenes de firma (en línea), correos adjuntos y vínculos de nube,
    y los duplicados por huella del contenido."""
    base = f"{_buzon(buzon)}/messages/{segmento(mensaje_id)}/attachments"
    salida = []
    for a in cliente.paginas(f"{base}?$select=id,name,contentType,size,isInline"):
        if a.get("@odata.type") != "#microsoft.graph.fileAttachment":
            continue
        if a.get("isInline") and not incluir_en_linea:
            continue
        contenido = cliente.solicitar("GET", f"{base}/{segmento(a['id'])}/$value",
                                      encabezados={"Accept": "*/*"}).cuerpo
        huella = hashlib.sha256(contenido).hexdigest()
        if vistos is not None:
            if huella in vistos:
                continue
            vistos.add(huella)
        salida.append(Adjunto(a.get("name") or "adjunto", a.get("contentType") or "", len(contenido), contenido, huella))
    return salida


def descargar(cliente: ClienteGraph, desde: dt.date, hasta: dt.date | None = None,
              remitentes: list[str] | None = None, buzon: str | None = None) -> list[Correo]:
    vistos: set[str] = set()
    salida = []
    for m in correos_con_adjuntos(cliente, desde, hasta, remitentes, buzon):
        adjuntos = adjuntos_de(cliente, m["id"], buzon, vistos)
        if adjuntos:
            salida.append(Correo(m["id"], m.get("subject") or "", m["from"]["emailAddress"]["address"],
                                 dt.datetime.fromisoformat(m["receivedDateTime"].replace("Z", "+00:00")), adjuntos))
    return salida
