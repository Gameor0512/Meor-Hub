"""«Por revisar» en Mis pendientes es de quien administra cada reporte (su dueño),
igual que en Inicio; Marca puede aprobar desde el tablero sin recibir todas las revisiones."""
import copy

from .conftest import H, login


def test_review_tasks_only_for_report_owner(client):
    reg = login(client, "regulatorio@meor.com.mx", ["editor"], "Regina")
    login(client, "duena@meor.com.mx", ["editor"], "Dueña")
    p = client.post("/api/reports", json={"title": "R", "templateId": "reporte-mensual", "period": "2026-11",
                                          "areas": [{"id": "regulatorio", "assigneeIds": [reg["id"]]}]}, headers=H).json()
    cur = client.get(f"/api/presentations/{p['id']}").json()
    d = copy.deepcopy(cur["document"])
    i = next(k for k, s in enumerate(d["slides"]) if s.get("area") == "regulatorio")
    d["slides"][i]["status"] = "lista"
    client.put(f"/api/presentations/{p['id']}/document", json={"document": d, "revision": cur["revision"]}, headers=H).raise_for_status()
    assert client.get("/api/reports/tasks").json()["toReview"] == 1

    login(client, "marca@meor.com.mx", ["marca"], "Persona de Marca")
    t = client.get("/api/reports/tasks").json()
    assert t["toReview"] == 0 and t["items"] == []
    # Marca sí puede aprobar si entra al reporte.
    rev = client.get(f"/api/presentations/{p['id']}").json()["revision"]
    sid = d["slides"][i]["id"]
    r = client.post(f"/api/presentations/{p['id']}/slides/{sid}/review", json={"action": "aprobar", "revision": rev}, headers=H)
    assert r.status_code == 200
