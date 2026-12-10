/* Elementos nuevos con los valores de marca por defecto. */
import { resolveColor, type Theme } from "../brand/BrandContext";
import type {
  IconElement,
  ImageElement,
  LogoElement,
  PageFormat,
  Paragraph,
  ShapeElement,
  Slide,
  SlideElement,
  TextElement,
  TextStyle,
} from "../model/document";
import { els, newId } from "./ops";

const base = (prefix: string, name: string, x: number, y: number, width: number, height: number) => ({
  id: newId(prefix),
  name,
  x,
  y,
  width,
  height,
  rotation: 0,
  opacity: 1,
  locked: false,
  hidden: false,
  placeholder: null,
});

export const paragraph = (text: string): Paragraph => ({
  runs: [{ text, bold: null, italic: null, underline: null, color: null, fontSize: null, superscript: null }],
  align: null,
  bullet: "none",
  level: 0,
  spaceAfter: 0,
});

const style = (s: Partial<TextStyle>): TextStyle => ({
  typeStyle: "body",
  fontRole: null,
  fontFamily: null,
  fontSize: null,
  fontWeight: null,
  italic: false,
  color: "token:navy",
  lineHeight: null,
  letterSpacing: null,
  uppercase: null,
  align: "left",
  ...s,
});

// ---------------------------------------------------------------------------
// Contraste: qué hay debajo de un punto
// ---------------------------------------------------------------------------

function luminance(hex: string) {
  const h = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** ¿Es oscuro lo que queda debajo del punto? Fotografías cuentan como oscuras. */
export function isDarkAt(theme: Theme | null, slide: Slide, x: number, y: number, ignore?: Set<string>): boolean {
  const list = els(slide);
  for (let i = list.length - 1; i >= 0; i--) {
    const e = list[i];
    if (e.hidden || ignore?.has(e.id)) continue;
    if (x < e.x || x > e.x + e.width || y < e.y || y > e.y + e.height) continue;
    if (e.type === "image") return true;
    if ((e.type === "shape" && e.shape !== "line") || e.type === "text") {
      if (e.fill && e.fill.opacity > 0.4) return luminance(resolveColor(theme, e.fill.color)) < 0.45;
    }
  }
  return luminance(resolveColor(theme, slide.background.color, "#FFFFFF")) < 0.45;
}

// ---------------------------------------------------------------------------

export type TextPreset = "titulo" | "subtitulo" | "texto" | "eyebrow" | "cifra" | "nota";

export const TEXT_PRESETS: { id: TextPreset; label: string }[] = [
  { id: "titulo", label: "Título" },
  { id: "subtitulo", label: "Subtítulo" },
  { id: "texto", label: "Texto" },
  { id: "eyebrow", label: "Eyebrow" },
  { id: "cifra", label: "Cifra" },
  { id: "nota", label: "Nota al pie" },
];

const PRESET_TEXT: Record<TextPreset, { es: string; en: string }> = {
  titulo: { es: "Título de la lámina", en: "Slide title" },
  subtitulo: { es: "Subtítulo de apoyo", en: "Supporting subtitle" },
  texto: { es: "Escriba aquí el texto. Una idea por lámina.", en: "Type your text here. One idea per slide." },
  eyebrow: { es: "SECCIÓN", en: "SECTION" },
  cifra: { es: "65,480", en: "65,480" },
  nota: { es: "Fuente: MEOR", en: "Source: MEOR" },
};

export function textElement(preset: TextPreset, format: PageFormat, lang: "es" | "en", dark: boolean): TextElement {
  const wide = format.id === "wide-16x9";
  const k = wide ? 1 : 0.425;
  const color = dark ? "token:white" : "token:navy";
  const spec: Record<TextPreset, [number, number, TextStyle["typeStyle"], string]> = {
    titulo: [1100, 170, "h1", color],
    subtitulo: [1000, 70, "h2", color],
    texto: [760, 160, "body", dark ? "token:gray-400" : "token:gray-700"],
    eyebrow: [600, 30, "eyebrow", dark ? "token:yellow" : "token:navy"],
    cifra: [520, 120, wide ? "stat" : "numeral-l", color],
    nota: [760, 32, "caption", dark ? "token:gray-400" : "token:gray-500"],
  };
  const [w, h, typeStyle, c] = spec[preset];
  const width = w * k;
  const height = h * k;
  return {
    ...base("txt", TEXT_PRESETS.find((p) => p.id === preset)!.label, (format.width - width) / 2, (format.height - height) / 2, width, height),
    type: "text",
    paragraphs: [paragraph(PRESET_TEXT[preset][lang])],
    style: style({ typeStyle, color: c }),
    verticalAlign: "top",
    padding: 0,
    autoFit: "none",
    fill: null,
  };
}

export type ShapePreset = ShapeElement["shape"] | "regla";

export const SHAPE_PRESETS: { id: ShapePreset; label: string }[] = [
  { id: "rect", label: "Rectángulo" },
  { id: "ellipse", label: "Elipse" },
  { id: "line", label: "Línea" },
  { id: "triangle", label: "Triángulo" },
  { id: "parallelogram", label: "Paralelogramo" },
  { id: "chevron", label: "Chevrón" },
  { id: "regla", label: "Regla amarilla 56 × 3" },
];

export function shapeElement(preset: ShapePreset, format: PageFormat, dark: boolean): ShapeElement {
  const k = format.id === "wide-16x9" ? 1 : 0.425;
  if (preset === "regla") {
    const w = format.id === "wide-16x9" ? 56 : 40;
    return {
      ...base("shp", "Regla amarilla", (format.width - w) / 2, format.height / 2, w, 3),
      type: "shape", shape: "rect", fill: { color: "token:yellow", opacity: 1 }, stroke: null, flipH: false, flipV: false,
    };
  }
  if (preset === "line") {
    const w = 600 * k;
    return {
      ...base("shp", "Línea", (format.width - w) / 2, format.height / 2, w, 1),
      type: "shape", shape: "line", fill: null,
      stroke: { color: dark ? "token:navy-600" : "token:gray-200", width: 1, dash: "solid", opacity: 1 },
      flipH: false, flipV: false,
    };
  }
  const s = 320 * k;
  return {
    ...base("shp", SHAPE_PRESETS.find((p) => p.id === preset)!.label, (format.width - s) / 2, (format.height - s) / 2, s, preset === "parallelogram" || preset === "chevron" ? s * 0.4 : s),
    type: "shape",
    shape: preset,
    fill: { color: dark ? "token:navy-700" : "token:gray-50", opacity: 1 },
    stroke: null,
    flipH: false,
    flipV: false,
  };
}

export const LOGO_VARIANTS: { id: LogoElement["variant"]; label: string; ratio: number }[] = [
  { id: "meor-blue", label: "MEOR azul", ratio: 2000 / 418 },
  { id: "meor-white", label: "MEOR blanco", ratio: 2000 / 418 },
  { id: "isotipo", label: "Isotipo", ratio: 1297 / 1534 },
  { id: "isotipo-yellow-bg", label: "Isotipo con fondo", ratio: 1 },
];

export function logoElement(variant: LogoElement["variant"], format: PageFormat): LogoElement {
  const v = LOGO_VARIANTS.find((l) => l.id === variant)!;
  const width = v.ratio > 2 ? format.width * 0.22 : format.width * 0.06;
  const height = width / v.ratio;
  return { ...base("logo", v.label, (format.width - width) / 2, (format.height - height) / 2, width, height), type: "logo", variant };
}

export function iconElement(iconId: string, label: string, format: PageFormat, _dark: boolean, at?: { x: number; y: number }): IconElement {
  const size = Math.round(format.width / 20);
  return {
    ...base("ico", label, (at?.x ?? format.width / 2) - size / 2, (at?.y ?? format.height / 2) - size / 2, size, size),
    type: "icon",
    iconId,
    color: "token:yellow", // regla de marca: siempre amarillo
    strokeWidth: 2,
  };
}

export function imageElement(
  asset: { id: string; width: number | null; height: number | null; filename: string } | null,
  format: PageFormat,
  at?: { x: number; y: number },
): ImageElement {
  const nw = asset?.width ?? 1600;
  const nh = asset?.height ?? 900;
  const scale = Math.min((format.width * 0.6) / nw, (format.height * 0.6) / nh);
  const width = nw * scale;
  const height = nh * scale;
  return {
    ...base("img", asset ? asset.filename : "Espacio para fotografía", (at?.x ?? format.width / 2) - width / 2, (at?.y ?? format.height / 2) - height / 2, width, height),
    placeholder: asset ? null : "FOTOGRAFÍA OFICIAL MEOR",
    type: "image",
    assetId: asset?.id ?? null,
    fit: "cover",
    crop: null,
    scrim: null,
    alt: null,
    naturalWidth: asset?.width ?? null,
    naturalHeight: asset?.height ?? null,
  };
}

export function isTextual(e: SlideElement): e is TextElement {
  return e.type === "text";
}
