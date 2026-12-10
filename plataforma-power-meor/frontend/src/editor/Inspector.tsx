import {
  AlignCenterHorizontal,
  AlignCenterVertical,
  AlignEndHorizontal,
  AlignEndVertical,
  AlignHorizontalDistributeCenter,
  AlignStartHorizontal,
  AlignStartVertical,
  AlignVerticalDistributeCenter,
  ArrowDownToLine,
  ArrowUpToLine,
  ChevronDown,
  ChevronUp,
  Copy,
  Eye,
  EyeOff,
  ImagePlus,
  Lock,
  Trash2,
  Type,
  Unlock,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { resolveColor, useBrand } from "../brand/BrandContext";
import {
  ELEMENT_LABEL,
  type ChartElement,
  type ImageElement,
  type PageFormat,
  type ShapeElement,
  type Slide,
  type SlideElement,
  type TableElement,
  type TextElement,
  type TextStyle,
} from "../model/document";
import { CHART_TYPES, NUMBER_FORMATS, SERIES_COLOR_OPTIONS, SERIES_PALETTE, type ChartType } from "./chartOps";
import { LOGO_VARIANTS } from "./factories";
import { useAreas } from "../library/useLibrary";
import { cellStyle, deleteCol, deleteRow, distributeColumns, insertCol, insertRow, mapCells } from "./tableOps";
import { yellowCoverage, type AlignMode, type LayerMove } from "./ops";

const TEXT_COLORS = ["navy", "navy-deep", "white", "yellow", "yellow-600", "gray-700", "gray-600", "gray-500", "gray-400", "slate"];
const FILL_COLORS = ["navy", "navy-deep", "navy-700", "navy-600", "white", "gray-50", "gray-100", "gray-200", "gray-300", "yellow", "slate", "blue-corporate", "teal-deep", "green-asg"];
const ICON_COLORS = ["yellow"];
const BG_COLORS = ["white", "gray-50", "navy", "navy-deep", "navy-700"];

const TYPE_STYLES: { id: TextStyle["typeStyle"]; label: string }[] = [
  { id: "display", label: "Display" },
  { id: "h1", label: "Título (H1)" },
  { id: "h2", label: "Subtítulo (H2)" },
  { id: "h3", label: "Encabezado (H3)" },
  { id: "lead", label: "Entrada" },
  { id: "body", label: "Texto" },
  { id: "caption", label: "Nota" },
  { id: "eyebrow", label: "Eyebrow" },
  { id: "stat", label: "Cifra" },
  { id: "numeral-l", label: "Cifra grande" },
  { id: "numeral-xl", label: "Cifra hero" },
  { id: "folio", label: "Folio" },
];

interface Props {
  slide: Slide;
  selected: SlideElement[];
  format: PageFormat;
  editable: boolean;
  canEditLocked: boolean;
  /** Quien colabora por área no cambia el área de la lámina. */
  areaLocked?: boolean;
  unit: string;
  onElements: (ids: string[], fn: (e: SlideElement) => SlideElement, coalesce?: string) => void;
  onSlide: (fn: (s: Slide) => Slide, coalesce?: string) => void;
  onAlign: (mode: AlignMode) => void;
  onDistribute: (axis: "h" | "v") => void;
  onReorder: (mode: LayerMove) => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onEditText: (id: string) => void;
  onPickImage: (id: string) => void;
  selectedCell: { r: number; c: number } | null;
  onEditCell: (cell: { id: string; r: number; c: number }) => void;
  onEditChart: (id: string) => void;
}

export function Inspector(p: Props) {
  if (p.selected.length === 0) return <SlideInspector {...p} />;
  if (p.selected.length > 1) return <MultiInspector {...p} />;
  return <ElementInspector {...p} el={p.selected[0]} />;
}

// ---------------------------------------------------------------------------
// Controles
// ---------------------------------------------------------------------------

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="insp-section">
      <h4>{title}</h4>
      {children}
    </section>
  );
}

function NumberField({ label, value, onCommit, step = 1, min, max, suffix, disabled, placeholder }: {
  label: string;
  value: number | null;
  onCommit: (v: number | null) => void;
  step?: number;
  min?: number;
  max?: number;
  suffix?: string;
  disabled?: boolean;
  placeholder?: string;
}) {
  const [v, setV] = useState(value === null ? "" : String(round(value)));
  useEffect(() => setV(value === null ? "" : String(round(value))), [value]);
  const commit = () => {
    if (v.trim() === "") return onCommit(null);
    let n = Number(v);
    if (Number.isNaN(n)) return setV(value === null ? "" : String(round(value)));
    if (min !== undefined) n = Math.max(min, n);
    if (max !== undefined) n = Math.min(max, n);
    if (n !== value) onCommit(n);
  };
  return (
    <label className="num-field">
      <span>{label}</span>
      <input
        type="number"
        step={step}
        value={v}
        disabled={disabled}
        placeholder={placeholder}
        onChange={(e) => setV(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
      />
      {suffix && <em>{suffix}</em>}
    </label>
  );
}

function Swatches({ options, value, onChange, disabled, allowNone }: {
  options: string[];
  value: string | null;
  onChange: (token: string | null) => void;
  disabled?: boolean;
  allowNone?: boolean;
}) {
  const { theme } = useBrand();
  return (
    <div className="swatch-row">
      {allowNone && (
        <button type="button" disabled={disabled} className={`sw-btn none ${value === null ? "on" : ""}`} onClick={() => onChange(null)} title="Sin color" />
      )}
      {options.map((t) => (
        <button
          type="button"
          key={t}
          disabled={disabled}
          className={`sw-btn ${value === `token:${t}` ? "on" : ""}`}
          style={{ background: resolveColor(theme, `token:${t}`) }}
          title={theme?.colors[t]?.label ?? t}
          onClick={() => onChange(`token:${t}`)}
        />
      ))}
    </div>
  );
}

function Seg<T extends string>({ value, options, onChange, disabled }: { value: T; options: { id: T; label: ReactNode; title?: string }[]; onChange: (v: T) => void; disabled?: boolean }) {
  return (
    <div className="segmented seg-sm">
      {options.map((o) => (
        <button key={o.id} type="button" disabled={disabled} title={o.title} className={value === o.id ? "on" : ""} onClick={() => onChange(o.id)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

function AlignTools({ onAlign, disabled }: { onAlign: (m: AlignMode) => void; disabled: boolean }) {
  const b = (m: AlignMode, icon: ReactNode, title: string) => (
    <button className="icon-btn" disabled={disabled} title={title} onClick={() => onAlign(m)}>
      {icon}
    </button>
  );
  return (
    <div className="tool-row">
      {b("left", <AlignStartVertical size={16} />, "Alinear a la izquierda")}
      {b("hcenter", <AlignCenterVertical size={16} />, "Centrar horizontalmente")}
      {b("right", <AlignEndVertical size={16} />, "Alinear a la derecha")}
      {b("top", <AlignStartHorizontal size={16} />, "Alinear arriba")}
      {b("vcenter", <AlignCenterHorizontal size={16} />, "Centrar verticalmente")}
      {b("bottom", <AlignEndHorizontal size={16} />, "Alinear abajo")}
    </div>
  );
}

function LayerTools({ onReorder, disabled }: { onReorder: (m: LayerMove) => void; disabled: boolean }) {
  return (
    <div className="tool-row">
      <button className="icon-btn" disabled={disabled} title="Traer al frente (Ctrl+Shift+])" onClick={() => onReorder("front")}><ArrowUpToLine size={16} /></button>
      <button className="icon-btn" disabled={disabled} title="Traer adelante (Ctrl+])" onClick={() => onReorder("forward")}><ChevronUp size={16} /></button>
      <button className="icon-btn" disabled={disabled} title="Enviar atrás (Ctrl+[)" onClick={() => onReorder("backward")}><ChevronDown size={16} /></button>
      <button className="icon-btn" disabled={disabled} title="Enviar al fondo (Ctrl+Shift+[)" onClick={() => onReorder("back")}><ArrowDownToLine size={16} /></button>
    </div>
  );
}

// ---------------------------------------------------------------------------

function SlideInspector({ slide, format, editable, unit, onSlide, areaLocked }: Props) {
  const { accentExceptions } = useBrand();
  const areas = useAreas();
  const exception = slide.layoutId ? accentExceptions.get(slide.layoutId) : undefined;
  const coverage = yellowCoverage(slide, { x: 0, y: 0, width: format.width, height: format.height });
  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">{unit}</span>
        <h3 className="panel-title">{slide.name ?? "Sin nombre"}</h3>
      </div>
      {(slide.area || areas.length > 0) && (
        <Section title="Área y avance">
          <select className="select" disabled={!editable || areaLocked} value={slide.area ?? ""}
            onChange={(e) => onSlide((s) => ({ ...s, area: e.target.value || null, status: e.target.value ? s.status ?? "pendiente" : null }))}>
            <option value="">Sin área asignada</option>
            {areas.map((a) => <option key={a.id} value={a.id}>{a.num} · {a.name}</option>)}
          </select>
          {slide.area && slide.status === "aprobada" && <div className="lint ok">Aprobada por quien revisa el reporte.</div>}
          {slide.area && slide.status !== "aprobada" && (
            <Seg value={slide.status ?? "pendiente"} disabled={!editable} onChange={(v) => onSlide((s) => ({ ...s, status: v }))} options={[
              { id: "pendiente", label: "Pendiente" }, { id: "en-proceso", label: "En proceso" }, { id: "lista", label: "Lista" },
            ]} />
          )}
          {slide.area && <p className="muted-note">{areas.find((a) => a.id === slide.area)?.description}</p>}
        </Section>
      )}
      <Section title="Fondo">
        <Swatches options={BG_COLORS} value={slide.background.color} disabled={!editable} onChange={(t) => t && onSlide((s) => ({ ...s, background: { ...s.background, color: t } }))} />
      </Section>
      <Section title="Reglas de marca">
        <div className={`lint ${coverage > 0.05 && !exception ? "warn" : "ok"}`}>
          Amarillo: {(coverage * 100).toFixed(1)} % de la {unit}{" "}
          {coverage <= 0.05 ? "· dentro del 5 %" : exception ? "· uso de amarillo aprobado para este diseño" : "· supera el 5 % recomendado"}
        </div>
        {coverage > 0.05 && exception && <p className="muted-note">{exception}</p>}
        {slide.layoutId && <p className="muted-note" title={slide.layoutId}>Diseño de la biblioteca oficial MEOR.</p>}
      </Section>
      <label className="field">
        <span>Nombre</span>
        <input className="input" disabled={!editable} value={slide.name ?? ""} onChange={(e) => onSlide((s) => ({ ...s, name: e.target.value || null }), `slide-name:${slide.id}`)} />
      </label>
      <label className="field">
        <span>Notas del orador</span>
        <textarea className="textarea" disabled={!editable} value={slide.notes} onChange={(e) => onSlide((s) => ({ ...s, notes: e.target.value }), `notes:${slide.id}`)} />
      </label>
      <p className="muted-note">Doble clic en un texto para editarlo. Shift + clic, o arrastre desde la zona gris o el fondo, para seleccionar varios. Alt al arrastrar desactiva el imán. Atajos: Ctrl+Z, Ctrl+Y, Ctrl+C, Ctrl+V, Ctrl+D, Supr, flechas (Shift = 10 px), Ctrl+[ y Ctrl+] para capas.</p>
    </div>
  );
}

function MultiInspector({ selected, editable, canEditLocked, onAlign, onDistribute, onReorder, onDuplicate, onDelete }: Props) {
  const free = selected.filter((e) => !e.locked || canEditLocked);
  const dis = !editable || free.length === 0;
  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">Selección</span>
        <h3 className="panel-title">{selected.length} elementos</h3>
        {free.length < selected.length && <p className="muted-note" style={{ marginTop: 6 }}>{selected.length - free.length} bloqueados por Marca no se modifican.</p>}
      </div>
      <Section title="Alinear entre sí">
        <AlignTools onAlign={onAlign} disabled={dis} />
      </Section>
      <Section title="Distribuir">
        <div className="tool-row">
          <button className="icon-btn" disabled={dis || free.length < 3} title="Distribuir horizontalmente" onClick={() => onDistribute("h")}><AlignHorizontalDistributeCenter size={16} /></button>
          <button className="icon-btn" disabled={dis || free.length < 3} title="Distribuir verticalmente" onClick={() => onDistribute("v")}><AlignVerticalDistributeCenter size={16} /></button>
          <span className="muted-note">Requiere 3 o más.</span>
        </div>
      </Section>
      <Section title="Capas">
        <LayerTools onReorder={onReorder} disabled={dis} />
      </Section>
      <div className="tool-row">
        <button className="btn btn-outline btn-sm" disabled={!editable} onClick={onDuplicate}><Copy size={14} /> Duplicar</button>
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={onDelete}><Trash2 size={14} /> Eliminar</button>
      </div>
    </div>
  );
}

function ElementInspector(p: Props & { el: SlideElement }) {
  const { el, editable, canEditLocked } = p;
  const dis = !editable || (el.locked && !canEditLocked);
  const set = (patch: Partial<SlideElement>) => p.onElements([el.id], (e) => ({ ...e, ...patch }) as SlideElement);

  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">{ELEMENT_LABEL[el.type]}</span>
        <input className="name-field" disabled={dis} value={el.name ?? ""} placeholder={el.id} onChange={(e) => p.onElements([el.id], (x) => ({ ...x, name: e.target.value || null }), `name:${el.id}`)} aria-label="Nombre del elemento" />
      </div>

      <div className="tool-row">
        {canEditLocked ? (
          <button className="btn btn-ghost btn-sm" disabled={!editable} onClick={() => set({ locked: !el.locked })} title="Solo Marca y Admin">
            {el.locked ? <><Unlock size={14} /> Desbloquear</> : <><Lock size={14} /> Bloquear</>}
          </button>
        ) : (
          el.locked && <span className="badge badge-accent"><Lock size={11} style={{ marginRight: 4 }} /> Bloqueado por Marca</span>
        )}
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => set({ hidden: !el.hidden })}>
          {el.hidden ? <><Eye size={14} /> Mostrar</> : <><EyeOff size={14} /> Ocultar</>}
        </button>
      </div>

      <Section title="Posición y tamaño">
        <div className="num-grid">
          <NumberField label="X" value={el.x} disabled={dis} onCommit={(v) => set({ x: v ?? 0 })} />
          <NumberField label="Y" value={el.y} disabled={dis} onCommit={(v) => set({ y: v ?? 0 })} />
          <NumberField label="An" value={el.width} min={1} disabled={dis} onCommit={(v) => set({ width: v ?? el.width })} />
          <NumberField label="Al" value={el.height} min={1} disabled={dis} onCommit={(v) => set({ height: v ?? el.height })} />
          <NumberField label="Giro" value={el.rotation} min={-360} max={360} suffix="°" disabled={dis} onCommit={(v) => set({ rotation: v ?? 0 })} />
          <NumberField label="Opac." value={Math.round(el.opacity * 100)} min={0} max={100} suffix="%" disabled={dis} onCommit={(v) => set({ opacity: (v ?? 100) / 100 })} />
        </div>
        <span className="sub-label">Alinear a la {p.unit}</span>
        <AlignTools onAlign={p.onAlign} disabled={dis} />
      </Section>

      {el.type === "text" && <TextSection el={el} dis={dis} p={p} />}
      {el.type === "shape" && <ShapeSection el={el} dis={dis} p={p} />}
      {el.type === "image" && <ImageSection el={el} dis={dis} p={p} />}
      {el.type === "table" && <TableSection el={el} dis={dis} p={p} />}
      {el.type === "chart" && <ChartSection el={el} dis={dis} p={p} />}
      {el.type === "icon" && (
        <Section title="Ícono">
          <span className="sub-label">Color</span>
          <Swatches options={ICON_COLORS} value={el.color} disabled={dis} onChange={(t) => t && set({ color: t } as Partial<SlideElement>)} />
          <span className="sub-label">Grosor de trazo</span>
          <Seg
            value={String(el.strokeWidth)}
            disabled={dis}
            options={["1.5", "2", "2.5", "3"].map((v) => ({ id: v, label: v }))}
            onChange={(v) => set({ strokeWidth: Number(v) } as Partial<SlideElement>)}
          />
          <p className="muted-note">Regla de marca: el contorno de los íconos siempre es amarillo, sobre fondo claro u oscuro.</p>
        </Section>
      )}
      {el.type === "logo" && (
        <Section title="Logotipo">
          <select
            className="select"
            disabled={dis}
            value={el.variant}
            onChange={(e) => {
              const v = LOGO_VARIANTS.find((l) => l.id === e.target.value)!;
              set({ variant: v.id, height: el.width / v.ratio } as Partial<SlideElement>);
            }}
          >
            {LOGO_VARIANTS.map((v) => (
              <option key={v.id} value={v.id}>{v.label}</option>
            ))}
          </select>
          <p className="muted-note">El logotipo no se recolorea ni se deforma: siempre conserva su proporción.</p>
        </Section>
      )}

      <Section title="Capas">
        <LayerTools onReorder={p.onReorder} disabled={dis} />
      </Section>
      <div className="tool-row">
        <button className="btn btn-outline btn-sm" disabled={!editable} onClick={p.onDuplicate}><Copy size={14} /> Duplicar</button>
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={p.onDelete}><Trash2 size={14} /> Eliminar</button>
      </div>
    </div>
  );
}

function TableSection({ el, dis, p }: { el: TableElement; dis: boolean; p: Props }) {
  const [scope, setScope] = useState<"celda" | "fila" | "columna">("celda");
  const upd = (fn: (t: TableElement) => TableElement, key?: string) => p.onElements([el.id], (e) => fn(e as TableElement) as SlideElement, key);
  const cell = p.selectedCell && p.selectedCell.r < el.rows.length && p.selectedCell.c < el.columns.length ? p.selectedCell : null;
  const r = cell?.r ?? el.rows.length - 1;
  const c = cell?.c ?? el.columns.length - 1;
  const pick = (ri: number, ci: number) => (scope === "celda" ? ri === r && ci === c : scope === "fila" ? ri === r : ci === c);
  const cur = cell ? el.rows[cell.r].cells[cell.c] : null;
  return (
    <Section title="Tabla">
      <button className="btn btn-outline btn-sm" disabled={dis} onClick={() => p.onEditCell({ id: el.id, r: cell?.r ?? 0, c: cell?.c ?? 0 })}>
        <Type size={14} /> Editar celda
      </button>
      <p className="muted-note">Doble clic en una celda para escribir; Tab pasa a la siguiente. Pegue un rango de Excel dentro de una celda para llenar la tabla.</p>
      <span className="sub-label">Estilo</span>
      <Seg value={el.preset} disabled={dis} onChange={(v) => upd((t) => ({ ...t, preset: v }))} options={[
        { id: "meor-rules", label: "Líneas" }, { id: "meor-dark", label: "Navy" }, { id: "meor-plain", label: "Sin líneas" },
      ]} />
      <span className="sub-label">Filas de encabezado</span>
      <Seg value={String(el.headerRows)} disabled={dis} onChange={(v) => upd((t) => ({ ...t, headerRows: Math.min(Number(v), t.rows.length) }))} options={[
        { id: "0", label: "0" }, { id: "1", label: "1" }, { id: "2", label: "2" },
      ]} />
      <div className="num-grid">
        <NumberField label="Tam." value={el.style.fontSize} min={6} max={120} disabled={dis} onCommit={(v) => upd((t) => ({ ...t, style: { ...t.style, fontSize: v } }))} />
        <NumberField label="Filas" value={el.rows.length} disabled onCommit={() => {}} />
      </div>
      <span className="sub-label">Color del texto</span>
      <Swatches options={TEXT_COLORS} value={el.style.color} disabled={dis} onChange={(t) => t && upd((x) => ({ ...x, style: { ...x.style, color: t } }))} />
      <span className="sub-label">{cell ? "Filas · fila " + (r + 1) : "Filas"}</span>
      <div className="tool-row">
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => upd((t) => insertRow(t, cell ? r : t.rows.length))}>+ Arriba</button>
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => upd((t) => insertRow(t, r + 1))}>+ Abajo</button>
        <button className="btn btn-ghost btn-sm" disabled={dis || el.rows.length <= 1} onClick={() => upd((t) => deleteRow(t, r))}>Eliminar</button>
      </div>
      <span className="sub-label">{cell ? "Columnas · columna " + (c + 1) : "Columnas"}</span>
      <div className="tool-row">
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => upd((t) => insertCol(t, cell ? c : t.columns.length))}>+ Izq.</button>
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => upd((t) => insertCol(t, c + 1))}>+ Der.</button>
        <button className="btn btn-ghost btn-sm" disabled={dis || el.columns.length <= 1} onClick={() => upd((t) => deleteCol(t, c))}>Eliminar</button>
        <button className="btn btn-ghost btn-sm" disabled={dis} onClick={() => upd(distributeColumns)}>Repartir anchos</button>
      </div>
      {cell && cur && (
        <>
          <span className="sub-label">{"Formato · fila " + (r + 1) + ", columna " + (c + 1)}</span>
          <Seg value={scope} onChange={setScope} options={[{ id: "celda", label: "Celda" }, { id: "fila", label: "Fila" }, { id: "columna", label: "Columna" }]} />
          <span className="sub-label">Relleno</span>
          <Swatches options={FILL_COLORS} value={cur.fill?.color ?? null} allowNone disabled={dis}
            onChange={(t) => upd((x) => mapCells(x, pick, (k) => ({ ...k, fill: t ? { color: t, opacity: 1 } : null })))} />
          <div className="tool-row">
            <Seg value={cur.style?.align ?? el.style.align} disabled={dis} onChange={(v) => upd((x) => mapCells(x, pick, (k) => ({ ...k, style: cellStyle(x.style, { align: v }, k.style) })))} options={[
              { id: "left", label: "Izq." }, { id: "center", label: "Centro" }, { id: "right", label: "Der." },
            ]} />
            <button className={"btn btn-sm " + (cur.style?.fontWeight === 700 ? "btn-primary" : "btn-ghost")} disabled={dis}
              onClick={() => upd((x) => mapCells(x, pick, (k) => ({ ...k, style: cellStyle(x.style, { fontWeight: cur.style?.fontWeight === 700 ? null : 700 }, k.style) })))}>
              Negrita
            </button>
          </div>
          <span className="sub-label">Color del texto de la selección</span>
          <Swatches options={TEXT_COLORS} value={cur.style?.color ?? null} disabled={dis}
            onChange={(t) => t && upd((x) => mapCells(x, pick, (k) => ({ ...k, style: cellStyle(x.style, { color: t }, k.style) })))} />
        </>
      )}
    </Section>
  );
}

function ChartSection({ el, dis, p }: { el: ChartElement; dis: boolean; p: Props }) {
  const set = (patch: Partial<ChartElement>, key?: string) => p.onElements([el.id], (e) => ({ ...e, ...patch }) as SlideElement, key);
  const pie = el.chartType === "pie" || el.chartType === "doughnut";
  return (
    <Section title="Gráfica">
      <button className="btn btn-primary btn-sm" disabled={dis} onClick={() => p.onEditChart(el.id)}>Editar datos…</button>
      {!el.source && <div className="lint warn">Sin fuente. Indique de dónde vienen los datos; la plataforma no inventa cifras.</div>}
      <span className="sub-label">Tipo</span>
      <select className="select" disabled={dis} value={el.chartType} onChange={(e) => set({ chartType: e.target.value as ChartType })}>
        {CHART_TYPES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
      </select>
      <span className="sub-label">Formato numérico</span>
      <select className="select" disabled={dis} value={el.numberFormat} onChange={(e) => set({ numberFormat: e.target.value })}>
        {NUMBER_FORMATS.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
        {!NUMBER_FORMATS.some((f) => f.id === el.numberFormat) && <option value={el.numberFormat}>{el.numberFormat}</option>}
      </select>
      {!pie && (
        <>
          <span className="sub-label">Color por serie</span>
          {el.series.map((s, i) => (
            <div key={i} className="series-row">
              <span title={s.name}>{s.name}</span>
              <Swatches options={SERIES_COLOR_OPTIONS} value={s.color ?? SERIES_PALETTE[i % SERIES_PALETTE.length]} disabled={dis}
                onChange={(t) => set({ series: el.series.map((x, j) => (j === i ? { ...x, color: t } : x)) })} />
            </div>
          ))}
        </>
      )}
      <div className="tool-row">
        <label className="check"><input type="checkbox" disabled={dis} checked={el.showLegend} onChange={(e) => set({ showLegend: e.target.checked })} /> Leyenda</label>
        <label className="check"><input type="checkbox" disabled={dis} checked={el.showDataLabels} onChange={(e) => set({ showDataLabels: e.target.checked })} /> Etiquetas de datos</label>
      </div>
      {!pie && (
        <>
          <label className="field"><span>Título del eje de valores</span>
            <input className="input" disabled={dis} value={el.valueAxisTitle ?? ""} onChange={(e) => set({ valueAxisTitle: e.target.value || null }, "vat:" + el.id)} /></label>
          <label className="field"><span>Título del eje de categorías</span>
            <input className="input" disabled={dis} value={el.categoryAxisTitle ?? ""} onChange={(e) => set({ categoryAxisTitle: e.target.value || null }, "cat:" + el.id)} /></label>
        </>
      )}
      <label className="field"><span>Fuente</span>
        <input className="input" disabled={dis} value={el.source ?? ""} placeholder="Ej. CBRE, 3T 2026" onChange={(e) => set({ source: e.target.value || null }, "src:" + el.id)} /></label>
    </Section>
  );
}

function TextSection({ el, dis, p }: { el: TextElement; dis: boolean; p: Props }) {
  const { theme } = useBrand();
  const st = (patch: Partial<TextStyle>) => p.onElements([el.id], (e) => ({ ...e, style: { ...(e as TextElement).style, ...patch } }) as SlideElement);
  const spec = theme?.typeScales[p.format.id]?.[el.style.typeStyle];
  return (
    <Section title="Texto">
      <button className="btn btn-outline btn-sm" disabled={dis} onClick={() => p.onEditText(el.id)}>
        <Type size={14} /> Editar texto
      </button>
      <span className="sub-label">Estilo</span>
      <select className="select" disabled={dis} value={el.style.typeStyle} onChange={(e) => st({ typeStyle: e.target.value as TextStyle["typeStyle"], fontSize: null, lineHeight: null, letterSpacing: null, uppercase: null, fontWeight: null })}>
        {TYPE_STYLES.map((t) => (
          <option key={t.id} value={t.id}>{t.label}</option>
        ))}
      </select>
      <span className="sub-label">Color</span>
      <Swatches options={TEXT_COLORS} value={el.style.color} disabled={dis} onChange={(t) => t && st({ color: t })} />
      <div className="num-grid">
        <NumberField label="Tam." value={el.style.fontSize} placeholder={String(spec?.size ?? "")} min={4} max={1000} disabled={dis} onCommit={(v) => st({ fontSize: v })} />
        <NumberField label="Interl." value={el.style.lineHeight} placeholder={String(spec?.lineHeight ?? "")} step={0.05} min={0.6} max={3} disabled={dis} onCommit={(v) => st({ lineHeight: v })} />
        <NumberField label="Track." value={el.style.letterSpacing} placeholder={String(spec?.letterSpacing ?? "")} step={0.01} min={-0.1} max={0.5} suffix="em" disabled={dis} onCommit={(v) => st({ letterSpacing: v })} />
        <label className="num-field">
          <span>Peso</span>
          <select disabled={dis} value={el.style.fontWeight ?? ""} onChange={(e) => st({ fontWeight: e.target.value ? Number(e.target.value) : null })}>
            <option value="">Tema</option>
            <option value="400">Regular</option>
            <option value="500">Medium</option>
            <option value="700">Bold</option>
            <option value="900">Black</option>
          </select>
        </label>
      </div>
      <span className="sub-label">Alineación</span>
      <div className="tool-row">
        <Seg value={el.style.align} disabled={dis} onChange={(v) => st({ align: v })} options={[
          { id: "left", label: "Izq." }, { id: "center", label: "Centro" }, { id: "right", label: "Der." }, { id: "justify", label: "Just." },
        ]} />
      </div>
      <div className="tool-row">
        <Seg value={el.verticalAlign} disabled={dis} onChange={(v) => p.onElements([el.id], (e) => ({ ...e, verticalAlign: v }) as SlideElement)} options={[
          { id: "top", label: "Arriba" }, { id: "middle", label: "Medio" }, { id: "bottom", label: "Abajo" },
        ]} />
      </div>
      <label className="check">
        <input type="checkbox" disabled={dis} checked={el.style.uppercase ?? spec?.uppercase ?? false} onChange={(e) => st({ uppercase: e.target.checked })} />
        Mayúsculas
      </label>
      <span className="sub-label">Fondo del cuadro</span>
      <Swatches options={FILL_COLORS} value={el.fill?.color ?? null} allowNone disabled={dis} onChange={(t) => p.onElements([el.id], (e) => ({ ...e, fill: t ? { color: t, opacity: 1 } : null }) as SlideElement)} />
      {el.fill && (
        <NumberField label="Margen" value={el.padding} min={0} max={200} disabled={dis} onCommit={(v) => p.onElements([el.id], (e) => ({ ...e, padding: v ?? 0 }) as SlideElement)} />
      )}
    </Section>
  );
}

function ShapeSection({ el, dis, p }: { el: ShapeElement; dis: boolean; p: Props }) {
  const set = (patch: Partial<ShapeElement>) => p.onElements([el.id], (e) => ({ ...e, ...patch }) as SlideElement);
  return (
    <Section title="Forma">
      <select className="select" disabled={dis} value={el.shape} onChange={(e) => set({ shape: e.target.value as ShapeElement["shape"] })}>
        <option value="rect">Rectángulo</option>
        <option value="ellipse">Elipse</option>
        <option value="line">Línea</option>
        <option value="triangle">Triángulo</option>
        <option value="parallelogram">Paralelogramo</option>
        <option value="chevron">Chevrón</option>
      </select>
      {el.shape !== "line" && (
        <>
          <span className="sub-label">Relleno</span>
          <Swatches options={FILL_COLORS} value={el.fill?.color ?? null} allowNone disabled={dis} onChange={(t) => set({ fill: t ? { color: t, opacity: el.fill?.opacity ?? 1 } : null })} />
          {el.fill && (
            <NumberField label="Opac." value={Math.round(el.fill.opacity * 100)} min={0} max={100} suffix="%" disabled={dis} onCommit={(v) => set({ fill: { ...el.fill!, opacity: (v ?? 100) / 100 } })} />
          )}
        </>
      )}
      <span className="sub-label">{el.shape === "line" ? "Trazo" : "Borde"}</span>
      <Swatches options={FILL_COLORS} value={el.stroke?.color ?? null} allowNone={el.shape !== "line"} disabled={dis} onChange={(t) => set({ stroke: t ? { color: t, width: el.stroke?.width ?? 1, dash: el.stroke?.dash ?? "solid", opacity: 1 } : null })} />
      {el.stroke && (
        <div className="num-grid">
          <NumberField label="Grosor" value={el.stroke.width} min={0.5} max={40} step={0.5} disabled={dis} onCommit={(v) => set({ stroke: { ...el.stroke!, width: v ?? 1 } })} />
          <label className="num-field">
            <span>Tipo</span>
            <select disabled={dis} value={el.stroke.dash} onChange={(e) => set({ stroke: { ...el.stroke!, dash: e.target.value as "solid" | "dash" | "dot" } })}>
              <option value="solid">Continuo</option>
              <option value="dash">Guiones</option>
              <option value="dot">Puntos</option>
            </select>
          </label>
        </div>
      )}
      <div className="tool-row">
        <label className="check"><input type="checkbox" disabled={dis} checked={el.flipH} onChange={(e) => set({ flipH: e.target.checked })} /> Voltear horizontal</label>
        <label className="check"><input type="checkbox" disabled={dis} checked={el.flipV} onChange={(e) => set({ flipV: e.target.checked })} /> Voltear vertical</label>
      </div>
    </Section>
  );
}

function ImageSection({ el, dis, p }: { el: ImageElement; dis: boolean; p: Props }) {
  const set = (patch: Partial<ImageElement>) => p.onElements([el.id], (e) => ({ ...e, ...patch }) as SlideElement);
  const crop = el.crop ?? { left: 0, top: 0, right: 0, bottom: 0 };
  const setCrop = (k: keyof typeof crop, v: number) => {
    const next = { ...crop, [k]: Math.max(0, Math.min(0.45, v / 100)) };
    const empty = !next.left && !next.top && !next.right && !next.bottom;
    set({ crop: empty ? null : next });
  };
  return (
    <Section title="Imagen">
      <button className="btn btn-outline btn-sm" disabled={dis} onClick={() => p.onPickImage(el.id)}>
        <ImagePlus size={14} /> {el.assetId ? "Reemplazar imagen" : "Elegir fotografía"}
      </button>
      {el.placeholder && !el.assetId && <p className="muted-note">{el.placeholder}</p>}
      <span className="sub-label">Ajuste</span>
      <Seg value={el.fit} disabled={dis} onChange={(v) => set({ fit: v })} options={[
        { id: "cover", label: "Cubrir" }, { id: "contain", label: "Contener" }, { id: "fill", label: "Estirar" },
      ]} />
      {el.assetId && el.naturalWidth ? (
        <>
          <span className="sub-label">Recorte</span>
          <div className="num-grid">
            <NumberField label="Izq." value={Math.round(crop.left * 100)} min={0} max={45} suffix="%" disabled={dis} onCommit={(v) => setCrop("left", v ?? 0)} />
            <NumberField label="Der." value={Math.round(crop.right * 100)} min={0} max={45} suffix="%" disabled={dis} onCommit={(v) => setCrop("right", v ?? 0)} />
            <NumberField label="Arriba" value={Math.round(crop.top * 100)} min={0} max={45} suffix="%" disabled={dis} onCommit={(v) => setCrop("top", v ?? 0)} />
            <NumberField label="Abajo" value={Math.round(crop.bottom * 100)} min={0} max={45} suffix="%" disabled={dis} onCommit={(v) => setCrop("bottom", v ?? 0)} />
          </div>
          <button
            className="btn btn-ghost btn-sm"
            disabled={dis}
            onClick={() => {
              const visW = el.naturalWidth! * (1 - crop.left - crop.right);
              const visH = el.naturalHeight! * (1 - crop.top - crop.bottom);
              set({ height: (el.width * visH) / visW });
            }}
          >
            Ajustar marco a la imagen
          </button>
        </>
      ) : null}
      <span className="sub-label">Velo para texto encima</span>
      <Seg
        value={el.scrim ? String(Math.round(el.scrim.opacity * 100)) : "0"}
        disabled={dis}
        onChange={(v) => set({ scrim: v === "0" ? null : { color: "token:navy-deep", opacity: Number(v) / 100 } })}
        options={[{ id: "0", label: "No" }, { id: "35", label: "35 %" }, { id: "60", label: "60 %" }]}
      />
      <label className="field">
        <span>Texto alternativo</span>
        <input className="input" disabled={dis} value={el.alt ?? ""} placeholder="Describa la imagen" onChange={(e) => p.onElements([el.id], (x) => ({ ...x, alt: e.target.value || null }) as SlideElement, `alt:${el.id}`)} />
      </label>
    </Section>
  );
}

const round = (v: number) => Math.round(v * 100) / 100;
