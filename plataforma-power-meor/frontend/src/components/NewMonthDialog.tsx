/* «Nuevo mes» con vista previa: qué se copia, qué vuelve a Pendiente y cómo se recorren las fechas. */
import { ArrowRight, CalendarDays, CopyPlus, RotateCcw, Type, Users, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Presentation } from "../api/client";
import { celebrate } from "../ui/cultura";
import { useToast } from "./Toasts";

interface Preview {
  fromLabel: string;
  toLabel: string;
  title: string;
  resetSlides: number;
  replacedTexts: number;
  keptAssignees: number;
  dues: { area: string; name: string; before: string | null; after: string | null }[];
}

export function nextPeriod(period: string | null) {
  const d = period ? new Date(`${period}-01T00:00:00`) : new Date();
  d.setMonth(d.getMonth() + 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

const fmt = (iso: string | null) => (iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("es-MX", { day: "numeric", month: "short" }) : "Sin fecha");

export function NewMonthDialog({ presentationId, period, onClose }: { presentationId: string; period: string | null; onClose: () => void }) {
  const nav = useNavigate();
  const toast = useToast();
  const [target, setTarget] = useState(nextPeriod(period));
  const [pv, setPv] = useState<Preview | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setPv(null);
    setErr(null);
    if (!target) return;
    api.get<Preview>(`/api/presentations/${presentationId}/new-month/preview?period=${target}`).then(setPv).catch((e: Error) => setErr(e.message));
  }, [presentationId, target]);

  async function create() {
    setBusy(true);
    try {
      const n = await api.post<Presentation>(`/api/presentations/${presentationId}/new-month`, { period: target });
      celebrate();
      toast(`Listo: «${n.title}». Los responsables ya lo ven en «Mis pendientes».`);
      onClose();
      nav(`/p/${n.id}/tablero`);
    } catch (e) {
      toast((e as Error).message, "error");
      setBusy(false);
    }
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog nm-dialog" role="dialog" aria-modal aria-labelledby="nm-title">
        <header>
          <span className="eyebrow">Reporte mensual</span>
          <h2 id="nm-title">Preparar el siguiente mes</h2>
          <button type="button" className="dialog-x" onClick={onClose} aria-label="Cerrar"><X size={18} /></button>
        </header>
        <div className="content">
          <label className="field">
            <span>Mes del nuevo reporte</span>
            <input className="input" type="month" value={target} onChange={(e) => setTarget(e.target.value)} />
          </label>
          {err && <div className="error-box">{err}</div>}
          {!pv && !err && <p className="muted-note">Calculando lo que cambiará…</p>}
          {pv && (
            <>
              <div className="nm-title"><span>{pv.fromLabel}</span><ArrowRight size={16} /><strong>{pv.toLabel}</strong></div>
              <p className="nm-new">Se creará <strong>«{pv.title}»</strong>. El reporte actual no cambia.</p>
              <ul className="nm-list">
                <li><RotateCcw size={16} /><span><b>{pv.resetSlides}</b> láminas regresan a «Pendiente» para que cada área las actualice.</span></li>
                <li><Type size={16} /><span>{pv.replacedTexts === 0 ? <>Ningún texto menciona «{pv.fromLabel}»; el título se ajusta al nuevo mes.</> : <><b>{pv.replacedTexts}</b> {pv.replacedTexts === 1 ? "mención" : "menciones"} de «{pv.fromLabel}» {pv.replacedTexts === 1 ? "cambia" : "cambian"} a «{pv.toLabel}».</>}</span></li>
                <li><Users size={16} /><span>Se conservan <b>{pv.keptAssignees}</b> responsables en sus mismas áreas.</span></li>
              </ul>
              {pv.dues.length > 0 && (
                <table className="wz-table">
                  <thead><tr><th>Área</th><th><CalendarDays size={13} /> Fecha actual</th><th>Nueva fecha</th></tr></thead>
                  <tbody>{pv.dues.map((d) => <tr key={d.area}><td>{d.name}</td><td>{fmt(d.before)}</td><td><b>{fmt(d.after)}</b></td></tr>)}</tbody>
                </table>
              )}
            </>
          )}
        </div>
        <footer>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button type="button" className="btn btn-accent btn-lg" disabled={!pv || busy} onClick={create}><CopyPlus size={16} /> {busy ? "Creando…" : pv ? `Crear reporte de ${pv.toLabel}` : "Crear"}</button>
        </footer>
      </div>
    </div>
  );
}
