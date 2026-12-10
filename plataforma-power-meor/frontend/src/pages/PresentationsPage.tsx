import { LayoutGrid, List, Plus, Search } from "lucide-react";
import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { api, type Presentation, type PresentationSummary, unitOf } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useCreate } from "../components/AppShell";
import { AreaProgress, PresentationCard, relative } from "../components/PresentationCard";
import { useToast } from "../components/Toasts";
import { FAMILY, PageBanner } from "../ui/cultura";

export function formatDate(iso: string) {
  return new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}

function readView(): "grid" | "list" {
  try {
    return localStorage.getItem("pm.view") === "list" ? "list" : "grid";
  } catch {
    return "grid";
  }
}

export function PresentationsPage() {
  const { can } = useAuth();
  const create = useCreate();
  const toast = useToast();
  const [items, setItems] = useState<PresentationSummary[] | null>(null);
  const [folders, setFolders] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [folder, setFolder] = useState("");
  const [family, setFamily] = useState("");
  const [mine, setMine] = useState(false);
  const [view, setView] = useState<"grid" | "list">(readView);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (folder) params.set("folder", folder);
    if (family) params.set("family", family);
    if (mine) params.set("mine", "true");
    api.get<PresentationSummary[]>(`/api/presentations?${params}`).then(setItems).catch((e: Error) => setError(e.message));
    api.get<string[]>("/api/presentations/folders").then(setFolders).catch(() => {});
  }, [q, folder, family, mine]);

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [load]);

  const setV = (v: "grid" | "list") => {
    setView(v);
    try {
      localStorage.setItem("pm.view", v);
    } catch {
      /* solo esta sesión */
    }
  };

  async function duplicate(p: PresentationSummary) {
    await api.post<Presentation>(`/api/presentations/${p.id}/duplicate`);
    toast(`Se duplicó «${p.title}».`);
    load();
  }

  return (
    <div className="page">
      <PageBanner
        section="presentaciones"
        eyebrow="Estudio"
        title="Presentaciones"
        lead={items ? `${items.length} ${items.length === 1 ? "presentación" : "presentaciones"} del equipo. Abra una o empiece desde una plantilla.` : "Cargando…"}
        actions={can("editor") && <button className="btn btn-accent btn-lg" onClick={() => create()}><Plus size={18} /> Nueva presentación</button>}
      />

      <div className="filters">
        <div className="search-box">
          <Search size={18} />
          <input placeholder="Buscar por título o carpeta" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="chips" role="group" aria-label="Tipo">
          {[["", "Todas"], ["comercial", "Comercial"], ["ficha", "Ficha"], ["reporte", "Reporte mensual"], ["onepager", "One Pager"]].map(([id, label]) => (
            <button key={id} className={`chip ${family === id ? "on" : ""}`} style={id ? ({ "--chip": FAMILY[id].color } as CSSProperties) : undefined} onClick={() => setFamily(id)}>
              {id && <i className="chip-dot" />}{label}
            </button>
          ))}
        </div>
        <select className="select" value={folder} onChange={(e) => setFolder(e.target.value)} aria-label="Carpeta">
          <option value="">Todas las carpetas</option>
          {folders.map((f) => <option key={f}>{f}</option>)}
        </select>
        <div className="segmented" role="group" aria-label="Propietario">
          <button className={!mine ? "on" : ""} onClick={() => setMine(false)}>Todas</button>
          <button className={mine ? "on" : ""} onClick={() => setMine(true)}>Mías</button>
        </div>
        <div className="segmented icon-seg" role="group" aria-label="Vista">
          <button className={view === "grid" ? "on" : ""} onClick={() => setV("grid")} title="Tarjetas"><LayoutGrid size={16} /></button>
          <button className={view === "list" ? "on" : ""} onClick={() => setV("list")} title="Lista"><List size={16} /></button>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}
      {!items && <div className="grid-cards">{Array.from({ length: 6 }, (_, i) => <div key={i} className="p-card skeleton" />)}</div>}
      {items && items.length === 0 && (
        <div className="empty">
          <h3>Nada por aquí todavía</h3>
          <p>{can("editor") ? "Cree la primera presentación desde una plantilla comercial, una ficha técnica o un reporte mensual." : "Cuando el equipo publique presentaciones aparecerán aquí."}</p>
          {can("editor") && <button className="btn btn-primary" onClick={() => create()}><Plus size={16} /> Crear presentación</button>}
        </div>
      )}

      {items && view === "grid" && (
        <div className="grid-cards">
          {items.map((p, i) => (
            <div key={p.id} className="reveal" style={{ animationDelay: `${Math.min(i, 12) * 35}ms` }}>
              <PresentationCard p={p} onDuplicate={can("editor") ? duplicate : undefined} />
            </div>
          ))}
        </div>
      )}

      {items && view === "list" && items.length > 0 && (
        <div className="list-table" role="table">
          <div className="lt-row lt-head" role="row">
            <span>Título</span><span>Tipo</span><span>Avance</span><span>Propietario</span><span>Actualizada</span>
          </div>
          {items.map((p) => (
            <Link key={p.id} to={`/p/${p.id}`} className="lt-row" role="row" style={{ "--fam": FAMILY[p.family]?.color } as CSSProperties}>
              <span className="lt-title"><i className="lt-dot" />{p.title}{p.folder && <small>{p.folder}</small>}</span>
              <span>{FAMILY[p.family]?.label}</span>
              <span>{p.progress ? <AreaProgress p={p.progress} compact /> : `${p.slide_count} ${unitOf(p.family, p.slide_count, true)}`}</span>
              <span>{p.owner.display_name}</span>
              <span>{relative(p.updated_at)}</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
