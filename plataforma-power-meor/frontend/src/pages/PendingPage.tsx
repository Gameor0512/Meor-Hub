/* Mis pendientes: cada lámina que espera a la persona, con fecha y enlace directo.
   «Entregar» = láminas de sus áreas sin terminar; «Revisar» = láminas listas en
   los reportes que administra. Lo vencido aparece primero. */
import { AlertTriangle, ArrowRight, CalendarClock, CheckCircle2, ClipboardCheck, MessageSquare, PartyPopper, Send } from "lucide-react";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { api, slideLink, type Task, type Tasks } from "../api/client";
import { STATUS } from "../editor/panels/ReportPanel";
import { PageBanner } from "../ui/cultura";

type Filter = "todo" | "entregar" | "revisar" | "vencidas";

const cssColor = (token: string) => `var(--${token.replace("token:", "")})`;

export function dueLabel(due: string | null, overdue: boolean) {
  if (!due) return "Sin fecha límite";
  const d = new Date(`${due}T00:00:00`);
  const days = Math.round((d.getTime() - new Date(new Date().toDateString()).getTime()) / 86400000);
  const date = d.toLocaleDateString("es-MX", { day: "numeric", month: "short" });
  if (overdue) return `Vencida · ${date}`;
  if (days === 0) return `Vence hoy · ${date}`;
  if (days === 1) return `Vence mañana · ${date}`;
  if (days > 1 && days <= 7) return `Vence en ${days} días · ${date}`;
  return `Vence ${date}`;
}

export function PendingPage() {
  const [data, setData] = useState<Tasks | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("todo");

  useEffect(() => {
    api.get<Tasks>("/api/reports/tasks").then(setData).catch((e: Error) => setError(e.message));
  }, []);

  const groups = useMemo(() => {
    const items = (data?.items ?? []).filter((t) =>
      filter === "todo" ? true : filter === "vencidas" ? t.overdue : t.kind === filter);
    const map = new Map<string, { title: string; period: string | null; items: Task[] }>();
    for (const t of items) {
      const g = map.get(t.presentationId) ?? { title: t.presentationTitle, period: t.periodLabel, items: [] };
      g.items.push(t);
      map.set(t.presentationId, g);
    }
    return [...map.entries()];
  }, [data, filter]);

  const tiles: { id: Filter; label: string; value: number; color: string; icon: typeof Send }[] = [
    { id: "entregar", label: "Por entregar", value: data?.toDeliver ?? 0, color: "var(--c-azul)", icon: Send },
    { id: "revisar", label: "Por revisar", value: data?.toReview ?? 0, color: "var(--c-aqua)", icon: ClipboardCheck },
    { id: "vencidas", label: "Vencidas", value: data?.overdue ?? 0, color: "var(--c-rojo)", icon: AlertTriangle },
  ];

  return (
    <div className="page pending">
      <PageBanner section="pendientes" eyebrow="Colaboración" title="Mis pendientes"
        lead="Las láminas que esperan por usted en los reportes. Lo vencido aparece primero; un clic abre la lámina." />

      <div className="pd-tiles">
        {tiles.map(({ id, label, value, color, icon: Icon }) => (
          <button key={id} className={`pd-tile ${filter === id ? "on" : ""}`} style={{ "--tile": color } as CSSProperties}
            onClick={() => setFilter(filter === id ? "todo" : id)} aria-pressed={filter === id}>
            <Icon size={20} />
            <strong>{data ? value : "–"}</strong>
            <span>{label}</span>
          </button>
        ))}
      </div>

      {error && <div className="error-box">{error}</div>}
      {!data && !error && <p className="muted-note">Cargando sus pendientes…</p>}
      {data && data.items.length === 0 && (
        <div className="empty pd-empty">
          <PartyPopper size={36} />
          <h3>Todo al día</h3>
          <p>No tiene láminas por entregar ni por revisar. Cuando le asignen un área o alguien marque una lámina como lista, aparecerá aquí.</p>
        </div>
      )}
      {data && data.items.length > 0 && groups.length === 0 && <p className="muted-note">Nada en este filtro.</p>}

      {groups.map(([pid, g]) => (
        <section key={pid} className="pd-group">
          <header>
            <div>
              <h2>{g.title}</h2>
              {g.period && <small>{g.period}</small>}
            </div>
            <Link to={`/p/${pid}/tablero`} className="btn btn-ghost btn-sm">Ver tablero <ArrowRight size={14} /></Link>
          </header>
          <ul className="pd-list">
            {g.items.map((t) => (
              <li key={t.slideId}>
                <Link to={slideLink(t.presentationId, t.slideIndex)} className={`pd-row ${t.overdue ? "late" : ""}`} style={{ "--area": cssColor(t.areaColor) } as CSSProperties}>
                  <span className="pd-num">{String(t.slideIndex + 1).padStart(2, "0")}</span>
                  <span className="pd-main">
                    <strong>{t.slideName}</strong>
                    <small><i className="pd-dot" />{t.areaName}</small>
                  </span>
                  <span className={`pd-kind k-${t.kind}`}>{t.kind === "entregar" ? <><Send size={13} /> Entregar</> : <><CheckCircle2 size={13} /> Revisar</>}</span>
                  <span className="pd-status" style={{ "--st": STATUS[t.status].color } as CSSProperties}>{STATUS[t.status].label}</span>
                  <span className={`pd-due ${t.overdue ? "late" : ""}`}><CalendarClock size={14} /> {dueLabel(t.due, t.overdue)}</span>
                  <span className="pd-com">{t.openComments > 0 && <><MessageSquare size={14} /> {t.openComments}</>}</span>
                  <span className="pd-go">Abrir <ArrowRight size={15} /></span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
