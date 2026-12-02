import { Eye, EyeOff, Image, Lock, Shapes, Square, Table, BarChart3, Type, Stamp } from "lucide-react";
import type { ReactNode } from "react";
import { ELEMENT_LABEL, type Slide, type SlideElement } from "../model/document";
import { els } from "./ops";

const ICON: Record<SlideElement["type"], ReactNode> = {
  text: <Type size={14} />,
  image: <Image size={14} />,
  shape: <Square size={14} />,
  icon: <Shapes size={14} />,
  logo: <Stamp size={14} />,
  table: <Table size={14} />,
  chart: <BarChart3 size={14} />,
};

function label(e: SlideElement) {
  if (e.name) return e.name;
  if (e.type === "text") return e.paragraphs.map((p) => p.runs.map((r) => r.text).join("")).join(" ").slice(0, 40) || "Texto vacío";
  return ELEMENT_LABEL[e.type];
}

export function LayersPanel({ slide, selection, onSelect, onToggleHidden, editable, canEditLocked }: {
  slide: Slide;
  selection: string[];
  onSelect: (ids: string[]) => void;
  onToggleHidden: (id: string) => void;
  editable: boolean;
  canEditLocked: boolean;
}) {
  const list = [...els(slide)].reverse();
  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">Capas</span>
        <p className="muted-note" style={{ marginTop: 6 }}>Arriba lo que queda al frente. Shift + clic para seleccionar varias.</p>
      </div>
      {list.length === 0 && <p className="muted-note">La lámina no tiene elementos.</p>}
      <ol className="layer-list">
        {list.map((e) => {
          const on = selection.includes(e.id);
          return (
            <li key={e.id} className={`layer ${on ? "on" : ""} ${e.hidden ? "is-hidden" : ""}`}>
              <button
                className="layer-main"
                onClick={(ev) => onSelect(ev.shiftKey ? (on ? selection.filter((x) => x !== e.id) : [...selection, e.id]) : [e.id])}
              >
                <span className="layer-ico">{ICON[e.type]}</span>
                <span className="layer-name">{label(e)}</span>
                {e.locked && <Lock size={12} className="layer-lock" />}
              </button>
              <button
                className="icon-btn"
                disabled={!editable || (e.locked && !canEditLocked)}
                title={e.hidden ? "Mostrar" : "Ocultar"}
                onClick={() => onToggleHidden(e.id)}
              >
                {e.hidden ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
