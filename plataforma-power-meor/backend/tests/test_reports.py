"""Reporte mensual colaborativo: permisos por área, revisión, comentarios, «Nuevo mes»."""
import copy

from app.services import collab as C

from .conftest import H, login


def _setup(client):
    owner = login(client, "duena@meor.com.mx", ["editor"], "Dueña del reporte")
    r = client.post("/api/presentations", json={"title": "AXA · Reporte mensual noviembre 2026", "family": "reporte", "language": "es", "templateId": "reporte-mensual"}, headers=H)
    assert r.status_code == 201, r.text
    p = r.json()
    reg = login(client, "regulatorio@meor.com.mx", ["editor"], "Persona de Regulatorio")
    login(client, "duena@meor.com.mx", ["editor"])
    return p, owner, reg


def _first(doc, area):
    return next(i for i, s in enumerate(doc["slides"]) if s.get("area") == area)


def test_roll_helpers():
    assert C.shift_period("2026-12", 1) == "2027-01"
    assert C.period_label("2026-11") == "noviembre 2026"
    assert C.roll_text("Reporte NOVIEMBRE 2026 · Noviembre de 2026 · November 2026 · noviembre 2025", "2026-11", "2026-12") == (
        "Reporte DICIEMBRE 2026 · Diciembre de 2026 · December 2026 · noviembre 2025", 3)
    assert C.shift_date("2026-01-31", 1) == "2026-02-28"


def test_area_permissions_review_and_comments(client):
    p, owner, reg = _setup(client)
    pid = p["id"]
    # La dueña asigna Regulatorio con fecha límite.
    r = client.put(f"/api/presentations/{pid}/collab/areas/regulatorio", json={"assigneeIds": [reg["id"]], "due": "2026-12-05"}, headers=H)
    assert r.status_code == 200, r.text
    reg_area = next(a for a in r.json()["areas"] if a["id"] == "regulatorio")
    assert [u["id"] for u in reg_area["assignees"]] == [reg["id"]] and reg_area["due"] == "2026-12-05"

    # Regulatorio entra: puede editar su área, no las demás.
    login(client, "regulatorio@meor.com.mx", ["editor"])
    cur = client.get(f"/api/presentations/{pid}").json()
    assert cur["can_edit"] is False and cur["edit_areas"] == ["regulatorio"]
    doc = copy.deepcopy(cur["document"])
    i = _first(doc, "regulatorio")
    doc["slides"][i]["status"] = "lista"
    doc["slides"][i]["notes"] = "Permisos al día."
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": cur["revision"]}, headers=H)
    assert r.status_code == 200, r.text
    rev = r.json()["revision"]

    j = _first(doc, "financiero")
    doc["slides"][j]["notes"] = "intento ajeno"
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 403 and "otra área" in r.json()["detail"]["message"]
    doc["slides"][j]["notes"] = cur["document"]["slides"][j]["notes"]

    doc["slides"][i]["status"] = "aprobada"
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 403 and "aprobar" in r.json()["detail"]["message"]
    doc["slides"][i]["status"] = "lista"

    doc["meta"]["title"] = "Otro título"
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 403

    # Regulatorio no administra: no asigna ni aprueba.
    assert client.put(f"/api/presentations/{pid}/collab/areas/regulatorio", json={"assigneeIds": []}, headers=H).status_code == 403
    sid = doc["slides"][i]["id"]
    assert client.post(f"/api/presentations/{pid}/slides/{sid}/review", json={"action": "aprobar", "revision": rev}, headers=H).status_code == 403

    # Comentarios: cualquiera comenta; el área lo resuelve.
    r = client.post(f"/api/presentations/{pid}/comments", json={"slideId": sid, "body": "¿Incluimos el permiso de CFE?"}, headers=H)
    assert r.status_code == 201
    cid = r.json()["id"]

    # La dueña devuelve (requiere comentario), luego aprueba.
    login(client, "duena@meor.com.mx", ["editor"])
    collab = client.get(f"/api/presentations/{pid}/collab").json()
    assert collab["openBySlide"][sid] == 1 and collab["canManage"]
    assert client.post(f"/api/presentations/{pid}/slides/{sid}/review", json={"action": "devolver", "revision": rev}, headers=H).status_code == 422
    r = client.post(f"/api/presentations/{pid}/slides/{sid}/review", json={"action": "devolver", "comment": "Falta la fecha del permiso.", "revision": rev}, headers=H)
    assert r.status_code == 200 and r.json()["document"]["slides"][i]["status"] == "en-proceso"
    rev = r.json()["revision"]
    r = client.post(f"/api/presentations/{pid}/slides/{sid}/review", json={"action": "aprobar", "revision": rev}, headers=H)
    assert r.json()["document"]["slides"][i]["status"] == "aprobada"
    assert r.json()["progress"]["aprobadas"] == 1
    kinds = [c["kind"] for c in client.get(f"/api/presentations/{pid}/comments", params={"slideId": sid}).json()]
    assert kinds == ["comentario", "devolucion", "aprobacion"]
    devol = [c for c in client.get(f"/api/presentations/{pid}/comments", params={"slideId": sid}).json() if c["kind"] == "devolucion"]
    assert devol[0]["resolved"] is True

    # Una lámina aprobada no la cambia el área sin que se devuelva.
    login(client, "regulatorio@meor.com.mx", ["editor"])
    cur = client.get(f"/api/presentations/{pid}").json()
    d = cur["document"]
    d["slides"][i]["notes"] = "cambio tardío"
    r = client.put(f"/api/presentations/{pid}/document", json={"document": d, "revision": cur["revision"]}, headers=H)
    assert r.status_code == 403 and "aprobada" in r.json()["detail"]["message"]
    assert client.patch(f"/api/presentations/{pid}/comments/{cid}", json={"resolved": True}, headers=H).json()["resolved"] is True

    # Pendientes personales.
    mine = client.get("/api/reports/mine").json()
    assert mine[0]["role"] == "responsable" and mine[0]["areas"][0]["id"] == "regulatorio"


def test_new_month(client):
    p, owner, reg = _setup(client)
    pid = p["id"]
    client.put(f"/api/presentations/{pid}/collab/areas/comercial", json={"assigneeIds": [reg["id"]], "due": "2026-11-28"}, headers=H)
    client.put(f"/api/presentations/{pid}/collab/period", json={"period": "2026-11"}, headers=H)
    cur = client.get(f"/api/presentations/{pid}").json()
    doc = cur["document"]
    for s in doc["slides"]:
        if s.get("area"):
            s["status"] = "lista"
    doc["slides"][0]["notes"] = "Cierre de noviembre 2026."
    client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": cur["revision"]}, headers=H).raise_for_status()

    assert client.post(f"/api/presentations/{pid}/new-month", json={"period": "2026-10"}, headers=H).status_code == 422
    r = client.post(f"/api/presentations/{pid}/new-month", json={"period": "2026-12"}, headers=H)
    assert r.status_code == 201, r.text
    n = r.json()
    assert n["title"] == "AXA · Reporte mensual diciembre 2026" and n["period"] == "2026-12"
    assert n["document"]["slides"][0]["notes"] == "Cierre de diciembre 2026."
    assert all(s["status"] == "pendiente" for s in n["document"]["slides"] if s.get("area"))
    collab = client.get(f"/api/presentations/{n['id']}/collab").json()
    com = next(a for a in collab["areas"] if a["id"] == "comercial")
    assert com["due"] == "2026-12-28" and com["assignees"][0]["id"] == reg["id"]
    # El original no cambia.
    assert client.get(f"/api/presentations/{pid}").json()["progress"]["listas"] > 0


def test_my_tasks_by_slide(client):
    p, owner, reg = _setup(client)
    pid = p["id"]
    client.put(f"/api/presentations/{pid}/collab/areas/regulatorio", json={"assigneeIds": [reg["id"]], "due": "2026-01-05"}, headers=H)
    login(client, "regulatorio@meor.com.mx", ["editor"])
    t = client.get("/api/reports/tasks").json()
    entregar = [x for x in t["items"] if x["kind"] == "entregar"]
    assert entregar and all(x["area"] == "regulatorio" for x in entregar)
    assert all(x["overdue"] for x in entregar)  # la fecha límite ya pasó
    assert t["overdue"] == len(entregar) and t["toReview"] == 0
    # La dueña ve las láminas marcadas como lista para revisar.
    lr = next(x for x in entregar)
    login(client, "duena@meor.com.mx", ["editor"])
    cur = client.get(f"/api/presentations/{pid}").json()
    d = copy.deepcopy(cur["document"])
    d["slides"][lr["slideIndex"]]["status"] = "lista"
    client.put(f"/api/presentations/{pid}/document", json={"document": d, "revision": cur["revision"]}, headers=H).raise_for_status()
    t2 = client.get("/api/reports/tasks").json()
    assert t2["toReview"] == 1 and [x for x in t2["items"] if x["kind"] == "revisar"][0]["slideId"] == lr["slideId"]


def test_create_report_in_one_step_and_preview(client):
    owner = login(client, "duena@meor.com.mx", ["editor"], "Dueña")
    reg = login(client, "regulatorio@meor.com.mx", ["editor"], "Regina")
    login(client, "duena@meor.com.mx", ["editor"])
    r = client.post("/api/reports", json={
        "title": "AXA · Reporte mensual noviembre 2026", "templateId": "reporte-mensual", "period": "2026-11",
        "areas": [{"id": "regulatorio", "assigneeIds": [reg["id"]], "due": "2026-11-28"}, {"id": "comercial", "assigneeIds": [owner["id"]]}],
    }, headers=H)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert r.json()["period"] == "2026-11"
    c = client.get(f"/api/presentations/{pid}/collab").json()
    assert next(a for a in c["areas"] if a["id"] == "regulatorio")["due"] == "2026-11-28"
    bad = client.post("/api/reports", json={"title": "x", "templateId": "reporte-mensual", "period": "2026-11", "areas": [{"id": "inventada"}]}, headers=H)
    assert bad.status_code == 422
    pv = client.get(f"/api/presentations/{pid}/new-month/preview", params={"period": "2026-12"}).json()
    assert pv["title"] == "AXA · Reporte mensual diciembre 2026" and pv["toLabel"] == "diciembre 2026"
    assert {d["area"]: d["after"] for d in pv["dues"]}["regulatorio"] == "2026-12-28"
    assert pv["keptAssignees"] == 2
    login(client, "regulatorio@meor.com.mx", ["editor"])
    assert client.get(f"/api/presentations/{pid}/new-month/preview", params={"period": "2026-12"}).status_code == 403
