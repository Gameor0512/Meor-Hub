import sys, json, httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
res = []


def check(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "FAIL ") + name, info)


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=30)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()
pid = api.post("/api/presentations", json={"title": "Prueba tablas y gráficas", "family": "comercial", "language": "es"}).json()["id"]


def slide(i=1):
    return api.get(f"/api/presentations/{pid}").json()["document"]["slides"][i]


def find(i, typ):
    return next(e for e in slide(i)["elements"] if e["type"] == typ)


def cell_text(t, r, c):
    return "".join(x["text"] for p in t["rows"][r]["cells"][c]["paragraphs"] for x in p["runs"])


with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 1000})
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{B}/p/{pid}")
    pg.wait_for_selector(".editor-surface canvas")

    def saved():
        pg.wait_for_timeout(200)
        pg.wait_for_selector("text=/^Guardado$/", timeout=10000)

    # Lámina en blanco
    pg.click(".rail-head .icon-btn")
    pg.click("text=Lámina en blanco")
    saved()
    for _ in range(40):  # confirmar en el servidor (el indicador puede adelantarse)
        if len(api.get(f"/api/presentations/{pid}").json()["document"]["slides"]) == 2:
            break
        pg.wait_for_timeout(250)
    surf = pg.locator(".editor-surface").bounding_box()
    sc = surf["width"] / 1920
    scr = lambda x, y: (surf["x"] + x * sc, surf["y"] + y * sc)

    # 1. Insertar tabla 4 × 3
    pg.click(".insert-bar >> text=Tabla")
    pg.click(".size-grid button[aria-label='4 filas por 3 columnas']")
    saved()
    t = find(1, "table")
    check("insertar tabla 4 × 3", len(t["rows"]) == 4 and len(t["columns"]) == 3 and cell_text(t, 0, 0) == "Columna 1")

    def cell_center(t, r, c):
        kx = t["width"] / sum(t["columns"])
        ky = t["height"] / sum(x["height"] for x in t["rows"])
        x = t["x"] + sum(t["columns"][:c]) * kx + t["columns"][c] * kx / 2
        y = t["y"] + sum(x_["height"] for x_ in t["rows"][:r]) * ky + t["rows"][r]["height"] * ky / 2
        return scr(x, y)

    # 2. Escribir en celdas con Tab
    pg.mouse.dblclick(*cell_center(t, 1, 0))
    pg.wait_for_selector("td [data-editing-text]")
    pg.keyboard.type("Superficie")
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(150)
    pg.keyboard.type("11,137 m²")
    pg.keyboard.press("Escape")
    saved()
    t = find(1, "table")
    check("escribir en celdas y Tab", cell_text(t, 1, 0) == "Superficie" and cell_text(t, 1, 1) == "11,137 m²", f"{cell_text(t,1,0)!r} | {cell_text(t,1,1)!r}")

    # 3. Tab en la última celda agrega fila
    pg.mouse.dblclick(*cell_center(t, 3, 2))
    pg.wait_for_selector("td [data-editing-text]")
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(200)
    pg.keyboard.press("Escape")
    saved()
    t = find(1, "table")
    check("Tab al final agrega una fila", len(t["rows"]) == 5, str(len(t["rows"])))

    # 4. Pegar rango tipo Excel en una celda
    pg.mouse.dblclick(*cell_center(t, 2, 0))
    pg.wait_for_selector("td [data-editing-text]")
    pg.evaluate("""() => {
        const el = document.querySelector('td [data-editing-text]');
        const dt = new DataTransfer();
        dt.setData('text/plain', 'Altura libre\\t9.55 m\\t10 m\\nAndenes\\t7\\t12\\nEnergía\\t2,133 kVA\\t3,000 kVA\\tExtra');
        el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
    }""")
    saved()
    t = find(1, "table")
    check("pegar rango de Excel (crece a 4 columnas)", cell_text(t, 2, 0) == "Altura libre" and cell_text(t, 4, 1) == "2,133 kVA" and len(t["columns"]) == 4,
          f"{len(t['rows'])}×{len(t['columns'])}")

    # 5. Inspector: estilo navy y agregar columna
    pg.click(".insp-section .segmented button:text-is('Navy')")
    saved()
    pg.click(".insp-section button:text-is('+ Der.')")
    saved()
    t = find(1, "table")
    check("estilo navy y columna agregada", t["preset"] == "meor-dark" and len(t["columns"]) == 5, f"{t['preset']} · {len(t['columns'])} col")

    # 6. Redimensionar escala columnas
    bx, by = scr(t["x"] + t["width"], t["y"] + t["height"])
    pg.mouse.move(bx, by)
    pg.mouse.down()
    pg.mouse.move(bx - 200 * sc, by, steps=8)
    pg.mouse.up()
    saved()
    t2 = find(1, "table")
    check("redimensionar escala columnas", abs(sum(t2["columns"]) - t2["width"]) < 1 and t2["width"] < t["width"] - 100, f"{t['width']:.0f} → {t2['width']:.0f}")
    pg.screenshot(path=f"{out}/p4-table.png")

    # 7. Gráfica: insertar, pegar datos, fuente
    pg.mouse.click(surf["x"] - 14, surf["y"] + 40)
    pg.click(".insert-bar >> text=Gráfica")
    pg.click(".menu-pop >> text=Columnas apiladas")
    saved()
    ch = find(1, "chart")
    check("insertar gráfica sin fuente → aviso", pg.locator("text=Sin fuente").count() == 1)
    pg.click("text=Editar datos…")
    pg.wait_for_selector(".sheet")
    pg.evaluate("""() => {
        const el = document.querySelector('.sheet td.cat input');
        const dt = new DataTransfer();
        dt.setData('text/plain', 'Mercado\\tDisponible\\tEn construcción\\nTijuana\\t120,500\\t80,000\\nCd. Juárez\\t95,000\\t40,000\\nMonterrey\\t60,250\\t110,000');
        el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
    }""")
    pg.wait_for_timeout(200)
    pg.fill(".chart-form input.input", "CBRE, reporte industrial 3T 2026")
    pg.select_option(".chart-form select >> nth=1", label="1,234 m²")
    pg.screenshot(path=f"{out}/p4-chart-dialog.png")
    pg.click(".dialog button:text-is('Aplicar')")
    saved()
    ch = find(1, "chart")
    ok = ch["categories"] == ["Tijuana", "Cd. Juárez", "Monterrey"] and [s["name"] for s in ch["series"]] == ["Disponible", "En construcción"] \
        and ch["series"][0]["values"] == [120500, 95000, 60250] and ch["source"].startswith("CBRE")
    check("datos pegados, series y fuente", ok, json.dumps({"cat": ch["categories"], "v": ch["series"][0]["values"]}, ensure_ascii=False))
    check("aviso de fuente desaparece", pg.locator("text=Sin fuente").count() == 0)

    # 8. Valor inválido bloquea Aplicar
    pg.click("text=Editar datos…")
    pg.wait_for_selector(".sheet")
    pg.fill(".sheet tbody tr >> nth=0 >> td >> nth=1 >> input", "doce")
    blocked = pg.locator(".dialog button:text-is('Aplicar')").is_disabled()
    check("valor no numérico bloquea Aplicar", blocked)
    pg.click(".dialog button:text-is('Cancelar')")

    # 9. Cambiar tipo a barras
    pg.select_option(".insp-section select >> nth=0", label="Barras horizontales")
    saved()
    check("cambiar tipo de gráfica", find(1, "chart")["chartType"] == "bar")
    pg.screenshot(path=f"{out}/p4-chart.png")
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:300])
    br.close()

api.delete(f"/api/presentations/{pid}")
print(f"{sum(res)}/{len(res)}")
