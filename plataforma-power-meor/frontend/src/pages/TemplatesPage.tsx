import { useEffect, useState } from "react";
import { api, FORMATS, isLetter, unitOf, type Family, type TemplateInfo } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { NewPresentationDialog } from "../components/NewPresentationDialog";
import { SlideThumb } from "../components/SlideThumb";
import { useLayouts, useTemplates } from "../library/useLibrary";
import "../styles/library.css";
import { FAMILY, PageBanner } from "../ui/cultura";


export function TemplatesPage() {
  const { can } = useAuth();
  const [family, setFamily] = useState<Family>("comercial");
  const [lang, setLang] = useState<"es" | "en">("es");
  const [view, setView] = useState<"plantillas" | "layouts">("plantillas");
  const [open, setOpen] = useState<TemplateInfo | null>(null);
  const [use, setUse] = useState<TemplateInfo | null>(null);
  const [folders, setFolders] = useState<string[]>([]);
  const templates = useTemplates(family, lang);
  const layouts = useLayouts(view === "layouts" ? family : null, lang);
  const fmt = FORMATS[isLetter(family) ? "letter-portrait" : "wide-16x9"];

  useEffect(() => {
    api.get<string[]>("/api/presentations/folders").then(setFolders).catch(() => {});
  }, []);

  return (
    <div className="page">
      <PageBanner section="plantillas" eyebrow="Biblioteca" title="Plantillas MEOR"
        lead="Esqueletos listos para usar: The Right Ground, la ficha Hubs El Florido III, el reporte mensual y el One Pager para inversionistas." />

      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Tipo">
          <button className={family === "comercial" ? "on" : ""} onClick={() => setFamily("comercial")}>COMERCIAL 16:9</button>
          <button className={family === "ficha" ? "on" : ""} onClick={() => setFamily("ficha")}>FICHA CARTA</button>
          <button className={family === "reporte" ? "on" : ""} onClick={() => setFamily("reporte")}>REPORTE MENSUAL</button>
          <button className={family === "onepager" ? "on" : ""} onClick={() => setFamily("onepager")}>ONE PAGER</button>
        </div>
        <div className="segmented" role="group" aria-label="Vista">
          <button className={view === "plantillas" ? "on" : ""} onClick={() => setView("plantillas")}>PLANTILLAS</button>
          <button className={view === "layouts" ? "on" : ""} onClick={() => setView("layouts")}>LAYOUTS</button>
        </div>
        <span className="grow" />
        <div className="segmented" role="group" aria-label="Idioma">
          <button className={lang === "es" ? "on" : ""} onClick={() => setLang("es")}>ES</button>
          <button className={lang === "en" ? "on" : ""} onClick={() => setLang("en")}>EN</button>
        </div>
      </div>

      {view === "plantillas" && (
        <div className="tpl-page-grid">
          {!templates && <p className="muted-note">Cargando…</p>}
          {templates?.map((t) => (
            <article key={t.id} className="p-card">
              <button className="thumb thumb-btn" onClick={() => setOpen(t)} title="Ver todas las láminas">
                <SlideThumb slide={t.cover} format={fmt} fontSetId={t.fontSetId} maxHeight={170} />
              </button>
              <div className="body">
                <div className="meta">
                  <span className="badge">{FAMILY[family].label}</span>
                  <span className="badge badge-muted">{t.slideCount} {unitOf(family, t.slideCount, true)}</span>
                </div>
                <h3>{t.name}</h3>
                <p className="muted-note">{t.description}</p>
              </div>
              <div className="foot">
                <button className="btn btn-ghost btn-sm" onClick={() => setOpen(t)}>Ver láminas</button>
                {can("editor") && <button className="btn btn-primary btn-sm" onClick={() => setUse(t)}>Usar plantilla</button>}
              </div>
            </article>
          ))}
        </div>
      )}

      {view === "layouts" && (
        <div>
          {!layouts && <p className="muted-note">Cargando…</p>}
          {layouts &&
            Object.entries(layouts.categories).map(([cat, label]) => {
              const items = layouts.layouts.filter((l) => l.category === cat);
              if (!items.length) return null;
              return (
                <section key={cat} className="brand-section">
                  <h2>{label}</h2>
                  <div className={`layout-grid big ${isLetter(family) ? "ficha" : family}`}>
                    {items.map((l) => (
                      <figure key={l.id} className="layout-fig">
                        <div className="tpl-thumb">{l.slide && <SlideThumb slide={l.slide} format={fmt} fontSetId={l.fontSetId} />}</div>
                        <figcaption>
                          <strong>{l.name}</strong>
                          <small>{l.description}</small>
                          {l.source && <em>Base: {l.source}</em>}
                          {l.accentException && <em className="exc">Excepción de amarillo aprobada</em>}
                        </figcaption>
                      </figure>
                    ))}
                  </div>
                </section>
              );
            })}
        </div>
      )}

      {open && (
        <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && setOpen(null)}>
          <div className="dialog dialog-wide" role="dialog" aria-modal>
            <header>
              <span className="eyebrow">Plantilla · {open.slideCount} {unitOf(family, open.slideCount)}</span>
              <h2>{open.name}</h2>
            </header>
            <div className={`content version-preview ${isLetter(family) ? "ficha" : family}`}>
              {open.slides.map((s, i) => (
                <SlideThumb key={s.id} slide={s} format={fmt} fontSetId={open.fontSetId} folio={i + 1} />
              ))}
            </div>
            <footer>
              <button className="btn btn-ghost" onClick={() => setOpen(null)}>Cerrar</button>
              {can("editor") && <button className="btn btn-primary" onClick={() => { setUse(open); setOpen(null); }}>Usar plantilla</button>}
            </footer>
          </div>
        </div>
      )}

      {use && <NewPresentationDialog folders={folders} initialFamily={use.family} initialTemplate={use.id} initialLanguage={lang} onClose={() => setUse(null)} />}
    </div>
  );
}
