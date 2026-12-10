/* Tablero del reporte: áreas en filas y una tarjeta por lámina con su estado,
   responsable, fecha y comentarios. Quien administra aprueba desde aquí. */
import { ArrowLeft, CalendarClock, CheckCircle2, CopyPlus, MessageSquare, PencilLine, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type CSSProperties } from "react";
import { Link, useParams } from "react-router-dom";
import { api, slideLink, type Collab, type Presentation, type SlideStatus } from "../api/client";
import { SlideThumb } from "../components/SlideThumb";
import { useToast } from "../components/Toasts";
import { NewMonthDialog } from "../components/NewMonthDialog";
import { STATUS } from "../editor/panels/ReportPanel";
import { celebrate } from "../ui/cultura";
import { dueLabel } from "./PendingPage";
import { LoadError } from "../components/LoadError";
import "../styles/editor.css";

const cssColor = (token: string) => `var(--${token.replace("token:", "")})`;
const ORDER: SlideStatus[] = ["pendiente", "en-proceso", "lista", "aprobada"];

export function BoardPage() {
  const { id } = useParams<{ id: string }>();
  const toast = useToast();
  const [pres, setPres] = useState<Presentation | null>(null);
  const [collab, setCollab] = useState<Collab | null>(null);
  const [status, setStatus] = useState<"" | SlideStatus>("");
  const [onlyMine, setOnlyMine] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [monthDialog, setMonthDialog] = useState(false);

  const load = useCallback(() => {
    setPres(null);  // al cambiar de reporte no se muestran datos del anterior
    setCollab(null);
    Promise.all([api.get<Presentation>(`/api/presentations/${id}`), api.get<Collab>(`/api/presentations/${id}/collab`)])
      .then(([p, c]) => { setPres(p); setCollab(c); })
      .catch((e: Error) => setError(e.message));
  }, [id]);
  useEffect(load, [load]);

  const rows = useMemo(() => {
    if (!pres || !collab) return [];
    const slides = pres.document.slides.map((s, i) => ({ s, i }));
    return collab.areas
      .filter((a) => !onlyMine || collab.myAreas.includes(a.id))
      .map((a) => ({ area: a, cards: slides.filter(({ s }) => s.area === a.id && (!status || (s.status ?? "pendiente") === status)) }));
  }, [pres, collab, status, onlyMine]);

  async function approve(slideId: string) {
    if (!pres) return;
    setBusy(slideId);
    try {
      const p = await api.post<Presentation>(`/api/presentations/${pres.id}/slides/${slideId}/review`, { action: "aprobar", comment: null, revision: pres.revision });
      setPres(p);
      setCollab(await api.get<Collab>(`/api/presentations/${pres.id}/collab`));
      celebrate();
      toast("Lámina aprobada.");
    } catch (e) {
      toast((e as Error).message, "error");
      load();
    } finally {
      setBusy(null);
    }
  }

  if (error) return <LoadError message={error} />;
  if (!pres || !collab) return <div className="page"><p className="eyebrow">Cargando el tablero…</p></div>;

  const totals = collab.areas.reduce((t, a) => {
    ORDER.forEach((k) => (t[k] += a.counts[k] ?? 0));
    t.total += a.counts.total;
    return t;
  }, { pendiente: 0, "en-proceso": 0, lista: 0, aprobada: 0, total: 0 } as Record<SlideStatus | "total", number>);
  const done = totals.lista + totals.aprobada;
  const pct = totals.total ? Math.round((100 * done) / totals.total) : 0;

  return (
    <div className="page board">
      <div className="bd-head">
        <Link to="/pendientes" className="icon-btn" title="Volver a Mis pendientes"><ArrowLeft size={18} /></Link>
        <div className="grow">
          <span className="eyebrow">Tablero del reporte{collab.periodLabel ? ` · ${collab.periodLabel}` : ""}</span>
          <h1>{pres.title}</h1>
        </div>
        {collab.canManage && <button className="btn btn-outline" onClick={() => setMonthDialog(true)}><CopyPlus size={16} /> Siguiente mes</button>}
        <Link to={`/p/${pres.id}?panel=reporte`} className="btn btn-primary"><PencilLine size={16} /> Abrir en el editor</Link>
      </div>

      <div className="bd-progress">
        <div className="bd-pct"><strong>{pct} %</strong><span>{done} de {totals.total} láminas listas · {totals.aprobada} aprobadas</span></div>
        <div className="bd-bar">
          {(["aprobada", "lista", "en-proceso", "pendiente"] as SlideStatus[]).map((k) =>
            totals[k] ? <i key={k} style={{ width: `${(100 * totals[k]) / Math.max(1, totals.total)}%`, background: STATUS[k].color }} title={`${STATUS[k].label}: ${totals[k]}`} /> : null)}
        </div>
      </div>

      <div className="bd-filters">
        <div className="chips">
          <button className={`chip ${status === "" ? "on" : ""}`} onClick={() => setStatus("")}>Todas {totals.total}</button>
          {ORDER.map((k) => (
            <button key={k} className={`chip ${status === k ? "on" : ""}`} style={{ "--chip": STATUS[k].color } as CSSProperties} onClick={() => setStatus(status === k ? "" : k)}>
              <i className="chip-dot" />{STATUS[k].label} {totals[k]}
            </button>
          ))}
        </div>
        {collab.myAreas.length > 0 && (
          <label className="bd-mine"><input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} /> Solo mis áreas</label>
        )}
      </div>

      {rows.map(({ area: a, cards }) => {
        const doneA = a.counts.lista + a.counts.aprobada;
        return (
          <section key={a.id} className={`bd-area ${collab.myAreas.includes(a.id) ? "mine" : ""}`} style={{ "--area": cssColor(a.color) } as CSSProperties}>
            <header>
              <div className="bd-area-name">
                <strong>{a.num} · {a.name}</strong>
                {collab.myAreas.includes(a.id) && <span className="badge">Mi área</span>}
              </div>
              <span className="bd-meta"><Users size={14} /> {a.assignees.length ? a.assignees.map((u) => u.display_name).join(", ") : "Sin responsable"}</span>
              <span className={`bd-meta ${a.overdue ? "late" : ""}`}><CalendarClock size={14} /> {dueLabel(a.due, a.overdue)}</span>
              <span className="bd-meta">{doneA}/{a.counts.total} listas</span>
              {a.openComments > 0 && <span className="bd-meta late"><MessageSquare size={14} /> {a.openComments} abiertos</span>}
            </header>
            {cards.length === 0 ? <p className="muted-note">Sin láminas en este filtro.</p> : (
              <div className="bd-cards">
                {cards.map(({ s, i }) => {
                  const st = (s.status ?? "pendiente") as SlideStatus;
                  const open = collab.openBySlide[s.id] ?? 0;
                  return (
                    <div key={s.id} className="bd-card">
                      <Link to={slideLink(pres.id, i)} className="bd-thumb" title="Abrir la lámina">
                        <SlideThumb slide={s} format={pres.document.format} fontSetId={pres.document.fontSetId} folio={i + 1} />
                        <span className="slide-chip" style={{ "--st": STATUS[st].color } as CSSProperties}>{st === "lista" ? "Lista" : STATUS[st].label}</span>
                        {open > 0 && <span className="slide-comments">{open}</span>}
                      </Link>
                      <div className="bd-card-foot">
                        <span><b>{String(i + 1).padStart(2, "0")}</b> {s.name ?? `Lámina ${i + 1}`}</span>
                        {collab.canManage && st === "lista" && (
                          <button className="btn btn-accent btn-xs" disabled={busy !== null} onClick={() => approve(s.id)}><CheckCircle2 size={13} /> Aprobar</button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        );
      })}
      {monthDialog && <NewMonthDialog presentationId={pres.id} period={collab.period} onClose={() => setMonthDialog(false)} />}
    </div>
  );
}
