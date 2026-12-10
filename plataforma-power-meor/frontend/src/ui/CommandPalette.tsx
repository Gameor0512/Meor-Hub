import { ArrowRight, BookOpen, FileText, Home, LayoutTemplate, Palette, Plus, Presentation, Search, Shapes } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, type PresentationSummary, type Family } from "../api/client";
import { FAMILY } from "./cultura";

interface Item {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: ReactNode;
  color?: string;
  run: () => void;
}

/** Buscador y lanzador (Ctrl+K): presentaciones, secciones y acciones rápidas. */
export function CommandPalette({ open, onClose, onCreate }: { open: boolean; onClose: () => void; onCreate: (family: Family) => void }) {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [items, setItems] = useState<PresentationSummary[]>([]);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setQ("");
    setActive(0);
    api.get<PresentationSummary[]>("/api/presentations").then(setItems).catch(() => setItems([]));
    setTimeout(() => input.current?.focus(), 20);
  }, [open]);

  const all = useMemo<Item[]>(() => {
    const go = (path: string) => () => { nav(path); onClose(); };
    const create = (f: Family) => () => { onClose(); onCreate(f); };
    const base: Item[] = [
      { id: "n-c", group: "Crear", label: "Nueva presentación comercial", hint: "16:9", icon: <Plus size={16} />, color: FAMILY.comercial.color, run: create("comercial") },
      { id: "n-f", group: "Crear", label: "Nueva ficha técnica", hint: "Carta", icon: <Plus size={16} />, color: FAMILY.ficha.color, run: create("ficha") },
      { id: "n-r", group: "Crear", label: "Nuevo reporte mensual a inversionistas", hint: "Colaborativo", icon: <Plus size={16} />, color: FAMILY.reporte.color, run: create("reporte") },
      { id: "n-o", group: "Crear", label: "Nuevo One Pager para inversionistas", hint: "Carta", icon: <Plus size={16} />, color: FAMILY.onepager.color, run: create("onepager") },
      { id: "g-i", group: "Ir a", label: "Inicio", icon: <Home size={16} />, run: go("/") },
      { id: "g-p", group: "Ir a", label: "Presentaciones", icon: <Presentation size={16} />, run: go("/presentaciones") },
      { id: "g-t", group: "Ir a", label: "Plantillas", icon: <LayoutTemplate size={16} />, run: go("/biblioteca/plantillas") },
      { id: "g-c", group: "Ir a", label: "Íconos MEOR", icon: <Shapes size={16} />, run: go("/biblioteca/iconos") },
      { id: "g-m", group: "Ir a", label: "Marca y colores", icon: <Palette size={16} />, run: go("/biblioteca/marca") },
    ];
    const docs: Item[] = items.map((p) => ({
      id: p.id, group: "Presentaciones", label: p.title, hint: `${FAMILY[p.family]?.label ?? p.family}${p.folder ? " · " + p.folder : ""}`,
      icon: p.family === "reporte" ? <BookOpen size={16} /> : <FileText size={16} />, color: FAMILY[p.family]?.color, run: go(`/p/${p.id}`),
    }));
    const t = q.trim().toLowerCase();
    const list = [...base, ...docs];
    return t ? list.filter((i) => i.label.toLowerCase().includes(t) || i.hint?.toLowerCase().includes(t)) : [...base, ...docs.slice(0, 6)];
  }, [items, q, nav, onClose, onCreate]);

  if (!open) return null;

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, all.length - 1)); }
    if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    if (e.key === "Enter") { e.preventDefault(); all[active]?.run(); }
    if (e.key === "Escape") onClose();
  };

  let lastGroup = "";
  return (
    <div className="scrim palette-scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="palette" role="dialog" aria-modal aria-label="Buscar o crear">
        <div className="palette-input">
          <Search size={18} />
          <input ref={input} value={q} onChange={(e) => { setQ(e.target.value); setActive(0); }} onKeyDown={onKey} placeholder="Buscar presentaciones, ir a una sección o crear…" />
          <kbd>Esc</kbd>
        </div>
        <ul className="palette-list" role="listbox">
          {all.length === 0 && <li className="palette-empty">Sin resultados para «{q}».</li>}
          {all.map((it, i) => {
            const header = it.group !== lastGroup ? <li key={`h-${it.group}`} className="palette-group">{it.group}</li> : null;
            lastGroup = it.group;
            return [
              header,
              <li key={it.id} role="option" aria-selected={i === active}>
                <button className={`palette-item ${i === active ? "on" : ""}`} onMouseEnter={() => setActive(i)} onClick={it.run}>
                  <span className="pi-icon" style={{ background: it.color ?? "var(--ink-100)", color: it.color ? "#fff" : "var(--ink-800)" }}>{it.icon}</span>
                  <span className="pi-label">{it.label}</span>
                  {it.hint && <span className="pi-hint">{it.hint}</span>}
                  <ArrowRight size={14} className="pi-go" />
                </button>
              </li>,
            ];
          })}
        </ul>
        <div className="palette-foot"><kbd>↑</kbd><kbd>↓</kbd> moverse · <kbd>Enter</kbd> abrir · <kbd>Ctrl</kbd>+<kbd>K</kbd> en cualquier pantalla</div>
      </div>
    </div>
  );
}
