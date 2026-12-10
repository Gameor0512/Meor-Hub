import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, FORMATS, type Presentation } from "../api/client";
import { useTemplates } from "../library/useLibrary";
import { SlideThumb } from "./SlideThumb";
import { useToast } from "./Toasts";

type Family = "comercial" | "ficha";

export function NewPresentationDialog({ folders, onClose, initialFamily = "comercial", initialTemplate, initialLanguage = "es" }: {
  folders: string[];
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
  const [templateId, setTemplateId] = useState<string | null>(initialTemplate ?? null);
  const [busy, setBusy] = useState(false);
  const templates = useTemplates(family, language);

  useEffect(() => {
    if (templates && !templates.some((t) => t.id === templateId)) setTemplateId(templates[0]?.id ?? null);
  }, [templates]); // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const p = await api.post<Presentation>("/api/presentations", { title: title.trim(), family, language, folder: folder.trim() || null, templateId });
      toast("Presentación creada.");
      nav(`/p/${p.id}`);
    } catch (err) {
      toast((err as Error).message, "error");
      setBusy(false);
    }
  }

  const fmt = FORMATS[family === "ficha" ? "letter-portrait" : "wide-16x9"];

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="dialog dialog-wide" onSubmit={submit} role="dialog" aria-modal aria-labelledby="new-title">
        <header>
          <span className="eyebrow">Nueva presentación</span>
          <h2 id="new-title">Elija tipo y plantilla</h2>
        </header>
        <div className="content">
          <div className="new-grid">
            <label className="field">
              <span>Título</span>
              <input className="input" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} autoFocus placeholder={family === "ficha" ? "Hubs El Florido III" : "Propuesta comercial"} />
            </label>
            <div className="field">
              <span>Tipo</span>
              <div className="segmented">
                <button type="button" className={family === "comercial" ? "on" : ""} onClick={() => setFamily("comercial")}>COMERCIAL 16:9</button>
                <button type="button" className={family === "ficha" ? "on" : ""} onClick={() => setFamily("ficha")}>FICHA CARTA</button>
              </div>
            </div>
            <div className="field">
              <span>Idioma</span>
              <div className="segmented">
                <button type="button" className={language === "es" ? "on" : ""} onClick={() => setLanguage("es")}>ESPAÑOL</button>
                <button type="button" className={language === "en" ? "on" : ""} onClick={() => setLanguage("en")}>ENGLISH</button>
              </div>
            </div>
            <label className="field">
              <span>Carpeta (opcional)</span>
              <input className="input" list="folders" value={folder} onChange={(e) => setFolder(e.target.value)} placeholder="Clientes, Tijuana…" />
              <datalist id="folders">
                {folders.map((f) => (
                  <option key={f} value={f} />
                ))}
              </datalist>
            </label>
          </div>

          <div className="field">
            <span>Plantilla</span>
            <div className={`tpl-grid ${family}`}>
              {!templates && <p className="muted-note">Cargando plantillas…</p>}
              {templates?.map((t) => (
                <button type="button" key={t.id} className={`tpl-card ${templateId === t.id ? "on" : ""}`} onClick={() => setTemplateId(t.id)}>
                  <div className="tpl-thumb">
                    <SlideThumb slide={t.cover} format={fmt} fontSetId={t.fontSetId} />
                  </div>
                  <strong>{t.name}</strong>
                  <small>{t.description}</small>
                  <em>{t.slideCount} {family === "ficha" ? (t.slideCount === 1 ? "página" : "páginas") : t.slideCount === 1 ? "lámina" : "láminas"}</em>
                </button>
              ))}
            </div>
          </div>
        </div>
        <footer>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn btn-primary" disabled={busy || !title.trim() || !templateId}>{busy ? "Creando…" : "Crear presentación"}</button>
        </footer>
      </form>
    </div>
  );
}
