from app.assistant import data, planner, style, summarize
from app.assistant.review import contrast, review
from app.library.base import LAYOUTS
from app.library.registry import build_document
from app.services.brand import load_theme

from .conftest import H, login


def test_style_rules():
    r = style.fix("¡Nueva nave clase a de 62000 m2 en hubspark El Valle para one hub!!  Contacto: comercial@meor.com.mx")
    assert r.text == "Nueva nave Clase A de 62,000 m² en HubsPark El Valle para One Hub Solution. Contacto: comercial@meor.com.mx"
    assert {c.rule for c in r.changes} >= {"exclamacion", "clase-a", "unidad-m2", "miles", "marca-hubspark", "marca-onehub"}
    assert style.fix("Somos meor.").text == "Somos MEOR."
    assert style.fix("Año 2026 y 2,133 kva").text == "Año 2026 y 2,133 kVA"  # años sin unidad no llevan coma


def test_compact_and_summary():
    r = style.compact("Es importante mencionar que la nave tiene 7 andenes. Con el objetivo de crecer, ofrecemos expansión.", lang="es")
    assert r.text == "La nave tiene 7 andenes. Para crecer, ofrecemos expansión."
    text = ("La nave tiene 11,137 m² de superficie rentable. El parque está en el submercado sureste de Tijuana. "
            "Cuenta con 2,133 kVA de energía disponible. Las oficinas ocupan 13 % del área en dos niveles. "
            "El clima de la región es templado. La nave está a 25 minutos de la frontera con Estados Unidos.")
    out = summarize.textrank(text, 3)
    assert len(out) == 3 and all(s in text for s in out)


def test_data_insights_are_computed_not_invented():
    r = data.analyze("Año\tGLA\n2023\t40,000\n2024\t55,000\n2025\t62,000\n2026\t70,000")
    assert r["chartType"] == "column"
    assert r["series"][0]["values"] == [40000, 55000, 62000, 70000]
    assert "75 %" in r["title"]  # (70,000 − 40,000) / 40,000
    r2 = data.analyze("Industria;%\nManufactura;45\nLogística;30\nComercio;15\nOtros;10")
    assert r2["chartType"] == "doughnut" and "Manufactura concentra 45 %" in r2["title"]
    r3 = data.analyze("Mercado\tDisponible\tEn construcción\nTijuana\t120,500\t80,000\nCd. Juárez\t95,000\t40,000\nMonterrey\t60,250\t110,000")
    assert len(r3["series"]) == 2 and any("Tijuana concentra" in i for i in r3["insights"])


def test_planner():
    p = planner.plan("Propuesta para Daikin Applied: nave BTS de 40,000 m2 en Tijuana con 2,000 kVA, incluir servicios One Hub y fotos")
    assert p["templateId"] == "propuesta-cliente"
    assert p["entities"]["cliente"] == "Daikin Applied" and p["entities"]["superficie"] == "40,000 m²" and p["entities"]["ciudad"] == "Tijuana"
    assert "comercial/galeria" in p["layouts"]
    doc, filled = planner.build(p)
    assert doc.meta.title == "Propuesta Daikin Applied · Tijuana"
    assert "Destinatario" in filled
    r = planner.plan("Reporte mensual a inversionistas de AXA para HubsPark El Valle, noviembre 2026")
    assert r["family"] == "reporte" and r["entities"]["parque"] == "HubsPark El Valle" and r["entities"]["periodo"] == "Noviembre 2026"
    f = planner.plan("Ficha técnica de terreno para BTS en Apodaca")
    assert f["family"] == "ficha"
    assert planner.plan("Building proposal for Tesla in Monterrey")["language"] == "en"


def test_review_flags_placeholders_and_scores():
    theme = load_theme("meor-brandbook")
    exc = {lid: l.accent_exception for lid, l in LAYOUTS.items() if l.accent_exception}
    doc = build_document("propuesta-cliente", "x", "es")
    out = review(doc, theme, exc)
    cats = {f["category"] for f in out["findings"]}
    assert "Contenido" in cats and out["score"] < 100
    assert not any(f["severity"] == "error" for f in out["findings"])
    assert round(contrast("#FFFFFF", "#000000")) == 21


def test_review_detects_brand_errors_with_fix():
    raw = build_document("comercial-portada", "x", "es").model_dump(mode="json")
    raw["slides"][0]["elements"].append({"id": "ic1", "type": "icon", "iconId": "energia", "x": 10, "y": 10, "width": 48, "height": 48, "color": "token:navy"})
    raw["slides"][0]["elements"].append({"id": "t1", "type": "text", "x": 100, "y": 900, "width": 600, "height": 40,
                                         "paragraphs": [{"runs": [{"text": "¡Nave clase a!"}]}], "style": {"color": "token:white"}})
    from app.schemas.document import parse_document
    out = review(parse_document(raw), load_theme("meor-brandbook"), {})
    icon = next(f for f in out["findings"] if f["elementId"] == "ic1")
    assert icon["severity"] == "error" and icon["fix"]["patch"]["color"] == "token:yellow"
    st = next(f for f in out["findings"] if f["elementId"] == "t1" and f["category"] == "Estilo")
    assert st["fix"]["paragraphs"][0]["runs"][0]["text"] == "Nave Clase A."


def test_assistant_api(client):
    login(client, "ana@meor.com.mx", ["editor"])
    s = client.get("/api/ai/status").json()
    assert s["provider"] == "Asistente MEOR" and s["simulated"] is False
    r = client.post("/api/ai/rewrite", json={"text": "¡Nave clase a!", "mode": "corregir"}, headers=H).json()
    assert r["text"] == "Nave Clase A." and r["changes"]
    p = client.post("/api/ai/plan", json={"brief": "Propuesta para Daikin en Tijuana de 40,000 m2"}, headers=H).json()
    assert p["templateId"] == "propuesta-cliente" and p["layoutNames"]
    c = client.post("/api/ai/plan/create", json={"brief": "Propuesta para Daikin en Tijuana de 40,000 m2"}, headers=H)
    assert c.status_code == 201 and c.json()["title"] == "Propuesta Daikin · Tijuana"
    rv = client.post("/api/ai/review", json={"document": c.json()["document"]}, headers=H).json()
    assert 0 <= rv["score"] <= 100 and rv["findings"]
    d = client.post("/api/ai/data", json={"text": "Año\tGLA\n2024\t10\n2025\t20"}, headers=H).json()
    assert d["chartType"] == "column" and any(e["type"] == "chart" for e in d["elements"])
    assert client.post("/api/ai/data", json={"text": "hola"}, headers=H).status_code == 422


def test_review_exempts_large_yellow_chapter_numbers():
    from app.assistant.review import review
    doc = build_document("propuesta-cliente", "x", "es")
    res = review(doc, load_theme("meor-brandbook"), {})
    assert not any(f["category"] == "Legibilidad" and "Número" in f["message"] for f in res["findings"])


def test_planner_one_pager_intents():
    cases = {
        "Teaser para Afores del fondo de US$200M": "onepager-teaser-fondo",
        "Un one pager de una hoja con el resumen del fondo": "onepager-fondo",
        "Oportunidad de inversión: HubsPark Ocoyoacac en Toluca para inversionistas": "onepager-proyecto",
        "MEOR en una página para un banco": "onepager-corporativo",
        "Reporte mensual a inversionistas de AXA": "reporte-mensual",
    }
    for text, tid in cases.items():
        p = planner.plan(text, None)
        assert p["templateId"] == tid, (text, p["templateId"])
        assert p["family"] == ("reporte" if tid.startswith("reporte") else "onepager")
