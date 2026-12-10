import io

from PIL import Image

from .conftest import H, login


def test_requires_session(client):
    assert client.get("/api/presentations").status_code == 401


def test_csrf_header_required_for_writes(client):
    login(client, "ana@meor.com.mx", ["editor"])
    r = client.post("/api/presentations", json={"title": "Sin encabezado"})
    assert r.status_code == 403


def test_full_lifecycle(client):
    login(client, "ana@meor.com.mx", ["editor"])
    r = client.post("/api/presentations", json={"title": "Propuesta Daikin", "family": "comercial", "folder": "Clientes"}, headers=H)
    assert r.status_code == 201, r.text
    p = r.json()
    pid, rev = p["id"], p["revision"]
    assert p["latest_version"] == 1 and p["can_edit"]

    # Autoguardado
    doc = p["document"]
    doc["slides"].append({"id": "s_nueva", "name": "Cifras", "elements": []})
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["revision"] == rev + 1

    # Conflicto: guardar sobre una revisión vieja
    r = client.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 409

    # Documento inválido
    bad = {**doc, "slides": [{"id": "x", "elements": [{"id": "e", "type": "nope"}]}]}
    r = client.put(f"/api/presentations/{pid}/document", json={"document": bad, "revision": rev + 1}, headers=H)
    assert r.status_code == 422

    # Versión y restauración
    r = client.post(f"/api/presentations/{pid}/versions", json={"label": "Con lámina de cifras"}, headers=H)
    assert r.json()["number"] == 2
    r = client.post(f"/api/presentations/{pid}/versions/1/restore", headers=H)
    assert r.status_code == 200
    assert len(r.json()["document"]["slides"]) == 1
    versions = client.get(f"/api/presentations/{pid}/versions").json()
    assert [v["label"] for v in versions][:2] == ["Restaurada desde v1", "Antes de restaurar v1"]

    # Listado, carpetas, duplicado
    assert client.get("/api/presentations?q=daikin").json()[0]["id"] == pid
    assert client.get("/api/presentations/folders").json() == ["Clientes"]
    r = client.post(f"/api/presentations/{pid}/duplicate", headers=H)
    assert r.status_code == 201 and r.json()["title"].endswith("(copia)")

    # Eliminación lógica
    assert client.delete(f"/api/presentations/{pid}", headers=H).status_code == 204
    assert client.get(f"/api/presentations/{pid}").status_code == 404


def test_roles(client):
    login(client, "ana@meor.com.mx", ["editor"])
    pid = client.post("/api/presentations", json={"title": "De Ana"}, headers=H).json()["id"]

    login(client, "luis@meor.com.mx", ["lector"])
    assert client.get(f"/api/presentations/{pid}").json()["can_edit"] is False
    assert client.post("/api/presentations", json={"title": "No"}, headers=H).status_code == 403
    assert client.patch(f"/api/presentations/{pid}", json={"title": "No"}, headers=H).status_code == 403

    login(client, "otro@meor.com.mx", ["editor"])
    assert client.patch(f"/api/presentations/{pid}", json={"title": "No"}, headers=H).status_code == 403

    login(client, "marca@meor.com.mx", ["marca"])
    assert client.patch(f"/api/presentations/{pid}", json={"status": "final"}, headers=H).status_code == 200
    assert client.delete(f"/api/presentations/{pid}", headers=H).status_code == 403

    login(client, "admin@meor.com.mx", ["admin"])
    assert client.delete(f"/api/presentations/{pid}", headers=H).status_code == 204


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), (34, 38, 62)).save(buf, "PNG")
    return buf.getvalue()


def test_assets(client):
    login(client, "ana@meor.com.mx", ["editor"])
    r = client.post("/api/assets", files={"file": ("nave.png", _png(), "image/png")}, headers=H)
    assert r.status_code == 201, r.text
    a = r.json()
    assert (a["width"], a["height"]) == (40, 20)
    # Deduplicación por contenido
    again = client.post("/api/assets", files={"file": ("otra.png", _png(), "image/png")}, headers=H).json()
    assert again["id"] == a["id"]
    # Contenido falso
    r = client.post("/api/assets", files={"file": ("x.png", b"<svg onload=alert(1)>", "image/png")}, headers=H)
    assert r.status_code == 415
    c = client.get(f"/api/assets/{a['id']}/content")
    assert c.status_code == 200 and c.headers["content-type"] == "image/png"


def test_library_and_ai(client):
    assert client.get("/api/library/logos/meor-blue.png").status_code == 200
    assert client.get("/api/library/logos/..%2F..%2Fsecret").status_code == 404
    login(client, "ana@meor.com.mx", ["lector"])
    icons = client.get("/api/library/icons").json()
    assert len(icons["icons"]) >= 40
    assert client.get("/api/library/themes/meor-brandbook").json()["colors"]["navy"]["value"] == "#22263E"
    r = client.post("/api/ai/rewrite", json={"text": "hola mundo!", "maxWords": 5}, headers=H)
    assert r.json()["simulated"] is False and "!" not in r.json()["text"]


def test_locked_elements_protected(client):
    login(client, "ana@meor.com.mx", ["editor"])
    p = client.post("/api/presentations", json={"title": "Ficha", "family": "ficha"}, headers=H).json()
    doc, rev = p["document"], p["revision"]
    els = doc["slides"][0]["elements"]
    locked = next(e for e in els if e["locked"])
    free = next(e for e in els if not e["locked"])

    # Editar un elemento libre sí se permite
    free["x"] += 10
    r = client.put(f"/api/presentations/{p['id']}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 200, r.text
    rev = r.json()["revision"]

    # Mover o desbloquear un elemento corporativo no
    locked["x"] += 10
    r = client.put(f"/api/presentations/{p['id']}/document", json={"document": doc, "revision": rev}, headers=H)
    assert r.status_code == 403 and locked["id"] in r.json()["detail"]["elements"]
    locked["x"] -= 10
    locked["locked"] = False
    assert client.put(f"/api/presentations/{p['id']}/document", json={"document": doc, "revision": rev}, headers=H).status_code == 403

    # Marca sí puede
    login(client, "marca@meor.com.mx", ["marca"])
    assert client.put(f"/api/presentations/{p['id']}/document", json={"document": doc, "revision": rev}, headers=H).status_code == 200
