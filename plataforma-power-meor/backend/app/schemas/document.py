"""Modelo nativo de presentación MEOR — formato v1.

Es la referencia única del documento. El frontend genera sus tipos a partir del
JSON Schema que produce este módulo (scripts/export_schema.py) y los exportadores
(PPTX, PDF) leen únicamente esta estructura.

Unidades: píxeles lógicos a 96 dpi. 1 px = 9,525 EMU en PPTX.
  - wide-16x9       1920 × 1080 (20 × 11.25 in, igual que The Right Ground)
  - letter-portrait  816 × 1056 (8.5 × 11 in, igual que las fichas técnicas)

Orden de capas: el orden de `Slide.elements` es el orden de apilado (el primero
queda al fondo).
"""

from __future__ import annotations

import re
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = 1

# ---------------------------------------------------------------------------
# Tipos base
# ---------------------------------------------------------------------------

_COLOR_RE = re.compile(r"^(#[0-9A-Fa-f]{6}|token:[a-z0-9-]+)$")
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

ColorRef = Annotated[
    str,
    Field(
        description="Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).",
        examples=["#22263E", "token:yellow"],
    ),
]


def _check_color(v: str | None) -> str | None:
    if v is None:
        return v
    if not _COLOR_RE.match(v):
        raise ValueError(f"Color inválido: {v!r}. Use #RRGGBB o token:<nombre>.")
    return v


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, json_schema_serialization_defaults_required=True)


class PageFormat(_Model):
    id: Literal["wide-16x9", "letter-portrait"]
    width: float
    height: float


PAGE_FORMATS: dict[str, PageFormat] = {
    "wide-16x9": PageFormat(id="wide-16x9", width=1920, height=1080),
    "letter-portrait": PageFormat(id="letter-portrait", width=816, height=1056),
}


class Fill(_Model):
    color: ColorRef
    opacity: float = Field(1.0, ge=0, le=1)

    _c = field_validator("color")(_check_color)


class Stroke(_Model):
    color: ColorRef
    width: float = Field(1.0, ge=0, le=200)
    dash: Literal["solid", "dash", "dot"] = "solid"
    opacity: float = Field(1.0, ge=0, le=1)

    _c = field_validator("color")(_check_color)


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------

TypeStyleId = Literal[
    "numeral-xl", "numeral-l", "stat", "display", "h1", "h2", "h3",
    "lead", "body", "caption", "eyebrow", "folio",
]


class TextStyle(_Model):
    """Estilo de un cuadro de texto. `typeStyle` toma tamaño, interlineado y
    tracking de la escala del tema; los demás campos lo sobrescriben."""

    typeStyle: TypeStyleId = "body"
    fontRole: Literal["display", "subhead", "body", "eyebrow", "numeral"] | None = None
    fontFamily: str | None = Field(None, description="Sobrescribe la familia del juego de fuentes.")
    fontSize: float | None = Field(None, gt=0, le=1000)
    fontWeight: int | None = Field(None, ge=100, le=900)
    italic: bool = False
    color: ColorRef = "token:navy"
    lineHeight: float | None = Field(None, gt=0, le=5)
    letterSpacing: float | None = Field(None, ge=-0.5, le=2, description="En em.")
    uppercase: bool | None = None
    align: Literal["left", "center", "right", "justify"] = "left"

    _c = field_validator("color")(_check_color)


class TextRun(_Model):
    text: str
    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    color: ColorRef | None = None
    fontSize: float | None = Field(None, gt=0, le=1000)
    superscript: bool | None = None

    _c = field_validator("color")(_check_color)


class Paragraph(_Model):
    runs: list[TextRun] = Field(default_factory=list)
    align: Literal["left", "center", "right", "justify"] | None = None
    bullet: Literal["none", "disc", "number"] = "none"
    level: int = Field(0, ge=0, le=4)
    spaceAfter: float = Field(0, ge=0, le=400)


# ---------------------------------------------------------------------------
# Elementos
# ---------------------------------------------------------------------------


class ElementBase(_Model):
    id: str
    name: str | None = None
    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    rotation: float = Field(0, ge=-360, le=360)
    opacity: float = Field(1.0, ge=0, le=1)
    locked: bool = Field(False, description="Elemento corporativo bloqueado: no lo edita el rol Editor.")
    hidden: bool = False
    placeholder: str | None = Field(
        None,
        description="Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.",
    )

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not _ID_RE.match(v):
            raise ValueError("El id debe tener 1–64 caracteres: letras, números, guion o guion bajo.")
        return v


class TextElement(ElementBase):
    type: Literal["text"] = "text"
    paragraphs: list[Paragraph] = Field(default_factory=list)
    style: TextStyle = Field(default_factory=TextStyle)
    verticalAlign: Literal["top", "middle", "bottom"] = "top"
    padding: float = Field(0, ge=0, le=200)
    autoFit: Literal["none", "shrink"] = "none"
    fill: Fill | None = None


class ImageCrop(_Model):
    """Recorte normalizado (0–1) sobre la imagen original."""

    left: float = Field(0, ge=0, le=1)
    top: float = Field(0, ge=0, le=1)
    right: float = Field(0, ge=0, le=1)
    bottom: float = Field(0, ge=0, le=1)

    @model_validator(mode="after")
    def _area(self) -> "ImageCrop":
        if self.left + self.right >= 1 or self.top + self.bottom >= 1:
            raise ValueError("El recorte elimina toda la imagen.")
        return self


class ImageElement(ElementBase):
    type: Literal["image"] = "image"
    assetId: str | None = Field(None, description="None = espacio para fotografía pendiente.")
    fit: Literal["cover", "contain", "fill"] = "cover"
    crop: ImageCrop | None = None
    scrim: Fill | None = Field(None, description="Velo navy para texto sobre foto (Design System: 60 %).")
    alt: str | None = None
    naturalWidth: float | None = Field(None, gt=0, description="Ancho original del recurso; necesario para recortar sin deformar.")
    naturalHeight: float | None = Field(None, gt=0)


ShapeKind = Literal["rect", "ellipse", "line", "triangle", "parallelogram", "chevron"]


class ShapeElement(ElementBase):
    type: Literal["shape"] = "shape"
    shape: ShapeKind = "rect"
    fill: Fill | None = None
    stroke: Stroke | None = None
    flipH: bool = False
    flipV: bool = False


class IconElement(ElementBase):
    type: Literal["icon"] = "icon"
    iconId: str
    color: ColorRef = "token:navy"
    strokeWidth: float = Field(2.0, gt=0, le=6, description="Grosor en la retícula de 48 del ícono.")

    _c = field_validator("color")(_check_color)


class LogoElement(ElementBase):
    """Logotipo oficial. Nunca se recolorea: solo se elige la variante aprobada."""

    type: Literal["logo"] = "logo"
    variant: Literal["meor-blue", "meor-white", "isotipo", "isotipo-yellow-bg"] = "meor-blue"


class TableCell(_Model):
    paragraphs: list[Paragraph] = Field(default_factory=list)
    colSpan: int = Field(1, ge=1, le=50)
    rowSpan: int = Field(1, ge=1, le=200)
    fill: Fill | None = None
    style: TextStyle | None = None


class TableRow(_Model):
    height: float = Field(gt=0)
    cells: list[TableCell]


class TableElement(ElementBase):
    type: Literal["table"] = "table"
    columns: list[float] = Field(description="Ancho de cada columna en px.", min_length=1)
    rows: list[TableRow] = Field(min_length=1)
    headerRows: int = Field(1, ge=0)
    preset: Literal["meor-rules", "meor-dark", "meor-plain"] = "meor-rules"
    style: TextStyle = Field(default_factory=TextStyle)

    @model_validator(mode="after")
    def _shape(self) -> "TableElement":
        ncols = len(self.columns)
        for i, row in enumerate(self.rows):
            span = sum(c.colSpan for c in row.cells)
            if span > ncols:
                raise ValueError(f"La fila {i + 1} ocupa {span} columnas; la tabla tiene {ncols}.")
        if self.headerRows > len(self.rows):
            raise ValueError("headerRows no puede ser mayor que el número de filas.")
        return self


class ChartSeries(_Model):
    name: str
    values: list[float | None]
    color: ColorRef | None = None

    _c = field_validator("color")(_check_color)


class ChartElement(ElementBase):
    type: Literal["chart"] = "chart"
    chartType: Literal["column", "bar", "line", "pie", "doughnut", "stacked-column"] = "column"
    categories: list[str]
    series: list[ChartSeries] = Field(min_length=1)
    showLegend: bool = True
    showDataLabels: bool = False
    numberFormat: str = Field("#,##0", description="Formato numérico estilo Excel.")
    valueAxisTitle: str | None = None
    categoryAxisTitle: str | None = None
    source: str | None = Field(None, description="Fuente de los datos. La IA no puede inventarla.")

    @model_validator(mode="after")
    def _lengths(self) -> "ChartElement":
        n = len(self.categories)
        for s in self.series:
            if len(s.values) != n:
                raise ValueError(f"La serie {s.name!r} tiene {len(s.values)} valores; hay {n} categorías.")
        return self


Element = Annotated[
    Union[TextElement, ImageElement, ShapeElement, IconElement, LogoElement, TableElement, ChartElement],
    Field(discriminator="type"),
]

# ---------------------------------------------------------------------------
# Lámina y documento
# ---------------------------------------------------------------------------


class Background(_Model):
    color: ColorRef = "token:white"
    assetId: str | None = None
    scrim: Fill | None = None

    _c = field_validator("color")(_check_color)


class Slide(_Model):
    id: str
    name: str | None = None
    layoutId: str | None = Field(None, description="Layout de la biblioteca del que nació la lámina.")
    background: Background = Field(default_factory=Background)
    elements: list[Element] = Field(default_factory=list)
    notes: str = ""
    hidden: bool = False
    area: str | None = Field(None, max_length=40, description="Área responsable de la lámina (reportes colaborativos).")
    status: Literal["pendiente", "en-proceso", "lista", "aprobada"] | None = Field(None, description="Avance del área sobre la lámina. «aprobada» solo la asigna quien revisa el reporte.")

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not _ID_RE.match(v):
            raise ValueError("Id de lámina inválido.")
        return v


class DocumentMeta(_Model):
    title: str = Field(min_length=1, max_length=200)
    subtitle: str | None = None
    family: Literal["comercial", "ficha", "reporte", "onepager", "libre"] = "libre"
    language: Literal["es", "en"] = "es"


class PresentationDocument(_Model):
    schemaVersion: Literal[1] = SCHEMA_VERSION
    format: PageFormat
    themeId: str = "meor-brandbook"
    fontSetId: str = "right-ground"
    meta: DocumentMeta
    slides: list[Slide] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def _ids_unique(self) -> "PresentationDocument":
        seen: set[str] = set()
        for s in self.slides:
            if s.id in seen:
                raise ValueError(f"Id repetido: {s.id}")
            seen.add(s.id)
            for e in s.elements:
                if e.id in seen:
                    raise ValueError(f"Id repetido: {e.id}")
                seen.add(e.id)
        return self

    def asset_ids(self) -> set[str]:
        """Recursos referenciados; sirve para conservar la integridad de versiones."""
        ids: set[str] = set()
        for s in self.slides:
            if s.background.assetId:
                ids.add(s.background.assetId)
            for e in s.elements:
                if isinstance(e, ImageElement) and e.assetId:
                    ids.add(e.assetId)
        return ids

    def color_tokens(self) -> set[str]:
        """Tokens de color usados, para validarlos contra el tema."""
        found: set[str] = set()

        def walk(o: object) -> None:
            if isinstance(o, str):
                if o.startswith("token:"):
                    found.add(o[6:])
            elif isinstance(o, dict):
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)

        walk(self.model_dump())
        return found


# ---------------------------------------------------------------------------
# Migraciones de formato
# ---------------------------------------------------------------------------

# Cada entrada convierte un documento de la versión N a N+1. Cuando exista v2,
# se agrega {1: _v1_to_v2}. Así las presentaciones antiguas siempre abren.
MIGRATIONS: dict[int, "callable"] = {}


def migrate(raw: dict) -> dict:
    version = int(raw.get("schemaVersion", 1))
    if version > SCHEMA_VERSION:
        raise ValueError(
            f"El documento usa el formato v{version}; esta versión de la plataforma solo conoce hasta v{SCHEMA_VERSION}."
        )
    while version < SCHEMA_VERSION:
        raw = MIGRATIONS[version](raw)
        version += 1
        raw["schemaVersion"] = version
    return raw


def parse_document(raw: dict) -> PresentationDocument:
    return PresentationDocument.model_validate(migrate(dict(raw)))
