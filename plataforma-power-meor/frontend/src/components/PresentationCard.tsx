import { BookOpen, Copy, ExternalLink } from "lucide-react";
import type { CSSProperties, MouseEvent } from "react";
import { Link } from "react-router-dom";
import { unitOf, type PresentationSummary } from "../api/client";
import { useAreas } from "../library/useLibrary";
import { Avatar, FAMILY } from "../ui/cultura";
import { SlideThumb } from "./SlideThumb";

export function relative(iso: string) {
  const d = (Date.now() - new Date(iso).getTime()) / 1000;
  if (d < 60) return "hace un momento";
  if (d < 3600) return `hace ${Math.floor(d / 60)} min`;
  if (d < 86400) return `hace ${Math.floor(d / 3600)} h`;
  if (d < 86400 * 7) return `hace ${Math.floor(d / 86400)} d`;
  return new Intl.DateTimeFormat("es-MX", { dateStyle: "medium" }).format(new Date(iso));
}

const STATUS_LABEL = { borrador: "Borrador", final: "Final", archivada: "Archivada" } as const;

/** Barra de avance por área (reportes colaborativos). */
export function AreaProgress({ p, compact }: { p: NonNullable<PresentationSummary["progress"]>; compact?: boolean }) {
  const areas = useAreas();
  const pct = Math.round((p.listas / Math.max(1, p.total)) * 100);
  return (
    <div className={`area-progress ${compact ? "compact" : ""}`}>
      <div className="ap-bar" role="img" aria-label={`${p.listas} de ${p.total} láminas listas`}>
        {areas.filter((a) => p.areas[a.id]).map((a) => {
          const [done, total] = p.areas[a.id];
          const color = a.color.startsWith("token:") ? `var(--${a.color.slice(6)})` : a.color;
          return (
            <span key={a.id} className="ap-seg" style={{ flex: total, "--area": color } as CSSProperties} title={`${a.name}: ${done}/${total}`}>
              <i style={{ width: `${(done / total) * 100}%` }} />
            </span>
          );
        })}
      </div>
      <span className="ap-label">{p.listas}/{p.total} láminas listas · {pct} %</span>
    </div>
  );
}

export function PresentationCard({ p, onDuplicate }: { p: PresentationSummary; onDuplicate?: (p: PresentationSummary) => void }) {
  const fam = FAMILY[p.family] ?? FAMILY.libre;
  const unit = unitOf(p.family, p.slide_count);
  const dup = (e: MouseEvent) => {
    e.preventDefault();
    onDuplicate?.(p);
  };
  return (
    <Link to={`/p/${p.id}`} className="p-card" style={{ "--fam": fam.color, "--fam-soft": fam.soft } as CSSProperties}>
      <div className="thumb">
        {p.cover && <SlideThumb slide={p.cover.slide} format={p.cover.format} fontSetId={p.cover.fontSetId} />}
        <span className="fam-tag">{p.family === "reporte" && <BookOpen size={12} />}{fam.label}</span>
        <span className="card-actions">
          {onDuplicate && <button className="ca-btn" onClick={dup} title="Duplicar"><Copy size={15} /></button>}
          <span className="ca-btn" title="Abrir"><ExternalLink size={15} /></span>
        </span>
      </div>
      <div className="body">
        <h3>{p.title}</h3>
        <div className="meta">
          <span className={`status-pill s-${p.status}`}>{STATUS_LABEL[p.status]}</span>
          <span>{p.slide_count} {unit}</span>
          <span>· {p.language.toUpperCase()}</span>
          {p.folder && <span className="folder">· {p.folder}</span>}
        </div>
        {p.progress && <AreaProgress p={p.progress} compact />}
      </div>
      <div className="foot">
        <Avatar name={p.owner.display_name} seed={p.owner.email} size={24} />
        <span>{p.owner.display_name}</span>
        <span className="when">{relative(p.updated_at)}</span>
      </div>
    </Link>
  );
}
