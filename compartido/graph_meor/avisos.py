"""Avisos por correo (Power Meor) con Graph y token de la aplicación.

Sistemas limita el permiso Mail.Send en Exchange (RBAC para aplicaciones) a un solo buzón remitente, así la
aplicación no puede enviar como ninguna otra persona. Si se intenta otro remitente, Graph responde 403.
"""
from __future__ import annotations

import re

from .cliente import ClienteGraph, ErrorGraph, segmento

CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def enviar(cliente: ClienteGraph, remitente: str, para: list[str], asunto: str, html: str,
           guardar_en_enviados: bool = True) -> None:
    destinatarios = [p.strip() for p in para if p and p.strip()]
    if not CORREO.match(remitente or ""):
        raise ErrorGraph("Falta configurar el buzón que envía los avisos.", 400)
    if not destinatarios or not all(CORREO.match(p) for p in destinatarios):
        raise ErrorGraph("Revisa las direcciones de correo de los destinatarios.", 400)
    cuerpo = {"message": {"subject": asunto[:255], "body": {"contentType": "HTML", "content": html},
                          "toRecipients": [{"emailAddress": {"address": p}} for p in destinatarios]},
              "saveToSentItems": guardar_en_enviados}
    cliente.solicitar("POST", f"/users/{segmento(remitente)}/sendMail", cuerpo=cuerpo)
