/* Asistente MEOR: inteligencia propia basada en reglas y algoritmos clásicos.
   No usa modelos de lenguaje; cada sugerencia explica la regla que la produjo. */
import { BarChart3, CheckCheck, PenLine, ShieldCheck, Sparkles, Wand2 } from "lucide-react";
import { useEffect, useState, type CSSProperties } from "react";
import { api } from "../../api/client";
import type { PresentationDocument, SlideElement, TextElement } from "../../model/document";
import { plainText } from "../textEditing";

export interface Finding {
  id: string;
  severity: "error" | "aviso" | "sugerencia";
  category: string;
  message: string;
  slide: number;
  slideId: string;
  elementId: string | null;
  fix: { type: "paragraphs"; paragraphs: unknown[] } | { type: "patch"; patch: Record<string, unknown> } | null;
}

interface ReviewResult {
  score: number;
  counts: Record<string, number>;
  findings: Finding[];
}

interface RewriteResult {
  text: string;
  changes: { rule: string; label: string; before: string; after: string }[];
  notes: string[];
}

interface DataResult {
  chartType: string;
  reasons: string[];
  title: string;
  insights: string[];
  elements: SlideElement[];
}

type Mode = "revisar" | "redactar" | "datos";
const SEV: Record<Finding["severity"], { label: string; color: string }> = {
  error: { label: "Error", color: "var(--c-rojo)" },
  aviso: { label: "Aviso", color: "var(--c-ambar)" },
  sugerencia: { label: "Sugerencia", color: "var(--c-aqua)" },
};
const CHART_LABEL: Record<string, string> = { column: "Columnas", bar: "Barras", line: "Líneas", doughnut: "Dona", pie: "Pastel", "stacked-column": "Apiladas" };

export function AssistantPanel(p: {
  doc: PresentationDocument;
  element: SlideElement | null;
  editable: boolean;
  onGoto: (slideIndex: number, elementId: string | null) => void;
  onFix: (findings: Finding[]) => void;
  onApplyText: (text: string) => void;
  onInsert: (elements: SlideElement[], newSlide: boolean) => void;
}) {
  const [mode, setMode] = useState<Mode>("revisar");
  return (
    <div className="panel-stack assistant">
      <div className="as-head">
        <span className="as-badge"><Sparkles size={16} /></span>
        <div>
          <strong>Asistente MEOR</strong>
          <small>Inteligencia propia con las reglas de marca. Sin modelos externos; nada sale de la plataforma.</small>
        </div>
      </div>
      <div className="segmented as-modes">
        <button className={mode === "revisar" ? "on" : ""} onClick={() => setMode("revisar")}><ShieldCheck size={14} /> Revisar</button>
        <button className={mode === "redactar" ? "on" : ""} onClick={() => setMode("redactar")}><PenLine size={14} /> Redactar</button>
        <button className={mode === "datos" ? "on" : ""} onClick={() => setMode("datos")}><BarChart3 size={14} /> Datos</button>
      </div>
      {mode === "revisar" && <Review {...p} />}
      {mode === "redactar" && <Write {...p} />}
      {mode === "datos" && <Data {...p} />}
    </div>
  );
}

function Review({ doc, editable, onGoto, onFix }: Parameters<typeof AssistantPanel>[0]) {
  const [res, setRes] = useState<ReviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<"" | Finding["severity"]>("");
  const [rerun, setRerun] = useState(false);

  const run = () => {
    setBusy(true);
    api.post<ReviewResult>("/api/ai/review", { document: doc }).then(setRes).finally(() => setBusy(false));
  };
  useEffect(run, []); // eslint-disable-line react-hooks/exhaustive-deps
  // Tras corregir, revisa de nuevo cuando el documento ya trae los cambios (evita usar la versión anterior).
  useEffect(() => {
    if (rerun) {
      setRerun(false);
      run();
    }
  }, [doc]); // eslint-disable-line react-hooks/exhaustive-deps

  const fixable = res?.findings.filter((f) => f.fix) ?? [];
  const list = (res?.findings ?? []).filter((f) => !filter || f.severity === filter);
  const tone = !res ? "var(--ink-300)" : res.score >= 85 ? "var(--success)" : res.score >= 65 ? "var(--c-ambar)" : "var(--c-rojo)";

  return (
    <>
      <div className="score-card" style={{ "--tone": tone } as CSSProperties}>
        <div className="score-ring" style={{ "--p": `${res?.score ?? 0}` } as CSSProperties}>
          <span>{res ? res.score : "–"}</span>
        </div>
        <div>
          <strong>Puntaje de marca</strong>
          <small>{busy ? "Revisando…" : res ? `${res.findings.length} hallazgos en ${doc.slides.length} láminas` : ""}</small>
          <div className="tool-row" style={{ marginTop: 8 }}>
            <button className="btn btn-outline btn-sm" onClick={run} disabled={busy}><ShieldCheck size={14} /> Revisar de nuevo</button>
            {editable && fixable.length > 0 && (
              <button className="btn btn-accent btn-sm" onClick={() => { setRerun(true); onFix(fixable); }}><Wand2 size={14} /> Corregir {fixable.length}</button>
            )}
          </div>
        </div>
      </div>
      {res && (
        <div className="chips">
          <button className={`chip ${filter === "" ? "on" : ""}`} onClick={() => setFilter("")}>Todos {res.findings.length}</button>
          {(Object.keys(SEV) as Finding["severity"][]).map((k) => (
            <button key={k} className={`chip ${filter === k ? "on" : ""}`} style={{ "--chip": SEV[k].color } as CSSProperties} onClick={() => setFilter(k)}>
              <i className="chip-dot" />{SEV[k].label} {res.counts[k] ?? 0}
            </button>
          ))}
        </div>
      )}
      {res && res.findings.length === 0 && <div className="lint ok">Todo en orden: la presentación cumple las reglas de marca revisadas.</div>}
      <ul className="finding-list">
        {list.map((f) => (
          <li key={f.id} className="finding" style={{ "--sev": SEV[f.severity].color } as CSSProperties}>
            <button className="fd-main" onClick={() => onGoto(f.slide - 1, f.elementId)}>
              <span className="fd-slide">{String(f.slide).padStart(2, "0")}</span>
              <span className="fd-body">
                <em>{SEV[f.severity].label} · {f.category}</em>
                <span>{f.message}</span>
              </span>
            </button>
            {editable && f.fix && (
              <button className="icon-btn fd-fix" title="Aplicar corrección" onClick={() => { onFix([f]); setRes((r) => r && { ...r, findings: r.findings.filter((x) => x.id !== f.id) }); }}>
                <CheckCheck size={16} />
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

function Write({ element, editable, onApplyText, doc }: Parameters<typeof AssistantPanel>[0]) {
  const textEl = element?.type === "text" ? (element as TextElement) : null;
  const [text, setText] = useState("");
  const [mode, setMode] = useState<"corregir" | "compactar" | "resumir">("corregir");
  const [maxWords, setMaxWords] = useState(25);
  const [res, setRes] = useState<RewriteResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (textEl) setText(plainText(textEl.paragraphs));
    setRes(null);
  }, [textEl?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function run() {
    setBusy(true);
    try {
      setRes(await api.post<RewriteResult>("/api/ai/rewrite", { text, mode, maxWords: mode === "compactar" ? maxWords : null, language: doc.meta.language }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <label className="field">
        <span>{textEl ? `Texto de «${textEl.name ?? "texto"}»` : "Texto"}</span>
        <textarea className="textarea" value={text} onChange={(e) => setText(e.target.value)} placeholder="Seleccione un cuadro de texto en la lámina o pegue aquí el texto." />
      </label>
      <div className="segmented">
        <button className={mode === "corregir" ? "on" : ""} onClick={() => setMode("corregir")}>Corregir estilo</button>
        <button className={mode === "compactar" ? "on" : ""} onClick={() => setMode("compactar")}>Compactar</button>
        <button className={mode === "resumir" ? "on" : ""} onClick={() => setMode("resumir")}>Resumir</button>
      </div>
      {mode === "compactar" && (
        <label className="field"><span>Máximo de palabras</span>
          <input className="input" type="number" min={3} max={400} value={maxWords} onChange={(e) => setMaxWords(Number(e.target.value))} /></label>
      )}
      <p className="muted-note">
        {mode === "corregir" && "Aplica la guía de voz MEOR: nombres de marca, «Clase A», m², separador de miles, sin exclamaciones ni emoji."}
        {mode === "compactar" && "Quita frases de relleno y recorta por oraciones completas hasta el límite."}
        {mode === "resumir" && "Elige las oraciones más representativas con TextRank y las convierte en viñetas. No agrega información."}
      </p>
      <button className="btn btn-primary" disabled={!text.trim() || busy} onClick={run}><Sparkles size={14} /> {busy ? "Procesando…" : "Proponer"}</button>
      {res && (
        <div className="ai-result">
          <span className="eyebrow">Propuesta</span>
          <p style={{ whiteSpace: "pre-line" }}>{res.text}</p>
          {res.changes.length > 0 && (
            <ul className="change-list">
              {res.changes.slice(0, 8).map((c, i) => (
                <li key={i}><del>{c.before}</del> → <ins>{c.after || "∅"}</ins> <small>{c.label}</small></li>
              ))}
            </ul>
          )}
          {res.notes.map((n) => <small key={n}>{n}</small>)}
          {textEl && editable && !textEl.locked && <button className="btn btn-accent btn-sm" onClick={() => onApplyText(res.text)}>Aplicar al texto</button>}
        </div>
      )}
    </>
  );
}

function Data({ doc, editable, onInsert }: Parameters<typeof AssistantPanel>[0]) {
  const [text, setText] = useState("");
  const [res, setRes] = useState<DataResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true);
    setErr(null);
    try {
      setRes(await api.post<DataResult>("/api/ai/data", { text, language: doc.meta.language, format: doc.format.id }));
    } catch (e) {
      setErr((e as Error).message);
      setRes(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <label className="field">
        <span>Tabla de datos</span>
        <textarea className="textarea mono" rows={7} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={"Pegue desde Excel, por ejemplo:\nAño\tGLA (m²)\n2023\t40,000\n2024\t55,000\n2025\t62,000"} />
      </label>
      <button className="btn btn-primary" disabled={!text.trim() || busy} onClick={run}><BarChart3 size={14} /> {busy ? "Analizando…" : "Analizar datos"}</button>
      {err && <div className="error-box">{err}</div>}
      {res && (
        <div className="ai-result">
          <span className="eyebrow">Gráfica sugerida · {CHART_LABEL[res.chartType] ?? res.chartType}</span>
          {res.reasons.map((r) => <small key={r}>{r}</small>)}
          <p><strong>{res.title}</strong></p>
          <ul className="insight-list">{res.insights.map((i) => <li key={i}>{i}</li>)}</ul>
          <small>Cifras calculadas solo con la tabla pegada. Indique la fuente antes de presentar.</small>
          {editable && (
            <div className="tool-row">
              <button className="btn btn-accent btn-sm" onClick={() => onInsert(res.elements, true)}>Insertar en lámina nueva</button>
              <button className="btn btn-outline btn-sm" onClick={() => onInsert(res.elements.filter((e) => e.type === "chart"), false)}>Solo la gráfica aquí</button>
            </div>
          )}
        </div>
      )}
    </>
  );
}
