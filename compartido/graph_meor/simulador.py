"""Microsoft Graph simulado: buzones, adjuntos, un sitio de SharePoint y envío de correo, todo en memoria.

Responde con la misma forma que Graph (JSON, códigos de estado, @odata.nextLink, eTag, Retry-After), así el
mismo código corre igual contra el simulador y contra Microsoft. No hay red, credenciales ni datos reales.

Casos que reproduce a propósito:
- 401 con un token vencido; 403 en un sitio sin Sites.Selected y al enviar desde un buzón no autorizado.
- 429 con Retry-After la primera vez que se pide una página marcada.
- 412 si el eTag no coincide (otra persona cambió el archivo) y 423 si el archivo está bloqueado.
- 409 al crear un archivo que ya existe.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from .cliente import Respuesta

HOST = "meor.sharepoint.com"
RUTA_SITIO = "/sites/Operaciones"
SITIO_ID = f"{HOST},11111111-2222-3333-4444-555555555555,66666666-7777-8888-9999-000000000000"


def _json(estado: int, datos: dict | None = None, encabezados: dict | None = None) -> Respuesta:
    return Respuesta(estado, {"content-type": "application/json", "request-id": "simulado-0001", **(encabezados or {})},
                     json.dumps(datos or {}).encode("utf-8"))


def _error(estado: int, codigo: str, mensaje: str, encabezados: dict | None = None) -> Respuesta:
    return _json(estado, {"error": {"code": codigo, "message": mensaje, "innerError": {"request-id": "simulado-err"}}},
                 encabezados)


class GraphSimulado:
    def __init__(self, token_valido: str = "token-simulado", buzon_avisos: str = "powermeor@meor.com.mx",
                 tam_pagina: int = 2):
        self.token_valido, self.buzon_avisos, self.tam_pagina = token_valido, buzon_avisos, tam_pagina
        self.buzones: dict[str, list[dict]] = {"me": [], "compras@meor.com.mx": []}
        self.archivos: dict[str, dict] = {}
        self.enviados: list[dict] = []
        self.solicitudes: list[tuple[str, str]] = []
        self.limitar_una_vez: set[str] = set()     # rutas que responden 429 la primera vez
        self.bloqueados: set[str] = set()
        self._n = 0

    # ------------------------------------------------------------ datos de prueba
    def agregar_correo(self, buzon: str, asunto: str, remitente: str, fecha: str, adjuntos: list[tuple]) -> str:
        self._n += 1
        ident = f"AAMk-{self._n:04d}"
        self.buzones.setdefault(buzon, []).append({
            "id": ident, "subject": asunto, "receivedDateTime": fecha, "hasAttachments": bool(adjuntos),
            "internetMessageId": f"<{ident}@simulado>", "from": {"emailAddress": {"address": remitente}},
            "_adjuntos": [self._adjunto_de(f"{ident}-A{i}", *a) for i, a in enumerate(adjuntos, 1)]})
        return ident

    @staticmethod
    def _adjunto_de(ident, nombre, tipo, contenido, en_linea=False, odata="#microsoft.graph.fileAttachment") -> dict:
        """Adjunto: (nombre, tipo, contenido[, en_linea[, tipo de Graph]])."""
        return {"id": ident, "name": nombre, "contentType": tipo, "contenido": contenido, "isInline": en_linea,
                "@odata.type": odata}

    def agregar_archivo(self, ruta: str, contenido: bytes) -> None:
        ruta = ruta.strip("/")
        self.archivos[ruta] = {"id": "ITEM-" + hashlib.md5(ruta.encode()).hexdigest()[:8], "contenido": contenido,  # noqa: S324
                               "version": 1, "modificado": "2026-12-11T10:00:00Z"}

    def etag(self, ruta: str) -> str:
        a = self.archivos[ruta.strip("/")]
        return f'"{{{a["id"]}}},{a["version"]}"'

    def _meta(self, ruta: str) -> dict:
        a = self.archivos[ruta]
        return {"id": a["id"], "name": ruta.rsplit("/", 1)[-1], "size": len(a["contenido"]), "eTag": self.etag(ruta),
                "lastModifiedDateTime": a["modificado"], "file": {},
                "@microsoft.graph.downloadUrl": f"https://descarga.simulada/{a['id']}?firma=temporal"}

    # ------------------------------------------------------------ transporte
    def __call__(self, metodo: str, url: str, encabezados: dict, cuerpo: bytes | None) -> Respuesta:
        partes = urlsplit(url)
        self.solicitudes.append((metodo, url))
        if partes.netloc == "descarga.simulada":
            if "Authorization" in encabezados:
                return _error(400, "invalidRequest", "No envíes el token a la URL de descarga.")
            item = partes.path.strip("/")
            ruta = next((r for r, a in self.archivos.items() if a["id"] == item), None)
            return Respuesta(200, {"content-type": "application/octet-stream"}, self.archivos[ruta]["contenido"]) \
                if ruta else _error(404, "itemNotFound", "No existe.")
        auth = encabezados.get("Authorization", "")
        if auth != f"Bearer {self.token_valido}":
            return _error(401, "InvalidAuthenticationToken", "Access token has expired or is not yet valid.")
        ruta = unquote(partes.path.removeprefix("/v1.0"))
        consulta = {k: v[0] for k, v in parse_qs(partes.query).items()}
        clave_limite = ruta + "?" + partes.query
        if clave_limite in self.limitar_una_vez:
            self.limitar_una_vez.discard(clave_limite)
            return _error(429, "TooManyRequests", "Too many requests.", {"retry-after": "1"})
        if m := re.fullmatch(r"/(me|users/([^/]+))/messages", ruta):
            return self._mensajes(m.group(2) or "me", consulta)
        if m := re.fullmatch(r"/(me|users/([^/]+))/messages/([^/]+)/attachments", ruta):
            return self._adjuntos(m.group(2) or "me", m.group(3))
        if m := re.fullmatch(r"/(me|users/([^/]+))/messages/([^/]+)/attachments/([^/]+)/\$value", ruta):
            return self._adjunto(m.group(2) or "me", m.group(3), m.group(4))
        if m := re.fullmatch(r"/users/([^/]+)/sendMail", ruta):
            return self._enviar(m.group(1), cuerpo)
        if ruta.startswith("/sites/"):
            return self._sitio(metodo, ruta, consulta, encabezados, cuerpo)
        return _error(404, "ResourceNotFound", "Ruta no simulada: " + ruta)

    # ------------------------------------------------------------ correo
    def _mensajes(self, buzon: str, q: dict) -> Respuesta:
        if buzon not in self.buzones:
            return _error(403, "ErrorAccessDenied", "Access is denied. Check credentials and try again.")
        filtro = q.get("$filter", "")
        desde = re.search(r"receivedDateTime ge (\S+)", filtro)
        hasta = re.search(r"receivedDateTime lt (\S+)", filtro)
        filas = [m for m in self.buzones[buzon]
                 if (not desde or m["receivedDateTime"] >= desde.group(1))
                 and (not hasta or m["receivedDateTime"] < hasta.group(1))
                 and ("hasAttachments eq true" not in filtro or m["hasAttachments"])]
        filas.sort(key=lambda m: m["receivedDateTime"], reverse=True)
        salto = int(q.get("$skip", 0))
        pagina = filas[salto: salto + self.tam_pagina]
        datos = {"value": [{k: v for k, v in m.items() if not k.startswith("_")} for m in pagina]}
        if salto + self.tam_pagina < len(filas):
            base = "https://graph.microsoft.com/v1.0" + ("/me" if buzon == "me" else f"/users/{buzon}") + "/messages"
            datos["@odata.nextLink"] = (f"{base}?$filter={filtro.replace(' ', '%20')}&$top={self.tam_pagina}"
                                        f"&$skip={salto + self.tam_pagina}")
        return _json(200, datos)

    def _buscar(self, buzon: str, mensaje: str) -> dict | None:
        return next((m for m in self.buzones.get(buzon, []) if m["id"] == mensaje), None)

    def _adjuntos(self, buzon: str, mensaje: str) -> Respuesta:
        m = self._buscar(buzon, mensaje)
        if not m:
            return _error(404, "ErrorItemNotFound", "The specified object was not found in the store.")
        return _json(200, {"value": [{"@odata.type": a["@odata.type"], "id": a["id"], "name": a["name"],
                                      "contentType": a["contentType"], "size": len(a["contenido"]),
                                      "isInline": a["isInline"]} for a in m["_adjuntos"]]})

    def _adjunto(self, buzon: str, mensaje: str, adjunto: str) -> Respuesta:
        m = self._buscar(buzon, mensaje)
        a = next((x for x in (m or {}).get("_adjuntos", []) if x["id"] == adjunto), None)
        if not a:
            return _error(404, "ErrorItemNotFound", "The specified object was not found in the store.")
        return Respuesta(200, {"content-type": a["contentType"]}, a["contenido"])

    def _enviar(self, remitente: str, cuerpo: bytes | None) -> Respuesta:
        if remitente.lower() != self.buzon_avisos:
            return _error(403, "ErrorAccessDenied", "Access is denied. Check credentials and try again.")
        self.enviados.append({"remitente": remitente, **json.loads(cuerpo or b"{}")})
        return Respuesta(202, {}, b"")

    # ------------------------------------------------------------ SharePoint
    def _sitio(self, metodo: str, ruta: str, q: dict, enc: dict, cuerpo: bytes | None) -> Respuesta:
        if m := re.fullmatch(r"/sites/([^/:]+):(/sites/[^/]+)", ruta):
            if (m.group(1), m.group(2)) != (HOST, RUTA_SITIO):
                return _error(403, "accessDenied", "Sites.Selected: el sitio no está autorizado para la aplicación.")
            return _json(200, {"id": SITIO_ID, "displayName": "Operaciones"})
        if not ruta.startswith(f"/sites/{SITIO_ID}/drive/"):
            return _error(403, "accessDenied", "Sites.Selected: el sitio no está autorizado para la aplicación.")
        resto = ruta.removeprefix(f"/sites/{SITIO_ID}/drive/")
        if resto == "root/children":
            return _json(200, {"value": self._hijos("")})
        m = re.fullmatch(r"root:/(.+?)(:/content|:/children)?", resto)
        if not m:
            return _error(400, "invalidRequest", "Ruta de drive no válida.")
        archivo, accion = m.group(1).strip("/"), m.group(2)
        if accion == ":/children":
            return _json(200, {"value": self._hijos(archivo)})
        if metodo == "GET" and not accion:
            return _json(200, self._meta(archivo)) if archivo in self.archivos else \
                _error(404, "itemNotFound", "The resource could not be found.")
        if metodo == "PUT" and accion == ":/content":
            if archivo in self.bloqueados:
                return _error(423, "resourceLocked", "The resource you are attempting to access is locked.")
            existe = archivo in self.archivos
            if q.get("@microsoft.graph.conflictBehavior") == "fail" and existe:
                return _error(409, "nameAlreadyExists", "The specified item name already exists.")
            if "If-Match" in enc and (not existe or enc["If-Match"] != self.etag(archivo)):
                return _error(412, "resourceModified", "ETag does not match current item's value.")
            if existe:
                a = self.archivos[archivo]
                a["contenido"], a["version"], a["modificado"] = cuerpo or b"", a["version"] + 1, \
                    dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            else:
                self.agregar_archivo(archivo, cuerpo or b"")
            return _json(200 if existe else 201, self._meta(archivo))
        return _error(405, "notAllowed", "Operación no simulada.")

    def _hijos(self, carpeta: str) -> list[dict]:
        prefijo = (carpeta.strip("/") + "/") if carpeta else ""
        nombres, salida = set(), []
        for r in sorted(self.archivos):
            if not r.startswith(prefijo):
                continue
            resto = r[len(prefijo):]
            if "/" in resto:
                d = resto.split("/", 1)[0]
                if d not in nombres:
                    nombres.add(d)
                    salida.append({"name": d, "folder": {"childCount": 1}, "size": 0})
            else:
                salida.append({k: v for k, v in self._meta(r).items() if not k.startswith("@")})
        return salida


def pdf_minimo(texto: str) -> bytes:
    """Un PDF de juguete, solo para tener bytes reconocibles en las pruebas."""
    return b"%PDF-1.4\n% " + texto.encode() + b"\n%%EOF\n"


def xml_minimo(rfc: str, total: str) -> bytes:
    return (f'<?xml version="1.0"?><cfdi:Comprobante Total="{total}"><cfdi:Emisor Rfc="{rfc}"/>'
            f"</cfdi:Comprobante>").encode()


def png_firma() -> bytes:
    return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
