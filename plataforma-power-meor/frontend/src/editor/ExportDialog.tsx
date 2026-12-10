import { Download, FileText, Presentation as PptIcon, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Version } from "../api/client";
import { formatDate } from "../pages/PresentationsPage";
import { celebrate } from "../ui/cultura";

export interface ExportJob {
  id: string;
  status: "pendiente" | "ejecutando" | "terminado" | "error";
  format: "pptx" | "pdf";
  versionNumber: number | null;
  filename: string | null;
  size: number | null;
  warnings: string[];
  error: string | null;
  attempts: number;
  createdAt: string;
  finishedAt: string | null;
  createdBy: string | null;
}

const STATUS: Record<ExportJob["status"], string> = {
  pendiente: "En cola",
  ejecutando: "Generando",
  terminado: "Listo",
  error: "Error",
};

const kb = (n: number | null) => (n ? (n > 1024 * 1024 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.round(n / 1024)} KB`) : "");

function download(job: ExportJob) {
  const a = document.createElement("a");
  a.href = `/api/jobs/${job.id}/download`;
  a.download = job.filename ?? "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export function ExportDialog({ presentationId, canEdit, pendingPhotos, beforeExport, onClose, onVersionCreated }: {
  presentationId: string;
  canEdit: boolean;
  pendingPhotos: number;
  beforeExport: () => Promise<void>;
  onClose: () => void;
  onVersionCreated: () => void;
}) {
  const [format, setFormat] = useState<"pptx" | "pdf">("pptx");
  const [version, setVersion] = useState<string>("actual");
  const [fonts, setFonts] = useState<"marca" | "compatible">("marca");
  const [placeholders, setPlaceholders] = useState(true);
  const [versions, setVersions] = useState<Version[]>([]);
  const [history, setHistory] = useState<ExportJob[]>([]);
  const [job, setJob] = useState<ExportJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [pdfOk, setPdfOk] = useState(true);
  const [pdfEngine, setPdfEngine] = useState<string | null>(null);
  const timer = useRef<number | undefined>(undefined);

  const loadHistory = useCallback(() => {
    api.get<ExportJob[]>(`/api/presentations/${presentationId}/exports`).then(setHistory).catch(() => {});
  }, [presentationId]);

  useEffect(() => {
    api.get<Version[]>(`/api/presentations/${presentationId}/versions`).then(setVersions).catch(() => {});
    loadHistory();
    api.get<{ pdf: boolean; pdfEngine: string | null }>("/api/exports/capabilities").then((c) => {
      setPdfOk(c.pdf);
      setPdfEngine(c.pdfEngine);
      if (!c.pdf) setFormat("pptx");
    }).catch(() => {});
    return () => window.clearTimeout(timer.current);
  }, [presentationId, loadHistory]);

  const poll = (id: string) => {
    api.get<ExportJob>(`/api/jobs/${id}`).then((j) => {
      setJob(j);
      if (j.status === "terminado") {
        setBusy(false);
        celebrate();
        download(j);
        loadHistory();
      } else if (j.status === "error") {
        setBusy(false);
        loadHistory();
      } else {
        timer.current = window.setTimeout(() => poll(id), 1000);
      }
    });
  };

  async function start() {
    setBusy(true);
    setJob(null);
    try {
      await beforeExport();
      const j = await api.post<ExportJob>(`/api/presentations/${presentationId}/exports`, {
        format,
        versionNumber: version === "actual" ? null : Number(version),
        options: { fonts, placeholders },
      });
      setJob(j);
      if (version === "actual") onVersionCreated();
      poll(j.id);
    } catch (e) {
      setBusy(false);
      setJob({ id: "", status: "error", format, versionNumber: null, filename: null, size: null, warnings: [], error: (e as Error).message, attempts: 0, createdAt: "", finishedAt: null, createdBy: null });
    }
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && !busy && onClose()}>
      <div className="dialog" style={{ width: "min(720px, calc(100vw - 32px))" }} role="dialog" aria-modal aria-labelledby="ex-title">
        <header>
          <span className="eyebrow">Exportar</span>
          <h2 id="ex-title">Descargar la presentación</h2>
        </header>
        <div className="content">
          <div className="choice-grid">
            <button type="button" className={`choice ${format === "pptx" ? "selected" : ""}`} onClick={() => setFormat("pptx")} disabled={busy}>
              <PptIcon size={22} />
              <strong>PowerPoint (PPTX)</strong>
              <small>Editable: textos, tablas y gráficas siguen siendo editables en PowerPoint.</small>
            </button>
            <button type="button" className={`choice ${format === "pdf" ? "selected" : ""}`} onClick={() => setFormat("pdf")} disabled={busy || !pdfOk}>
              <FileText size={22} />
              <strong>PDF</strong>
              <small>{pdfOk
                ? pdfEngine === "powerpoint"
                  ? "Para enviar o imprimir. Lo genera PowerPoint de esta PC; tarda alrededor de medio minuto."
                  : "Para enviar o imprimir. Fuentes incrustadas; se ve igual en cualquier equipo."
                : "Para generar PDF, esta PC necesita Microsoft PowerPoint o LibreOffice. Mientras tanto, exporte en PPTX."}</small>
            </button>
          </div>

          <div className="export-grid">
            <label className="field">
              <span>Versión</span>
              <select className="select" value={version} onChange={(e) => setVersion(e.target.value)} disabled={busy}>
                <option value="actual">{canEdit ? "Estado actual (se guarda como versión)" : "Última versión guardada"}</option>
                {versions.map((v) => (
                  <option key={v.id} value={v.number}>v{v.number} · {v.label}</option>
                ))}
              </select>
            </label>
            <div className="field">
              <span>Fuentes</span>
              <div className="segmented">
                <button type="button" className={fonts === "marca" ? "on" : ""} onClick={() => setFonts("marca")} disabled={busy}>MARCA</button>
                <button type="button" className={fonts === "compatible" ? "on" : ""} onClick={() => setFonts("compatible")} disabled={busy}>COMPATIBLE</button>
              </div>
            </div>
          </div>
          <p className="muted-note">
            {fonts === "marca"
              ? format === "pptx"
                ? "Usa GT America y Lato. En equipos sin esas fuentes, PowerPoint las sustituye; elija «Compatible» si enviará el archivo editable fuera de MEOR."
                : "El PDF incrusta las fuentes. Mientras no esté la licencia de GT America, se usa Lato."
              : "Usa Arial en todos los textos: se ve igual en cualquier computadora, con menos carácter de marca."}
          </p>

          {pendingPhotos > 0 && (
            <label className="check" style={{ alignItems: "flex-start" }}>
              <input type="checkbox" checked={placeholders} onChange={(e) => setPlaceholders(e.target.checked)} disabled={busy} />
              <span>
                Incluir los {pendingPhotos} espacios para fotografía pendientes
                <small className="muted-note" style={{ display: "block" }}>Desmárquelo para un archivo final sin marcos de «Fotografía oficial MEOR».</small>
              </span>
            </label>
          )}

          {job && (
            <div className={`export-status ${job.status}`}>
              <strong>{STATUS[job.status]}</strong>
              {job.status === "terminado" && (
                <>
                  <span>{job.filename} · {kb(job.size)}</span>
                  <button className="btn btn-outline btn-sm" onClick={() => download(job)}><Download size={14} /> Descargar de nuevo</button>
                </>
              )}
              {(job.status === "pendiente" || job.status === "ejecutando") && <span className="spinner" aria-hidden />}
              {job.status === "error" && <span>{job.error}</span>}
              {job.warnings.length > 0 && <small>{job.warnings.join(" ")}</small>}
            </div>
          )}

          {history.length > 0 && (
            <div>
              <span className="eyebrow">Exportaciones recientes</span>
              <ul className="export-history">
                {history.slice(0, 6).map((h) => (
                  <li key={h.id}>
                    <span className={`badge ${h.status === "terminado" ? "badge-success" : h.status === "error" ? "badge-accent" : "badge-muted"}`}>{h.format.toUpperCase()}</span>
                    <span className="eh-name">{h.filename ?? `v${h.versionNumber}`}</span>
                    <span className="eh-meta">{h.createdBy} · {formatDate(h.createdAt)}</span>
                    {h.status === "terminado" ? (
                      <button className="icon-btn" title="Descargar" onClick={() => download(h)}><Download size={14} /></button>
                    ) : (
                      <span className="eh-meta">{STATUS[h.status]}</span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
        <footer>
          <button className="btn btn-ghost" onClick={onClose} disabled={busy}>Cerrar</button>
          <button className="btn btn-accent" onClick={start} disabled={busy}>
            {job?.status === "error" ? <><RotateCcw size={14} /> Reintentar</> : <><Download size={14} /> {busy ? "Generando…" : `Exportar ${format.toUpperCase()}`}</>}
          </button>
        </footer>
      </div>
    </div>
  );
}
