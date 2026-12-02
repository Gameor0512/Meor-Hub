/* Gráficas: formato numérico, escalas, paleta de marca y lectura de datos pegados. */
import type { ChartElement, PageFormat } from "../model/document";
import { newId } from "./ops";

export type ChartType = ChartElement["chartType"];

export const CHART_TYPES: { id: ChartType; label: string }[] = [
  { id: "column", label: "Columnas" },
  { id: "stacked-column", label: "Columnas apiladas" },
  { id: "bar", label: "Barras horizontales" },
  { id: "line", label: "Líneas" },
  { id: "pie", label: "Pastel" },
  { id: "doughnut", label: "Dona" },
];

/** Orden de colores para series: navy primero, amarillo como acento. */
export const SERIES_PALETTE = ["token:navy", "token:yellow", "token:gray-500", "token:slate", "token:navy-600", "token:gray-300", "token:blue-corporate", "token:teal-deep"];
/** Sobre fondos navy: amarillo y blanco primero para que ninguna serie desaparezca. */
export const SERIES_PALETTE_DARK = ["token:yellow", "token:white", "token:gray-400", "token:gray-500", "token:navy-600", "token:yellow-600", "token:gray-300", "token:slate"];
export const SERIES_COLOR_OPTIONS = ["navy", "yellow", "gray-500", "slate", "navy-600", "gray-300", "blue-corporate", "teal-deep", "green-asg"];

export const NUMBER_FORMATS: { id: string; label: string }[] = [
  { id: "#,##0", label: "1,234" },
  { id: "#,##0.0", label: "1,234.5" },
  { id: "#,##0.00", label: "1,234.56" },
  { id: '#,##0" %"', label: "12 %" },
  { id: '#,##0.0" %"', label: "12.5 %" },
  { id: '"$"#,##0', label: "$1,234" },
  { id: '#,##0" m²"', label: "1,234 m²" },
];

/** Formato numérico estilo Excel simplificado: literales entre comillas, separador
    de miles con coma, decimales con ceros y % sin comillas (multiplica por 100). */
export function formatter(pattern: string): (v: number) => string {
  let prefix = "";
  let suffix = "";
  const core = pattern.replace(/"([^"]*)"/g, (_m, lit: string, offset: number) => {
    if (offset === 0) prefix += lit;
    else suffix += lit;
    return "";
  });
  const percent = /%\s*$/.test(core);
  const num = core.replace(/%/g, "");
  const decimals = (num.split(".")[1] ?? "").replace(/[^0#]/g, "").length;
  const grouping = num.includes(",");
  const nf = new Intl.NumberFormat("es-MX", { minimumFractionDigits: decimals, maximumFractionDigits: decimals, useGrouping: grouping });
  return (v: number) => `${prefix}${nf.format(percent ? v * 100 : v)}${percent ? "%" : ""}${suffix}`;
}

/** Interpreta números como se escriben en México: 1,234.5 · $1,234 · 12 % · 1,234 m². */
export function parseNumber(s: string): number | null {
  const t = s.replace(/[$\s%]|m²|ft²/g, "").replace(/,/g, "");
  if (t === "" || t === "-" || t === "—") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}

function niceNum(range: number, round: boolean): number {
  if (range <= 0) return 1;
  const exp = Math.floor(Math.log10(range));
  const f = range / 10 ** exp;
  let nf: number;
  if (round) nf = f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10;
  else nf = f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10;
  return nf * 10 ** exp;
}

/** Escala «bonita» para el eje de valores. */
export function niceScale(min: number, max: number, ticks = 5): { min: number; max: number; step: number } {
  if (min === max) max = min + 1;
  const range = niceNum(max - min, false);
  const step = niceNum(range / (ticks - 1), true);
  return { min: Math.floor(min / step) * step, max: Math.ceil(max / step) * step, step };
}

/** Lee un rango copiado de Excel (tabulaciones y saltos de línea). */
export function parseGrid(text: string): string[][] {
  const rows = text.replace(/\r/g, "").split("\n");
  while (rows.length && rows[rows.length - 1].trim() === "") rows.pop();
  return rows.map((r) => r.split("\t").map((c) => c.trim()));
}

export function isGrid(text: string): boolean {
  return text.includes("\t") || text.replace(/\r/g, "").trim().includes("\n");
}

/** Convierte un rango pegado en categorías y series. Primera columna = categorías;
    primera fila = nombres de serie si no es numérica. */
export function gridToChartData(grid: string[][]): Pick<ChartElement, "categories" | "series"> | null {
  if (!grid.length || grid[0].length < 2) return null;
  const firstRowNumeric = grid[0].slice(1).every((c) => parseNumber(c) !== null);
  const header = firstRowNumeric ? grid[0].slice(1).map((_, i) => `Serie ${i + 1}`) : grid[0].slice(1);
  const body = firstRowNumeric ? grid : grid.slice(1);
  if (!body.length) return null;
  return {
    categories: body.map((r) => r[0] ?? ""),
    series: header.map((name, i) => ({ name: name || `Serie ${i + 1}`, values: body.map((r) => parseNumber(r[i + 1] ?? "")), color: null })),
  };
}

export function chartElement(type: ChartType, format: PageFormat): ChartElement {
  const wide = format.id === "wide-16x9";
  const width = wide ? 1100 : 700;
  const height = wide ? 600 : 380;
  const pie = type === "pie" || type === "doughnut";
  return {
    id: newId("cht"),
    name: "Gráfica (datos de ejemplo)",
    x: (format.width - width) / 2,
    y: (format.height - height) / 2,
    width,
    height,
    rotation: 0,
    opacity: 1,
    locked: false,
    hidden: false,
    placeholder: null,
    type: "chart",
    chartType: type,
    categories: pie ? ["Manufactura", "Logística", "Comercio", "Otros"] : ["2023", "2024", "2025", "2026"],
    series: pie
      ? [{ name: "Participación", values: [45, 30, 15, 10], color: null }]
      : [{ name: "Serie 1", values: [40, 55, 62, 70], color: null }, ...(type === "stacked-column" || type === "line" ? [{ name: "Serie 2", values: [20, 25, 30, 32], color: null }] : [])],
    showLegend: pie || type === "stacked-column" || type === "line",
    showDataLabels: true,
    numberFormat: pie ? '#,##0" %"' : "#,##0",
    valueAxisTitle: null,
    categoryAxisTitle: null,
    source: null,
  };
}
