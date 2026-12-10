"""Colaboración sencilla (fases 1, 2, 3, 5 y 6) en Edge, con dos personas:
la dueña crea el reporte con el asistente; Regina lo encuentra en «Mis pendientes»
en dos clics, lo entrega en modo «Mi área»; la dueña aprueba en el tablero y
prepara el siguiente mes; el recorrido de ayuda se abre y llega a los pendientes."""
import sys

import httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
H = {"X-Requested-With": "studio"}
res = []


def check(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "FAIL ") + name, info)


def session(email, name):
    c = httpx.Client(base_url=B, headers=H, timeout=60)
    c.post("/api/auth/dev-login", json={"email": email, "name": name, "roles": ["editor"]}).raise_for_status()
    return c


owner = session("duena.simple@meor.com.mx", "Dueña Simple")
reg = session("regina.simple@meor.com.mx", "Regina Simple")
created = []


def browser(p, client):
    ctx = p.chromium.launch(channel="msedge", headless=True).new_context(viewport={"width": 1600, "height": 1000})
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(120000)
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in client.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


with sync_playwright() as p:
    # 1. Fase 3: la dueña crea el reporte con el asistente de 3 pasos.
    ctx, pg, errs = browser(p, owner)
    pg.goto(B + "/")
    pg.click(".quick-card:has-text('Reporte a inversionistas')")
    pg.wait_for_selector(".tpl-card")
    pg.fill(".dialog input.input >> nth=0", "Simple · Reporte mensual noviembre 2026")
    pg.fill(".dialog input[type=month]", "2026-11")
    pg.click(".dialog footer >> text=Siguiente: responsables")
    row = pg.locator(".wz-areas li:has-text('Regulatorio')")
    row.locator("text=Agregar").click()
    pg.fill(".wz-search input", "Regina Simple")
    pg.locator(".wz-picker > button:has-text('Regina Simple')").click()
    row.locator("input[type=date]").fill("2026-11-20")
    pg.click(".dialog footer >> text=Siguiente: revisar")
    pg.wait_for_selector(".wz-summary")
    check("resumen muestra a la responsable", "Regina Simple" in pg.locator(".wz-table").inner_text())
    pg.click(".dialog footer >> text=Crear reporte")
    pg.wait_for_url("**/tablero")
    pid = pg.url.split("/p/")[1].split("/")[0]
    created.append(pid)
    pg.wait_for_selector(".bd-area:has-text('Regulatorio') .bd-meta.late")
    check("tablero con fecha vencida visible", True)
    ctx.close()

    # 2. Fases 1 y 5: Regina encuentra su pendiente en dos clics y lo entrega.
    ctx, pg, errs2 = browser(p, reg)
    pg.goto(B + "/")
    pg.wait_for_selector(".sb-link[href='/pendientes'] .sb-count.late")
    check("contador rojo en la barra lateral", True, pg.locator(".sb-count").inner_text())
    pg.click(".nb-btn")
    pg.wait_for_selector(".nb-item.unread:has-text('Le asignaron Regulatorio')")
    check("aviso de asignación en la campana", True)
    pg.screenshot(path=f"{out}/s-avisos.png")
    pg.keyboard.press("Escape")
    pg.click(".sb-link[href='/pendientes']")                       # clic 1
    pg.wait_for_selector(".pd-row")
    first = pg.locator(".pd-row").first
    check("lo vencido aparece primero", "Vencida" in first.inner_text())
    first.click()                                                   # clic 2
    pg.wait_for_selector(".area-bar")
    check("dos clics hasta la lámina", "Regulatorio" in pg.locator(".area-bar").inner_text())
    check("modo «Mi área»: solo 3 pestañas", pg.locator(".side-tabs button").count() == 3)
    check("modo «Mi área»: sin Forma ni Logotipo", pg.locator(".insert-bar >> text=Forma").count() == 0 and pg.locator(".insert-bar >> text=Logotipo").count() == 0)
    check("filtro «Solo mis áreas» activo", pg.locator(".rail-areas select").input_value() == "mias")
    pg.screenshot(path=f"{out}/s-mi-area.png")
    try:
        with pg.expect_response(lambda r: r.request.method == "PUT" and "/document" in r.url and r.status == 200):
            pg.click(".area-bar >> text=Marcar como lista")
        pg.wait_for_selector(".area-bar .ab-status:has-text('Lista para revisión')", timeout=20000)
    except Exception:
        pg.screenshot(path=f"{out}/s-falla-lista.png")
        print("DIAG barra:", pg.locator(".area-bar").inner_text().replace(chr(10), " | "), "· url:", pg.url, "· badges:", pg.locator(".studio-top .badge").all_inner_texts())
        raise
    nxt = pg.locator(".area-bar button:has-text('Siguiente')")
    check("botón a la siguiente lámina pendiente", nxt.count() == 1)
    nxt.click()
    pg.wait_for_selector(".area-bar .ab-status:has-text('Pendiente')")
    ctx.close()

    # 3. Fase 2 y 3: la dueña aprueba desde el tablero y prepara el siguiente mes.
    ctx, pg, errs3 = browser(p, owner)
    pg.goto(B + "/")
    pg.click(".nb-btn")
    pg.wait_for_selector(".nb-item:has-text('Regulatorio entregó la lámina')")
    pg.click(".nb-item:has-text('Regulatorio entregó la lámina')")
    pg.wait_for_selector(".area-bar:has-text('Lista para revisión')")
    check("aviso de entrega lleva a la lámina", True)
    pg.goto(B + "/pendientes")
    pg.wait_for_selector(".pd-row .pd-kind.k-revisar")
    check("la dueña ve «Revisar» en sus pendientes", True)
    pg.goto(f"{B}/p/{pid}/tablero")
    pg.wait_for_selector(".bd-card button:has-text('Aprobar')")
    pg.click(".bd-card button:has-text('Aprobar')")
    pg.wait_for_selector(".bd-card .slide-chip:has-text('Aprobada')")
    check("aprobada desde el tablero", True)
    pg.click("text=Siguiente mes")
    pg.wait_for_selector(".nm-list")
    check("vista previa del nuevo mes", "diciembre 2026" in pg.locator(".nm-new").inner_text(), pg.locator(".nm-new").inner_text())
    pg.click(".nm-dialog footer .btn-accent")
    pg.wait_for_url(lambda u: "/tablero" in u and pid not in u)
    created.append(pg.url.split("/p/")[1].split("/")[0])
    pg.wait_for_selector(".bd-head h1:has-text('diciembre 2026')")
    check("nuevo mes abre su tablero", pg.locator(".bd-head h1").inner_text().endswith("diciembre 2026"))

    # 4. Fase 6: recorrido de ayuda.
    pg.click(".sb-tour")
    pg.wait_for_selector(".tour")
    for _ in range(3):
        pg.click(".tour footer >> text=Siguiente")
    pg.click(".tour footer >> text=Ver mis pendientes")
    pg.wait_for_url("**/pendientes")
    check("recorrido termina en Mis pendientes", True)
    check("sin errores de JavaScript", not (errs + errs2 + errs3), "; ".join(errs + errs2 + errs3)[:200])
    ctx.close()

for i in created:
    owner.delete(f"/api/presentations/{i}")
print(f"{sum(res)}/{len(res)}")
