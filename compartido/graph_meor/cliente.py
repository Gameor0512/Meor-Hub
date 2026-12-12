"""Cliente HTTP mínimo para Microsoft Graph, sin dependencias externas.

- El transporte es intercambiable: en producción usa urllib; en pruebas, el simulador (sin red ni costo).
- Reintenta 429, 503 y 504 respetando Retry-After (límites de Graph), con un máximo de intentos.
- Sigue @odata.nextLink para las listas por páginas.
- Traduce los errores de Graph a mensajes en español para la persona, sin exponer tokens.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Iterator, Protocol
from urllib.parse import quote

from .config import GRAPH


@dataclass
class Respuesta:
    estado: int
    encabezados: dict = field(default_factory=dict)
    cuerpo: bytes = b""

    def json(self) -> dict:
        return json.loads(self.cuerpo or b"{}")


# transporte(metodo, url, encabezados, cuerpo) -> Respuesta
Transporte = Callable[[str, str, dict, bytes | None], Respuesta]


class ProveedorToken(Protocol):
    def token(self) -> str: ...


class ErrorGraph(Exception):
    def __init__(self, mensaje: str, estado: int = 0, codigo: str = "", solicitud: str = ""):
        super().__init__(mensaje)
        self.estado, self.codigo, self.solicitud = estado, codigo, solicitud


MENSAJES = {
    400: "Microsoft rechazó la solicitud.",
    401: "La sesión de Microsoft venció. Vuelve a iniciar sesión.",
    403: "Microsoft no dio permiso para esta operación. Pide a Sistemas revisar los permisos de MEOR Hub.",
    404: "No se encontró el correo, el sitio o el archivo.",
    409: "El archivo ya existe o está en conflicto con otro cambio.",
    412: "El archivo cambió en SharePoint mientras trabajabas. Vuelve a abrirlo para no perder los cambios de otra persona.",
    413: "El archivo es demasiado grande para esta operación.",
    423: "El archivo está bloqueado (abierto o desprotegido por alguien). Ciérralo e inténtalo de nuevo.",
    429: "Microsoft pidió esperar por exceso de solicitudes. Inténtalo en unos minutos.",
    503: "Microsoft no está disponible en este momento. Inténtalo en unos minutos.",
}


def transporte_urllib(metodo: str, url: str, encabezados: dict, cuerpo: bytes | None) -> Respuesta:
    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=encabezados)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:   # noqa: S310 - solo URL https de Graph
            return Respuesta(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, {k.lower(): v for k, v in e.headers.items()}, e.read())


class ClienteGraph:
    def __init__(self, tokens: ProveedorToken | None, transporte: Transporte | None = None,
                 intentos: int = 4, dormir: Callable[[float], None] = time.sleep, base: str = GRAPH):
        self.tokens, self.transporte = tokens, transporte or transporte_urllib
        self.intentos, self.dormir, self.base = intentos, dormir, base

    # ------------------------------------------------------------------ básico
    def solicitar(self, metodo: str, ruta: str, cuerpo=None, encabezados: dict | None = None,
                  autenticar: bool = True) -> Respuesta:
        url = ruta if ruta.startswith("https://") else self.base + ruta
        enc = {"Accept": "application/json", **(encabezados or {})}
        datos = None
        if isinstance(cuerpo, (bytes, bytearray)):
            datos = bytes(cuerpo)
        elif cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            enc.setdefault("Content-Type", "application/json")
        if autenticar:
            enc["Authorization"] = "Bearer " + self.tokens.token()
        for intento in range(1, self.intentos + 1):
            r = self.transporte(metodo, url, enc, datos)
            if r.estado in (429, 503, 504) and intento < self.intentos:
                espera = r.encabezados.get("retry-after")
                self.dormir(min(float(espera), 60.0) if espera and espera.isdigit() else 2.0 ** intento)
                continue
            if r.estado >= 400:
                raise self._error(r)
            return r
        raise self._error(r)

    def _error(self, r: Respuesta) -> ErrorGraph:
        codigo, solicitud = "", r.encabezados.get("request-id", "")
        try:
            err = r.json().get("error", {})
            codigo = err.get("code", "")
            solicitud = (err.get("innerError") or {}).get("request-id", solicitud)
        except (ValueError, AttributeError):
            pass
        mensaje = MENSAJES.get(r.estado, f"Microsoft respondió con un error ({r.estado}).")
        return ErrorGraph(mensaje, r.estado, codigo, solicitud)

    def obtener(self, ruta: str, **kw) -> dict:
        return self.solicitar("GET", ruta, **kw).json()

    def paginas(self, ruta: str, maximo: int = 5000) -> Iterator[dict]:
        """Recorre una colección completa siguiendo @odata.nextLink."""
        n, siguiente = 0, ruta
        while siguiente:
            pagina = self.obtener(siguiente)
            for item in pagina.get("value", []):
                yield item
                n += 1
                if n >= maximo:
                    return
            siguiente = pagina.get("@odata.nextLink")


def segmento(texto: str) -> str:
    """Codifica un segmento de ruta (nombres de archivo con espacios, acentos o #)."""
    return quote(texto, safe="/")
