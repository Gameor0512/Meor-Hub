/* Lenguaje visual de la interfaz: eje Meor Cultura (Brand Book, p. 35).
   Paleta: azul brillante, morado profundo, aqua, rojo intenso y verde, con
   complementarios salmón, ámbar, azul profundo, rosa y verde bosque. Las formas
   retoman la iconografía Cultura: personas de círculos, pastillas apiladas, la
   «L», el rehilete y el chevrón. Solo se usa en la interfaz: las láminas
   conservan la identidad corporativa navy y amarillo. */
import type { CSSProperties, ReactNode } from "react";

export const CULTURA = {
  azul: "#0072BA",
  morado: "#542375",
  aqua: "#15BBBB",
  rojo: "#C12616",
  verde: "#8CC63F",
  salmon: "#F07F5F",
  ambar: "#FEC24E",
  azulProfundo: "#1E3F8C",
  rosa: "#F6B2B6",
  bosque: "#398563",
  amarillo: "#FFC400",
  navy: "#142D4E",
} as const;

export type SectionId = "inicio" | "pendientes" | "presentaciones" | "plantillas" | "iconos" | "marca" | "estudio";

/** Cada sección de la app tiene su color de Cultura. */
export const SECTION: Record<SectionId, { color: string; soft: string; ink: string; shapes: string[] }> = {
  inicio: { color: CULTURA.navy, soft: "#E7ECF4", ink: "#FFFFFF", shapes: [CULTURA.amarillo, CULTURA.aqua, CULTURA.salmon, CULTURA.verde, CULTURA.morado] },
  pendientes: { color: CULTURA.salmon, soft: "#FDEDE8", ink: "#FFFFFF", shapes: [CULTURA.amarillo, CULTURA.navy, CULTURA.aqua, CULTURA.rosa] },
  presentaciones: { color: CULTURA.azul, soft: "#E3F0F9", ink: "#FFFFFF", shapes: [CULTURA.amarillo, CULTURA.aqua, CULTURA.azulProfundo, CULTURA.rosa] },
  plantillas: { color: CULTURA.morado, soft: "#EFE7F5", ink: "#FFFFFF", shapes: [CULTURA.amarillo, CULTURA.rosa, CULTURA.salmon, CULTURA.aqua] },
  iconos: { color: CULTURA.aqua, soft: "#E0F6F6", ink: "#0B3B44", shapes: [CULTURA.amarillo, CULTURA.navy, CULTURA.verde, CULTURA.azul] },
  marca: { color: CULTURA.bosque, soft: "#E4F1EA", ink: "#FFFFFF", shapes: [CULTURA.amarillo, CULTURA.verde, CULTURA.ambar, CULTURA.aqua] },
  estudio: { color: CULTURA.azul, soft: "#E3F0F9", ink: "#FFFFFF", shapes: [CULTURA.amarillo] },
};

export const FAMILY: Record<string, { label: string; color: string; soft: string }> = {
  comercial: { label: "Comercial 16:9", color: CULTURA.azul, soft: "#E3F0F9" },
  ficha: { label: "Ficha técnica", color: CULTURA.aqua, soft: "#E0F6F6" },
  reporte: { label: "Reporte mensual", color: CULTURA.salmon, soft: "#FDEDE8" },
  onepager: { label: "One Pager", color: CULTURA.bosque, soft: "#E4F1EA" },
  libre: { label: "Libre", color: CULTURA.morado, soft: "#EFE7F5" },
};

const AVATAR = [CULTURA.azul, CULTURA.morado, CULTURA.aqua, CULTURA.salmon, CULTURA.bosque, CULTURA.azulProfundo, CULTURA.rojo];

export function avatarColor(seed: string) {
  let h = 0;
  for (const ch of seed) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return AVATAR[h % AVATAR.length];
}

export function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("") || "·";
}

export function Avatar({ name, seed, size = 36 }: { name: string; seed: string; size?: number }) {
  return (
    <span className="avatar" style={{ width: size, height: size, background: avatarColor(seed), fontSize: size * 0.38 }} aria-hidden>
      {initials(name)}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Formas de la iconografía Cultura
// ---------------------------------------------------------------------------

type ShapeProps = { color: string; style?: CSSProperties; className?: string };

export const Shape = {
  /** Dos personas: círculos y medios círculos. */
  People: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 120 100" style={style} className={className} aria-hidden>
      <circle cx="34" cy="22" r="16" fill={color} />
      <circle cx="86" cy="22" r="16" fill={color} />
      <path d="M4 96a30 30 0 0 1 60 0z" fill={color} />
      <path d="M56 96a30 30 0 0 1 60 0z" fill={color} />
      <circle cx="60" cy="44" r="12" fill={color} opacity=".75" />
    </svg>
  ),
  /** Pastillas apiladas. */
  Pills: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 80 120" style={style} className={className} aria-hidden>
      <rect x="4" y="2" width="72" height="34" rx="17" fill={color} />
      <rect x="10" y="43" width="60" height="34" rx="17" fill={color} />
      <rect x="4" y="84" width="72" height="34" rx="17" fill={color} />
    </svg>
  ),
  /** La «L». */
  Ell: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 100 100" style={style} className={className} aria-hidden>
      <path d="M8 18a14 14 0 0 1 28 0v46h46a14 14 0 0 1 0 28H22A14 14 0 0 1 8 78z" fill={color} />
    </svg>
  ),
  /** Rehilete de cuatro aspas. */
  Pinwheel: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 100 100" style={style} className={className} aria-hidden>
      <g fill={color}>
        {[0, 90, 180, 270].map((r) => (
          <path key={r} d="M50 50V6a22 22 0 0 1 0 44z" transform={`rotate(${r} 50 50)`} />
        ))}
      </g>
    </svg>
  ),
  /** Chevrón con punto (palomita amable). */
  Check: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 100 90" style={style} className={className} aria-hidden>
      <path d="M6 30l44 44 44-44-16-16-28 28L22 14z" fill={color} />
      <circle cx="50" cy="14" r="11" fill={color} />
    </svg>
  ),
  Dot: ({ color, style, className }: ShapeProps) => (
    <svg viewBox="0 0 10 10" style={style} className={className} aria-hidden>
      <circle cx="5" cy="5" r="5" fill={color} />
    </svg>
  ),
};

/** Composición de formas que flotan en el encabezado. */
export function ShapeCloud({ colors }: { colors: string[] }) {
  const c = (i: number) => colors[i % colors.length];
  return (
    <div className="shape-cloud" aria-hidden>
      <Shape.Pinwheel color={c(0)} className="sc sc-1" />
      <Shape.Pills color={c(1)} className="sc sc-2" />
      <Shape.People color={c(2)} className="sc sc-3" />
      <Shape.Ell color={c(3)} className="sc sc-4" />
      <Shape.Check color={c(0)} className="sc sc-5" />
      <Shape.Dot color={c(1)} className="sc sc-6" />
      <Shape.Dot color={c(2)} className="sc sc-7" />
      <div className="dot-grid" />
    </div>
  );
}

export function PageBanner({ section, eyebrow, title, lead, actions, children }: {
  section: SectionId;
  eyebrow: string;
  title: ReactNode;
  lead?: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
}) {
  const s = SECTION[section];
  return (
    <section className="banner" style={{ "--banner": s.color, "--banner-ink": s.ink } as CSSProperties}>
      <ShapeCloud colors={s.shapes} />
      <div className="banner-copy">
        <span className="banner-eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        {lead && <p>{lead}</p>}
        {actions && <div className="banner-actions">{actions}</div>}
      </div>
      {children}
    </section>
  );
}

// ---------------------------------------------------------------------------
// Celebración breve (crear, exportar). Respeta «reducir movimiento».
// ---------------------------------------------------------------------------

export function celebrate() {
  if (typeof window === "undefined" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  const layer = document.createElement("div");
  layer.className = "celebrate";
  const colors = [CULTURA.amarillo, CULTURA.azul, CULTURA.aqua, CULTURA.salmon, CULTURA.verde, CULTURA.morado, CULTURA.rosa];
  const kinds = ["dot", "pill", "ring", "tri"];
  for (let i = 0; i < 36; i++) {
    const p = document.createElement("i");
    const a = (Math.PI * 2 * i) / 36 + Math.random() * 0.4;
    const d = 160 + Math.random() * 260;
    p.className = `bit ${kinds[i % kinds.length]}`;
    p.style.setProperty("--x", `${Math.cos(a) * d}px`);
    p.style.setProperty("--y", `${Math.sin(a) * d - 120}px`);
    p.style.setProperty("--r", `${Math.random() * 540 - 270}deg`);
    p.style.setProperty("--c", colors[i % colors.length]);
    p.style.animationDelay = `${Math.random() * 120}ms`;
    layer.appendChild(p);
  }
  document.body.appendChild(layer);
  setTimeout(() => layer.remove(), 1600);
}
