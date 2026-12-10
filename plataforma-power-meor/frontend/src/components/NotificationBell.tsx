/* Campana de avisos: asignaciones, entregas, devoluciones, aprobaciones, comentarios,
   nuevo mes y fechas por vencer. Se actualiza al cambiar de pantalla y cada minuto. */
import { AtSign, Bell, CalendarClock, CheckCircle2, CheckCheck, CopyPlus, Send, Undo2, UserPlus, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { relative } from "./PresentationCard";

interface Notice {
  id: string;
  kind: string;
  title: string;
  body: string;
  link: string;
  createdAt: string;
  read: boolean;
}

interface Notices { items: Notice[]; unread: number; channel: "none" | "email" | "teams" }

const ICON: Record<string, { icon: ReactNode; color: string }> = {
  asignacion: { icon: <UserPlus size={15} />, color: "var(--c-azul)" },
  entrega: { icon: <Send size={15} />, color: "var(--c-aqua)" },
  devolucion: { icon: <Undo2 size={15} />, color: "var(--c-rojo)" },
  aprobacion: { icon: <CheckCircle2 size={15} />, color: "var(--success)" },
  comentario: { icon: <AtSign size={15} />, color: "var(--c-morado)" },
  nuevo_mes: { icon: <CopyPlus size={15} />, color: "var(--c-salmon)" },
  vence: { icon: <CalendarClock size={15} />, color: "var(--c-ambar)" },
};

export function NotificationBell() {
  const nav = useNavigate();
  const loc = useLocation();
  const [data, setData] = useState<Notices | null>(null);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  const load = useCallback(() => { api.get<Notices>("/api/notifications").then(setData).catch(() => {}); }, []);
  useEffect(load, [load, loc.pathname]);
  useEffect(() => {
    const t = window.setInterval(load, 60000);
    return () => window.clearInterval(t);
  }, [load]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  async function markAll() {
    await api.post("/api/notifications/read", {});
    load();
  }

  async function go(n: Notice) {
    setOpen(false);
    if (!n.read) api.post("/api/notifications/read", { ids: [n.id] }).then(load).catch(() => {});
    nav(n.link);
  }

  const unread = data?.unread ?? 0;
  return (
    <div className="nb" ref={box}>
      <button className={`sb-help nb-btn ${open ? "on" : ""}`} onClick={() => setOpen((v) => !v)} title="Avisos" aria-expanded={open}>
        <Bell size={17} /><span>Avisos</span>
        {unread > 0 && <b className="nb-count">{unread > 99 ? "99+" : unread}</b>}
      </button>
      {open && (
        <div className="nb-panel" role="dialog" aria-label="Avisos">
          <header>
            <strong>Avisos</strong>
            {unread > 0 && <button className="link-btn" onClick={markAll}><CheckCheck size={13} /> Marcar todo como leído</button>}
            <button className="icon-btn" onClick={() => setOpen(false)} aria-label="Cerrar"><X size={16} /></button>
          </header>
          <ul>
            {data && data.items.length === 0 && <li className="nb-empty">Sin avisos por ahora. Aquí verá asignaciones, entregas, comentarios y fechas por vencer.</li>}
            {data?.items.map((n) => {
              const ic = ICON[n.kind] ?? ICON.comentario;
              return (
                <li key={n.id}>
                  <button className={`nb-item ${n.read ? "" : "unread"}`} onClick={() => go(n)}>
                    <span className="nb-ico" style={{ background: ic.color }}>{ic.icon}</span>
                    <span className="nb-text">
                      <strong>{n.title}</strong>
                      {n.body && <small>{n.body}</small>}
                      <em>{relative(n.createdAt)}</em>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          {data?.channel === "none" && <footer>Los avisos por correo o Teams se activan cuando Power Meor se conecte con Microsoft Entra ID.</footer>}
        </div>
      )}
    </div>
  );
}
