"""Excel y documentos en SharePoint con Graph (permiso Sites.Selected: solo el sitio que Sistemas autorice).

El patrón para editar un Excel desde la web:
1. abrir(): descarga el archivo y guarda su eTag (versión).
2. La plataforma lo edita igual que hoy (por ejemplo excel_agua.escribir sobre una copia en memoria).
3. guardar(): lo sube con If-Match = eTag. Si alguien lo cambió en medio, SharePoint responde 412 y no se pisa
   el trabajo de otra persona; si está bloqueado, 423. En los dos casos no se modifica nada.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

from .cliente import ClienteGraph, ErrorGraph, segmento

LIMITE_SUBIDA = 250 * 1024 * 1024   # subida simple de Graph


@dataclass
class Archivo:
    id: str
    nombre: str
    ruta: str
    etag: str
    contenido: bytes


class SharePoint:
    def __init__(self, cliente: ClienteGraph, sitio: str):
        """`sitio`: «meor.sharepoint.com:/sites/Operaciones» o el id del sitio."""
        self.cliente, self.sitio, self._id = cliente, sitio, None

    @property
    def sitio_id(self) -> str:
        if self._id is None:
            self._id = self.cliente.obtener(f"/sites/{quote(self.sitio, safe='/:,')}?$select=id,displayName")["id"]
        return self._id

    def _item(self, ruta: str) -> str:
        return f"/sites/{self.sitio_id}/drive/root:/{segmento(ruta.strip('/'))}"

    def listar(self, carpeta: str = "") -> list[dict]:
        base = f"{self._item(carpeta)}:/children" if carpeta.strip("/") else f"/sites/{self.sitio_id}/drive/root/children"
        return [{"nombre": x["name"], "carpeta": "folder" in x, "tamano": x.get("size", 0),
                 "modificado": x.get("lastModifiedDateTime")}
                for x in self.cliente.paginas(base + "?$select=name,size,folder,file,lastModifiedDateTime")]

    def abrir(self, ruta: str) -> Archivo:
        meta = self.cliente.obtener(self._item(ruta))
        url = meta.get("@microsoft.graph.downloadUrl")
        if not url:
            raise ErrorGraph("SharePoint no entregó el archivo.", 404)
        # La dirección de descarga ya viene autorizada por SharePoint: no se envía el token.
        contenido = self.cliente.solicitar("GET", url, encabezados={"Accept": "*/*"}, autenticar=False).cuerpo
        return Archivo(meta["id"], meta["name"], ruta, meta.get("eTag", ""), contenido)

    def guardar(self, archivo: Archivo, contenido: bytes) -> Archivo:
        """Reemplaza el archivo solo si nadie lo cambió desde que se abrió."""
        if len(contenido) > LIMITE_SUBIDA:
            raise ErrorGraph("El archivo es demasiado grande para esta operación.", 413)
        meta = self.cliente.solicitar("PUT", f"{self._item(archivo.ruta)}:/content", cuerpo=contenido,
                                      encabezados={"Content-Type": "application/octet-stream",
                                                   "If-Match": archivo.etag}).json()
        return Archivo(meta["id"], meta["name"], archivo.ruta, meta.get("eTag", ""), contenido)

    def crear(self, ruta: str, contenido: bytes) -> Archivo:
        """Crea un archivo nuevo; falla con 409 si ya existe (nunca sobrescribe)."""
        meta = self.cliente.solicitar("PUT", f"{self._item(ruta)}:/content?@microsoft.graph.conflictBehavior=fail",
                                      cuerpo=contenido, encabezados={"Content-Type": "application/octet-stream"}).json()
        return Archivo(meta["id"], meta["name"], ruta, meta.get("eTag", ""), contenido)
