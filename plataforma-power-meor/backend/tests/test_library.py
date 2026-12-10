import pytest

from app.library.base import LAYOUTS
from app.library.registry import FAMILY_FONTS, FAMILY_FORMAT, TEMPLATES, build_document, build_slide
from app.schemas.document import PAGE_FORMATS, PresentationDocument
from app.services.brand import brand_problems

from .conftest import H, login

YELLOW = {"token:yellow", "token:yellow-600"}
BLEED = 60  # px que un elemento puede salir de la página (sangrado)


def yellow_coverage(slide: dict, w: float, h: float) -> float:
    area = 0.0
    for e in slide["elements"]:
        fill = e.get("fill")
        if e["type"] in ("shape", "text") and fill and fill["color"] in YELLOW:
            area += e["width"] * e["height"] * fill["opacity"]
    return area / (w * h)


@pytest.mark.parametrize("tid", list(TEMPLATES))
@pytest.mark.parametrize("lang", ["es", "en"])
def test_templates_valid_and_on_brand(tid, lang):
    doc = build_document(tid, "Prueba", lang)
    assert brand_problems(doc) == []
    assert len(doc.slides) == len(TEMPLATES[tid].layouts)


@pytest.mark.parametrize("lid", list(LAYOUTS))
def test_layout_rules(lid):
    lay = LAYOUTS[lid]
    fmt = PAGE_FORMATS[FAMILY_FORMAT[lay.family]]
    for lang in ("es", "en"):
        slide = build_slide(lid, lang)
        doc = PresentationDocument.model_validate({"format": fmt.model_dump(), "meta": {"title": "x"}, "slides": [slide],
                                                   "fontSetId": FAMILY_FONTS[lay.family]})
        assert brand_problems(doc) == []
        for e in slide["elements"]:
            assert -BLEED <= e["x"] and e["x"] + e["width"] <= fmt.width + BLEED, f"{lid}: {e['name']} sale de la página en X"
            assert -BLEED <= e["y"] and e["y"] + e["height"] <= fmt.height + BLEED, f"{lid}: {e['name']} sale de la página en Y"
            if e["type"] == "image":
                assert e["placeholder"], f"{lid}: espacio de imagen sin indicación"
            if e["type"] == "logo":
                assert e["locked"], f"{lid}: logotipo sin bloquear"
            if e["name"] in ("Regla amarilla", "Folio", "Franja amarilla", "Franja superior"):
                assert e["locked"], f"{lid}: {e['name']} sin bloquear"
        cov = yellow_coverage(slide, fmt.width, fmt.height)
        assert cov <= 0.05 or lay.accent_exception, f"{lid}: amarillo {cov:.1%} sin excepción aprobada"
        assert sum("{{folio}}" in r["text"] for e in slide["elements"] if e["type"] == "text" for p in e["paragraphs"] for r in p["runs"]) <= 1
        if lang == "en":
            texts = " ".join(r["text"] for e in slide["elements"] if e["type"] == "text" for p in e["paragraphs"] for r in p["runs"])
            for word in (" de la ", " del ", "Título", "Fotografía oficial"):
                assert word not in texts, f"{lid}: texto en español dentro de la versión en inglés: {word!r}"


def test_fresh_ids_each_build():
    a = build_slide("comercial/cifras", "es")
    b = build_slide("comercial/cifras", "es")
    assert a["id"] != b["id"]
    assert not {e["id"] for e in a["elements"]} & {e["id"] for e in b["elements"]}


def test_create_from_template_api(client):
    login(client, "ana@meor.com.mx", ["editor"])
    r = client.post("/api/presentations", json={"title": "Daikin", "family": "comercial", "language": "en", "templateId": "propuesta-cliente"}, headers=H)
    assert r.status_code == 201, r.text
    assert r.json()["slide_count"] == len(TEMPLATES["propuesta-cliente"].layouts)
    r = client.post("/api/presentations", json={"title": "x", "family": "ficha", "templateId": "propuesta-cliente"}, headers=H)
    assert r.status_code == 422
    t = client.get("/api/library/templates?family=ficha&lang=en").json()
    assert {x["id"] for x in t} == {k for k, v in TEMPLATES.items() if v.family == "ficha"}
    lay = client.get("/api/library/layouts?family=comercial").json()
    assert len(lay["layouts"]) == sum(1 for l in LAYOUTS.values() if l.family == "comercial")
    s = client.get("/api/library/layouts/comercial/cierre/slide?lang=en").json()
    assert s["layoutId"] == "comercial/cierre"


def test_report_slides_have_areas():
    from app.library.areas import AREA_BY_ID
    doc = build_document("reporte-mensual", "x", "es")
    areas = [s.area for s in doc.slides]
    assert all(a in AREA_BY_ID for a in areas)
    assert {"regulatorio", "desarrollo", "financiero", "comercial", "riesgo"} <= set(areas)
    assert all(s.status == "pendiente" for s in doc.slides)
    breve = build_document("reporte-breve", "x", "en")
    assert [s.area for s in breve.slides][2:6] == ["regulatorio", "desarrollo", "financiero", "comercial"]
