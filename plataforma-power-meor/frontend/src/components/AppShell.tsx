import { LogOut } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { ROLE_INFO, useAuth } from "../auth/AuthContext";

export function AppShell() {
  const { user, logout } = useAuth();
  return (
    <div className="app">
      <header className="app-header">
        <NavLink to="/" className="brand" aria-label="Inicio">
          <img src="/api/library/logos/meor-white.png" alt="MEOR" />
          <span>Power Meor</span>
        </NavLink>
        <nav className="app-nav" aria-label="Principal">
          <NavLink to="/" end>
            Presentaciones
          </NavLink>
          <NavLink to="/biblioteca/plantillas">Plantillas</NavLink>
          <NavLink to="/biblioteca/iconos">Íconos</NavLink>
          <NavLink to="/biblioteca/marca">Marca</NavLink>
        </nav>
        <div className="app-user">
          <div className="who">
            {user?.display_name}
            <small>{user?.roles.map((r) => ROLE_INFO[r]?.label ?? r).join(" · ")}</small>
          </div>
          <button className="btn btn-inverse btn-sm" onClick={logout} title="Cerrar sesión">
            <LogOut size={16} /> Salir
          </button>
        </div>
      </header>
      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
