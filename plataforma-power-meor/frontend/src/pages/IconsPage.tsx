import { Check, Copy, Download } from "lucide-react";
import { useMemo, useState } from "react";
import { BrandIcon, iconSvgSource } from "../brand/BrandIcon";
import { useBrand, type IconDef } from "../brand/BrandContext";
import { useToast } from "../components/Toasts";
import "../styles/library.css";

const NAVY = "#22263E";
const YELLOW = "#FFCC03";

export function IconsPage() {
  const { icons } = useBrand();
  const toast = useToast();
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [lang, setLang] = useState<"es" | "en">("es");
  const [bg, setBg] = useState<"navy" | "white">("navy");
  const [sel, setSel] = useState<IconDef | null>(null);
  const [copied, setCopied] = useState(false);

  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (icons?.icons ?? []).filter(
      (i) =>
        (!cat || i.category === cat) &&
        (!t || i.id.includes(t) || i.label.es.toLowerCase().includes(t) || i.label.en.toLowerCase().includes(t) || i.keywords.some((k) => k.includes(t))),
    );
  }, [icons, q, cat]);

  const color = bg === "navy" ? YELLOW : NAVY;
  const current = sel ?? list[0] ?? null;

  function download(icon: IconDef, c: string, suffix: string) {
    const blob = new Blob([iconSvgSource(icon, c)], { type: "image/svg+xml" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `meor-${icon.id}-${suffix}.svg`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  async function copy(icon: IconDef) {
    await navigator.clipboard.writeText(iconSvgSource(icon, color));
    setCopied(true);
    toast("SVG copiado.");
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <span className="eyebrow eyebrow-rule">Biblioteca</span>
          <h1>Íconos MEOR</h1>
          <p className="lead">
            {icons?.icons.length ?? 0} íconos de contorno en retícula de 48, trazo 2, puntas redondeadas y sin relleno. Amarillo sobre navy, navy sobre blanco.
          </p>
        </div>
      </div>

      <div className="toolbar">
        <input className="input grow" placeholder="Buscar en español o inglés" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="select" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Categoría">
          <option value="">Todas las categorías</option>
          {icons &&
            Object.entries(icons.categories).map(([k, v]) => (
              <option key={k} value={k}>
                {v.es}
              </option>
            ))}
        </select>
        <div className="segmented" role="group" aria-label="Fondo">
          <button className={bg === "navy" ? "on" : ""} onClick={() => setBg("navy")}>
            NAVY
          </button>
          <button className={bg === "white" ? "on" : ""} onClick={() => setBg("white")}>
            BLANCO
          </button>
        </div>
        <div className="segmented" role="group" aria-label="Idioma">
          <button className={lang === "es" ? "on" : ""} onClick={() => setLang("es")}>
            ES
          </button>
          <button className={lang === "en" ? "on" : ""} onClick={() => setLang("en")}>
            EN
          </button>
        </div>
      </div>

      <div className="icons-layout">
        <div className={`icon-grid ${bg}`}>
          {list.map((i) => (
            <button key={i.id} className={`icon-cell ${current?.id === i.id ? "on" : ""}`} onClick={() => setSel(i)}>
              <BrandIcon icon={i} size={48} color={color} />
              <span>{i.label[lang]}</span>
            </button>
          ))}
          {list.length === 0 && <p className="muted-note">Sin resultados.</p>}
        </div>

        {current && (
          <aside className="icon-detail">
            <span className="eyebrow">{icons?.categories[current.category]?.[lang]}</span>
            <h2>{current.label[lang]}</h2>
            <div className="icon-specimen">
              <div style={{ background: NAVY }}>
                <BrandIcon icon={current} size={120} color={YELLOW} />
              </div>
              <div style={{ background: "#fff" }}>
                <BrandIcon icon={current} size={120} color={NAVY} />
              </div>
            </div>
            <div className="icon-sizes">
              {[24, 32, 48, 64].map((s) => (
                <div key={s}>
                  <BrandIcon icon={current} size={s} color={NAVY} />
                  <small>{s}</small>
                </div>
              ))}
            </div>
            <div className="props">
              <div className="prop-row"><span>Id</span><div>{current.id}</div></div>
              <div className="prop-row"><span>Español</span><div>{current.label.es}</div></div>
              <div className="prop-row"><span>English</span><div>{current.label.en}</div></div>
              <div className="prop-row"><span>Claves</span><div>{current.keywords.join(", ")}</div></div>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              <button className="btn btn-outline btn-sm" onClick={() => copy(current)}>
                {copied ? <Check size={14} /> : <Copy size={14} />} Copiar SVG
              </button>
              <button className="btn btn-outline btn-sm" onClick={() => download(current, YELLOW, "amarillo")}>
                <Download size={14} /> Amarillo
              </button>
              <button className="btn btn-outline btn-sm" onClick={() => download(current, NAVY, "navy")}>
                <Download size={14} /> Navy
              </button>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
