"""Configuración de Microsoft Graph para MEOR Hub.

Todo sale de variables de entorno (en Vercel: Project Settings › Environment Variables). Nada de esto va en el
código ni en el repositorio. Con MEOR_GRAPH_SIMULADO=1 no se necesita ninguna y se usa el simulador.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

GRAPH = "https://graph.microsoft.com/v1.0"
ALCANCE_GRAPH = ["https://graph.microsoft.com/.default"]

# Permisos delegados que pide la aplicación (deben coincidir con la hoja de permisos para Sistemas).
PERMISOS_DELEGADOS = ["User.Read", "Mail.Read", "Mail.Read.Shared", "Sites.Selected"]


class ErrorConfiguracion(Exception):
    """Falta una variable de entorno o tiene un valor inválido."""


@dataclass(frozen=True)
class ConfigGraph:
    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = ""          # solo en el servidor; nunca en el navegador
    sitio_sharepoint: str = ""       # p. ej. meor.sharepoint.com:/sites/Operaciones
    buzon_avisos: str = ""           # buzón que envía los avisos, p. ej. powermeor@meor.com.mx
    simulado: bool = False

    @property
    def audiencia_api(self) -> str:
        return f"api://{self.client_id}"

    @property
    def autoridad(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}"

    @classmethod
    def desde_entorno(cls, entorno: dict | None = None) -> "ConfigGraph":
        e = os.environ if entorno is None else entorno
        simulado = str(e.get("MEOR_GRAPH_SIMULADO", "")).strip().lower() in ("1", "true", "si", "sí")
        c = cls(tenant_id=e.get("MEOR_TENANT_ID", "").strip(), client_id=e.get("MEOR_CLIENT_ID", "").strip(),
                client_secret=e.get("MEOR_CLIENT_SECRET", "").strip(),
                sitio_sharepoint=e.get("MEOR_SHAREPOINT_SITIO", "").strip(),
                buzon_avisos=e.get("MEOR_BUZON_AVISOS", "").strip(), simulado=simulado)
        if not simulado:
            faltan = [n for n, v in (("MEOR_TENANT_ID", c.tenant_id), ("MEOR_CLIENT_ID", c.client_id),
                                     ("MEOR_CLIENT_SECRET", c.client_secret)) if not v]
            if faltan:
                raise ErrorConfiguracion("Faltan variables de entorno: " + ", ".join(faltan) + ".")
        return c
