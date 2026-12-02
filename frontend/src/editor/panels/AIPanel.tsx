import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type AIStatus, type RewriteResult } from "../../api/client";
import type { SlideElement, TextElement } from "../../model/document";

export function AIPanel({ element, editable, language, onApply }: { element: SlideElement | null; editable: boolean; language: string; onApply: (t: string) => void }) {
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [text, setText] = useState("");
  const [tone, setTone] = useState("ejecutivo");
  const [maxWords, setMaxWords] = useState(25);
  const [result, setResult] = useState<RewriteResult | null>(null);
  const [busy, setBusy] = useState(false);
  const textEl = element?.type === "text" ? (element as TextElement) : null;

  useEffect(() => {
    api.get<AIStatus>("/api/ai/status").then(setStatus);
  }, []);
  useEffect(() => {
    if (textEl) setText(textEl.paragraphs.map((p) => p.runs.map((r) => r.text).join("")).join("\n"));
    setResult(null);
  }, [textEl?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function run() {
    setBusy(true);
    try {
      setResult(await api.post<RewriteResult>("/api/ai/rewrite", { text, tone, language, maxWords }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">Asistente de IA</span>
        {status && (
          <p className="muted-note" style={{ marginTop: 8 }}>
            Proveedor: {status.provider}
            {status.simulated && " · aún no hay proveedor autorizado; las respuestas son de prueba y no salen de la plataforma."}
          </p>
        )}
      </div>
      <label className="field">
        <span>{textEl ? "Texto seleccionado" : "Texto a reescribir"}</span>
        <textarea className="textarea" value={text} onChange={(e) => setText(e.target.value)} placeholder="Seleccione un cuadro de texto en el lienzo o escriba aquí." />
      </label>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 110px", gap: 8 }}>
        <label className="field">
          <span>Tono</span>
          <select className="select" value={tone} onChange={(e) => setTone(e.target.value)}>
            <option value="ejecutivo">Ejecutivo</option>
            <option value="comercial">Comercial</option>
            <option value="tecnico">Técnico</option>
          </select>
        </label>
        <label className="field">
          <span>Máx. palabras</span>
          <input className="input" type="number" min={3} max={400} value={maxWords} onChange={(e) => setMaxWords(Number(e.target.value))} />
        </label>
      </div>
      <button className="btn btn-primary" disabled={!text.trim() || busy || !status?.enabled} onClick={run}>
        <Sparkles size={14} /> {busy ? "Proponiendo…" : "Proponer redacción"}
      </button>
      {result && (
        <div className="ai-result">
          <span className="eyebrow">Propuesta</span>
          <p>{result.text}</p>
          {result.notes.map((n) => (
            <small key={n}>{n}</small>
          ))}
          {textEl && editable && !textEl.locked && (
            <button className="btn btn-outline btn-sm" onClick={() => onApply(result.text)}>
              Aplicar al texto
            </button>
          )}
        </div>
      )}
      <p className="muted-note">La IA propone; usted revisa y decide. No agrega cifras ni fuentes que no estén en el texto. Generación de estructura y recomendaciones de layout: Parte 6.</p>
    </div>
  );
}
