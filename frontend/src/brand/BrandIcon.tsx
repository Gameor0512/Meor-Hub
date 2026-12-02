import type { IconDef } from "./BrandContext";

interface Props {
  icon: IconDef;
  size?: number;
  color?: string;
  strokeWidth?: number;
  title?: string;
}

/** Ícono de la biblioteca MEOR: contorno, puntas redondeadas, sin relleno. */
export function BrandIcon({ icon, size = 48, color = "currentColor", strokeWidth = 2, title }: Props) {
  return (
    <svg
      viewBox="0 0 48 48"
      width={size}
      height={size}
      fill="none"
      stroke={color}
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      <g transform={icon.transform ?? undefined}>
        {icon.paths.map((d, i) => (
          <path key={i} d={d} />
        ))}
      </g>
    </svg>
  );
}

export function iconSvgSource(icon: IconDef, color = "currentColor", strokeWidth = 2): string {
  const paths = icon.paths.map((d) => `<path d="${d}"/>`).join("");
  const body = icon.transform ? `<g transform="${icon.transform}">${paths}</g>` : paths;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48" fill="none" stroke="${color}" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
}
