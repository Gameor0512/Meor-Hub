import { ArrowRight, Crown, Eye, Palette, PenTool } from "lucide-react";
import { useState, type CSSProperties, type FormEvent } from "react";
import type { RoleId } from "../api/client";
import { ROLE_INFO, useAuth } from "../auth/AuthContext";
import { CULTURA, Shape } from "../ui/cultura";

const ROLE_STYLE: Record<RoleId, { color: string; icon: typeof Crown }> = {
  admin: { color: CULTURA.morado, icon: Crown },
  marca: { color: CULTURA.bosque, icon: Palette },
  editor: { color: CULTURA.azul, icon: PenTool },
  lector: { color: CULTURA.aqua, icon: Eye },
};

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
      <section className="login-art" aria-hidden>
        <img src="/api/library/logos/meor-white.png" alt="" className="la-logo" />
        <div className="la-shapes">
          <Shape.Pinwheel color={CULTURA.amarillo} className="la s1" />
          <Shape.People color={CULTURA.aqua} className="la s2" />
          <Shape.Pills color={CULTURA.salmon} className="la s3" />
          <Shape.Ell color={CULTURA.verde} className="la s4" />
          <Shape.Check color={CULTURA.azul} className="la s5" />
          <Shape.Pinwheel color={CULTURA.rosa} className="la s6" />
          <Shape.Dot color={CULTURA.amarillo} className="la s7" />
          <Shape.Pills color={CULTURA.morado} className="la s8" />
        </div>
        <div className="la-copy">
          <span className="banner-eyebrow">Power Meor</span>
          <h1>Presentaciones que se construyen en equipo.</h1>
          <p>Plantillas comerciales, fichas técnicas y reportes a inversionistas con la identidad MEOR, de la idea al PPTX.</p>
        </div>
      </section>

      <section className="login-panel">
        <form className="login-card" onSubmit={submit}>
          <img src="/api/library/logos/isotipo.png" alt="" className="lc-pin" />
          <h2>Bienvenido</h2>
          <p className="muted-note">Entre con su cuenta corporativa.</p>

          {config?.mode === "entra" ? (
            <>
              <button type="button" className="btn btn-primary btn-lg btn-block" disabled>Iniciar sesión con Microsoft</button>
              <div className="notice">El inicio con Entra ID se habilita cuando TI registre la aplicación (Parte 7).</div>
            </>
          ) : (
            <>
              <label className="field">
                <span>Nombre</span>
                <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" placeholder="Nombre y apellido" />
              </label>
              <label className="field">
                <span>Correo corporativo</span>
                <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="nombre@meor.com.mx" autoComplete="email" />
              </label>
              <div className="field">
                <span>Rol de prueba</span>
                <div className="role-grid" role="radiogroup">
                  {(Object.keys(ROLE_INFO) as RoleId[]).map((r) => {
                    const { color, icon: Icon } = ROLE_STYLE[r];
                    return (
                      <label key={r} className={`role-tile ${role === r ? "on" : ""}`} style={{ "--role": color } as CSSProperties}>
                        <input type="radio" name="role" checked={role === r} onChange={() => setRole(r)} />
                        <span className="rt-ico"><Icon size={18} /></span>
                        <strong>{ROLE_INFO[r].label}</strong>
                        <small>{ROLE_INFO[r].desc}</small>
                      </label>
                    );
                  })}
                </div>
              </div>
              {error && <div className="error-box">{error}</div>}
              <button className="btn btn-accent btn-lg btn-block" disabled={busy} type="submit">
                {busy ? "Entrando…" : <>Entrar <ArrowRight size={18} /></>}
              </button>
              <p className="dev-note">Modo de desarrollo: este acceso desaparece al conectar Microsoft Entra ID.</p>
            </>
          )}
        </form>
      </section>
    </div>
  );
}
