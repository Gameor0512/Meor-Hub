import { Plus, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type PresentationSummary } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { SlideThumb } from "../components/SlideThumb";
import { NewPresentationDialog } from "../components/NewPresentationDialog";

const FAMILY_LABEL = { comercial: "Comercial 16:9", ficha: "Ficha técnica", libre: "Libre 16:9" } as const;
const STATUS_BADGE = { borrador: "badge-muted", final: "badge-success", archivada: "badge-muted" } as const;

export function formatDate(iso: string) {
  return new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}

export function PresentationsPage() {
  const { can } = useAuth();
  const [items, setItems] = useState<PresentationSummary[] | null>(null);
  const [folders, setFolders] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [folder, setFolder] = useState("");
  const [family, setFamily] = useState("");
  const [mine, setMine] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (folder) params.set("folder", folder);
    if (family) params.set("family", family);
    if (mine) params.set("mine", "true");
    api
      .get<PresentationSummary[]>(`/api/presentations?${params}`)
      .then(setItems)
      .catch((e: Error) => setError(e.message));
    api.get<string[]>("/api/presentations/folders").then(setFolders).catch(() => {});
  }, [q, folder, family, mine]);

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load]);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <span className="eyebrow eyebrow-rule">Estudio</span>
          <h1>Presentaciones</h1>
          <p className="lead">Presentaciones comerciales y fichas técnicas con la identidad MEOR.</p>
        </div>
        <div className="actions">
          {can("editor") && (
            <button className="btn btn-primary" onClick={() => setCreating(true)}>
              <Plus size={16} /> Nueva presentación
            </button>
          )}
        </div>
      </div>

      <div className="toolbar">
        <div style={{ position: "relative" }} className="grow">
          <Search size={16} style={{ position: "absolute", left: 12, top: 12, color: "var(--gray-500)" }} />
          <input className="input" style={{ paddingLeft: 36, width: "100%" }} placeholder="Buscar por título o carpeta" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="select" value={folder} onChange={(e) => setFolder(e.target.value)} aria-label="Carpeta">
          <option value="">Todas las carpetas</option>
          {folders.map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
        <select className="select" value={family} onChange={(e) => setFamily(e.target.value)} aria-label="Familia">
          <option value="">Todas las familias</option>
          <option value="comercial">Comercial 16:9</option>
          <option value="ficha">Ficha técnica</option>
          <option value="libre">Libre</option>
        </select>
        <div className="segmented" role="group" aria-label="Propietario">
          <button className={!mine ? "on" : ""} onClick={() => setMine(false)}>
            TODAS
          </button>
          <button className={mine ? "on" : ""} onClick={() => setMine(true)}>
            MÍAS
          </button>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}
      {items && items.length === 0 && (
        <div className="empty">
          <h3>Aún no hay presentaciones</h3>
          <p>{can("editor") ? "Cree la primera a partir de una plantilla comercial o una ficha técnica." : "Cuando el equipo publique presentaciones aparecerán aquí."}</p>
        </div>
      )}
      <div className="grid-cards">
        {items?.map((p) => (
          <Link key={p.id} to={`/p/${p.id}`} className="p-card">
            <div className="thumb">{p.cover && <SlideThumb slide={p.cover.slide} format={p.cover.format} fontSetId={p.cover.fontSetId} maxHeight={150} />}</div>
            <div className="body">
              <div className="meta">
                <span className="badge">{FAMILY_LABEL[p.family]}</span>
                <span className="badge badge-muted">{p.language.toUpperCase()}</span>
                <span className={`badge ${STATUS_BADGE[p.status]}`}>{p.status}</span>
              </div>
              <h3>{p.title}</h3>
              <div className="meta">
                {p.slide_count} {p.slide_count === 1 ? (p.family === "ficha" ? "página" : "lámina") : p.family === "ficha" ? "páginas" : "láminas"}
                {p.folder && <> · {p.folder}</>}
              </div>
            </div>
            <div className="foot">
              <span>{p.owner.display_name}</span>
              <span>{formatDate(p.updated_at)}</span>
            </div>
          </Link>
        ))}
      </div>

      {creating && <NewPresentationDialog folders={folders} onClose={() => setCreating(false)} />}
    </div>
  );
}
