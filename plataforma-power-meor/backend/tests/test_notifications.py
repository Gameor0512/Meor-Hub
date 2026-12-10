"""Avisos (Fase 4): dentro de la plataforma, recordatorios y envío por correo o Teams."""
import copy
import json
import uuid

import httpx

from app.config import Settings
from app.db import get_sessionmaker
from app.models import Notification, User
from app.services.notify import deliver, notify

from .conftest import H, login


def _report(client):
    owner = login(client, "duena@meor.com.mx", ["editor"], "Dueña")
    reg = login(client, "regulatorio@meor.com.mx", ["editor"], "Regina")
    login(client, "duena@meor.com.mx", ["editor"])
    p = client.post("/api/reports", json={"title": "AXA · Reporte noviembre 2026", "templateId": "reporte-mensual", "period": "2026-11",
                                          "areas": [{"id": "regulatorio", "assigneeIds": [reg["id"]], "due": "2026-01-05"}]}, headers=H).json()
    return p, owner, reg


def _kinds(client):
    return [n["kind"] for n in client.get("/api/notifications").json()["items"]]


def test_in_app_flow(client):
    p, owner, reg = _report(client)
    pid = p["id"]
    assert "asignacion" not in _kinds(client)  # quien asigna no se avisa a sí misma

    login(client, "regulatorio@meor.com.mx", ["editor"])
    data = client.get("/api/notifications").json()
    kinds = [n["kind"] for n in data["items"]]
    assert "asignacion" in kinds and "vence" in kinds  # la fecha límite ya pasó
    assert data["unread"] == len(data["items"]) and data["channel"] == "none"
    assert _kinds(client).count("vence") == 1  # un recordatorio por día, no uno por consulta

    # Regina entrega una lámina y comenta.
    cur = client.get(f"/api/presentations/{pid}").json()
    d = copy.deepcopy(cur["document"])
    i = next(k for k, s in enumerate(d["slides"]) if s.get("area") == "regulatorio")
    sid = d["slides"][i]["id"]
    d["slides"][i]["status"] = "lista"
    client.put(f"/api/presentations/{pid}/document", json={"document": d, "revision": cur["revision"]}, headers=H).raise_for_status()
    client.post(f"/api/presentations/{pid}/comments", json={"slideId": sid, "body": "¿Falta algo?"}, headers=H).raise_for_status()
    client.post("/api/notifications/read", json={}, headers=H)
    assert client.get("/api/notifications").json()["unread"] == 0

    # La dueña recibe la entrega y el comentario; devuelve.
    login(client, "duena@meor.com.mx", ["editor"])
    items = client.get("/api/notifications").json()["items"]
    entrega = next(n for n in items if n["kind"] == "entrega")
    assert "Regulatorio entregó la lámina" in entrega["title"] and entrega["link"].startswith(f"/p/{pid}?l=")
    assert any(n["kind"] == "comentario" and n["actor"]["email"] == "regulatorio@meor.com.mx" for n in items)
    rev = client.get(f"/api/presentations/{pid}").json()["revision"]
    client.post(f"/api/presentations/{pid}/slides/{sid}/review", json={"action": "devolver", "comment": "Falta la fecha.", "revision": rev}, headers=H).raise_for_status()

    login(client, "regulatorio@meor.com.mx", ["editor"])
    dev = next(n for n in client.get("/api/notifications").json()["items"] if n["kind"] == "devolucion")
    assert dev["body"] == "Falta la fecha." and not dev["read"]
    client.post("/api/notifications/read", json={"ids": [dev["id"]]}, headers=H)
    assert next(n for n in client.get("/api/notifications").json()["items"] if n["id"] == dev["id"])["read"]


def _pending(client, kind="asignacion"):
    login(client, "ana@meor.com.mx", ["editor"], "Ana López")
    db = get_sessionmaker()()
    user = db.query(User).filter_by(email="ana@meor.com.mx").one()
    n = Notification(user_id=user.id, kind=kind, title="Le asignaron Regulatorio en «AXA»", body="Fecha límite: 5/12/2026.",
                     link="/pendientes", delivery="pendiente")
    db.add(n)
    db.commit()
    return db, n


def test_email_delivery_with_graph(client):
    db, n = _pending(client)
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if "oauth2/v2.0/token" in str(req.url):
            return httpx.Response(200, json={"access_token": "tok"})
        return httpx.Response(202)

    s = Settings(notify_channel="email", entra_tenant_id="t", entra_client_id="c", entra_client_secret="x",
                 notify_sender="powermeor@meor.com.mx", public_url="https://powermeor.meor.local")
    out = deliver(db, [str(n.id)], s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert out == {"enviados": 1, "errores": 0}
    mail = json.loads(calls[1].content)
    assert str(calls[1].url).endswith("/users/powermeor@meor.com.mx/sendMail")
    assert calls[1].headers["authorization"] == "Bearer tok"
    assert mail["message"]["toRecipients"][0]["emailAddress"]["address"] == "ana@meor.com.mx"
    assert "https://powermeor.meor.local/pendientes" in mail["message"]["body"]["content"]
    db.refresh(n)
    assert n.delivery == "enviado"


def test_teams_delivery_and_errors(client):
    db, n = _pending(client)
    sent = []
    s = Settings(notify_channel="teams", teams_webhook_url="https://example.invalid/webhook")
    ok = httpx.Client(transport=httpx.MockTransport(lambda r: (sent.append(json.loads(r.content)), httpx.Response(200))[1]))
    assert deliver(db, [str(n.id)], s, ok)["enviados"] == 1
    card = sent[0]["attachments"][0]["content"]
    assert card["actions"][0]["url"].endswith("/pendientes") and "Ana López" in json.dumps(card, ensure_ascii=False)

    db2, n2 = _pending(client)
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    assert deliver(db2, [str(n2.id)], s, bad)["errores"] == 1
    db2.refresh(n2)
    assert n2.delivery == "error" and n2.delivery_error


def test_notify_skips_actor_and_duplicates(client):
    login(client, "ana@meor.com.mx", ["editor"], "Ana")
    db = get_sessionmaker()()
    ana = db.query(User).filter_by(email="ana@meor.com.mx").one()
    other = uuid.uuid4()
    db.add(User(id=other, external_id="dev:otro", email="otro@meor.com.mx", display_name="Otro", roles=["editor"]))
    db.commit()
    made = notify(db, [ana.id, str(other), str(other)], "comentario", "x", actor=ana)
    assert [str(n.user_id) for n in made] == [str(other)]
    assert notify(db, [other], "vence", "y", dedupe_key="k") and not notify(db, [other], "vence", "y", dedupe_key="k")
    db.commit()
    assert all(n.delivery == "omitido" for n in made)  # sin canal externo configurado


def test_hides_notices_of_deleted_presentations(client):
    p, owner, reg = _report(client)
    login(client, "regulatorio@meor.com.mx", ["editor"])
    assert client.get("/api/notifications").json()["unread"] > 0
    login(client, "duena@meor.com.mx", ["editor"])
    client.delete(f"/api/presentations/{p['id']}", headers=H)
    login(client, "regulatorio@meor.com.mx", ["editor"])
    data = client.get("/api/notifications").json()
    assert data["items"] == [] and data["unread"] == 0
