/* Nuevo reporte mensual, pasos 2 y 3: responsables y fechas por área, y resumen.
   El paso 1 (plantilla, título, idioma, carpeta y periodo) vive en el diálogo de creación. */
import { AlertTriangle, ArrowLeft, CalendarDays, Check, Search, Sparkles, UserPlus, X } from "lucide-react";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Area, type Presentation, type TemplateInfo, type User } from "../api/client";
import { useAreas } from "../library/useLibrary";
import { celebrate } from "../ui/cultura";
import { useToast } from "./Toasts";

export interface ReportBasics {
  title: string;
  template: TemplateInfo;
  language: "es" | "en";
  folder: string;
  period: string;
}

interface Setup { people: User[]; due: string }

const cssColor = (token: string) => `var(--${token.replace("token:", "")})`;
const initials = (u: User) => u.display_name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
export const monthLabel = (period: string) =>
  new Date(`${period}-01T00:00:00`).toLocaleDateString("es-MX", { month: "long", year: "numeric" });

export function ReportWizard({ basics, onBack, onClose }: { basics: ReportBasics; onBack: () => void; onClose: () => void }) {
  const nav = useNavigate();
  const toast = useToast();
  const allAreas = useAreas(basics.language);
  const [step, setStep] = useState<2 | 3>(2);
  const [users, setUsers] = useState<User[]>([]);
  const [setup, setSetup] = useState<Record<string, Setup>>({});
  const [picking, setPicking] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [sameDue, setSameDue] = useState("");
  const [busy, setBusy] = useState(false);

  // Solo las áreas que tiene la plantilla elegida, en el orden oficial.
  const areas: Area[] = useMemo(() => {
    const used = new Set(basics.template.slides.map((s) => s.area).filter(Boolean));
    return allAreas.filter((a) => used.has(a.id));
  }, [allAreas, basics.template]);

  useEffect(() => { api.get<User[]>("/api/users").then(setUsers).catch(() => setUsers([])); }, []);

  const get = (id: string): Setup => setup[id] ?? { people: [], due: "" };
  const put = (id: string, patch: Partial<Setup>) => setSetup((s) => ({ ...s, [id]: { ...get(id), ...patch } }));
  const toggle = (id: string, u: User) => {
    const cur = get(id).people;
    put(id, { people: cur.some((x) => x.id === u.id) ? cur.filter((x) => x.id !== u.id) : [...cur, u] });
  };
  const without = areas.filter((a) => get(a.id).people.length === 0);
  const slidesOf = (id: string) => basics.template.slides.filter((s) => s.area === id).length;

  async function create() {
    setBusy(true);
    try {
      const p = await api.post<Presentation>("/api/reports", {
        title: basics.title.trim(), templateId: basics.template.id, language: basics.language, folder: basics.folder.trim() || null, period: basics.period,
        areas: areas.map((a) => ({ id: a.id, assigneeIds: get(a.id).people.map((u) => u.id), due: get(a.id).due || null })),
      });
      celebrate();
      toast("Reporte creado. Cada responsable ya lo ve en «Mis pendientes».");
      onClose();
      nav(`/p/${p.id}/tablero`);
    } catch (e) {
      toast((e as Error).message, "error");
      setBusy(false);
    }
  }

  const candidates = users.filter((u) => !q || `${u.display_name} ${u.email}`.toLowerCase().includes(q.toLowerCase()));

  return (
    <>
      <div className="content wizard">
        <ol className="wz-steps" aria-label="Pasos">
          <li className="done"><Check size={14} /> Plantilla y periodo</li>
          <li className={step === 2 ? "on" : "done"}>{step === 3 ? <Check size={14} /> : <b>2</b>} Responsables y fechas</li>
          <li className={step === 3 ? "on" : ""}><b>3</b> Revisar y crear</li>
        </ol>

        {step === 2 && (
          <>
            <div className="wz-bar">
              <p className="muted-note">Asigne quién llena cada área y para cuándo. Puede dejar áreas sin responsable y asignarlas después.</p>
              <label className="wz-same"><CalendarDays size={15} /> Misma fecha para todas
                <input className="input input-sm" type="date" value={sameDue} onChange={(e) => setSameDue(e.target.value)} />
                <button type="button" className="btn btn-outline btn-sm" disabled={!sameDue} onClick={() => areas.forEach((a) => put(a.id, { due: sameDue }))}>Aplicar</button>
              </label>
            </div>
            <ul className="wz-areas">
              {areas.map((a) => {
                const s = get(a.id);
                return (
                  <li key={a.id} style={{ "--area": cssColor(a.color) } as CSSProperties}>
                    <div className="wz-area-name">
                      <strong>{a.num} · {a.name}</strong>
                      <small>{slidesOf(a.id)} láminas · {a.description}</small>
                    </div>
                    <div className="wz-people">
                      {s.people.map((u) => (
                        <span key={u.id} className="wz-person" title={u.email}>
                          <i>{initials(u)}</i>{u.display_name}
                          <button type="button" aria-label={`Quitar a ${u.display_name}`} onClick={() => toggle(a.id, u)}><X size={12} /></button>
                        </span>
                      ))}
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setPicking(picking === a.id ? null : a.id); setQ(""); }}><UserPlus size={14} /> Agregar</button>
                      {picking === a.id && (
                        <div className="wz-picker">
                          <label className="wz-search"><Search size={14} /><input autoFocus placeholder="Buscar por nombre o correo" value={q} onChange={(e) => setQ(e.target.value)} /></label>
                          {candidates.length === 0 && <small className="muted-note">Nadie coincide. Solo aparecen personas que ya entraron a Power Meor.</small>}
                          {candidates.slice(0, 8).map((u) => (
                            <button type="button" key={u.id} className={s.people.some((x) => x.id === u.id) ? "on" : ""} onClick={() => toggle(a.id, u)}>
                              <i>{initials(u)}</i><span>{u.display_name}<small>{u.email}</small></span>{s.people.some((x) => x.id === u.id) && <Check size={14} />}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                    <input className="input input-sm wz-due" type="date" value={s.due} onChange={(e) => put(a.id, { due: e.target.value })} aria-label={`Fecha límite de ${a.name}`} />
                  </li>
                );
              })}
            </ul>
          </>
        )}

        {step === 3 && (
          <div className="wz-summary">
            <div className="wz-sum-head">
              <Sparkles size={18} />
              <div>
                <strong>{basics.title}</strong>
                <small>{monthLabel(basics.period)} · {basics.template.name} · {basics.template.slideCount} láminas · {basics.language === "es" ? "Español" : "English"}</small>
              </div>
            </div>
            <table className="wz-table">
              <thead><tr><th>Área</th><th>Responsables</th><th>Fecha límite</th></tr></thead>
              <tbody>
                {areas.map((a) => {
                  const s = get(a.id);
                  return (
                    <tr key={a.id} style={{ "--area": cssColor(a.color) } as CSSProperties}>
                      <td><i className="wz-dot" />{a.num} · {a.name}</td>
                      <td>{s.people.length ? s.people.map((u) => u.display_name).join(", ") : <em>Sin responsable</em>}</td>
                      <td>{s.due ? new Date(`${s.due}T00:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "long" }) : <em>Sin fecha</em>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {without.length > 0 && (
              <p className="wz-warn"><AlertTriangle size={15} /> {without.length === 1 ? "Un área queda" : `${without.length} áreas quedan`} sin responsable: {without.map((a) => a.name).join(", ")}. Usted podrá asignarlas después desde el tablero.</p>
            )}
            <p className="muted-note">Al crear, cada responsable verá sus láminas en «Mis pendientes» con su fecha límite.</p>
          </div>
        )}
      </div>
      <footer>
        <button type="button" className="btn btn-ghost" onClick={step === 2 ? onBack : () => setStep(2)}><ArrowLeft size={15} /> Atrás</button>
        {step === 2
          ? <button type="button" className="btn btn-accent btn-lg" onClick={() => { setPicking(null); setStep(3); }}>Siguiente: revisar</button>
          : <button type="button" className="btn btn-accent btn-lg" disabled={busy} onClick={create}>{busy ? "Creando…" : "Crear reporte"}</button>}
      </footer>
    </>
  );
}
