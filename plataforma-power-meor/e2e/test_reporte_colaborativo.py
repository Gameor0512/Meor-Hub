"""Reporte mensual colaborativo en Edge: asignar áreas, colaborar por área, comentar,
devolver, aprobar, «Nuevo mes» y pendientes en Inicio."""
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


def session(email, name, roles):
    c = httpx.Client(base_url=B, headers=H, timeout=60)
    c.post("/api/auth/dev-login", json={"email": email, "name": name, "roles": roles}).raise_for_status()
    return c


owner = session("duena.reporte@meor.com.mx", "Dueña del Reporte", ["editor"])
reg = session("regulatorio.e2e@meor.com.mx", "Regina Regulatorio", ["editor"])
reg_id = reg.get("/api/auth/me").json()["id"]
pres = owner.post("/api/presentations", json={"title": "AXA · Reporte mensual noviembre 2026", "family": "reporte", "language": "es", "templateId": "reporte-mensual"}).json()
pid = pres["id"]
owner.put(f"/api/presentations/{pid}/collab/period", json={"period": "2026-11"}).raise_for_status()
created = [pid]


def browser_ctx(p, client):
    ctx = p.chromium.launch(channel="msedge", headless=True).new_context(viewport={"width": 1600, "height": 1000})
    ctx.set_default_timeout(90000)
    ctx.set_default_navigation_timeout(120000)
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in client.cookies.jar])
    return ctx


def open_report(pg):
    pg.goto(f"{B}/p/{pid}")
    pg.wait_for_selector(".editor-surface canvas")
    pg.click(".side-tabs >> text=Reporte")
    pg.wait_for_selector(".rp-areas .rp-area")


with sync_playwright() as p:
    errs = []
    # 1. La dueña asigna Regulatorio con fecha límite vencida.
    ctx = browser_ctx(p, owner)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    open_report(pg)
    check("panel con periodo", "noviembre 2026" in pg.locator(".rp-head strong").inner_text())
    area = pg.locator(".rp-area:has-text('Regulatorio')")
    area.locator("button[title='Asignar responsables']").click()
    area.locator("input[placeholder='Buscar persona…']").fill("Regina")
    area.locator(".rp-user:has-text('Regina Regulatorio') input").click()
    pg.wait_for_selector(".rp-area:has-text('Regulatorio') .rp-people .rp-ava")
    area.locator("input[type=date]").fill("2026-11-20")
    pg.wait_for_selector(".rp-area:has-text('Regulatorio') .badge-danger")
    check("responsable asignado y fecha vencida visible", area.locator(".badge-danger").count() == 1)
    pg.screenshot(path=f"{out}/r-owner.png")
    ctx.close()

    # 2. Regulatorio trabaja solo en su área.
    ctx = browser_ctx(p, reg)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/")
    pg.wait_for_selector(".todo-card")
    check("pendientes en Inicio", "Regulatorio" in pg.locator(".todo-card").first.inner_text())
    pg.screenshot(path=f"{out}/r-home.png")
    open_report(pg)
    pg.click(".rp-area:has-text('Regulatorio') .rp-area-name")
    pg.locator(".rail-item").first.click()
    pg.wait_for_selector(".rp-slide-area:has-text('Regulatorio')")
    check("su lámina es editable", pg.locator(".rp-steps").count() == 1)
    pg.click(".rp-steps >> text=Lista")
    pg.wait_for_selector("text=/^Guardado$/")
    pg.fill(".rp-compose textarea", "Permisos de CFE actualizados al cierre.")
    pg.click(".rp-compose >> text=Comentar")
    pg.wait_for_selector(".rp-comment:has-text('Permisos de CFE')")
    pg.click(".rp-area:has-text('Regulatorio') .rp-area-name")  # quita el filtro
    pg.locator(".rail-item").first.click()
    pg.wait_for_selector(".rp-slide-area")
    check("lámina de otra área en solo lectura", pg.locator(".rp-steps").count() == 0 and pg.locator("text=Solo el área responsable").count() == 1)
    ctx.close()

    # 3. La dueña devuelve y luego aprueba.
    ctx = browser_ctx(p, owner)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    open_report(pg)
    check("insignia de comentario en la miniatura", pg.locator(".slide-comments").count() >= 1)
    pg.click(".rp-area:has-text('Regulatorio') .rp-area-name")
    pg.locator(".rail-item").first.click()
    pg.wait_for_selector(".rp-status:has-text('Lista para revisión')")
    pg.click(".rp-card >> text=Devolver")
    pg.fill(".rp-return textarea", "Agregue la fecha del oficio.")
    pg.click("text=Devolver al área")
    pg.wait_for_selector(".rp-status:has-text('En proceso')")
    check("devolución registrada", pg.locator(".rp-comment.k-devolucion").count() == 1)
    pg.click(".rp-card >> text=Aprobar")
    pg.wait_for_selector(".rp-status:has-text('Aprobada')")
    pg.wait_for_selector(".rp-comment.k-aprobacion")
    check("lámina aprobada", pg.locator(".rp-comment.k-aprobacion").count() == 1)
    check("la devolución queda atendida", pg.locator(".rp-comment.k-devolucion.done").count() == 1)
    pg.wait_for_timeout(800)
    pg.screenshot(path=f"{out}/r-review.png")

    # 4. Nuevo mes.
    pg.click(".rp-period >> text=Preparar el siguiente mes")
    pg.fill(".nm-dialog input[type=month]", "2026-12")
    pg.wait_for_selector(".nm-list")
    pg.click(".nm-dialog footer .btn-accent")
    pg.wait_for_url(lambda u: pid not in u and "/tablero" in u)
    new_id = pg.url.split("/p/")[1].split("/")[0]
    created.append(new_id)
    n = owner.get(f"/api/presentations/{new_id}").json()
    check("nuevo mes con título y avance en cero", n["title"] == "AXA · Reporte mensual diciembre 2026" and n["progress"]["listas"] == 0, n["title"])
    c = owner.get(f"/api/presentations/{new_id}/collab").json()
    r_area = next(a for a in c["areas"] if a["id"] == "regulatorio")
    check("responsables y fecha conservados", r_area["due"] == "2026-12-20" and r_area["assignees"][0]["id"] == reg_id)
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:200])
    ctx.close()

for i in created:
    owner.delete(f"/api/presentations/{i}")
print(f"{sum(res)}/{len(res)}")
