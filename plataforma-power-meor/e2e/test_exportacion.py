"""Parte 5 · exportación PPTX y PDF desde la interfaz, con el worker real (Celery + LibreOffice)."""
import io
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


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=30)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()
pid = api.post("/api/presentations", json={"title": "Propuesta Daikin", "family": "comercial", "language": "es", "templateId": "propuesta-cliente"}).json()["id"]

with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 1000}, accept_downloads=True)
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{B}/p/{pid}")
    pg.wait_for_selector(".editor-surface canvas", timeout=90000)

    # 1. PPTX
    pg.click(".studio-top button:has-text('Exportar')")
    pg.wait_for_selector("#ex-title")
    check("espacios de foto pendientes detectados", pg.locator("text=/Incluir los \\d+ espacios/").count() == 1)
    t0 = time.time()
    with pg.expect_download(timeout=120000) as dl:
        pg.click(".dialog footer button:has-text('Exportar PPTX')")
    d = dl.value
    path = f"{out}/export-ui.pptx"
    d.save_as(path)
    t_pptx = time.time() - t0
    check("descarga PPTX", d.suggested_filename.endswith(".pptx") and open(path, "rb").read(2) == b"PK", f"{d.suggested_filename} · {t_pptx:.1f}s")
    from pptx import Presentation
    check("PPTX con 8 láminas", len(Presentation(path).slides) == 8)

    # 2. PDF sin espacios de foto
    pg.click(".choice:has-text('PDF')")
    pg.uncheck(".dialog input[type=checkbox]")
    t0 = time.time()
    with pg.expect_download(timeout=180000) as dl:
        pg.click(".dialog footer button:has-text('Exportar PDF')")
    d = dl.value
    path = f"{out}/export-ui.pdf"
    d.save_as(path)
    t_pdf = time.time() - t0
    data = open(path, "rb").read()
    check("descarga PDF", data.startswith(b"%PDF"), f"{d.suggested_filename} · {len(data)//1024} KB · {t_pdf:.1f}s")
    import pymupdf
    doc = pymupdf.open(path)
    text = "".join(pg_.get_text() for pg_ in doc)
    check("PDF con 8 páginas y sin marcos de foto", doc.page_count == 8 and "FOTOGRAFÍA OFICIAL" not in text.upper().replace("Í", "Í"), f"{doc.page_count} págs.")
    check("folio resuelto en el PDF", "{{" not in text and "02" in text)
    pg.screenshot(path=f"{out}/p5-dialog.png")
    check("historial de exportaciones", pg.locator(".export-history li").count() >= 2)
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:200])
    ctx.close()

vers = api.get(f"/api/presentations/{pid}/versions").json()
check("exportar sin cambios no duplica versiones", len(vers) == 1, str([v["label"] for v in vers]))
api.delete(f"/api/presentations/{pid}")
print(f"{sum(res)}/{len(res)}")
