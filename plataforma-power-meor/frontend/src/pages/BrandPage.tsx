import { fontStack, useBrand } from "../brand/BrandContext";
import "../styles/library.css";
import { CULTURA, PageBanner } from "../ui/cultura";

const SAMPLE: Record<string, string> = {
  "numeral-xl": "3",
  "numeral-l": "65,480",
  stat: "+150",
  display: "The Right Ground",
  h1: "17 años construyendo el suelo correcto.",
  h2: "Tu operación necesita más que una nave.",
  h3: "Velocidad.",
  lead: "Servicios integrados para la instalación y operación de tu empresa.",
  body: "Ubicaciones estratégicas y capacidad de ejecución alineadas con los tiempos de tu operación.",
  caption: "Desarrollo en Tijuana · HubsPark Technology Campus",
  eyebrow: "Propuesta de valor",
  folio: "04",
};

export function BrandPage() {
  const { theme } = useBrand();
  if (!theme) return <div className="page"><p className="eyebrow">Cargando…</p></div>;
  const scale = theme.typeScales["wide-16x9"];
  const rgFonts = theme.fontSets["right-ground"];

  return (
    <div className="page">
      <PageBanner section="marca" eyebrow="Biblioteca" title="Marca y colores"
        lead={`${theme.name}. Colores del Brand Book, paleta Meor Cultura y escala tipográfica medida en The Right Ground.`} />

      <section className="brand-section">
        <h2>Paleta Meor Cultura</h2>
        <p className="muted-note" style={{ marginTop: -12, marginBottom: 20 }}>Brand Book, página 35. Da color a la interfaz de Power Meor; las láminas conservan la identidad corporativa navy y amarillo.</p>
        <div className="cultura-row">
          {([["Azul brillante", CULTURA.azul], ["Morado profundo", CULTURA.morado], ["Aqua", CULTURA.aqua], ["Rojo intenso", CULTURA.rojo], ["Verde", CULTURA.verde],
             ["Salmón", CULTURA.salmon], ["Ámbar", CULTURA.ambar], ["Azul profundo", CULTURA.azulProfundo], ["Rosa", CULTURA.rosa], ["Verde bosque", CULTURA.bosque]] as const).map(([n, c], i) => (
            <div key={n} className={`cultura-chip ${i < 5 ? "main" : ""}`} style={{ background: c }}>
              <span>{n}</span>
              <code>{c}</code>
            </div>
          ))}
        </div>
      </section>

      <section className="brand-section">
        <h2>Colores</h2>
        <div className="swatches">
          {Object.entries(theme.colors).map(([k, c]) => (
            <div key={k} className="sw">
              <div className="chip" style={{ background: c.value }} />
              <strong>{k}</strong>
              <code>{c.value}</code>
              <small>{c.label}</small>
            </div>
          ))}
        </div>
        <p className="muted-note" style={{ marginTop: 16 }}>
          Amarillo como acento, como máximo 5 % de la lámina: reglas cortas de 56 × 3 px, números de capítulo y una cifra destacada.
        </p>
      </section>

      <section className="brand-section">
        <h2>Juegos de fuentes</h2>
        <div className="fontsets">
          {Object.entries(theme.fontSets).map(([k, fs]) => (
            <div key={k} className="fontset">
              <span className="eyebrow">{k}</span>
              <strong style={{ fontFamily: fontStack(fs.display), fontWeight: fs.display.weight }}>{fs.label}</strong>
              <small>
                Titulares: {fs.display.family} {fs.display.weight} · Texto: {fs.body.family} {fs.body.weight}
              </small>
            </div>
          ))}
        </div>
        <div className="notice" style={{ marginTop: 16 }}>
          GT America y Halyard Display requieren licencia de escritorio y servidor. Mientras no estén instaladas, la vista previa y la exportación usan Lato como alternativa.
        </div>
      </section>

      <section className="brand-section">
        <h2>Escala 16:9</h2>
        <div className="type-scale">
          {Object.entries(scale).map(([k, s]) => {
            const font = rgFonts[s.role];
            const shown = Math.min(s.size, 120) * 0.5;
            return (
              <div key={k} className="type-row">
                <div className="type-meta">
                  <strong>{k}</strong>
                  <small>
                    {s.size} px · {s.role} · {s.letterSpacing} em
                  </small>
                </div>
                <div
                  style={{
                    fontFamily: fontStack(font),
                    fontWeight: font.weight,
                    fontSize: shown,
                    lineHeight: s.lineHeight,
                    letterSpacing: `${s.letterSpacing}em`,
                    textTransform: s.uppercase ? "uppercase" : "none",
                    color: "#22263E",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {SAMPLE[k] ?? k}
                </div>
              </div>
            );
          })}
        </div>
        <p className="muted-note" style={{ marginTop: 12 }}>Muestras al 50 % (cifras grandes limitadas a 120 px).</p>
      </section>
    </div>
  );
}
