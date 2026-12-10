/* Recorrido de bienvenida en tres pasos. Aparece una vez por persona y se puede
   volver a abrir desde «Ayuda» en la barra lateral. */
import { ArrowLeft, ArrowRight, LayoutDashboard, ListChecks, MessageSquare, Send, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

const KEY = (userId: string) => `pm-tour-v1-${userId}`;

export function tourSeen(userId: string): boolean {
  try { return localStorage.getItem(KEY(userId)) === "1"; } catch { return true; }
}

function markSeen(userId: string) {
  try { localStorage.setItem(KEY(userId), "1"); } catch { /* sin almacenamiento: se mostrará de nuevo */ }
}

const STEPS: { icon: ReactNode; title: string; body: ReactNode; color: string }[] = [
  {
    icon: <ListChecks size={34} />, color: "var(--c-salmon)", title: "Sus pendientes en un solo lugar",
    body: <>En la barra lateral, <b>Mis pendientes</b> muestra cada lámina que espera por usted, con su fecha límite. El número indica cuántas son; se pone en rojo si alguna está vencida.</>,
  },
  {
    icon: <Send size={34} />, color: "var(--c-azul)", title: "Un clic para abrir y entregar",
    body: <>Abra la lámina, actualice textos, cifras o fotografías y presione <b>Marcar como lista</b>. Los cambios se guardan solos. La barra sobre la lámina le dice siempre cuál es el siguiente paso.</>,
  },
  {
    icon: <MessageSquare size={34} />, color: "var(--c-aqua)", title: "Comentarios y revisión",
    body: <>Use <b>Comentar</b> para dudas sobre una lámina. Quien administra el reporte la aprueba o se la devuelve con un comentario, y usted la verá de nuevo en sus pendientes.</>,
  },
  {
    icon: <LayoutDashboard size={34} />, color: "var(--c-bosque)", title: "El avance de todos, en el tablero",
    body: <>El <b>Tablero</b> de cada reporte muestra todas las áreas, sus responsables, fechas y el estado de cada lámina. Desde ahí también se prepara el siguiente mes.</>,
  },
];

export function WelcomeTour({ userId, name, onClose }: { userId: string; name: string; onClose: () => void }) {
  const nav = useNavigate();
  const [i, setI] = useState(0);
  const step = STEPS[i];
  const last = i === STEPS.length - 1;
  const close = () => { markSeen(userId); onClose(); };

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && close()}>
      <div className="dialog tour" role="dialog" aria-modal aria-labelledby="tour-title">
        <button type="button" className="dialog-x" onClick={close} aria-label="Cerrar"><X size={18} /></button>
        <div className="tour-art" style={{ background: step.color }}>{step.icon}</div>
        <div className="tour-body">
          {i === 0 && <span className="eyebrow">Hola, {name.split(" ")[0]}</span>}
          <h2 id="tour-title">{step.title}</h2>
          <p>{step.body}</p>
        </div>
        <footer>
          <div className="tour-dots" aria-label={`Paso ${i + 1} de ${STEPS.length}`}>
            {STEPS.map((_, k) => <button key={k} className={k === i ? "on" : ""} onClick={() => setI(k)} aria-label={`Paso ${k + 1}`} />)}
          </div>
          <span className="grow" />
          {i > 0 ? <button className="btn btn-ghost" onClick={() => setI(i - 1)}><ArrowLeft size={15} /> Anterior</button>
            : <button className="btn btn-ghost" onClick={close}>Omitir</button>}
          {last
            ? <button className="btn btn-accent btn-lg" onClick={() => { close(); nav("/pendientes"); }}>Ver mis pendientes <ArrowRight size={16} /></button>
            : <button className="btn btn-accent btn-lg" onClick={() => setI(i + 1)}>Siguiente <ArrowRight size={16} /></button>}
        </footer>
      </div>
    </div>
  );
}
