/* Operaciones puras sobre láminas y elementos. No tocan estado de React; el
   editor las compone y decide cuándo entran al historial. */
import type { Slide, SlideElement } from "../model/document";

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const newId = (prefix: string) => `${prefix}_${Math.random().toString(36).slice(2, 12)}`;

export const els = (slide: Slide) => slide.elements as SlideElement[];

export function bbox(items: Box[]): Box {
  const x1 = Math.min(...items.map((e) => e.x));
  const y1 = Math.min(...items.map((e) => e.y));
  const x2 = Math.max(...items.map((e) => e.x + e.width));
  const y2 = Math.max(...items.map((e) => e.y + e.height));
  return { x: x1, y: y1, width: x2 - x1, height: y2 - y1 };
}

export function intersects(a: Box, b: Box) {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
}

export function mapElements(slide: Slide, ids: Iterable<string>, fn: (e: SlideElement) => SlideElement): Slide {
  const set = new Set(ids);
  return { ...slide, elements: els(slide).map((e) => (set.has(e.id) ? fn(e) : e)) };
}

export function removeElements(slide: Slide, ids: Iterable<string>): Slide {
  const set = new Set(ids);
  return { ...slide, elements: els(slide).filter((e) => !set.has(e.id)) };
}

export function cloneElements(items: SlideElement[], offset = 0): SlideElement[] {
  return items.map((e) => ({ ...structuredClone(e), id: newId(e.type.slice(0, 3)), x: e.x + offset, y: e.y + offset, locked: false }));
}

/** Inserta copias justo encima del elemento más alto de la selección. */
export function insertAfter(slide: Slide, items: SlideElement[]): Slide {
  return { ...slide, elements: [...els(slide), ...items] };
}

export type LayerMove = "front" | "forward" | "backward" | "back";

export function reorder(slide: Slide, ids: string[], mode: LayerMove): Slide {
  const set = new Set(ids);
  const list = [...els(slide)];
  if (mode === "front") return { ...slide, elements: [...list.filter((e) => !set.has(e.id)), ...list.filter((e) => set.has(e.id))] };
  if (mode === "back") return { ...slide, elements: [...list.filter((e) => set.has(e.id)), ...list.filter((e) => !set.has(e.id))] };
  if (mode === "forward") {
    for (let i = list.length - 2; i >= 0; i--) {
      if (set.has(list[i].id) && !set.has(list[i + 1].id)) [list[i], list[i + 1]] = [list[i + 1], list[i]];
    }
  } else {
    for (let i = 1; i < list.length; i++) {
      if (set.has(list[i].id) && !set.has(list[i - 1].id)) [list[i], list[i - 1]] = [list[i - 1], list[i]];
    }
  }
  return { ...slide, elements: list };
}

export type AlignMode = "left" | "hcenter" | "right" | "top" | "vcenter" | "bottom";

/** Alinea a la caja de la selección; con un solo elemento, a la lámina. */
export function align(slide: Slide, ids: string[], mode: AlignMode, page: Box): Slide {
  const sel = els(slide).filter((e) => ids.includes(e.id));
  if (!sel.length) return slide;
  const f = sel.length === 1 ? page : bbox(sel);
  return mapElements(slide, ids, (e) => {
    switch (mode) {
      case "left": return { ...e, x: f.x };
      case "hcenter": return { ...e, x: f.x + (f.width - e.width) / 2 };
      case "right": return { ...e, x: f.x + f.width - e.width };
      case "top": return { ...e, y: f.y };
      case "vcenter": return { ...e, y: f.y + (f.height - e.height) / 2 };
      case "bottom": return { ...e, y: f.y + f.height - e.height };
    }
  });
}

/** Reparte el espacio libre por igual entre 3 o más elementos. */
export function distribute(slide: Slide, ids: string[], axis: "h" | "v"): Slide {
  const sel = els(slide).filter((e) => ids.includes(e.id));
  if (sel.length < 3) return slide;
  const pos = axis === "h" ? "x" : "y";
  const size = axis === "h" ? "width" : "height";
  const sorted = [...sel].sort((a, b) => a[pos] - b[pos]);
  const f = bbox(sorted);
  const total = sorted.reduce((s, e) => s + e[size], 0);
  const gap = ((axis === "h" ? f.width : f.height) - total) / (sorted.length - 1);
  const target = new Map<string, number>();
  let cursor = axis === "h" ? f.x : f.y;
  for (const e of sorted) {
    target.set(e.id, cursor);
    cursor += e[size] + gap;
  }
  return mapElements(slide, ids, (e) => ({ ...e, [pos]: target.get(e.id)! }));
}

// ---------------------------------------------------------------------------
// Ajuste a guías
// ---------------------------------------------------------------------------

export interface SnapResult {
  dx: number;
  dy: number;
  linesX: number[];
  linesY: number[];
}

function nearest(values: number[], targets: number[], threshold: number): { delta: number; at: number } | null {
  let best: { delta: number; at: number } | null = null;
  for (const v of values) {
    for (const t of targets) {
      const d = t - v;
      if (Math.abs(d) <= threshold && (!best || Math.abs(d) < Math.abs(best.delta))) best = { delta: d, at: t };
    }
  }
  return best;
}

/** Ajusta una caja en movimiento a bordes y centros de la lámina, márgenes y otros elementos. */
export function snapBox(box: Box, targetsX: number[], targetsY: number[], threshold: number): SnapResult {
  const xs = [box.x, box.x + box.width / 2, box.x + box.width];
  const ys = [box.y, box.y + box.height / 2, box.y + box.height];
  const sx = nearest(xs, targetsX, threshold);
  const sy = nearest(ys, targetsY, threshold);
  return { dx: sx?.delta ?? 0, dy: sy?.delta ?? 0, linesX: sx ? [sx.at] : [], linesY: sy ? [sy.at] : [] };
}

export function snapTargets(slide: Slide, exclude: Set<string>, page: Box, margins: { x: number; top: number; bottom: number }) {
  const tx = [0, page.width / 2, page.width, margins.x, page.width - margins.x];
  const ty = [0, page.height / 2, page.height, margins.top, page.height - margins.bottom];
  for (const e of els(slide)) {
    if (exclude.has(e.id) || e.hidden) continue;
    tx.push(e.x, e.x + e.width / 2, e.x + e.width);
    ty.push(e.y, e.y + e.height / 2, e.y + e.height);
  }
  return { tx, ty };
}

// ---------------------------------------------------------------------------
// Reglas de marca
// ---------------------------------------------------------------------------

const YELLOW_TOKENS = new Set(["token:yellow", "token:yellow-600"]);

/** Porcentaje aproximado de la lámina cubierto por amarillo (formas y fondos de texto). */
export function yellowCoverage(slide: Slide, page: Box): number {
  let area = 0;
  for (const e of els(slide)) {
    if (e.hidden) continue;
    const fill = e.type === "shape" || e.type === "text" ? e.fill : null;
    if (fill && YELLOW_TOKENS.has(fill.color)) area += e.width * e.height * fill.opacity * e.opacity;
  }
  if (YELLOW_TOKENS.has(slide.background.color)) area = page.width * page.height;
  return area / (page.width * page.height);
}
