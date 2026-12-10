import { BarChart3, ChevronDown, Grid3x3, Image, Redo2, Shapes, Square, Stamp, Table, Type, Undo2 } from "lucide-react";
import { CHART_TYPES, type ChartType } from "./chartOps";
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { LogoElement } from "../model/document";
import { LOGO_VARIANTS, SHAPE_PRESETS, TEXT_PRESETS, type ShapePreset, type TextPreset } from "./factories";

function Menu({ label, icon, disabled, children }: { label: string; icon: ReactNode; disabled?: boolean; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [open]);
  return (
    <div className="menu" ref={ref}>
      <button className="btn btn-ghost btn-sm" disabled={disabled} onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        {icon} {label} <ChevronDown size={12} />
      </button>
      {open && <div className="menu-pop" role="menu">{children(() => setOpen(false))}</div>}
    </div>
  );
}

export const ZOOMS = [
  { id: "fit", label: "Ajustar" },
  { id: "0.5", label: "50 %" },
  { id: "0.75", label: "75 %" },
  { id: "1", label: "100 %" },
];

export function InsertBar(p: {
  editable: boolean;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  onText: (k: TextPreset) => void;
  onShape: (k: ShapePreset) => void;
  onLogo: (v: LogoElement["variant"]) => void;
  onImage: () => void;
  onImagePlaceholder: () => void;
  onIcons: () => void;
  onTable: (rows: number, cols: number) => void;
  onChart: (type: ChartType) => void;
  showGuides: boolean;
  onGuides: (v: boolean) => void;
  zoom: string;
  onZoom: (z: string) => void;
  /** Modo «Mi área»: solo texto, imagen, tabla y gráfica. */
  simple?: boolean;
}) {
  const dis = !p.editable;
  return (
    <div className="insert-bar">
      <button className="icon-btn" disabled={dis || !p.canUndo} onClick={p.onUndo} title="Deshacer (Ctrl+Z)"><Undo2 size={16} /></button>
      <button className="icon-btn" disabled={dis || !p.canRedo} onClick={p.onRedo} title="Rehacer (Ctrl+Y)"><Redo2 size={16} /></button>
      <span className="bar-sep" />
      <Menu label="Texto" icon={<Type size={14} />} disabled={dis}>
        {(close) => TEXT_PRESETS.map((t) => (
          <button key={t.id} role="menuitem" onClick={() => { p.onText(t.id); close(); }}>{t.label}</button>
        ))}
      </Menu>
      {!p.simple && (
      <Menu label="Forma" icon={<Square size={14} />} disabled={dis}>
        {(close) => SHAPE_PRESETS.map((s) => (
          <button key={s.id} role="menuitem" onClick={() => { p.onShape(s.id); close(); }}>{s.label}</button>
        ))}
      </Menu>
      )}
      <Menu label="Imagen" icon={<Image size={14} />} disabled={dis}>
        {(close) => (
          <>
            <button role="menuitem" onClick={() => { p.onImage(); close(); }}>Subir o elegir imagen</button>
            <button role="menuitem" onClick={() => { p.onImagePlaceholder(); close(); }}>Espacio para fotografía</button>
          </>
        )}
      </Menu>
      <Menu label="Tabla" icon={<Table size={14} />} disabled={dis}>
        {(close) => <TableSizePicker onPick={(r, c) => { p.onTable(r, c); close(); }} />}
      </Menu>
      <Menu label="Gráfica" icon={<BarChart3 size={14} />} disabled={dis}>
        {(close) => CHART_TYPES.map((t) => (
          <button key={t.id} role="menuitem" onClick={() => { p.onChart(t.id); close(); }}>{t.label}</button>
        ))}
      </Menu>
      {!p.simple && (<>
      <button className="btn btn-ghost btn-sm" disabled={dis} onClick={p.onIcons}><Shapes size={14} /> Ícono</button>
      <Menu label="Logotipo" icon={<Stamp size={14} />} disabled={dis}>
        {(close) => LOGO_VARIANTS.map((l) => (
          <button key={l.id} role="menuitem" onClick={() => { p.onLogo(l.id); close(); }}>{l.label}</button>
        ))}
      </Menu>
      </>)}
      <span className="bar-grow" />
      <button className={`icon-btn ${p.showGuides ? "toggled" : ""}`} onClick={() => p.onGuides(!p.showGuides)} title="Márgenes y centros" aria-pressed={p.showGuides}>
        <Grid3x3 size={16} />
      </button>
      <select className="select zoom-select" value={p.zoom} onChange={(e) => p.onZoom(e.target.value)} aria-label="Zoom">
        {ZOOMS.map((z) => (
          <option key={z.id} value={z.id}>{z.label}</option>
        ))}
      </select>
    </div>
  );
}

function TableSizePicker({ onPick }: { onPick: (rows: number, cols: number) => void }) {
  const [hover, setHover] = useState<[number, number]>([3, 3]);
  return (
    <div className="size-picker">
      <div className="size-grid" onMouseLeave={() => setHover([3, 3])}>
        {Array.from({ length: 8 }, (_, r) =>
          Array.from({ length: 6 }, (_, c) => (
            <button
              key={r + "-" + c}
              className={r < hover[0] && c < hover[1] ? "on" : ""}
              onMouseEnter={() => setHover([r + 1, c + 1])}
              onClick={() => onPick(r + 1, c + 1)}
              aria-label={(r + 1) + " filas por " + (c + 1) + " columnas"}
            />
          )),
        )}
      </div>
      <span>{hover[0]} filas × {hover[1]} columnas</span>
    </div>
  );
}
