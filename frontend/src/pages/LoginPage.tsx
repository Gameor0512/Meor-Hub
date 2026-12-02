import { useState, type FormEvent } from "react";
import type { RoleId } from "../api/client";
import { ROLE_INFO, useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { config, devLogin } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<RoleId>("editor");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!email.toLowerCase().endsWith("@meor.com.mx")) {
      setError("Use una cuenta @meor.com.mx.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await devLogin(email.trim(), name.trim() || email.split("@")[0], [role]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <section className="login-hero">
        <div className="dots" aria-hidden />
        <img src="/api/library/logos/meor-white.png" alt="MEOR" />
        <h1>Presentaciones con la identidad MEOR, desde un solo estudio.</h1>
        <div className="rule" />
        <p>Plantillas comerciales y fichas técnicas, biblioteca de marca, versiones y exportación a PPTX y PDF.</p>
      </section>

      <section className="login-form">
        <div>
          <span className="eyebrow eyebrow-rule">Acceso</span>
          <h2 style={{ marginTop: 12 }}>Iniciar sesión</h2>
        </div>

        {config?.mode === "entra" ? (
          <>
            <p style={{ color: "var(--text-muted)" }}>Use su cuenta corporativa de Microsoft 365.</p>
            <button className="btn btn-primary" disabled>
              Iniciar sesión con Microsoft
            </button>
            <div className="notice">El inicio con Entra ID se habilita cuando TI registre la aplicación (Parte 7).</div>
          </>
        ) : (
          <form onSubmit={submit} style={{ display: "grid", gap: 16 }}>
            <div className="notice">Modo de desarrollo. Este acceso desaparece al conectar Microsoft Entra ID.</div>
            <label className="field">
              <span>Nombre</span>
              <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
            </label>
            <label className="field">
              <span>Correo corporativo</span>
              <input
                className="input"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nombre@meor.com.mx"
                autoComplete="email"
              />
            </label>
            <div className="field">
              <span>Rol de prueba</span>
              <div className="role-list" role="radiogroup">
                {(Object.keys(ROLE_INFO) as RoleId[]).map((r) => (
                  <label key={r} className={`role-opt ${role === r ? "on" : ""}`}>
                    <input type="radio" name="role" checked={role === r} onChange={() => setRole(r)} />
                    <span>
                      <strong>{ROLE_INFO[r].label}</strong>
                      <small>{ROLE_INFO[r].desc}</small>
                    </span>
                  </label>
                ))}
              </div>
            </div>
            {error && <div className="error-box">{error}</div>}
            <button className="btn btn-primary" disabled={busy} type="submit" style={{ justifyContent: "center" }}>
              {busy ? "Entrando…" : "Entrar"}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}
