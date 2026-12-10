import { ChevronsLeft, ChevronsRight, CircleHelp, Home, LayoutTemplate, ListChecks, LogOut, Palette, Plus, Presentation, Search, Shapes } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useState, type CSSProperties } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { ROLE_INFO, useAuth } from "../auth/AuthContext";
import { CommandPalette } from "../ui/CommandPalette";
import { Avatar, SECTION, type SectionId } from "../ui/cultura";
import { NewPresentationDialog } from "./NewPresentationDialog";
import { tourSeen, WelcomeTour } from "./WelcomeTour";
import { NotificationBell } from "./NotificationBell";

import { api, type Family, type Tasks } from "../api/client";

const CreateCtx = createContext<(family?: Family) => void>(() => {});
/** Abre el diálogo de nueva presentación desde cualquier pantalla. */
export const useCreate = () => useContext(CreateCtx);

const NAV: { to: string; label: string; section: SectionId; icon: typeof Home; end?: boolean }[] = [
  { to: "/", label: "Inicio", section: "inicio", icon: Home, end: true },
  { to: "/pendientes", label: "Mis pendientes", section: "pendientes", icon: ListChecks },
  { to: "/presentaciones", label: "Presentaciones", section: "presentaciones", icon: Presentation },
  { to: "/biblioteca/plantillas", label: "Plantillas", section: "plantillas", icon: LayoutTemplate },
  { to: "/biblioteca/iconos", label: "Íconos", section: "iconos", icon: Shapes },
  { to: "/biblioteca/marca", label: "Marca", section: "marca", icon: Palette },
];

function readCollapsed() {
  try {
    return localStorage.getItem("pm.sidebar") === "1";
  } catch {
    return false;
  }
}

export function AppShell() {
  const { user, config, logout, can } = useAuth();
  const loc = useLocation();
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [palette, setPalette] = useState(false);
  const [tour, setTour] = useState(false);
  // Primera visita: recorrido de bienvenida (no en navegadores automatizados de prueba).
  useEffect(() => {
    if (user && !navigator.webdriver && !tourSeen(user.id)) setTour(true);
  }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  // Contador de pendientes en la barra lateral: se actualiza al cambiar de pantalla.
  const [pending, setPending] = useState(0);
  const [overdue, setOverdue] = useState(0);
  useEffect(() => {
    api.get<Tasks>("/api/reports/tasks").then((t) => { setPending(t.items.length); setOverdue(t.overdue); }).catch(() => {});
  }, [loc.pathname]);
  const [creating, setCreating] = useState<Family | null>(null);
  const inStudio = loc.pathname.startsWith("/p/");

  const toggle = () => {
    setCollapsed((c) => {
      try {
        localStorage.setItem("pm.sidebar", c ? "0" : "1");
      } catch {
        /* sin almacenamiento: solo esta sesión */
      }
      return !c;
    });
  };

  const create = useCallback((family?: Family) => setCreating(family ?? "comercial"), []);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((o) => !o);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  const compact = collapsed || inStudio;

  return (
    <CreateCtx.Provider value={create}>
      <div className={`shell ${compact ? "compact" : ""}`}>
        <aside className="sidebar" aria-label="Navegación principal">
          <div className="sb-brand">
            <img src="/api/library/logos/meor-white.png" alt="MEOR" className="sb-logo" />
            <img src="/api/library/logos/isotipo.png" alt="" className="sb-pin" />
            <span className="sb-name">Power Meor</span>
          </div>

          {can("editor") && (
            <button className="sb-create" onClick={() => create()} title="Nueva presentación">
              <Plus size={20} strokeWidth={2.5} />
              <span>Crear</span>
            </button>
          )}

          <button className="sb-search" onClick={() => setPalette(true)} title="Buscar (Ctrl+K)">
            <Search size={17} />
            <span>Buscar…</span>
            <kbd>Ctrl K</kbd>
          </button>

          <nav className="sb-nav">
            {NAV.map(({ to, label, section, icon: Icon, end }) => (
              <NavLink key={to} to={to} end={end} className="sb-link" style={{ "--sec": SECTION[section].color === "#142D4E" ? "#FFC400" : SECTION[section].color } as CSSProperties} title={label}>
                <span className="sb-ico"><Icon size={19} /></span>
                <span className="sb-label">{label}</span>
                {to === "/pendientes" && pending > 0 && <span className={`sb-count ${overdue ? "late" : ""}`} title={overdue ? `${overdue} vencidas` : undefined}>{pending}</span>}
              </NavLink>
            ))}
          </nav>

          <div className="sb-foot">
            <NotificationBell />
            <button className="sb-help sb-tour" onClick={() => setTour(true)} title="Cómo funciona Power Meor"><CircleHelp size={17} /><span>Ayuda</span></button>
            {user && (
              <div className="sb-user" title={user.email}>
                <Avatar name={user.display_name} seed={user.email} size={36} />
                <span className="sb-who">
                  <strong>{user.display_name}</strong>
                  <small>{user.roles.map((r) => ROLE_INFO[r]?.label ?? r).join(" · ")}</small>
                </span>
                {config?.mode !== "local" && <button className="sb-out" onClick={logout} title="Cerrar sesión"><LogOut size={16} /></button>}
              </div>
            )}
            {!inStudio && (
              <button className="sb-collapse" onClick={toggle} title={collapsed ? "Expandir menú" : "Contraer menú"}>
                {collapsed ? <ChevronsRight size={16} /> : <ChevronsLeft size={16} />}
              </button>
            )}
          </div>
        </aside>

        <main className="shell-main">
          <Outlet />
        </main>

        <CommandPalette open={palette} onClose={() => setPalette(false)} onCreate={(f) => create(f)} />
        {tour && user && <WelcomeTour userId={user.id} name={user.display_name} onClose={() => setTour(false)} />}
        {creating && <NewPresentationDialog initialFamily={creating} onClose={() => setCreating(null)} />}
      </div>
    </CreateCtx.Provider>
  );
}
