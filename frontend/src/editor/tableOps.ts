/* Tablas: operaciones puras sobre TableElement. Las celdas combinadas no se
   crean desde el editor; todas las operaciones suponen una celda por columna. */
import type { PageFormat, Paragraph, TableElement, TextStyle } from "../model/document";
import { paragraph } from "./factories";
import { newId } from "./ops";

type Cell = TableElement["rows"][number]["cells"][number];
export type CellRef = { id: string; r: number; c: number };

export const emptyCell = (text = ""): Cell => ({ paragraphs: [paragraph(text)], colSpan: 1, rowSpan: 1, fill: null, style: null });

export function cellText(cell: Cell | undefined): string {
  return cell ? cell.paragraphs.map((p) => p.runs.map((r) => r.text).join("")).join("\n") : "";
}

const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);

/** Mantiene ancho y alto del elemento iguales a la suma de columnas y filas. */
function fit(t: TableElement): TableElement {
  return { ...t, width: sum(t.columns), height: sum(t.rows.map((r) => r.height)) };
}

export function setCell(t: TableElement, r: number, c: number, paragraphs: Paragraph[]): TableElement {
  return { ...t, rows: t.rows.map((row, ri) => (ri !== r ? row : { ...row, cells: row.cells.map((cell, ci) => (ci === c ? { ...cell, paragraphs } : cell)) })) };
}

export function mapCells(t: TableElement, pick: (r: number, c: number) => boolean, fn: (cell: Cell) => Cell): TableElement {
  return { ...t, rows: t.rows.map((row, ri) => ({ ...row, cells: row.cells.map((cell, ci) => (pick(ri, ci) ? fn(cell) : cell)) })) };
}

export function insertRow(t: TableElement, at: number): TableElement {
  const ref = t.rows[Math.min(Math.max(at - 1, 0), t.rows.length - 1)];
  const row = { height: ref?.height ?? 60, cells: t.columns.map(() => emptyCell()) };
  return fit({ ...t, rows: [...t.rows.slice(0, at), row, ...t.rows.slice(at)] });
}

export function deleteRow(t: TableElement, at: number): TableElement {
  if (t.rows.length <= 1) return t;
  const rows = t.rows.filter((_, i) => i !== at);
  return fit({ ...t, rows, headerRows: Math.min(t.headerRows - (at < t.headerRows ? 1 : 0), rows.length) });
}

export function insertCol(t: TableElement, at: number): TableElement {
  const w = sum(t.columns) / t.columns.length;
  return fit({
    ...t,
    columns: [...t.columns.slice(0, at), w, ...t.columns.slice(at)],
    rows: t.rows.map((row) => ({ ...row, cells: [...row.cells.slice(0, at), emptyCell(), ...row.cells.slice(at)] })),
  });
}

export function deleteCol(t: TableElement, at: number): TableElement {
  if (t.columns.length <= 1) return t;
  return fit({ ...t, columns: t.columns.filter((_, i) => i !== at), rows: t.rows.map((row) => ({ ...row, cells: row.cells.filter((_, i) => i !== at) })) });
}

export function distributeColumns(t: TableElement): TableElement {
  const w = t.width / t.columns.length;
  return { ...t, columns: t.columns.map(() => w) };
}

/** Escala columnas y filas al nuevo tamaño del marco (al redimensionar). */
export function scaleTable(t: TableElement, width: number, height: number): TableElement {
  const kx = width / (sum(t.columns) || width);
  const ky = height / (sum(t.rows.map((r) => r.height)) || height);
  return { ...t, width, height, columns: t.columns.map((c) => c * kx), rows: t.rows.map((r) => ({ ...r, height: r.height * ky })) };
}

/** Pega un rango (p. ej. desde Excel) a partir de una celda; crece si hace falta. */
export function pasteGrid(t: TableElement, r0: number, c0: number, grid: string[][]): TableElement {
  let out = t;
  const needRows = r0 + grid.length - out.rows.length;
  for (let i = 0; i < needRows; i++) out = insertRow(out, out.rows.length);
  const needCols = c0 + Math.max(...grid.map((g) => g.length)) - out.columns.length;
  for (let i = 0; i < needCols; i++) out = insertCol(out, out.columns.length);
  grid.forEach((row, ri) => row.forEach((val, ci) => { out = setCell(out, r0 + ri, c0 + ci, [paragraph(val)]); }));
  return out;
}

export function cellStyle(base: TextStyle, patch: Partial<TextStyle>, current: TextStyle | null): TextStyle {
  return { ...(current ?? base), ...patch };
}

export function tableElement(rows: number, cols: number, format: PageFormat, dark: boolean): TableElement {
  const wide = format.id === "wide-16x9";
  const width = wide ? Math.min(1500, 260 * cols) : Math.min(720, 140 * cols);
  const rowH = wide ? 72 : 30;
  return {
    id: newId("tbl"),
    name: "Tabla",
    x: (format.width - width) / 2,
    y: (format.height - rowH * rows) / 2,
    width,
    height: rowH * rows,
    rotation: 0,
    opacity: 1,
    locked: false,
    hidden: false,
    placeholder: null,
    type: "table",
    columns: Array.from({ length: cols }, () => width / cols),
    rows: Array.from({ length: rows }, (_, r) => ({ height: rowH, cells: Array.from({ length: cols }, (_, c) => emptyCell(r === 0 ? `Columna ${c + 1}` : "")) })),
    headerRows: 1,
    preset: dark ? "meor-dark" : "meor-rules",
    style: {
      typeStyle: "body", fontRole: null, fontFamily: null, fontSize: wide ? 24 : 12, fontWeight: null, italic: false,
      color: dark ? "token:white" : "token:navy", lineHeight: 1.3, letterSpacing: null, uppercase: null, align: "left",
    },
  };
}

/** Celda bajo un punto de la lámina (tabla sin rotación). */
export function cellAt(t: TableElement, x: number, y: number): { r: number; c: number } | null {
  const kx = t.width / (sum(t.columns) || 1);
  const ky = t.height / (sum(t.rows.map((r) => r.height)) || 1);
  let cx = t.x;
  let c = -1;
  for (let i = 0; i < t.columns.length; i++) {
    cx += t.columns[i] * kx;
    if (x <= cx) { c = i; break; }
  }
  let cy = t.y;
  let r = -1;
  for (let i = 0; i < t.rows.length; i++) {
    cy += t.rows[i].height * ky;
    if (y <= cy) { r = i; break; }
  }
  if (r < 0) r = t.rows.length - 1;
  if (c < 0) c = t.columns.length - 1;
  return { r, c };
}
