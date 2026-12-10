import { memo, useEffect, useMemo, useRef, type CSSProperties, type ReactNode } from "react";
import { htmlToParagraphs, paragraphsToHtml } from "../editor/textEditing";
import { ChartView } from "./ChartView";
import { TableView } from "./TableView";
import { fontStack, resolveColor, useBrand, type Theme } from "../brand/BrandContext";
import type {
  PageFormat,
  Paragraph,
  Slide,
  SlideElement,
  TextElement,
  TextStyle,
} from "../model/document";

/* Renderizador de lectura del modelo nativo (SVG). Sirve para miniaturas y vista
   previa. El editor interactivo (Konva) de la Parte 2 lee el mismo modelo, así
   que ambos deben coincidir con lo que exporta el PPTX. */

interface Props {
  slide: Slide;
  format: PageFormat;
  fontSetId: string;
  selectedId?: string | null;
  onSelect?: (id: string | null) => void;
  /** Texto en edición directa sobre la lámina. */
  editingTextId?: string | null;
  onTextCommit?: (id: string, paragraphs: Paragraph[]) => void;
  /** Número de página para los textos con {{folio}}. */
  folio?: number;
  /** Celda de tabla en edición directa. */
  editingCell?: { id: string; r: number; c: number } | null;
  selectedCell?: { id: string; r: number; c: number } | null;
  onCellCommit?: (id: string, r: number, c: number, paragraphs: Paragraph[], move: "next" | "prev" | null) => void;
  onCellPaste?: (id: string, r: number, c: number, grid: string[][]) => void;
  className?: string;
  style?: CSSProperties;
}

const LOGO_FILE: Record<string, string> = {
  "meor-blue": "meor-blue.png",
  "meor-white": "meor-white.png",
  isotipo: "isotipo.png",
  "isotipo-yellow-bg": "isotipo-yellow-bg.png",
};

export const SlideRenderer = memo(function SlideRenderer({ slide, format, fontSetId, selectedId, onSelect, editingTextId, onTextCommit, folio = 1, editingCell, selectedCell, onCellCommit, onCellPaste, className, style }: Props) {
  const { theme, iconMap } = useBrand();
  const c = (ref: string | null | undefined, fb?: string) => resolveColor(theme, ref, fb);
  const interactive = Boolean(onSelect);
  const bg = slide.background;
  const slideDark = luminance(c(bg.color, "#FFFFFF")) < 0.45;
  const elements = useMemo(() => withFolio(slide.elements as SlideElement[], folio, editingTextId ?? null), [slide.elements, folio, editingTextId]);

  return (
    <svg
      className={className}
      style={{ display: "block", width: "100%", height: "auto", ...style }}
      viewBox={`0 0 ${format.width} ${format.height}`}
      xmlns="http://www.w3.org/2000/svg"
      onClick={interactive ? () => onSelect?.(null) : undefined}
    >
      <rect width={format.width} height={format.height} fill={c(bg.color, "#FFFFFF")} />
      {bg.assetId && (
        <image href={`/api/assets/${bg.assetId}/content`} width={format.width} height={format.height} preserveAspectRatio="xMidYMid slice" />
      )}
      {bg.scrim && <rect width={format.width} height={format.height} fill={c(bg.scrim.color)} opacity={bg.scrim.opacity} />}

      {elements.map((el) => {
        if (el.hidden) return null;
        const rot = el.rotation ? `rotate(${el.rotation} ${el.x + el.width / 2} ${el.y + el.height / 2})` : undefined;
        return (
          <g
            key={el.id}
            transform={rot}
            opacity={el.opacity}
            style={interactive ? { cursor: "pointer" } : undefined}
            onClick={
              interactive
                ? (e) => {
                    e.stopPropagation();
                    onSelect?.(el.id);
                  }
                : undefined
            }
          >
            {el.type === "text" && el.id === editingTextId && onTextCommit ? (
              <EditableTextBox el={el} theme={theme} fontSetId={fontSetId} formatId={format.id} c={c} onCommit={onTextCommit} />
            ) : (
              renderElement(el, theme, fontSetId, format, iconMap, c, {
                dark: slideDark,
                editing:
                  el.type === "table" && editingCell?.id === el.id && onCellCommit && onCellPaste
                    ? {
                        r: editingCell.r,
                        c: editingCell.c,
                        onCommit: (paras, move) => onCellCommit(el.id, editingCell.r, editingCell.c, paras, move),
                        onPasteGrid: (grid) => onCellPaste(el.id, editingCell.r, editingCell.c, grid),
                      }
                    : null,
                selectedCell: selectedCell?.id === el.id ? selectedCell : null,
              })
            )}
            {interactive && selectedId === el.id && (
              <rect
                x={el.x}
                y={el.y}
                width={el.width}
                height={el.height}
                fill="none"
                stroke="#FFC400"
                strokeWidth={2}
                vectorEffect="non-scaling-stroke"
                pointerEvents="none"
              />
            )}
          </g>
        );
      })}
    </svg>
  );
});

type C = (ref: string | null | undefined, fb?: string) => string;

const AUTO = /\{\{(folio|capitulo)\}\}/g;

/** Sustituye {{folio}} (número de página) y {{capitulo}} (folio − 1) con dos dígitos.
    El texto en edición conserva los marcadores. */
function withFolio(list: SlideElement[], folio: number, skip: string | null): SlideElement[] {
  const values: Record<string, string> = {
    folio: String(folio).padStart(2, "0"),
    capitulo: String(Math.max(folio - 1, 0)).padStart(2, "0"),
  };
  return list.map((e) =>
    e.type === "text" && e.id !== skip && e.paragraphs.some((p) => p.runs.some((r) => r.text.includes("{{")))
      ? { ...e, paragraphs: e.paragraphs.map((p) => ({ ...p, runs: p.runs.map((r) => ({ ...r, text: r.text.replace(AUTO, (_, k: string) => values[k]) })) })) }
      : e,
  );
}

function luminance(hex: string) {
  const h = hex.replace("#", "");
  if (h.length !== 6) return 1;
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

interface RenderCtx {
  dark: boolean;
  editing: import("./TableView").CellEditing | null;
  selectedCell: { r: number; c: number } | null;
}

function renderElement(
  el: SlideElement,
  theme: Theme | null,
  fontSetId: string,
  format: PageFormat,
  iconMap: Map<string, import("../brand/BrandContext").IconDef>,
  c: C,
  ctx: RenderCtx,
): ReactNode {
  switch (el.type) {
    case "text":
      return <TextBox el={el} theme={theme} fontSetId={fontSetId} formatId={format.id} c={c} />;

    case "image": {
      const ar = el.fit === "contain" ? "xMidYMid meet" : el.fit === "fill" ? "none" : "xMidYMid slice";
      const clipId = `clip-${el.id}`;
      return (
        <>
          <defs>
            <clipPath id={clipId}>
              <rect x={el.x} y={el.y} width={el.width} height={el.height} />
            </clipPath>
          </defs>
          {el.assetId && el.naturalWidth && el.naturalHeight ? (
            // Recorte: el viewBox toma solo la parte visible de la imagen original.
            <svg
              x={el.x}
              y={el.y}
              width={el.width}
              height={el.height}
              viewBox={cropViewBox(el.naturalWidth, el.naturalHeight, el.crop)}
              preserveAspectRatio={ar}
            >
              <image href={`/api/assets/${el.assetId}/content`} width={el.naturalWidth} height={el.naturalHeight} />
            </svg>
          ) : el.assetId ? (
            <image
              href={`/api/assets/${el.assetId}/content`}
              x={el.x}
              y={el.y}
              width={el.width}
              height={el.height}
              preserveAspectRatio={ar}
              clipPath={`url(#${clipId})`}
            />
          ) : (
            <PhotoPlaceholder el={el} c={c} formatWidth={format.width} />
          )}
          {el.scrim && <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={c(el.scrim.color)} opacity={el.scrim.opacity} />}
        </>
      );
    }

    case "shape": {
      const fill = el.fill ? c(el.fill.color) : "none";
      const fillOpacity = el.fill?.opacity ?? 1;
      const stroke = el.stroke ? c(el.stroke.color) : "none";
      const sw = el.stroke?.width ?? 0;
      const dash = el.stroke?.dash === "dash" ? `${sw * 4} ${sw * 3}` : el.stroke?.dash === "dot" ? `${sw} ${sw * 2}` : undefined;
      const common = { fill, fillOpacity, stroke, strokeWidth: sw, strokeDasharray: dash, strokeOpacity: el.stroke?.opacity ?? 1 };
      const { x, y, width: w, height: h } = el;
      const flip = el.flipH || el.flipV
        ? `translate(${el.flipH ? 2 * x + w : 0} ${el.flipV ? 2 * y + h : 0}) scale(${el.flipH ? -1 : 1} ${el.flipV ? -1 : 1})`
        : undefined;
      let node: ReactNode;
      switch (el.shape) {
        case "ellipse":
          node = <ellipse cx={x + w / 2} cy={y + h / 2} rx={w / 2} ry={h / 2} {...common} />;
          break;
        case "line":
          // Igual que PowerPoint: de esquina a esquina del marco; 1 px de ancho = vertical.
          node = w <= 1 ? (
            <line x1={x} y1={y} x2={x} y2={y + h} {...common} fill="none" />
          ) : h <= 1 ? (
            <line x1={x} y1={y} x2={x + w} y2={y} {...common} fill="none" />
          ) : (
            <line x1={x} y1={y} x2={x + w} y2={y + h} {...common} fill="none" />
          );
          break;
        case "triangle":
          node = <polygon points={`${x + w / 2},${y} ${x + w},${y + h} ${x},${y + h}`} {...common} />;
          break;
        case "parallelogram": {
          const s = Math.min(h * 0.4, w * 0.25);
          node = <polygon points={`${x + s},${y} ${x + w},${y} ${x + w - s},${y + h} ${x},${y + h}`} {...common} />;
          break;
        }
        case "chevron": {
          const s = Math.min(h * 0.5, w * 0.4);
          node = <polygon points={`${x},${y} ${x + w - s},${y} ${x + w},${y + h / 2} ${x + w - s},${y + h} ${x},${y + h} ${x + s},${y + h / 2}`} {...common} />;
          break;
        }
        default:
          node = <rect x={x} y={y} width={w} height={h} {...common} />;
      }
      return flip ? <g transform={flip}>{node}</g> : node;
    }

    case "icon": {
      const icon = iconMap.get(el.iconId);
      if (!icon) return <rect x={el.x} y={el.y} width={el.width} height={el.height} fill="none" stroke="#B3261E" strokeDasharray="4 4" />;
      return (
        <svg x={el.x} y={el.y} width={el.width} height={el.height} viewBox="0 0 48 48" overflow="visible">
          <g
            transform={icon.transform ?? undefined}
            fill="none"
            stroke={c(el.color)}
            strokeWidth={el.strokeWidth}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            {icon.paths.map((d, i) => (
              <path key={i} d={d} />
            ))}
          </g>
        </svg>
      );
    }

    case "logo":
      return (
        <image
          href={`/api/library/logos/${LOGO_FILE[el.variant] ?? LOGO_FILE["meor-blue"]}`}
          x={el.x}
          y={el.y}
          width={el.width}
          height={el.height}
          preserveAspectRatio="xMidYMid meet"
        />
      );

    case "table":
      return (
        <TableView
          el={el}
          theme={theme}
          fontSetId={fontSetId}
          formatId={format.id}
          c={c}
          textCss={textCss}
          renderParagraphs={(paras) => <Paragraphs paragraphs={paras} c={c} />}
          editing={ctx.editing}
          selected={ctx.selectedCell}
        />
      );

    case "chart":
      return <ChartView el={el} theme={theme} fontSetId={fontSetId} c={c} dark={ctx.dark} />;
  }
}

function cropViewBox(w: number, h: number, crop: { left: number; top: number; right: number; bottom: number } | null) {
  const c = crop ?? { left: 0, top: 0, right: 0, bottom: 0 };
  return `${c.left * w} ${c.top * h} ${w * (1 - c.left - c.right)} ${h * (1 - c.top - c.bottom)}`;
}

// ---------------------------------------------------------------------------
// Texto
// ---------------------------------------------------------------------------

export function textCss(style: TextStyle, theme: Theme | null, fontSetId: string, formatId: string, c: C): CSSProperties {
  const spec = theme?.typeScales[formatId]?.[style.typeStyle] ?? theme?.typeScales[formatId]?.body;
  const role = style.fontRole ?? spec?.role ?? "body";
  const font = theme?.fontSets[fontSetId]?.[role];
  const family = style.fontFamily ? fontStack({ family: style.fontFamily, fallback: font?.fallback ?? [], weight: 400 }) : fontStack(font);
  return {
    fontFamily: family,
    fontSize: style.fontSize ?? spec?.size ?? 24,
    fontWeight: style.fontWeight ?? font?.weight ?? 400,
    fontStyle: style.italic ? "italic" : "normal",
    lineHeight: style.lineHeight ?? spec?.lineHeight ?? 1.3,
    letterSpacing: `${style.letterSpacing ?? spec?.letterSpacing ?? 0}em`,
    textTransform: (style.uppercase ?? spec?.uppercase) ? "uppercase" : "none",
    color: c(style.color),
    textAlign: style.align,
  };
}

function Paragraphs({ paragraphs, c }: { paragraphs: Paragraph[]; c: C }) {
  return (
    <>
      {paragraphs.map((p, i) => {
        const runs = p.runs.map((r, j) => (
          <span
            key={j}
            style={{
              fontWeight: r.bold ? 700 : undefined,
              fontStyle: r.italic ? "italic" : undefined,
              textDecoration: r.underline ? "underline" : undefined,
              color: r.color ? c(r.color) : undefined,
              fontSize: r.fontSize ?? undefined,
              verticalAlign: r.superscript ? "super" : undefined,
            }}
          >
            {r.text}
          </span>
        ));
        const style: CSSProperties = { margin: 0, marginBottom: p.spaceAfter || 0, textAlign: p.align ?? undefined, minHeight: "1em" };
        if (p.bullet !== "none") {
          return (
            <div key={i} style={{ ...style, display: "flex", gap: "0.5em", paddingLeft: `${p.level * 1.2}em` }}>
              <span>{p.bullet === "number" ? `${i + 1}.` : "•"}</span>
              <span>{runs}</span>
            </div>
          );
        }
        return (
          <p key={i} style={style}>
            {runs}
          </p>
        );
      })}
    </>
  );
}

function TextBox({ el, theme, fontSetId, formatId, c }: { el: TextElement; theme: Theme | null; fontSetId: string; formatId: string; c: C }) {
  const justify = el.verticalAlign === "middle" ? "center" : el.verticalAlign === "bottom" ? "flex-end" : "flex-start";
  return (
    <>
      {el.fill && <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={c(el.fill.color)} opacity={el.fill.opacity} />}
      <foreignObject x={el.x} y={el.y} width={el.width} height={el.height} style={{ overflow: "visible" }}>
        <div
          style={{
            ...textCss(el.style, theme, fontSetId, formatId, c),
            width: "100%",
            height: "100%",
            padding: el.padding,
            display: "flex",
            flexDirection: "column",
            justifyContent: justify,
            boxSizing: "border-box",
            overflowWrap: "break-word",
          }}
        >
          <Paragraphs paragraphs={el.paragraphs} c={c} />
        </div>
      </foreignObject>
    </>
  );
}

function EditableTextBox({
  el,
  theme,
  fontSetId,
  formatId,
  c,
  onCommit,
}: {
  el: TextElement;
  theme: Theme | null;
  fontSetId: string;
  formatId: string;
  c: C;
  onCommit: (id: string, paragraphs: Paragraph[]) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const done = useRef(false);
  // El contenido inicial se escribe una sola vez; después lo controla el navegador.
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    node.innerHTML = paragraphsToHtml(el.paragraphs, (x) => c(x));
    node.focus();
    const range = document.createRange();
    range.selectNodeContents(node);
    const sel = window.getSelection();
    sel?.removeAllRanges();
    sel?.addRange(range);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const commit = () => {
    if (done.current || !ref.current) return;
    done.current = true;
    onCommit(el.id, htmlToParagraphs(ref.current, el.paragraphs));
  };
  const justify = el.verticalAlign === "middle" ? "center" : el.verticalAlign === "bottom" ? "flex-end" : "flex-start";
  return (
    <>
      {el.fill && <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={c(el.fill.color)} opacity={el.fill.opacity} />}
      <foreignObject x={el.x} y={el.y} width={el.width} height={el.height} style={{ overflow: "visible" }}>
        <div
          ref={ref}
          contentEditable
          suppressContentEditableWarning
          spellCheck
          data-editing-text
          onBlur={commit}
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "Escape") (e.target as HTMLElement).blur();
          }}
          onPaste={(e) => {
            // Solo texto plano: evita estilos ajenos a la marca y contenido activo.
            e.preventDefault();
            document.execCommand("insertText", false, e.clipboardData.getData("text/plain"));
          }}
          style={{
            ...textCss(el.style, theme, fontSetId, formatId, c),
            width: "100%",
            minHeight: "100%",
            padding: el.padding,
            display: "flex",
            flexDirection: "column",
            justifyContent: justify,
            boxSizing: "border-box",
            overflowWrap: "break-word",
            outline: "2px solid #FFC400",
            outlineOffset: 2,
            cursor: "text",
            caretColor: "#FFC400",
          }}
        />
      </foreignObject>
    </>
  );
}

function PhotoPlaceholder({ el, c, formatWidth }: { el: { id: string; x: number; y: number; width: number; height: number; placeholder?: string | null; fit?: string }; c: C; formatWidth: number }) {
  const patternId = `ph-${el.id}`;
  if (el.fit === "contain") {
    // Logotipos y planos: espacio claro y punteado, no compite con el contenido.
    const fsl = Math.max(formatWidth / 140, Math.min(el.width / 16, formatWidth / 80));
    const [h0, ...r0] = (el.placeholder ?? "IMAGEN").split("·");
    return (
      <>
        <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={c("token:gray-50")} stroke={c("token:gray-300")} strokeDasharray="6 5" vectorEffect="non-scaling-stroke" />
        <foreignObject x={el.x} y={el.y} width={el.width} height={el.height}>
          <div style={{ height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", textAlign: "center", fontFamily: "Lato, Arial, sans-serif", padding: fsl }}>
            <div style={{ color: c("token:gray-500"), fontWeight: 700, letterSpacing: "0.18em", fontSize: fsl }}>{h0.trim()}</div>
            {r0.length > 0 && <div style={{ color: c("token:gray-400"), fontSize: fsl * 0.9, marginTop: fsl * 0.3 }}>{r0.join("·").trim()}</div>}
          </div>
        </foreignObject>
      </>
    );
  }
  const fs = Math.max(formatWidth / 110, Math.min(el.width / 34, formatWidth / 70));
  const [head, ...rest] = (el.placeholder ?? "FOTOGRAFÍA OFICIAL MEOR").split("·");
  return (
    <>
      <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={c("token:navy-700")} />
      <rect x={el.x} y={el.y} width={el.width} height={el.height} fill={`url(#${patternId})`} opacity={0.5} />
      <defs>
        <pattern id={patternId} width={fs * 2} height={fs * 2} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1={0} y1={0} x2={0} y2={fs * 2} stroke={c("token:navy-600")} strokeWidth={fs * 0.15} />
        </pattern>
      </defs>
      <foreignObject x={el.x} y={el.y} width={el.width} height={el.height}>
        <div style={{ padding: fs * 2, fontFamily: "Lato, Arial, sans-serif", color: "#FFFFFF", textAlign: "right", marginLeft: "auto", maxWidth: "70%" }}>
          <div style={{ color: c("token:yellow"), fontWeight: 700, letterSpacing: "0.2em", fontSize: fs, textTransform: "uppercase" }}>{head.trim()}</div>
          {rest.length > 0 && <div style={{ marginTop: fs * 0.6, fontSize: fs, opacity: 0.85 }}>{rest.join("·").trim()}</div>}
        </div>
      </foreignObject>
    </>
  );
}
