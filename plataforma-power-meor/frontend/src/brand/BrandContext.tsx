import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, type LayoutsResponse } from "../api/client";

export interface FontSpec {
  family: string;
  fallback: string[];
  weight: number;
}

export interface TypeSpec {
  role: "display" | "subhead" | "body" | "eyebrow" | "numeral";
  size: number;
  lineHeight: number;
  letterSpacing: number;
  uppercase?: boolean;
}

export interface Theme {
  id: string;
  name: string;
  colors: Record<string, { value: string; label: string }>;
  fontSets: Record<string, { label: string } & Record<TypeSpec["role"], FontSpec>>;
  typeScales: Record<string, Record<string, TypeSpec>>;
  layout: Record<string, { marginX: number; marginTop: number; marginBottom: number; columns: number; gutter: number }>;
  rules: Record<string, unknown>;
}

export interface IconDef {
  id: string;
  label: { es: string; en: string };
  category: string;
  keywords: string[];
  paths: string[];
  transform: string | null;
}

export interface IconManifest {
  version: number;
  grid: number;
  strokeWidth: number;
  categories: Record<string, { es: string; en: string }>;
  icons: IconDef[];
}

interface BrandState {
  theme: Theme | null;
  icons: IconManifest | null;
  iconMap: Map<string, IconDef>;
  /** Excepciones aprobadas a la regla de 5 % de amarillo, por layout. */
  accentExceptions: Map<string, string>;
  error: string | null;
}

const EMPTY: BrandState = { theme: null, icons: null, iconMap: new Map(), accentExceptions: new Map(), error: null };
const Ctx = createContext<BrandState>(EMPTY);

export function BrandProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<BrandState>(EMPTY);
  useEffect(() => {
    Promise.all([
      api.get<Theme>("/api/library/themes/meor-brandbook"),
      api.get<IconManifest>("/api/library/icons"),
      api.get<LayoutsResponse>("/api/library/layouts?slides=false"),
    ])
      .then(([theme, icons, layouts]) =>
        setState({
          theme,
          icons,
          iconMap: new Map(icons.icons.map((i) => [i.id, i])),
          accentExceptions: new Map(layouts.layouts.filter((l) => l.accentException).map((l) => [l.id, l.accentException!])),
          error: null,
        }),
      )
      .catch((e: Error) => setState((s) => ({ ...s, error: e.message })));
  }, []);
  return <Ctx.Provider value={state}>{children}</Ctx.Provider>;
}

export const useBrand = () => useContext(Ctx);

/** Resuelve `token:navy` o `#RRGGBB` a un color CSS. */
export function resolveColor(theme: Theme | null, ref: string | null | undefined, fallback = "#22263E"): string {
  if (!ref) return fallback;
  if (ref.startsWith("token:")) return theme?.colors[ref.slice(6)]?.value ?? fallback;
  return ref;
}

export function fontStack(spec: FontSpec | undefined): string {
  if (!spec) return "Lato, Arial, sans-serif";
  return [spec.family, ...spec.fallback].map((f) => (f.includes(" ") ? `"${f}"` : f)).join(", ") + ", sans-serif";
}
