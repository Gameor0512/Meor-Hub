"""One Pager en Edge: crear desde Inicio, versiones en Plantillas, editor carta y exportación PDF."""
import sys
import time

import httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
res = []


def check(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "FAIL ") + name, info)


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=120)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()
created = []

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 1000})
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(120000)
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    # 1. Plantillas: las cinco versiones del One Pager.
    pg.goto(B + "/biblioteca/plantillas")
    pg.click(".toolbar button:text-is('ONE PAGER')")
    pg.wait_for_selector(".p-card:has-text('Teaser de fondo')")
    names = pg.locator(".p-card h3").all_inner_texts()
    check("cinco versiones en Plantillas", len(names) == 5, " | ".join(names))
    pg.screenshot(path=f"{out}/o-plantillas.png")

    # 2. Crear desde la tarjeta de Inicio.
    pg.goto(B + "/")
    pg.click(".quick-card:has-text('One Pager')")
    pg.wait_for_selector(".family-opt.on:has-text('One Pager')")
    pg.fill(".dialog input.input >> nth=0", "Teaser Afores diciembre 2026")
    pg.wait_for_selector(".tpl-card:has-text('Teaser de fondo')")
    pg.click(".tpl-card:has-text('Teaser de fondo')")
    pg.screenshot(path=f"{out}/o-dialog.png")
    pg.click(".dialog footer >> text=Crear y abrir")
    pg.wait_for_url("**/p/**")
    pg.wait_for_selector(".editor-surface canvas")
    pid = pg.url.rsplit("/", 1)[-1]
    created.append(pid)
    pres = api.get(f"/api/presentations/{pid}").json()
    check("documento carta con 2 páginas", pres["format_id"] == "letter-portrait" and pres["slide_count"] == 2 and pres["family"] == "onepager")
    check("tipografía del Design System", pres["document"]["fontSetId"] == "halyard")
    check("unidad «páginas» en el editor", pg.locator("text=/2 PÁGINAS/i").count() >= 1)
    pg.screenshot(path=f"{out}/o-studio.png")

    # 3. Agregar una página desde el selector de layouts del One Pager.
    pg.click(".rail-head .add-slide")
    try:
        pg.wait_for_selector(".layout-card:has-text('Oportunidad de proyecto')", timeout=30000)
        check("selector muestra páginas de One Pager", True)
        pg.keyboard.press("Escape")
    except Exception:
        check("selector muestra páginas de One Pager", False)

    # 4. Exportación PDF (worker con LibreOffice).
    api.post(f"/api/presentations/{pid}/versions", json={"label": "Prueba e2e"}).raise_for_status()
    job = api.post(f"/api/presentations/{pid}/exports", json={"format": "pdf"}).json()
    for _ in range(90):
        st = api.get(f"/api/jobs/{job['id']}").json()
        if st["status"] in ("terminado", "error"):
            break
        time.sleep(2)
    check("PDF exportado", st["status"] == "terminado", st.get("error") or "")
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:200])
    ctx.close()

for i in created:
    api.delete(f"/api/presentations/{i}")
print(f"{sum(res)}/{len(res)}")
