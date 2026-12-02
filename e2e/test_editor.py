import sys, json, httpx
from playwright.sync_api import sync_playwright

out = sys.argv[1]
B = "http://127.0.0.1:5173"
results = []


def check(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("OK   " if cond else "FAIL ") + name, info)


api = httpx.Client(base_url=B, headers={"X-Requested-With": "studio"}, timeout=30)
api.post("/api/auth/dev-login", json={"email": "editor.prueba@meor.com.mx", "name": "Editor de prueba", "roles": ["editor"]}).raise_for_status()
pres = api.post("/api/presentations", json={"title": "Prueba del editor", "family": "comercial", "language": "es"}).json()
pid = pres["id"]


def elements():
    return api.get(f"/api/presentations/{pid}").json()["document"]["slides"][0]["elements"]


def by_id(i):
    return next(e for e in elements() if e["id"] == i)


def wait_saved(pg):
    pg.wait_for_timeout(150)
    pg.wait_for_selector("text=/Guardado · rev/", timeout=10000)


with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1600, "height": 950})
    ctx.add_cookies([{"name": c.name, "value": c.value, "domain": "127.0.0.1", "path": "/"} for c in api.cookies.jar])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and "401" not in m.text and errs.append(m.text))
    pg.goto(f"{B}/p/{pid}")
    pg.wait_for_selector(".editor-surface canvas")
    pg.wait_for_timeout(800)
    surf = pg.locator(".editor-surface").bounding_box()
    sc = surf["width"] / 1920

    def scr(x, y):
        return surf["x"] + x * sc, surf["y"] + y * sc

    def empty_click():
        pg.mouse.click(surf["x"] - 14, surf["y"] + 40)

    # 1. Insertar título
    pg.click(".insert-bar >> text=Texto")
    pg.click(".menu-pop >> text=Título")
    wait_saved(pg)
    t = [e for e in elements() if e["type"] == "text" and e["name"] == "Título"]
    check("insertar título", len(t) == 1)
    tid, x0, y0 = t[0]["id"], t[0]["x"], t[0]["y"]
    check("título sobre foto sale en blanco", t[0]["style"]["color"] == "token:white", t[0]["style"]["color"])

    # 2. Arrastrar 200 px (Alt desactiva el imán)
    cx, cy = scr(x0 + 100, y0 + 40)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.keyboard.down("Alt")
    for i in range(1, 11):
        pg.mouse.move(cx + 20 * sc * i, cy, steps=2)
    pg.mouse.up()
    pg.keyboard.up("Alt")
    wait_saved(pg)
    t2 = by_id(tid)
    check("arrastrar mueve ~200 px", abs((t2["x"] - x0) - 200) < 6, f"dx={t2['x'] - x0:.1f}")

    # 3. Imán al margen izquierdo (96)
    cx, cy = scr(t2["x"] + 100, t2["y"] + 40)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    dx = 99 - t2["x"]
    for i in range(1, 11):
        pg.mouse.move(cx + dx * sc * i / 10, cy, steps=2)
    pg.mouse.up()
    wait_saved(pg)
    t3 = by_id(tid)
    check("imán al margen de 96 px", t3["x"] == 96, f"x={t3['x']}")

    # 4. Editar texto con doble clic
    cx, cy = scr(t3["x"] + 60, t3["y"] + 40)
    pg.mouse.dblclick(cx, cy)
    pg.wait_for_selector("[data-editing-text]")
    pg.keyboard.type("Cuatro mercados. Una misma especificación.")
    empty_click()
    wait_saved(pg)
    t4 = by_id(tid)
    txt = "".join(r["text"] for p_ in t4["paragraphs"] for r in p_["runs"])
    check("editar texto en el lienzo", txt == "Cuatro mercados. Una misma especificación.", repr(txt))

    # 5. Negrita parcial
    pg.mouse.dblclick(cx, cy)
    pg.wait_for_selector("[data-editing-text]")
    pg.keyboard.press("End")
    for _ in range(14):
        pg.keyboard.press("Shift+ArrowLeft")
    pg.keyboard.press("Control+b")
    pg.keyboard.press("Escape")
    wait_saved(pg)
    runs = [r for p_ in by_id(tid)["paragraphs"] for r in p_["runs"]]
    # El título ya es negrita por estilo: Ctrl+B quita la negrita solo a ese tramo.
    check("formato parcial en el modelo", len(runs) == 2 and runs[1]["bold"] is False and runs[0]["bold"] is None, json.dumps([(r["text"], r["bold"]) for r in runs], ensure_ascii=False))

    # 6. Deshacer y rehacer
    empty_click()
    pg.keyboard.press("Control+z")
    wait_saved(pg)
    check("deshacer quita el formato", len(by_id(tid)["paragraphs"][0]["runs"]) == 1)
    pg.keyboard.press("Control+y")
    wait_saved(pg)
    check("rehacer lo devuelve", len(by_id(tid)["paragraphs"][0]["runs"]) == 2)

    # 7. Rectángulo y redimensionar desde la esquina
    pg.click(".insert-bar >> text=Forma")
    pg.click(".menu-pop >> text=Rectángulo")
    wait_saved(pg)
    r = [e for e in elements() if e["type"] == "shape" and e["name"] == "Rectángulo"][0]
    bx, by = scr(r["x"] + r["width"], r["y"] + r["height"])
    pg.mouse.move(bx, by)
    pg.mouse.down()
    pg.mouse.move(bx + 100 * sc, by + 50 * sc, steps=8)
    pg.mouse.up()
    wait_saved(pg)
    r2 = by_id(r["id"])
    check("redimensionar con el transformador", r2["width"] > r["width"] + 50, f"{r['width']:.0f} -> {r2['width']:.0f} x {r2['height']:.0f}")

    # 8. Selección por área + alinear
    empty_click()
    pg.mouse.move(surf["x"] - 14, surf["y"] - 10)
    pg.mouse.down()
    pg.mouse.move(surf["x"] + surf["width"] + 14, surf["y"] + surf["height"] + 10, steps=8)
    pg.mouse.up()
    pg.wait_for_timeout(200)
    title = pg.locator(".panel-title").first.inner_text()
    check("selección por área", "elementos" in title, title)
    pg.click("[title='Alinear a la izquierda']")
    wait_saved(pg)
    d8 = elements()
    free = [e for e in d8 if not e["locked"]]
    locked = [e for e in d8 if e["locked"]]
    check("alinear a la izquierda (solo libres)", len({round(e["x"], 1) for e in free}) == 1, str({round(e["x"], 1) for e in free}))
    check("bloqueados intactos", all(e["x"] == 96 for e in locked), str([(e["name"], e["x"]) for e in locked]))

    # 9. Supr respeta bloqueados; deshacer
    pg.keyboard.press("Delete")
    wait_saved(pg)
    d9 = elements()
    check("Supr borra solo los libres", len(d9) == len(locked) and all(e["locked"] for e in d9), f"{len(d9)} restantes")
    pg.keyboard.press("Control+z")
    wait_saved(pg)
    check("deshacer recupera lo borrado", len(elements()) == len(d8))

    # 10. Logotipo bloqueado no se arrastra
    logo = next(e for e in locked if e["type"] == "logo")
    empty_click()
    lx, ly = scr(logo["x"] + 200, logo["y"] + 70)
    pg.mouse.move(lx, ly)
    pg.mouse.down()
    pg.mouse.move(lx + 150 * sc, ly + 80 * sc, steps=8)
    pg.mouse.up()
    pg.wait_for_timeout(1200)
    logo2 = by_id(logo["id"])
    check("logotipo bloqueado no se mueve", (logo2["x"], logo2["y"]) == (logo["x"], logo["y"]))

    # 11. Ícono desde la biblioteca
    pg.click(".side-tabs >> text=Íconos")
    pg.click(".icon-pick button >> nth=17")
    wait_saved(pg)
    ic = [e for e in elements() if e["type"] == "icon"]
    check("ícono en amarillo sobre fotografía", bool(ic) and ic[-1]["color"] == "token:yellow", ic[-1]["color"] if ic else "-")

    pg.click(".side-tabs >> text=Capas")
    pg.wait_for_timeout(300)
    pg.screenshot(path=f"{out}/e2-layers.png")
    pg.click(".side-tabs >> text=Propiedades")
    pg.mouse.click(*scr(t3["x"] + 60, t3["y"] + 40))
    pg.wait_for_timeout(300)
    pg.screenshot(path=f"{out}/e2-text-selected.png")
    check("sin errores de JavaScript", not errs, "; ".join(errs)[:300])
    br.close()

print(f"\n{sum(ok for _, ok, _ in results)}/{len(results)} verificaciones correctas")
print("presentacion", pid)
