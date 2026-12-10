import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type RoleId, type User } from "../api/client";

interface AuthConfig {
  /** local: Power Meor en una sola PC (MEOR Hub); la persona es la cuenta de Windows. */
  mode: "dev" | "entra" | "local";
  tenantId: string | null;
  audience: string | null;
}

interface AuthState {
  user: User | null;
  config: AuthConfig | null;
  loading: boolean;
  devLogin: (email: string, name: string, roles: RoleId[]) => Promise<void>;
  logout: () => Promise<void>;
  can: (role: RoleId) => boolean;
}

const IMPLIES: Record<RoleId, RoleId[]> = {
  admin: ["admin", "marca", "editor", "lector"],
  marca: ["marca", "editor", "lector"],
  editor: ["editor", "lector"],
  lector: ["lector"],
};

export const ROLE_INFO: Record<RoleId, { label: string; desc: string }> = {
  admin: { label: "Admin", desc: "Opera la plataforma, usuarios y configuración." },
  marca: { label: "Marca", desc: "Administra plantillas, íconos y recursos aprobados." },
  editor: { label: "Editor", desc: "Crea y edita sus presentaciones." },
  lector: { label: "Lector", desc: "Consulta y exporta presentaciones." },
};

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get<AuthConfig>("/api/auth/config"),
      api.get<User>("/api/auth/me").catch((e) => {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }),
    ])
      .then(([cfg, me]) => {
        setConfig(cfg);
        setUser(me);
      })
      .finally(() => setLoading(false));
  }, []);

  const devLogin = useCallback(async (email: string, name: string, roles: RoleId[]) => {
    setUser(await api.post<User>("/api/auth/dev-login", { email, name, roles }));
  }, []);

  const logout = useCallback(async () => {
    await api.post("/api/auth/logout");
    setUser(null);
  }, []);

  const can = useCallback((role: RoleId) => !!user?.roles.some((r) => IMPLIES[r]?.includes(role)), [user]);

  return <Ctx.Provider value={{ user, config, loading, devLogin, logout, can }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth fuera de AuthProvider");
  return v;
}
