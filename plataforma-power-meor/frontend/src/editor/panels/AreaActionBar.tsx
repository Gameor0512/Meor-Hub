/* Barra de acción sobre la lámina en reportes colaborativos: dice de quién es la
   lámina, en qué estado está y cuál es el siguiente paso, con botones grandes. */
import { ArrowRight, CheckCircle2, Lock, MessageSquare, RotateCcw, Send, Undo2 } from "lucide-react";
import type { CSSProperties } from "react";
import type { SlideStatus } from "../../api/client";
import { STATUS } from "./ReportPanel";

export function AreaActionBar(p: {
  areaName: string;
  areaColor: string;
  status: SlideStatus;
  mine: boolean;
  manage: boolean;
  busy?: boolean;
  nextLabel: string | null;
  onStatus: (s: SlideStatus) => void;
  onApprove: () => void;
  onComment: () => void;
  onNext: () => void;
}) {
  const st = STATUS[p.status];
  let hint: string;
  if (p.status === "aprobada") hint = "Aprobada por quien revisa el reporte.";
  else if (p.status === "lista") hint = p.manage ? "El área la entregó. Revísela y apruébela o devuélvala con un comentario." : "Entregada. Espera la revisión.";
  else if (p.mine) hint = "Actualice el contenido y márquela como lista cuando termine.";
  else if (p.manage) hint = "El área responsable aún no la entrega.";
  else hint = `Esta lámina es de ${p.areaName}; usted puede verla y comentarla.`;

  return (
    <div className="area-bar" style={{ "--area": p.areaColor, "--st": st.color } as CSSProperties}>
      <span className="ab-area"><i />{p.areaName}</span>
      <span className="ab-status">{st.label}</span>
      <span className="ab-hint">{!p.mine && !p.manage && <Lock size={13} />} {hint}</span>
      <span className="ab-actions">
        {p.mine && (p.status === "pendiente" || p.status === "en-proceso") && (
          <button className="btn btn-accent btn-sm" disabled={p.busy} onClick={() => p.onStatus("lista")}><Send size={14} /> Marcar como lista</button>
        )}
        {p.mine && p.status === "lista" && !p.manage && (
          <button className="btn btn-outline btn-sm" disabled={p.busy} onClick={() => p.onStatus("en-proceso")}><RotateCcw size={14} /> Seguir editando</button>
        )}
        {p.manage && p.status === "lista" && (
          <>
            <button className="btn btn-accent btn-sm" disabled={p.busy} onClick={p.onApprove}><CheckCircle2 size={14} /> Aprobar</button>
            <button className="btn btn-outline btn-sm" disabled={p.busy} onClick={p.onComment} title="Devolver con un comentario desde el panel Reporte"><Undo2 size={14} /> Devolver</button>
          </>
        )}
        <button className="btn btn-ghost btn-sm" onClick={p.onComment}><MessageSquare size={14} /> Comentar</button>
        {p.nextLabel && <button className="btn btn-ghost btn-sm" onClick={p.onNext} title="Ir a la siguiente lámina pendiente">{p.nextLabel} <ArrowRight size={14} /></button>}
      </span>
    </div>
  );
}
