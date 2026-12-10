import sys, httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
res = []


def check(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "FAIL ") + name, info)


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=30)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 1000})
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    # 1. Nueva presentación desde plantilla (en inglés)
    pg.goto(B + "/presentaciones")
    pg.click(".banner >> text=Nueva presentación")
    pg.fill(".dialog input.input >> nth=0", "Propuesta Daikin")
    pg.click(".dialog button:text-is('English')")
    pg.wait_for_selector(".tpl-card:has-text('Client proposal')", timeout=90000)
    pg.click(".tpl-card:has-text('Client proposal')")
    pg.wait_for_timeout(300)
    pg.screenshot(path=f"{out}/t-new-dialog.png")
    pg.click(".dialog button:text-is('Crear y abrir')")
    pg.wait_for_url("**/p/**")
    pg.wait_for_selector(".editor-surface canvas")
    pid = pg.url.rsplit("/", 1)[-1]
    doc = api.get(f"/api/presentations/{pid}").json()["document"]
    check("plantilla Propuesta a cliente (8 láminas)", len(doc["slides"]) == 8, str(len(doc["slides"])))
    check("idioma inglés", doc["meta"]["language"] == "en" and doc["slides"][1]["name"] == "Agenda")

    # 2. Folio automático en la lámina 2
    pg.click(".rail-item >> nth=1")
    pg.wait_for_timeout(500)
    spans = pg.eval_on_selector_all(".editor-surface svg foreignObject span", "els => els.map(e => e.textContent)")
    check("folio automático muestra 02", "02" in spans)

    # 3. Insertar layout desde la biblioteca
    pg.click(".rail-head .icon-btn")
    pg.wait_for_selector(".layout-card")
    pg.click(".chip:has-text('Figures and data')")
    pg.click(".layout-card:has-text('Hero figure and six indicators')")
    pg.wait_for_timeout(300)
    pg.wait_for_selector("text=/^Guardado$/", timeout=10000)
    for _ in range(30):  # espera a que el autoguardado llegue al servidor
        doc2 = api.get(f"/api/presentations/{pid}").json()["document"]
        if len(doc2["slides"]) == 9:
            break
        pg.wait_for_timeout(500)
    check("layout insertado después de la actual", len(doc2["slides"]) == 9 and doc2["slides"][2]["layoutId"] == "comercial/cifras",
          doc2["slides"][2]["layoutId"])
    pg.screenshot(path=f"{out}/t-studio.png")

    # 4. Excepción de amarillo en Propuesta de valor? (no está en esta plantilla) → revisar lint normal
    lint = pg.locator(".lint").inner_text()
    check("regla de amarillo visible", "Amarillo" in lint, lint)

    # 5. Lámina con amarillo aprobado
    pg.click(".rail-head .icon-btn")
    pg.wait_for_selector(".layout-card")
    pg.click(".layout-card:has-text('Value proposition')")
    pg.wait_for_selector("text=/^Guardado$/", timeout=10000)
    try:
        pg.wait_for_selector(".lint:has-text('aprobado')", timeout=15000)
    except Exception:
        pass
    lint = pg.locator(".lint").inner_text()
    check("excepción aprobada reconocida", "aprobado" in lint, lint)
    pg.screenshot(path=f"{out}/t-valor.png")

    # 6. Página de plantillas → ficha
    pg.goto(B + "/biblioteca/plantillas")
    pg.click(".toolbar button:text-is('FICHA CARTA')")
    pg.wait_for_selector(".p-card:has-text('Ficha técnica de nave')", timeout=90000)
    pg.click(".p-card:has-text('Ficha técnica de nave') >> text=Ver láminas")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{out}/t-ficha-preview.png")
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:200])
    br.close()

    api.delete(f"/api/presentations/{pid}")
print(f"{sum(res)}/{len(res)}")
