import { Plus, Trash2 } from "lucide-react";
import { useState, type ClipboardEvent } from "react";
import type { ChartElement } from "../model/document";
import { CHART_TYPES, formatter, gridToChartData, isGrid, NUMBER_FORMATS, parseGrid, parseNumber, type ChartType } from "./chartOps";

interface Draft {
  chartType: ChartType;
  numberFormat: string;
  source: string;
  categories: string[];
  series: { name: string; values: string[]; color: string | null }[];
}

const fmtRaw = (v: number | null) => (v === null ? "" : String(v));

/** Hoja de datos de la gráfica. La plataforma no inventa cifras: todo valor viene de quien edita. */
export function ChartDataDialog({ el, onSave, onClose }: { el: ChartElement; onSave: (patch: Partial<ChartElement>) => void; onClose: () => void }) {
  const [d, setD] = useState<Draft>({
    chartType: el.chartType,
    numberFormat: el.numberFormat,
    source: el.source ?? "",
    categories: [...el.categories],
    series: el.series.map((s) => ({ name: s.name, values: s.values.map(fmtRaw), color: s.color ?? null })),
  });
  const [notice, setNotice] = useState<string | null>(null);
  const pie = d.chartType === "pie" || d.chartType === "doughnut";
  const invalid = new Set<string>();
  d.series.forEach((s, si) => s.values.forEach((v, ci) => v.trim() !== "" && parseNumber(v) === null && invalid.add(`${si}-${ci}`)));

  const setCat = (i: number, v: string) => setD({ ...d, categories: d.categories.map((c, j) => (j === i ? v : c)) });
  const setVal = (si: number, ci: number, v: string) =>
    setD({ ...d, series: d.series.map((s, j) => (j === si ? { ...s, values: s.values.map((x, k) => (k === ci ? v : x)) } : s)) });
  const setName = (si: number, v: string) => setD({ ...d, series: d.series.map((s, j) => (j === si ? { ...s, name: v } : s)) });
  const addRow = () => setD({ ...d, categories: [...d.categories, ""], series: d.series.map((s) => ({ ...s, values: [...s.values, ""] })) });
  const delRow = (i: number) =>
    d.categories.length > 1 && setD({ ...d, categories: d.categories.filter((_, j) => j !== i), series: d.series.map((s) => ({ ...s, values: s.values.filter((_, j) => j !== i) })) });
  const addSeries = () => setD({ ...d, series: [...d.series, { name: `Serie ${d.series.length + 1}`, values: d.categories.map(() => ""), color: null }] });
  const delSeries = (i: number) => d.series.length > 1 && setD({ ...d, series: d.series.filter((_, j) => j !== i) });

  const onPaste = (e: ClipboardEvent<HTMLInputElement>) => {
    const text = e.clipboardData.getData("text/plain");
    if (!isGrid(text)) return;
    e.preventDefault();
    const data = gridToChartData(parseGrid(text));
    if (!data) return setNotice("No se reconoció el rango. Copie categorías en la primera columna y series en las siguientes.");
    setD({ ...d, categories: data.categories, series: data.series.map((s) => ({ name: s.name, values: s.values.map(fmtRaw), color: null })) });
    setNotice(`Se pegaron ${data.categories.length} categorías y ${data.series.length} series.`);
  };

  const save = () => {
    onSave({
      chartType: d.chartType,
      numberFormat: d.numberFormat,
      source: d.source.trim() || null,
      categories: d.categories,
      series: d.series.map((s, i) => ({ name: s.name || `Serie ${i + 1}`, values: s.values.map((v) => parseNumber(v)), color: s.color })),
      showLegend: pie ? true : el.showLegend || d.series.length > 1,
    });
  };

  const preview = formatter(d.numberFormat)(1234.5);

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog dialog-wide" role="dialog" aria-modal aria-labelledby="cd-title">
        <header>
          <span className="eyebrow">Gráfica</span>
          <h2 id="cd-title">Datos de la gráfica</h2>
        </header>
        <div className="content">
          <div className="chart-form">
            <label className="field">
              <span>Tipo</span>
              <select className="select" value={d.chartType} onChange={(e) => setD({ ...d, chartType: e.target.value as ChartType })}>
                {CHART_TYPES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
              </select>
            </label>
            <label className="field">
              <span>Formato numérico</span>
              <select className="select" value={d.numberFormat} onChange={(e) => setD({ ...d, numberFormat: e.target.value })}>
                {NUMBER_FORMATS.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
                {!NUMBER_FORMATS.some((f) => f.id === d.numberFormat) && <option value={d.numberFormat}>{d.numberFormat}</option>}
              </select>
            </label>
            <label className="field grow">
              <span>Fuente de los datos</span>
              <input className="input" value={d.source} onChange={(e) => setD({ ...d, source: e.target.value })} placeholder="Ej. CBRE, reporte industrial 3T 2026" />
            </label>
          </div>
          <div className="notice">
            Pegue un rango de Excel en cualquier celda: categorías en la primera columna y una serie por columna. Ejemplo de formato: {preview}.
            {pie && " Pastel y dona usan solo la primera serie."}
          </div>
          {notice && <div className="lint ok">{notice}</div>}
          {!d.source.trim() && <div className="lint warn">Indique la fuente. La plataforma no inventa cifras: los valores deben venir de un dato verificado.</div>}

          <div className="sheet-wrap">
            <table className="sheet">
              <thead>
                <tr>
                  <th className="corner">Categoría</th>
                  {d.series.map((s, si) => (
                    <th key={si} className={pie && si > 0 ? "muted" : ""}>
                      <div className="sheet-head">
                        <input value={s.name} onChange={(e) => setName(si, e.target.value)} onPaste={onPaste} aria-label={`Nombre de la serie ${si + 1}`} />
                        <button className="icon-btn" title="Eliminar serie" disabled={d.series.length <= 1} onClick={() => delSeries(si)}><Trash2 size={13} /></button>
                      </div>
                    </th>
                  ))}
                  <th className="add">
                    <button className="btn btn-ghost btn-sm" onClick={addSeries}><Plus size={13} /> Serie</button>
                  </th>
                </tr>
              </thead>
              <tbody>
                {d.categories.map((cat, ci) => (
                  <tr key={ci}>
                    <td className="cat">
                      <input value={cat} onChange={(e) => setCat(ci, e.target.value)} onPaste={onPaste} aria-label={`Categoría ${ci + 1}`} />
                    </td>
                    {d.series.map((s, si) => (
                      <td key={si} className={`${invalid.has(`${si}-${ci}`) ? "bad" : ""} ${pie && si > 0 ? "muted" : ""}`}>
                        <input value={s.values[ci] ?? ""} onChange={(e) => setVal(si, ci, e.target.value)} onPaste={onPaste} inputMode="decimal" aria-label={`${s.name}, ${cat}`} />
                      </td>
                    ))}
                    <td className="add">
                      <button className="icon-btn" title="Eliminar fila" disabled={d.categories.length <= 1} onClick={() => delRow(ci)}><Trash2 size={13} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <button className="btn btn-ghost btn-sm" onClick={addRow}><Plus size={13} /> Categoría</button>
          </div>
          {invalid.size > 0 && <div className="lint warn">Hay {invalid.size} valores que no son números. Corríjalos o déjelos vacíos.</div>}
        </div>
        <footer>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn btn-primary" disabled={invalid.size > 0} onClick={save}>Aplicar</button>
        </footer>
      </div>
    </div>
  );
}
