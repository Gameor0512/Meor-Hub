"""Avisos a personas: dentro de la plataforma siempre; por correo o Teams cuando se
configure (NOTIFY_CHANNEL). El envío externo ocurre en el worker después del commit,
para que una falla de correo nunca bloquee el trabajo de nadie.

Correo: Microsoft Graph `POST /users/{remitente}/sendMail` con credenciales de cliente
(permiso de aplicación Mail.Send, con consentimiento de administrador).
Teams: tarjeta adaptable a la URL de un flujo «Cuando se reciba una solicitud de webhook»
de Workflows en el canal elegido.
"""

from __future__ import annotations

import html
import logging
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone

import httpx
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..models import Notification, User

log = logging.getLogger("studio.notify")

KINDS = {
    "asignacion": "Asignación",
    "entrega": "Entrega",
    "devolucion": "Devolución",
    "aprobacion": "Aprobación",
    "comentario": "Comentario",
    "nuevo_mes": "Nuevo mes",
    "vence": "Fecha límite",
}


def notify(db: Session, user_ids: Iterable, kind: str, title: str, *, body: str = "", link: str = "/",
           presentation_id=None, actor: User | None = None, dedupe_key: str | None = None) -> list[Notification]:
    """Crea un aviso por persona (sin repetir y sin avisar a quien hizo la acción).
    Con `dedupe_key`, no se crea si la persona ya tiene uno con esa clave."""
    channel = get_settings().notify_channel
    out: list[Notification] = []
    seen: set[str] = set()
    for uid in user_ids:
        key = str(uid)
        if not key or key in seen or (actor and key == str(actor.id)):
            continue
        seen.add(key)
        user_id = uuid.UUID(key)
        if dedupe_key and db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.dedupe_key == dedupe_key)):
            continue
        n = Notification(user_id=user_id, kind=kind, title=title[:300], body=body, link=link[:300], presentation_id=presentation_id,
                         actor_id=actor.id if actor else None, dedupe_key=dedupe_key,
                         delivery="omitido" if channel == "none" else "pendiente")
        db.add(n)
        out.append(n)
    if out and channel != "none":
        db.flush()
        db.info.setdefault("notify_ids", []).extend(str(n.id) for n in out)
    return out


@event.listens_for(Session, "after_commit")
def _dispatch_after_commit(session: Session) -> None:
    ids = session.info.pop("notify_ids", None)
    if not ids:
        return
    try:
        from ..worker import celery_app

        celery_app.send_task("studio.notify", args=[ids])
    except Exception as exc:  # el aviso queda «pendiente» y lo recoge el recordatorio diario
        log.warning("No se pudo encolar el envío de %d avisos: %s", len(ids), exc)


@event.listens_for(Session, "after_rollback")
def _drop_on_rollback(session: Session) -> None:
    session.info.pop("notify_ids", None)


# --- Envío externo ------------------------------------------------------------------------


def _email_html(n: Notification, url: str) -> str:
    kind = KINDS.get(n.kind, "Aviso")
    body = html.escape(n.body).replace("\n", "<br>")
    return f"""<div style="font-family:Lato,Arial,sans-serif;color:#142D4E;max-width:560px">
<div style="background:#142D4E;padding:18px 24px"><span style="color:#FFC400;font-weight:700;letter-spacing:.12em;font-size:11px">POWER MEOR · {html.escape(kind.upper())}</span></div>
<div style="padding:24px;border:1px solid #E0E1E2;border-top:0">
<p style="font-size:18px;font-weight:700;margin:0 0 12px">{html.escape(n.title)}</p>
{f'<p style="font-size:14px;line-height:1.5;margin:0 0 20px">{body}</p>' if body else ''}
<a href="{html.escape(url)}" style="display:inline-block;background:#FFC400;color:#0C1C33;font-weight:700;padding:10px 18px;text-decoration:none;border-radius:2px">Abrir en Power Meor</a>
<p style="font-size:11px;color:#5B6676;margin:24px 0 0">Recibe este aviso porque participa en un reporte de Power Meor.</p>
</div></div>"""


def _graph_token(s: Settings, client: httpx.Client) -> str:
    r = client.post(
        f"https://login.microsoftonline.com/{s.entra_tenant_id}/oauth2/v2.0/token",
        data={"grant_type": "client_credentials", "client_id": s.entra_client_id, "client_secret": s.entra_client_secret,
              "scope": "https://graph.microsoft.com/.default"},
    )
    r.raise_for_status()
    return r.json()["access_token"]


def send_email(n: Notification, s: Settings, client: httpx.Client, token: str) -> None:
    url = s.public_url.rstrip("/") + n.link
    r = client.post(
        f"https://graph.microsoft.com/v1.0/users/{s.notify_sender}/sendMail",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": {
            "subject": f"[Power Meor] {n.title}",
            "body": {"contentType": "HTML", "content": _email_html(n, url)},
            "toRecipients": [{"emailAddress": {"address": n.user.email, "name": n.user.display_name}}],
        }, "saveToSentItems": False},
    )
    r.raise_for_status()


def send_teams(n: Notification, s: Settings, client: httpx.Client) -> None:
    url = s.public_url.rstrip("/") + n.link
    card = {
        "type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.4",
        "body": [
            {"type": "TextBlock", "text": f"POWER MEOR · {KINDS.get(n.kind, 'Aviso').upper()}", "size": "Small", "weight": "Bolder", "color": "Accent"},
            {"type": "TextBlock", "text": n.title, "size": "Medium", "weight": "Bolder", "wrap": True},
            {"type": "TextBlock", "text": f"Para: {n.user.display_name}", "isSubtle": True, "spacing": "Small"},
            *([{"type": "TextBlock", "text": n.body, "wrap": True}] if n.body else []),
        ],
        "actions": [{"type": "Action.OpenUrl", "title": "Abrir en Power Meor", "url": url}],
    }
    r = client.post(s.teams_webhook_url, json={"type": "message", "attachments": [
        {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}]})
    r.raise_for_status()


def deliver(db: Session, ids: list[str], s: Settings | None = None, client: httpx.Client | None = None) -> dict[str, int]:
    """Envía los avisos pendientes por el canal configurado. Devuelve cuántos se enviaron y fallaron."""
    s = s or get_settings()
    rows = db.scalars(select(Notification).where(Notification.id.in_([uuid.UUID(i) for i in ids]), Notification.delivery == "pendiente")).unique().all()
    if not rows:
        return {"enviados": 0, "errores": 0}
    own = client is None
    client = client or httpx.Client(timeout=20)
    sent = errors = 0
    try:
        token = _graph_token(s, client) if s.notify_channel == "email" else ""
        for n in rows:
            try:
                if s.notify_channel == "email":
                    send_email(n, s, client, token)
                elif s.notify_channel == "teams":
                    send_teams(n, s, client)
                n.delivery, n.delivery_error = "enviado", None
                sent += 1
            except httpx.HTTPError as exc:
                n.delivery, n.delivery_error = "error", str(exc)[:500]
                errors += 1
    except httpx.HTTPError as exc:  # sin token: todos quedan con error y se reintentan
        for n in rows:
            n.delivery, n.delivery_error = "error", f"Token de Microsoft Graph: {exc}"[:500]
        errors = len(rows)
    finally:
        if own:
            client.close()
    db.commit()
    return {"enviados": sent, "errores": errors}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# --- Recordatorios de fecha límite ---------------------------------------------------------


def due_reminders(db: Session, *, user_id=None, today=None) -> int:
    """Crea un aviso «vence» por persona y área cuando falta un día, vence hoy o ya venció,
    mientras el área tenga láminas sin entregar. Uno por día (clave de deduplicación).
    Con `user_id`, solo para esa persona (se llama al abrir los avisos)."""
    from datetime import date, timedelta

    from ..library.areas import AREA_BY_ID
    from ..models import Presentation
    from . import collab as C

    today = today or date.today()
    created = 0
    rows = db.scalars(select(Presentation).where(Presentation.deleted_at.is_(None), Presentation.collab.is_not(None))).unique().all()
    for p in rows:
        cnt = C.counts(p.document.get("slides", []))
        lang = "en" if p.language == "en" else "es"
        for area, cfg in C.areas_cfg(p.collab).items():
            due, people = cfg.get("due"), cfg.get("assignees", [])
            c = cnt.get(area)
            if not due or not people or not c or area not in AREA_BY_ID:
                continue
            missing = c["total"] - c.get("lista", 0) - c.get("aprobada", 0)
            d = date.fromisoformat(due)
            if missing <= 0 or d > today + timedelta(days=1):
                continue
            if user_id is not None:
                people = [u for u in people if u == str(user_id)]
            name = AREA_BY_ID[area][lang]
            when = "vence mañana" if d > today else "vence hoy" if d == today else f"venció el {d.day}/{d.month}"
            created += len(notify(
                db, people, "vence", f"{name} {when} en «{p.title}»",
                body=f"Faltan {missing} {'lámina' if missing == 1 else 'láminas'} por entregar.",
                link="/pendientes", presentation_id=p.id, dedupe_key=f"vence:{p.id}:{area}:{today.isoformat()}",
            ))
    return created
