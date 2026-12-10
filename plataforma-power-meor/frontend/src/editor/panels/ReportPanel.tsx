/* Reporte mensual colaborativo: periodo, avance, revisión de la lámina actual,
   comentarios y responsables por área. */
import { CalendarDays, Check, CheckCircle2, ClipboardList, CopyPlus, MessageSquare, RotateCcw, Send, Undo2, UserPlus } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type CSSProperties } from "react";

import { api, type Collab, type CollabArea, type Presentation, type SlideComment, type SlideStatus, type User } from "../../api/client";
import { relative } from "../../components/PresentationCard";
import { useToast } from "../../components/Toasts";
import type { Slide } from "../../model/document";
import { celebrate } from "../../ui/cultura";
import { NewMonthDialog } from "../../components/NewMonthDialog";

export const STATUS: Record<SlideStatus, { label: string; color: string }> = {
  pendiente: { label: "Pendiente", color: "var(--ink-200)" },
  "en-proceso": { label: "En proceso", color: "var(--c-ambar)" },
  lista: { label: "Lista para revisión", color: "var(--c-aqua)" },
  aprobada: { label: "Aprobada", color: "var(--success)" },
};
const ORDER: SlideStatus[] = ["aprobada", "lista", "en-proceso", "pendiente"];
const cssColor = (token: string) => `var(--${token.replace("token:", "")})`;
const initials = (u: User) => u.display_name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();


function Bar({ counts, total }: { counts: Partial<Record<SlideStatus, number>>; total: number }) {
  return (
    <div className="rp-bar" aria-hidden>
      {ORDER.map((k) => (counts[k] ? <i key={k} style={{ width: `${(100 * (counts[k] ?? 0)) / Math.max(1, total)}%`, background: STATUS[k].color }} /> : null))}
    </div>
  );
}

export function ReportPanel(p: {
  pres: Presentation;
  slide: Slide;
  slideEditable: boolean;
  areaFilter: string;
  onFilterArea: (id: string) => void;
  onStatus: (s: SlideStatus) => void;
  /** Aprobar o devolver: guarda antes, llama a la API y recarga el documento. */
  onReview: (action: "aprobar" | "devolver", comment: string) => Promise<void>;
  onCollab: (c: Collab) => void;
}) {
  const { pres, slide } = p;
  const toast = useToast();
  const [collab, setCollab] = useState<Collab | null>(null);
  const [comments, setComments] = useState<SlideComment[]>([]);
  const [draft, setDraft] = useState("");
  const [returning, setReturning] = useState(false);
  const [returnNote, setReturnNote] = useState("");
  const [assigning, setAssigning] = useState<string | null>(null);
  const [users, setUsers] = useState<User[] | null>(null);
  const [userQ, setUserQ] = useState("");
  const [monthDialog, setMonthDialog] = useState(false);
  const [busy, setBusy] = useState(false);

  const publish = useCallback((c: Collab) => { setCollab(c); p.onCollab(c); }, [p.onCollab]); // eslint-disable-line react-hooks/exhaustive-deps
  const loadCollab = useCallback(() => api.get<Collab>(`/api/presentations/${pres.id}/collab`).then(publish), [pres.id, publish]);
  const loadComments = useCallback(
    () => api.get<SlideComment[]>(`/api/presentations/${pres.id}/comments?slideId=${encodeURIComponent(slide.id)}`).then(setComments),
    [pres.id, slide.id],
  );
  useEffect(() => { void loadCollab(); }, [loadCollab, pres.revision]);
  useEffect(() => { void loadComments(); setReturning(false); setReturnNote(""); }, [loadComments]);

  const area = collab?.areas.find((a) => a.id === slide.area) ?? null;
  const status = (slide.status ?? "pendiente") as SlideStatus;
  const manage = !!collab?.canManage;
  const totals = useMemo(() => {
    const t: Record<SlideStatus | "total", number> = { pendiente: 0, "en-proceso": 0, lista: 0, aprobada: 0, total: 0 };
    collab?.areas.forEach((a) => (Object.keys(t) as (keyof typeof t)[]).forEach((k) => (t[k] += a.counts[k] ?? 0)));
    return t;
  }, [collab]);

  async function run<T>(fn: () => Promise<T>, ok?: string) {
    setBusy(true);
    try {
      const r = await fn();
      if (ok) toast(ok);
      return r;
    } catch (e) {
      toast((e as Error).message, "error");
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  const putArea = (a: CollabArea, patch: { assigneeIds?: string[]; due?: string | null }) =>
    run(() => api.put<Collab>(`/api/presentations/${pres.id}/collab/areas/${a.id}`, {
      assigneeIds: patch.assigneeIds ?? a.assignees.map((u) => u.id), due: patch.due === undefined ? a.due : patch.due || null,
    }).then(publish));

  async function openAssign(id: string) {
    setAssigning(assigning === id ? null : id);
    if (!users) setUsers(await api.get<User[]>("/api/users"));
  }

  async function comment() {
    const body = draft.trim();
    if (!body) return;
    const c = await run(() => api.post<SlideComment>(`/api/presentations/${pres.id}/comments`, { slideId: slide.id, body }));
    if (c) {
      setDraft("");
      setComments((cs) => [...cs, c]);
      void loadCollab();
    }
  }

  async function resolve(c: SlideComment) {
    const r = await run(() => api.patch<SlideComment>(`/api/presentations/${pres.id}/comments/${c.id}`, { resolved: !c.resolved }));
    if (r) {
      setComments((cs) => cs.map((x) => (x.id === r.id ? r : x)));
      void loadCollab();
    }
  }

  async function review(action: "aprobar" | "devolver") {
    setBusy(true);
    try {
      await p.onReview(action, action === "devolver" ? returnNote.trim() : "");
      setReturning(false);
      setReturnNote("");
      if (action === "aprobar") celebrate();
      toast(action === "aprobar" ? "Lámina aprobada." : "Lámina devuelta al área con su comentario.");
      await Promise.all([loadComments(), loadCollab()]);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }


  if (!collab) return <div className="panel-stack"><p className="muted-note">Cargando el reporte…</p></div>;
  const done = totals.lista + totals.aprobada;
  const candidates = (users ?? []).filter((u) => !userQ || `${u.display_name} ${u.email}`.toLowerCase().includes(userQ.toLowerCase()));

  return (
    <div className="panel-stack report">
      <div className="rp-head">
        <span className="as-badge"><ClipboardList size={16} /></span>
        <div className="grow">
          <strong>Reporte mensual{collab.periodLabel ? ` · ${collab.periodLabel}` : ""}</strong>
          <small>{done} de {totals.total} láminas listas · {totals.aprobada} aprobadas</small>
          <Bar counts={totals} total={totals.total} />
        </div>
      </div>

      {manage && (
        <div className="rp-period">
          <label className="field">
            <span>Periodo</span>
            <input className="input" type="month" value={collab.period ?? ""} disabled={busy}
              onChange={(e) => e.target.value && run(() => api.put<Collab>(`/api/presentations/${pres.id}/collab/period`, { period: e.target.value }).then(publish), "Periodo actualizado.")} />
          </label>
          <button className="btn btn-accent" onClick={() => setMonthDialog(true)} title="Copia este reporte al mes siguiente con el avance en cero">
            <CopyPlus size={15} /> Preparar el siguiente mes
          </button>
        </div>
      )}

      <section className="rp-card">
        <span className="eyebrow">Esta lámina</span>
        {!slide.area ? (
          <p className="muted-note">No pertenece a un área. Asígnela en Propiedades para incluirla en el avance.</p>
        ) : (
          <>
            <div className="rp-slide-area" style={{ "--area": cssColor(area?.color ?? "token:gray-400") } as CSSProperties}>
              <i />
              <strong>{area ? `${area.num} · ${area.name}` : slide.area}</strong>
              <span className="rp-status" style={{ "--st": STATUS[status].color } as CSSProperties}>{STATUS[status].label}</span>
            </div>
            {status !== "aprobada" && p.slideEditable && (
              <div className="segmented rp-steps">
                {(["pendiente", "en-proceso", "lista"] as SlideStatus[]).map((k) => (
                  <button key={k} className={status === k ? "on" : ""} onClick={() => p.onStatus(k)}>{k === "lista" ? "Lista" : STATUS[k].label}</button>
                ))}
              </div>
            )}
            {status === "aprobada" && <p className="muted-note">Aprobada. Para cambiarla, quien revisa debe devolverla.</p>}
            {!p.slideEditable && status !== "aprobada" && !manage && <p className="muted-note">Solo el área responsable cambia el avance de esta lámina.</p>}
            {manage && (
              <div className="tool-row">
                {status !== "aprobada" && <button className="btn btn-accent btn-sm" disabled={busy} onClick={() => review("aprobar")}><CheckCircle2 size={14} /> Aprobar</button>}
                <button className="btn btn-outline btn-sm" disabled={busy} onClick={() => setReturning((v) => !v)}><Undo2 size={14} /> Devolver</button>
              </div>
            )}
            {returning && (
              <div className="rp-return">
                <textarea className="textarea" rows={3} value={returnNote} onChange={(e) => setReturnNote(e.target.value)} placeholder="¿Qué hay que corregir? El área lo verá en los comentarios." autoFocus />
                <button className="btn btn-primary btn-sm" disabled={busy || !returnNote.trim()} onClick={() => review("devolver")}>Devolver al área</button>
              </div>
            )}
          </>
        )}
      </section>

      <section className="rp-card">
        <span className="eyebrow"><MessageSquare size={12} /> Comentarios · {comments.filter((c) => !c.resolved).length} abiertos</span>
        <ul className="rp-comments">
          {comments.length === 0 && <li className="muted-note">Sin comentarios en esta lámina.</li>}
          {comments.map((c) => (
            <li key={c.id} className={`rp-comment k-${c.kind} ${c.resolved ? "done" : ""}`}>
              <span className="rp-ava">{initials(c.author)}</span>
              <div>
                <div className="rp-meta">
                  <strong>{c.author.display_name}</strong>
                  {c.kind !== "comentario" && <em>{c.kind === "devolucion" ? "Devolución" : "Aprobación"}</em>}
                  <small>{relative(c.createdAt)}</small>
                </div>
                <p>{c.body}</p>
                {c.kind !== "aprobacion" && (
                  <button className="link-btn" onClick={() => resolve(c)}>{c.resolved ? <><RotateCcw size={12} /> Reabrir</> : <><Check size={12} /> Resolver</>}</button>
                )}
              </div>
            </li>
          ))}
        </ul>
        <div className="rp-compose">
          <textarea className="textarea" rows={2} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Escriba un comentario para esta lámina…"
            onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void comment(); } e.stopPropagation(); }} />
          <button className="btn btn-primary btn-sm" disabled={busy || !draft.trim()} onClick={comment} title="Ctrl+Enter"><Send size={14} /> Comentar</button>
        </div>
      </section>

      <section>
        <span className="eyebrow">Áreas</span>
        <ul className="rp-areas">
          {collab.areas.map((a) => {
            const doneA = a.counts.lista + a.counts.aprobada;
            return (
              <li key={a.id} className={`rp-area ${p.areaFilter === a.id ? "on" : ""} ${collab.myAreas.includes(a.id) ? "mine" : ""}`} style={{ "--area": cssColor(a.color) } as CSSProperties}>
                <button className="rp-area-name" onClick={() => p.onFilterArea(p.areaFilter === a.id ? "" : a.id)} title="Mostrar solo las láminas de esta área">
                  <i />
                  <strong>{a.num} · {a.name}</strong>
                  {collab.myAreas.includes(a.id) && <span className="badge">Mi área</span>}
                </button>
                <div className="rp-area-row">
                  <Bar counts={a.counts} total={a.counts.total} />
                  <small>{doneA}/{a.counts.total}</small>
                </div>
                <div className="rp-area-row">
                  <CalendarDays size={13} />
                  {manage ? (
                    <input className="input input-sm" type="date" value={a.due ?? ""} onChange={(e) => putArea(a, { due: e.target.value })} aria-label={`Fecha límite de ${a.name}`} />
                  ) : (
                    <small>{a.due ? new Date(`${a.due}T00:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short" }) : "Sin fecha"}</small>
                  )}
                  {a.overdue && <span className="badge badge-danger">Vencida</span>}
                  {a.openComments > 0 && <span className="badge badge-muted"><MessageSquare size={11} /> {a.openComments}</span>}
                </div>
                <div className="rp-people">
                  {a.assignees.length === 0 && <small className="muted-note">Sin responsable</small>}
                  {a.assignees.map((u) => <span key={u.id} className="rp-ava" title={`${u.display_name} · ${u.email}`}>{initials(u)}</span>)}
                  {manage && <button className="icon-btn" title="Asignar responsables" onClick={() => openAssign(a.id)}><UserPlus size={15} /></button>}
                </div>
                {assigning === a.id && (
                  <div className="rp-assign">
                    <input className="input input-sm" placeholder="Buscar persona…" value={userQ} onChange={(e) => setUserQ(e.target.value)} onKeyDown={(e) => e.stopPropagation()} />
                    {!users && <small className="muted-note">Cargando…</small>}
                    {candidates.map((u) => {
                      const on = a.assignees.some((x) => x.id === u.id);
                      return (
                        <label key={u.id} className="rp-user">
                          <input type="checkbox" checked={on} disabled={busy}
                            onChange={() => putArea(a, { assigneeIds: on ? a.assignees.filter((x) => x.id !== u.id).map((x) => x.id) : [...a.assignees.map((x) => x.id), u.id] })} />
                          <span>{u.display_name}<small>{u.email}</small></span>
                        </label>
                      );
                    })}
                    {users && <small className="muted-note">Aparecen las personas que ya iniciaron sesión en Power Meor.</small>}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>
      {monthDialog && <NewMonthDialog presentationId={pres.id} period={collab.period} onClose={() => setMonthDialog(false)} />}
    </div>
  );
}
