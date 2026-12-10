"""Parte 6 · Asistente MEOR (sin modelos): crear desde descripción, revisar y corregir, datos a lámina."""
import sys

import httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
res = []


def check(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "FAIL ") + name, info)


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=60)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()
BRIEF = "Propuesta para Daikin Applied: nave BTS de 40,000 m2 en Tijuana con 2,000 kVA. Incluir servicios One Hub y fotos."

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 1000})
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(120000)
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    # 1. Crear desde una descripción
    pg.goto(B + "/presentaciones")
    pg.click(".banner >> text=Nueva presentación")
    pg.click("text=Describir con el Asistente")
    pg.fill(".brief-box textarea", BRIEF)
    pg.click("text=Ver propuesta")
    pg.wait_for_selector(".plan-card")
    plan_title = pg.locator(".pc-head strong").inner_text()
    check("propuesta del plan", plan_title == "Propuesta Daikin Applied · Tijuana", plan_title)
    check("datos detectados", pg.locator(".plan-card .chip").count() >= 3)
    pg.screenshot(path=f"{out}/a-plan.png")
    pg.click(".dialog footer >> text=Crear y abrir")
    pg.wait_for_url("**/p/**")
    pg.wait_for_selector(".editor-surface canvas")
    pid = pg.url.rsplit("/", 1)[-1]
    pres = api.get(f"/api/presentations/{pid}").json()
    doc = pres["document"]
    texts = ["".join(r["text"] for par in e["paragraphs"] for r in par["runs"]) for s in doc["slides"] for e in s["elements"] if e["type"] == "text"]
    check("se llenó el destinatario", any("Preparado para: Daikin Applied" in t for t in texts))
    check("se agregaron servicios y galería", {"comercial/servicios", "comercial/galeria"} <= {s["layoutId"] for s in doc["slides"]})

    # 2. Revisar y corregir: agregar errores de marca por la API y recargar
    doc["slides"][1]["elements"] += [
        {"id": "e2e_txt", "type": "text", "name": "Texto con errores", "x": 760, "y": 900, "width": 900, "height": 60,
         "paragraphs": [{"runs": [{"text": "¡Nave clase a de 62000 m2 en hubspark!"}]}], "style": {"color": "token:navy", "typeStyle": "body"}},
        {"id": "e2e_ico", "type": "icon", "iconId": "energia", "x": 700, "y": 900, "width": 48, "height": 48, "color": "token:navy"},
    ]
    api.put(f"/api/presentations/{pid}/document", json={"document": doc, "revision": pres["revision"]}).raise_for_status()
    pg.reload()
    pg.wait_for_selector(".editor-surface canvas")
    pg.click(".side-tabs >> text=Asistente")
    pg.wait_for_selector(".score-ring span:not(:text('–'))")
    pg.wait_for_selector(".finding")
    score_before = int(pg.locator(".score-ring span").inner_text())
    errors = pg.locator(".finding:has-text('debe ir en amarillo')").count()
    check("revisor detecta el ícono navy", errors == 1, f"puntaje {score_before}")
    check("revisor detecta texto de ejemplo", pg.locator(".finding:has-text('Texto de ejemplo')").count() > 0)
    pg.screenshot(path=f"{out}/a-review.png")
    pg.click(".score-card >> text=/Corregir \\d+/")
    pg.wait_for_selector("text=/^Guardado$/")
    pg.wait_for_timeout(1500)
    d2 = api.get(f"/api/presentations/{pid}").json()["document"]
    el = {e["id"]: e for e in d2["slides"][1]["elements"]}
    fixed = "".join(r["text"] for par in el["e2e_txt"]["paragraphs"] for r in par["runs"])
    check("corrección de estilo aplicada", fixed == "Nave Clase A de 62,000 m² en HubsPark.", repr(fixed))
    check("ícono corregido a amarillo", el["e2e_ico"]["color"] == "token:yellow")
    pg.wait_for_timeout(1200)
    score_after = int(pg.locator(".score-ring span").inner_text())
    check("el puntaje sube tras corregir", score_after > score_before, f"{score_before} → {score_after}")

    # 3. Datos a lámina
    n_before = len(d2["slides"])
    pg.click(".as-modes >> text=Datos")
    pg.fill(".assistant textarea", "Mercado\tDisponible (m²)\tEn construcción (m²)\nTijuana\t120,500\t80,000\nCd. Juárez\t95,000\t40,000\nMonterrey\t60,250\t110,000")
    pg.click("text=Analizar datos")
    pg.wait_for_selector(".insight-list li")
    insight = pg.locator(".insight-list").inner_text()
    check("hallazgos calculados de la tabla", "Tijuana concentra 44 %" in insight, insight.split("\n")[0])
    pg.screenshot(path=f"{out}/a-data.png")
    pg.click("text=Insertar en lámina nueva")
    pg.wait_for_selector("text=/^Guardado$/")
    pg.wait_for_timeout(1500)
    d3 = api.get(f"/api/presentations/{pid}").json()["document"]
    check("lámina de datos insertada", len(d3["slides"]) == n_before + 1 and any(e["type"] == "chart" for s in d3["slides"] for e in s["elements"]))
    pg.screenshot(path=f"{out}/a-studio.png")
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:200])
    ctx.close()

api.delete(f"/api/presentations/{pid}")
print(f"{sum(res)}/{len(res)}")
