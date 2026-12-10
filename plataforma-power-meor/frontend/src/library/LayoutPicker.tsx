import { useMemo, useState } from "react";
import { api, FORMATS, type LayoutInfo, isLetter, type Family } from "../api/client";
import { SlideThumb } from "../components/SlideThumb";
import { useToast } from "../components/Toasts";
import type { Slide } from "../model/document";
import { useLayouts } from "./useLibrary";

/** Diálogo para insertar una lámina desde la biblioteca de layouts. */
export function LayoutPicker({ family, lang, onPick, onBlank, onClose }: {
  family: Family;
  lang: "es" | "en";
  onPick: (slide: Slide) => void;
  onBlank: () => void;
  onClose: () => void;
}) {
  const toast = useToast();
  const data = useLayouts(family, lang);
  const [cat, setCat] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const fmt = FORMATS[isLetter(family) ? "letter-portrait" : "wide-16x9"];
  const unit = isLetter(family) ? "página" : "lámina";

  const groups = useMemo(() => {
    const out = new Map<string, LayoutInfo[]>();
    for (const l of data?.layouts ?? []) {
      if (cat && l.category !== cat) continue;
      out.set(l.categoryLabel, [...(out.get(l.categoryLabel) ?? []), l]);
    }
    return out;
  }, [data, cat]);

  async function pick(l: LayoutInfo) {
    setBusy(l.id);
    try {
      // Pedir una lámina nueva garantiza ids únicos aunque se inserte varias veces.
      const [fam, name] = l.id.split("/");
      onPick(await api.get<Slide>(`/api/library/layouts/${fam}/${name}/slide?lang=${lang}`));
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(null);
    }
  }

  const cats = data ? [...new Set(data.layouts.map((l) => l.category))] : [];

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog dialog-wide" role="dialog" aria-modal aria-labelledby="lp-title">
        <header>
          <span className="eyebrow">Biblioteca MEOR</span>
          <h2 id="lp-title">Nueva {unit}</h2>
        </header>
        <div className="content">
          <div className="toolbar" style={{ marginBottom: 0 }}>
            <div className="chips">
              <button className={`chip ${cat === "" ? "on" : ""}`} onClick={() => setCat("")}>Todas</button>
              {cats.map((c) => (
                <button key={c} className={`chip ${cat === c ? "on" : ""}`} onClick={() => setCat(c)}>
                  {data!.categories[c]}
                </button>
              ))}
            </div>
            <span className="grow" />
            <button className="btn btn-outline btn-sm" onClick={onBlank}>{unit === "página" ? "Página" : "Lámina"} en blanco</button>
          </div>
          <div className="layout-scroll">
            {!data && <p className="muted-note">Cargando layouts…</p>}
            {[...groups.entries()].map(([label, items]) => (
              <section key={label}>
                <h4 className="layout-group">{label}</h4>
                <div className={`layout-grid ${isLetter(family) ? "ficha" : family}`}>
                  {items.map((l) => (
                    <button key={l.id} className="layout-card" disabled={busy !== null} onClick={() => pick(l)} title={l.description}>
                      <div className="tpl-thumb">{l.slide && <SlideThumb slide={l.slide} format={fmt} fontSetId={l.fontSetId} />}</div>
                      <strong>{busy === l.id ? "Insertando…" : l.name}</strong>
                      {l.source && <small>Base: {l.source}</small>}
                    </button>
                  ))}
                </div>
              </section>
            ))}
          </div>
        </div>
        <footer>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
        </footer>
      </div>
    </div>
  );
}
