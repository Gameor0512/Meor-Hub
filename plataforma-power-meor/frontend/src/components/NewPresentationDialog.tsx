import { BookOpen, FileText, LayoutTemplate, NotebookText, Presentation as Deck, Sparkles, X } from "lucide-react";
import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, FORMATS, isLetter, unitOf, type Family, type Presentation } from "../api/client";
import { useTemplates } from "../library/useLibrary";
import { celebrate, FAMILY } from "../ui/cultura";
import { SlideThumb } from "./SlideThumb";
import { useToast } from "./Toasts";
import { ReportWizard, type ReportBasics } from "./ReportWizard";


interface Plan {
  templateId: string;
  family: Family;
  language: "es" | "en";
  layouts: string[];
  layoutNames: string[];
  entities: Record<string, string>;
  reasons: string[];
  title: string;
}

const FAMILIES: { id: Family; label: string; desc: string; icon: typeof Deck }[] = [
  { id: "comercial", label: "Comercial", desc: "16:9 · The Right Ground", icon: Deck },
  { id: "ficha", label: "Ficha técnica", desc: "Carta · Hubs El Florido III", icon: FileText },
  { id: "reporte", label: "Reporte mensual", desc: "16:9 · colaborativo por áreas", icon: BookOpen },
  { id: "onepager", label: "One Pager", desc: "Carta · teaser para inversionistas", icon: NotebookText },
];

export function NewPresentationDialog({ folders: given, onClose, initialFamily = "comercial", initialTemplate, initialLanguage = "es" }: {
  folders?: string[];
  onClose: () => void;
  initialFamily?: Family;
  initialTemplate?: string;
  initialLanguage?: "es" | "en";
}) {
  const nav = useNavigate();
  const toast = useToast();
  const [title, setTitle] = useState("");
  const [family, setFamily] = useState<Family>(initialFamily);
  const [language, setLanguage] = useState<"es" | "en">(initialLanguage);
  const [folder, setFolder] = useState("");
  const [folders, setFolders] = useState<string[]>(given ?? []);
  const [templateId, setTemplateId] = useState<string | null>(initialTemplate ?? null);
  const [busy, setBusy] = useState(false);
  const [how, setHow] = useState<"plantilla" | "describir">("plantilla");
  const [brief, setBrief] = useState("");
  const [plan, setPlan] = useState<Plan | null>(null);
  const now = new Date();
  const [period, setPeriod] = useState(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`);
  const [wizard, setWizard] = useState<ReportBasics | null>(null);
  const templates = useTemplates(family, language);

  async function propose() {
    setBusy(true);
    try {
      setPlan(await api.post<Plan>("/api/ai/plan", { brief, family }));
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function createFromBrief() {
    setBusy(true);
    try {
      const p = await api.post<Presentation>("/api/ai/plan/create", { brief, family: plan?.family ?? family, title: title.trim() || null, folder: folder.trim() || null });
      celebrate();
      toast("El Asistente MEOR armó su presentación.");
      onClose();
      nav(`/p/${p.id}`);
    } catch (err) {
      toast((err as Error).message, "error");
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!given) api.get<string[]>("/api/presentations/folders").then(setFolders).catch(() => {});
  }, [given]);

  useEffect(() => {
    if (templates && !templates.some((t) => t.id === templateId)) setTemplateId(templates[0]?.id ?? null);
  }, [templates]); // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(e: FormEvent) {
    e.preventDefault();
    // El reporte mensual sigue con responsables y fechas antes de crearse.
    const tpl = templates?.find((t) => t.id === templateId);
    if (family === "reporte" && tpl) {
      setWizard({ title, template: tpl, language, folder, period });
      return;
    }
    setBusy(true);
    try {
      const p = await api.post<Presentation>("/api/presentations", { title: title.trim(), family, language, folder: folder.trim() || null, templateId });
      celebrate();
      toast("Presentación creada. A trabajar.");
      onClose();
      nav(`/p/${p.id}`);
    } catch (err) {
      toast((err as Error).message, "error");
      setBusy(false);
    }
  }

  const fmt = FORMATS[isLetter(family) ? "letter-portrait" : "wide-16x9"];
  const accent = FAMILY[family].color;

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="dialog dialog-wide dialog-create" onSubmit={submit} role="dialog" aria-modal aria-labelledby="new-title" style={{ "--accent": accent } as CSSProperties}>
        <header>
          <span className="eyebrow">Nueva presentación</span>
          <h2 id="new-title">{wizard ? "Nuevo reporte mensual" : "¿Qué vamos a crear?"}</h2>
          <button type="button" className="dialog-x" onClick={onClose} aria-label="Cerrar"><X size={18} /></button>
        </header>
        {wizard ? <ReportWizard basics={wizard} onBack={() => setWizard(null)} onClose={onClose} /> : (<>
        <div className="content">
          <div className="segmented how-pick">
            <button type="button" className={how === "plantilla" ? "on" : ""} onClick={() => setHow("plantilla")}><LayoutTemplate size={15} /> Desde una plantilla</button>
            <button type="button" className={how === "describir" ? "on" : ""} onClick={() => setHow("describir")}><Sparkles size={15} /> Describir con el Asistente</button>
          </div>
          {how === "describir" && (
            <div className="brief-box">
              <label className="field">
                <span>¿Qué necesita?</span>
                <textarea className="textarea" rows={4} value={brief} onChange={(e) => { setBrief(e.target.value); setPlan(null); }}
                  placeholder="Ej.: Propuesta para Daikin Applied: nave BTS de 40,000 m² en Tijuana con 2,000 kVA. Incluir servicios One Hub y fotos." />
              </label>
              <p className="muted-note">El Asistente MEOR elige la plantilla y las láminas, y llena solo los datos que usted escribe (cliente, superficie, ciudad, parque, periodo). Lo demás queda como texto de ejemplo.</p>
              {plan && (
                <div className="plan-card">
                  <div className="pc-head"><Sparkles size={16} /><strong>{plan.title}</strong><span className="badge">{plan.layouts.length} láminas · {plan.language.toUpperCase()}</span></div>
                  {plan.reasons.map((r) => <small key={r}>{r}</small>)}
                  {Object.keys(plan.entities).length > 0 && (
                    <div className="chips">{Object.entries(plan.entities).map(([k, v]) => <span key={k} className="chip on" style={{ "--chip": accent } as CSSProperties}>{k}: {v}</span>)}</div>
                  )}
                  <ol className="plan-steps">{plan.layoutNames.map((n, i) => <li key={i}>{n}</li>)}</ol>
                </div>
              )}
            </div>
          )}
          {how === "plantilla" && (<>
          <div className="family-pick" role="radiogroup" aria-label="Tipo">
            {FAMILIES.map(({ id, label, desc, icon: Icon }) => (
              <button key={id} type="button" role="radio" aria-checked={family === id} className={`family-opt ${family === id ? "on" : ""}`}
                style={{ "--fam": FAMILY[id].color, "--fam-soft": FAMILY[id].soft } as CSSProperties} onClick={() => setFamily(id)}>
                <span className="fo-ico"><Icon size={22} /></span>
                <strong>{label}</strong>
                <small>{desc}</small>
              </button>
            ))}
          </div>

          <div className="new-grid">
            <label className="field">
              <span>Título</span>
              <input className="input" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} autoFocus
                placeholder={family === "ficha" ? "Hubs El Florido III" : family === "onepager" ? "Teaser de fondo · inversionistas" : family === "reporte" ? "AXA · Reporte mensual noviembre 2026" : "Propuesta comercial"} />
            </label>
            <div className="field">
              <span>Idioma</span>
              <div className="segmented">
                <button type="button" className={language === "es" ? "on" : ""} onClick={() => setLanguage("es")}>Español</button>
                <button type="button" className={language === "en" ? "on" : ""} onClick={() => setLanguage("en")}>English</button>
              </div>
            </div>
            {family === "reporte" && (
              <label className="field">
                <span>Periodo del reporte</span>
                <input className="input" type="month" required value={period} onChange={(e) => setPeriod(e.target.value)} />
              </label>
            )}
            <label className="field">
              <span>Carpeta (opcional)</span>
              <input className="input" list="folders" value={folder} onChange={(e) => setFolder(e.target.value)} placeholder="Clientes, Tijuana, Inversionistas…" />
              <datalist id="folders">
                {folders.map((f) => <option key={f} value={f} />)}
              </datalist>
            </label>
          </div>

          <div className="field">
            <span>Plantilla</span>
            <div className={`tpl-grid ${isLetter(family) ? "ficha" : family}`}>
              {!templates && Array.from({ length: 4 }, (_, i) => <div key={i} className="tpl-card skeleton" />)}
              {templates?.map((t) => (
                <button type="button" key={t.id} className={`tpl-card ${templateId === t.id ? "on" : ""}`} onClick={() => setTemplateId(t.id)}>
                  <div className="tpl-thumb"><SlideThumb slide={t.cover} format={fmt} fontSetId={t.fontSetId} /></div>
                  <strong>{t.name}</strong>
                  <small>{t.description}</small>
                  <em>{t.slideCount} {unitOf(family, t.slideCount)}</em>
                </button>
              ))}
            </div>
          </div>
          </>)}
        </div>
        <footer>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          {how === "plantilla" ? (
            <button className="btn btn-accent btn-lg" disabled={busy || !title.trim() || !templateId || (family === "reporte" && !period)}>
              {busy ? "Creando…" : family === "reporte" ? "Siguiente: responsables" : "Crear y abrir"}
            </button>
          ) : plan ? (
            <>
              <button type="button" className="btn btn-outline btn-lg" disabled={busy} onClick={propose}>Volver a proponer</button>
              <button type="button" className="btn btn-accent btn-lg" disabled={busy} onClick={createFromBrief}>{busy ? "Creando…" : "Crear y abrir"}</button>
            </>
          ) : (
            <button type="button" className="btn btn-accent btn-lg" disabled={busy || brief.trim().length < 8} onClick={propose}><Sparkles size={16} /> {busy ? "Pensando…" : "Ver propuesta"}</button>
          )}
        </footer>
        </>)}
      </form>
    </div>
  );
}
