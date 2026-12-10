import { ArrowRight, BookOpen, CalendarClock, CheckCircle2, Download, FileText, LayoutTemplate, MessageSquare, NotebookText, Presentation as Deck, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";
import { api, type MyReport, type PresentationSummary } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useCreate } from "../components/AppShell";
import { AreaProgress, PresentationCard, relative } from "../components/PresentationCard";
import { SlideThumb } from "../components/SlideThumb";
import { FAMILY, Shape, ShapeCloud, SECTION } from "../ui/cultura";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Buenos días" : h < 19 ? "Buenas tardes" : "Buenas noches";
}

const QUICK: { family: "comercial" | "ficha" | "reporte" | "onepager"; title: string; text: string; icon: typeof Deck; shape: keyof typeof Shape }[] = [
  { family: "comercial", title: "Presentación comercial", text: "The Right Ground, propuestas a cliente, parques HubsPark.", icon: Deck, shape: "Pinwheel" },
  { family: "ficha", title: "Ficha técnica", text: "Nave, terreno o parque, en carta lista para enviar.", icon: FileText, shape: "Ell" },
  { family: "reporte", title: "Reporte a inversionistas", text: "Cada área llena sus láminas y el avance se ve en vivo.", icon: BookOpen, shape: "People" },
  { family: "onepager", title: "One Pager", text: "Teaser de fondo, proyecto o MEOR en una hoja carta.", icon: NotebookText, shape: "Ell" },
];

export function HomePage() {
  const { user, can } = useAuth();
  const create = useCreate();
  const [items, setItems] = useState<PresentationSummary[] | null>(null);
  const [todo, setTodo] = useState<MyReport[]>([]);

  useEffect(() => {
    api.get<PresentationSummary[]>("/api/presentations").then(setItems).catch(() => setItems([]));
    api.get<MyReport[]>("/api/reports/mine").then(setTodo).catch(() => setTodo([]));
  }, []);

  const mine = useMemo(() => (items ?? []).filter((p) => p.owner.id === user?.id), [items, user]);
  const last = mine[0] ?? items?.[0];
  const reports = (items ?? []).filter((p) => p.progress);
  const first = user?.display_name.split(" ")[0] ?? "";
  const today = new Intl.DateTimeFormat("es-MX", { weekday: "long", day: "numeric", month: "long" }).format(new Date());

  const stats = [
    { label: "Presentaciones del equipo", value: items?.length ?? "–", color: "var(--c-azul)" },
    { label: "Mías en borrador", value: mine.filter((p) => p.status === "borrador").length, color: "var(--c-morado)" },
    { label: "Reportes en curso", value: reports.length, color: "var(--c-salmon)" },
    { label: "Plantillas listas", value: 15, color: "var(--c-aqua)" },
  ];

  return (
    <div className="page home">
      <section className="hero" style={{ "--banner": SECTION.inicio.color } as CSSProperties}>
        <ShapeCloud colors={SECTION.inicio.shapes} />
        <div className="hero-copy">
          <span className="banner-eyebrow">{today}</span>
          <h1>{greeting()}, {first}.</h1>
          <p>¿Qué vamos a presentar hoy? Empiece con una plantilla MEOR o continúe donde se quedó.</p>
          <div className="banner-actions">
            {can("editor") && <button className="btn btn-accent btn-lg" onClick={() => create()}><Sparkles size={18} /> Crear algo nuevo</button>}
            <Link to="/biblioteca/plantillas" className="btn btn-inverse btn-lg"><LayoutTemplate size={18} /> Ver plantillas</Link>
          </div>
        </div>
        {last?.cover && (
          <Link to={`/p/${last.id}`} className="hero-continue" title="Continuar">
            <span className="hc-label">Continuar donde se quedó</span>
            <div className="hc-thumb"><SlideThumb slide={last.cover.slide} format={last.cover.format} fontSetId={last.cover.fontSetId} /></div>
            <strong>{last.title}</strong>
            <small>Editada {relative(last.updated_at)} <ArrowRight size={14} /></small>
          </Link>
        )}
      </section>

      {can("editor") && (
        <section className="quick">
          {QUICK.map(({ family, title, text, icon: Icon, shape }, i) => {
            const S = Shape[shape];
            return (
              <button key={family} className="quick-card reveal" style={{ "--fam": FAMILY[family].color, "--fam-soft": FAMILY[family].soft, animationDelay: `${i * 60}ms` } as CSSProperties} onClick={() => create(family)}>
                <S color="var(--fam)" className="qc-shape" />
                <span className="qc-ico"><Icon size={22} /></span>
                <strong>{title}</strong>
                <small>{text}</small>
                <span className="qc-go">Crear <ArrowRight size={15} /></span>
              </button>
            );
          })}
        </section>
      )}

      <section className="stats">
        {stats.map((s, i) => (
          <div key={s.label} className="stat-tile reveal" style={{ "--tile": s.color, animationDelay: `${120 + i * 50}ms` } as CSSProperties}>
            <span className="st-value">{s.value}</span>
            <span className="st-label">{s.label}</span>
          </div>
        ))}
      </section>

      {todo.length > 0 && (
        <section className="block">
          <div className="block-head">
            <h2>Mis pendientes del reporte</h2>
            <span className="muted-note">Áreas a su cargo y láminas por revisar</span>
          </div>
          <div className="todo-list">
            {todo.map((r) => (
              <Link key={r.id} to={`/p/${r.id}`} className="todo-card">
                <div className="td-head">
                  <span className="rr-ico"><BookOpen size={18} /></span>
                  <span className="rr-title"><strong>{r.title}</strong><small>{r.periodLabel ?? "Sin periodo"} · {r.role === "responsable" ? "Responsable de área" : "Revisión"}</small></span>
                </div>
                {r.areas.map((a) => {
                  const done = a.counts.lista + a.counts.aprobada;
                  return (
                    <div key={a.id} className="td-area" style={{ "--area": `var(--${a.color.replace("token:", "")})` } as CSSProperties}>
                      <strong>{a.name}</strong>
                      <span className="td-count">{done}/{a.counts.total} listas</span>
                      {a.due && (
                        <span className={`td-due ${a.overdue ? "late" : ""}`}><CalendarClock size={13} />
                          {a.overdue ? "Vencida · " : ""}{new Date(`${a.due}T00:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short" })}</span>
                      )}
                    </div>
                  );
                })}
                <div className="td-foot">
                  {r.toReview > 0 && <span><CheckCircle2 size={13} /> {r.toReview} por revisar</span>}
                  {r.openComments > 0 && <span><MessageSquare size={13} /> {r.openComments} comentarios abiertos</span>}
                  <span className="grow" />
                  <span className="td-go">Abrir <ArrowRight size={14} /></span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {reports.length > 0 && (
        <section className="block">
          <div className="block-head">
            <h2>Reportes en curso</h2>
            <span className="muted-note">Avance de cada área sobre sus láminas</span>
          </div>
          <div className="report-list">
            {reports.slice(0, 4).map((p) => (
              <Link key={p.id} to={`/p/${p.id}`} className="report-row">
                <span className="rr-ico"><BookOpen size={18} /></span>
                <span className="rr-title"><strong>{p.title}</strong><small>{relative(p.updated_at)} · {p.owner.display_name}</small></span>
                <AreaProgress p={p.progress!} />
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="block">
        <div className="block-head">
          <h2>Recientes</h2>
          <Link to="/presentaciones" className="btn btn-ghost btn-sm">Ver todas <ArrowRight size={14} /></Link>
        </div>
        {items && items.length === 0 && (
          <div className="empty">
            <h3>Su estudio está listo</h3>
            <p>Cree su primera presentación con las tarjetas de arriba.</p>
          </div>
        )}
        <div className="grid-cards">
          {(items ?? []).slice(0, 6).map((p, i) => (
            <div key={p.id} className="reveal" style={{ animationDelay: `${200 + i * 40}ms` }}>
              <PresentationCard p={p} />
            </div>
          ))}
        </div>
      </section>

      <p className="home-foot"><Download size={14} /> Exportación a PPTX editable y PDF desde cada presentación · <kbd>Ctrl</kbd>+<kbd>K</kbd> para buscar o crear</p>
    </div>
  );
}
