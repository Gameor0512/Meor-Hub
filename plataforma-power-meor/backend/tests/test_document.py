import pytest
from pydantic import ValidationError

from app.schemas.document import PresentationDocument, migrate, parse_document
from app.services.brand import brand_problems, icon_ids, load_theme
from app.services.starter import starter_document


@pytest.mark.parametrize("family", ["comercial", "ficha", "libre"])
@pytest.mark.parametrize("lang", ["es", "en"])
def test_starters_are_valid_and_on_brand(family, lang):
    doc = starter_document("Prueba", family, lang)
    assert brand_problems(doc) == []
    again = parse_document(doc.model_dump(mode="json"))
    assert again == doc


def test_formats_match_references():
    assert starter_document("x", "comercial", "es").format.width == 1920
    f = starter_document("x", "ficha", "en").format
    assert (f.width, f.height) == (816, 1056)


def _base(elements):
    return {
        "format": {"id": "wide-16x9", "width": 1920, "height": 1080},
        "meta": {"title": "T"},
        "slides": [{"id": "s1", "elements": elements}],
    }


def test_rejects_bad_color():
    with pytest.raises(ValidationError):
        PresentationDocument.model_validate(_base([
            {"id": "t1", "type": "text", "x": 0, "y": 0, "width": 10, "height": 10, "style": {"color": "red"}}
        ]))


def test_rejects_duplicate_ids():
    with pytest.raises(ValidationError):
        PresentationDocument.model_validate(_base([
            {"id": "s1", "type": "shape", "x": 0, "y": 0, "width": 10, "height": 10}
        ]))


def test_rejects_unknown_field():
    with pytest.raises(ValidationError):
        PresentationDocument.model_validate(_base([
            {"id": "a", "type": "shape", "x": 0, "y": 0, "width": 10, "height": 10, "glow": True}
        ]))


def test_chart_series_length_must_match_categories():
    with pytest.raises(ValidationError):
        PresentationDocument.model_validate(_base([
            {"id": "c", "type": "chart", "x": 0, "y": 0, "width": 10, "height": 10,
             "categories": ["2024", "2025"], "series": [{"name": "GLA", "values": [1]}]}
        ]))


def test_table_span_cannot_exceed_columns():
    with pytest.raises(ValidationError):
        PresentationDocument.model_validate(_base([
            {"id": "t", "type": "table", "x": 0, "y": 0, "width": 10, "height": 10, "columns": [100, 100],
             "rows": [{"height": 20, "cells": [{"colSpan": 2}, {}]}]}
        ]))


def test_brand_problems_detect_unknown_token_and_icon():
    doc = PresentationDocument.model_validate(_base([
        {"id": "i", "type": "icon", "iconId": "no-existe", "x": 0, "y": 0, "width": 48, "height": 48, "color": "token:rosa"}
    ]))
    problems = brand_problems(doc)
    assert any("rosa" in p for p in problems)
    assert any("no-existe" in p for p in problems)


def test_future_schema_is_rejected():
    with pytest.raises(ValueError):
        migrate({"schemaVersion": 99})


def test_theme_and_icons_consistent():
    theme = load_theme("meor-brandbook")
    assert theme["colors"]["navy"]["value"] == "#22263E"
    assert theme["colors"]["yellow"]["value"] == "#FFCC03"
    assert {"nave-industrial", "energia", "carretera", "fabrica-engrane"} <= icon_ids()
