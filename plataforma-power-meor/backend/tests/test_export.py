import io
import math
import uuid

import pytest
from PIL import Image
from pptx import Presentation
from pptx.util import Emu

from app import db as dbmod
from app.export.pptx_writer import Context, ExportOptions, build_pptx
from app.export.svgpath import sample
from app.library.registry import TEMPLATES, build_document
from app.main import app
from app.routers.exports import get_dispatcher
from app.schemas.document import PresentationDocument
from app.services.brand import brand_dir, load_icons, load_theme
from app.services.exports import run_export
from app.storage import get_store

from .conftest import H, login


def ctx_for(doc: PresentationDocument, assets: dict[str, bytes] | None = None, **opts) -> Context:
    return Context(doc=doc, theme=load_theme(doc.themeId), icons={i["id"]: i for i in load_icons()["icons"]},
                   brand_dir=brand_dir(), load_asset=lambda a: (assets or {})[a], options=ExportOptions(**opts))


def all_text(prs) -> str:
    out = []
    for s in prs.slides:
        for sh in s.shapes:
            if sh.has_text_frame:
                out.append(sh.text_frame.text)
            if sh.has_table:
                out += [c.text for r in sh.table.rows for c in r.cells]
    return "\n".join(out)


@pytest.mark.parametrize("tid", list(TEMPLATES))
@pytest.mark.parametrize("lang", ["es", "en"])
def test_every_template_exports(tid, lang):
    doc = build_document(tid, "Prueba de exportación", lang)
    ctx = ctx_for(doc)
    data = build_pptx(ctx)
    assert ctx.warnings == []
    prs = Presentation(io.BytesIO(data))
    assert len(prs.slides) == len(doc.slides)
    assert prs.slide_width == Emu(int(doc.format.width * 9525))
    assert "{{" not in all_text(prs)
    # Sin sombras heredadas del tema de PowerPoint (effectRef distinto de 0).
    ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef"
    assert all(r.get("idx") == "0" for sl in prs.slides for r in sl.shapes._spTree.iter(ns))


def test_numbering_tables_charts_icons():
    doc = build_document("propuesta-cliente", "x", "es")
    prs = Presentation(io.BytesIO(build_pptx(ctx_for(doc))))
    texts = [sh.text_frame.text for sh in prs.slides[1].shapes if sh.has_text_frame]
    assert "01" in texts and "02" in texts  # capítulo y folio de la lámina 2
    comparativo = prs.slides[4]
    assert any(sh.has_table for sh in comparativo.shapes)
    t = next(sh for sh in comparativo.shapes if sh.has_table).table
    assert t.cell(0, 1).text in ("Opción A", "Option A")
    specs = prs.slides[3]
    assert sum(1 for sh in specs.shapes if sh.shape_type == 6) == 12  # 12 íconos como grupos vectoriales

    doc = build_document("casos-exito", "x", "en")
    prs = Presentation(io.BytesIO(build_pptx(ctx_for(doc))))
    charts = [sh for s in prs.slides for sh in s.shapes if sh.has_chart]
    assert len(charts) == 1
    ch = charts[0].chart
    assert list(ch.plots[0].categories) == ["2022", "2023", "2024", "2025", "2026"]


def test_image_cover_crop_and_placeholders():
    png = io.BytesIO()
    Image.new("RGB", (2000, 1000), (40, 50, 60)).save(png, "PNG")
    doc = PresentationDocument.model_validate({
        "format": {"id": "wide-16x9", "width": 1920, "height": 1080}, "meta": {"title": "x"},
        "slides": [{"id": "s1", "elements": [
            {"id": "i1", "type": "image", "x": 0, "y": 0, "width": 500, "height": 500, "assetId": "a1", "fit": "cover",
             "naturalWidth": 2000, "naturalHeight": 1000},
            {"id": "i2", "type": "image", "x": 600, "y": 0, "width": 400, "height": 300, "assetId": None, "placeholder": "FOTO"},
        ]}],
    })
    prs = Presentation(io.BytesIO(build_pptx(ctx_for(doc, {"a1": png.getvalue()}))))
    pic = next(sh for sh in prs.slides[0].shapes if sh.shape_type == 13)
    assert math.isclose(pic.crop_left, 0.25, abs_tol=1e-3) and math.isclose(pic.crop_right, 0.25, abs_tol=1e-3)
    assert any(sh.has_text_frame and sh.text_frame.text == "FOTO" for sh in prs.slides[0].shapes)
    prs2 = Presentation(io.BytesIO(build_pptx(ctx_for(doc, {"a1": png.getvalue()}, placeholders=False))))
    assert not any(sh.has_text_frame and sh.text_frame.text == "FOTO" for sh in prs2.slides[0].shapes)


def test_compatible_fonts():
    doc = build_document("comercial-portada", "x", "es")
    prs = Presentation(io.BytesIO(build_pptx(ctx_for(doc, fonts="compatible"))))
    fonts = {r.font.name for s in prs.slides for sh in s.shapes if sh.has_text_frame for p in sh.text_frame.paragraphs for r in p.runs}
    assert fonts == {"Arial"}


def test_svg_arc_sampling_is_a_circle():
    (pts, closed), = sample("M14 24a10 10 0 1 0 20 0a10 10 0 1 0 -20 0z")
    assert closed
    assert all(abs(math.hypot(x - 24, y - 24) - 10) < 1e-6 for x, y in pts[1:])


# --- API ------------------------------------------------------------------------


@pytest.fixture()
def inline_exports(client):
    """Ejecuta las exportaciones en el mismo proceso (sin Celery ni LibreOffice)."""
    store = app.dependency_overrides[get_store]()
    state = {"pdf": lambda b: b"%PDF-1.7 prueba"}

    def dispatch(job_id):
        with dbmod._SessionLocal() as db:
            try:
                run_export(db, store, job_id, pdf_converter=lambda b: state["pdf"](b))
            except Exception:
                pass

    app.dependency_overrides[get_dispatcher] = lambda: dispatch
    yield state


def test_export_flow(client, inline_exports):
    login(client, "ana@meor.com.mx", ["editor"])
    p = client.post("/api/presentations", json={"title": "Propuesta Daikin", "family": "comercial", "templateId": "institucional-breve"}, headers=H).json()
    pid = p["id"]

    r = client.post(f"/api/presentations/{pid}/exports", json={"format": "pptx"}, headers=H)
    assert r.status_code == 202, r.text
    job = client.get(f"/api/jobs/{r.json()['id']}").json()
    assert job["status"] == "terminado" and job["versionNumber"] == 1 and job["filename"] == "Propuesta Daikin · v1.pptx"
    d = client.get(f"/api/jobs/{job['id']}/download")
    assert d.status_code == 200 and d.content[:2] == b"PK"
    assert "filename*=UTF-8''Propuesta%20Daikin" in d.headers["content-disposition"]
    assert len(Presentation(io.BytesIO(d.content)).slides) == 6

    # Sin cambios no crea versión nueva; con cambios sí.
    client.post(f"/api/presentations/{pid}/exports", json={"format": "pptx"}, headers=H)
    assert len(client.get(f"/api/presentations/{pid}/versions").json()) == 1
    doc = client.get(f"/api/presentations/{pid}").json()
    doc["document"]["slides"].pop()
    client.put(f"/api/presentations/{pid}/document", json={"document": doc["document"], "revision": doc["revision"]}, headers=H)
    j = client.post(f"/api/presentations/{pid}/exports", json={"format": "pdf"}, headers=H).json()
    assert j["versionNumber"] == 2
    assert client.get(f"/api/presentations/{pid}/versions").json()[0]["label"] == "Exportación PDF"
    pdf = client.get(f"/api/jobs/{j['id']}/download")
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF")

    # Exportar una versión anterior
    j1 = client.post(f"/api/presentations/{pid}/exports", json={"format": "pptx", "versionNumber": 1}, headers=H).json()
    assert j1["versionNumber"] == 1

    # Falla de conversión: el trabajo queda en error con mensaje
    def boom(_):
        raise RuntimeError("LibreOffice no generó el PDF.")
    inline_exports["pdf"] = boom
    bad = client.post(f"/api/presentations/{pid}/exports", json={"format": "pdf"}, headers=H).json()
    bad = client.get(f"/api/jobs/{bad['id']}").json()
    assert bad["status"] == "error" and "LibreOffice" in bad["error"]
    assert client.get(f"/api/jobs/{bad['id']}/download").status_code == 409

    hist = client.get(f"/api/presentations/{pid}/exports").json()
    assert len(hist) == 5

    # El Lector exporta la última versión guardada sin crear versiones.
    login(client, "luis@meor.com.mx", ["lector"])
    j = client.post(f"/api/presentations/{pid}/exports", json={"format": "pptx"}, headers=H).json()
    assert j["versionNumber"] == 2
    assert client.get(f"/api/jobs/{uuid.uuid4()}").status_code == 404
