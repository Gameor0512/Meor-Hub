/* Tabla del modelo nativo. Filas separadas por líneas, sin cajas (Design System).
   Columnas y filas se dibujan proporcionales al marco del elemento. */
import { useEffect, useRef, type CSSProperties } from "react";
import type { Theme } from "../brand/BrandContext";
import { isGrid, parseGrid } from "../editor/chartOps";
import { htmlToParagraphs, paragraphsToHtml } from "../editor/textEditing";
import type { Paragraph, TableElement, TextStyle } from "../model/document";

type C = (ref: string | null | undefined, fb?: string) => string;
type TextCss = (style: TextStyle, theme: Theme | null, fontSetId: string, formatId: string, c: C) => CSSProperties;

export interface CellEditing {
  r: number;
  c: number;
  onCommit: (paragraphs: Paragraph[], move: "next" | "prev" | null) => void;
  onPasteGrid: (grid: string[][]) => void;
}

export function TableView({ el, theme, fontSetId, formatId, c, textCss, renderParagraphs, editing, selected }: {
  el: TableElement;
  theme: Theme | null;
  fontSetId: string;
  formatId: string;
  c: C;
  textCss: TextCss;
  renderParagraphs: (p: Paragraph[]) => JSX.Element;
  editing?: CellEditing | null;
  selected?: { r: number; c: number } | null;
}) {
  const base = textCss(el.style, theme, fontSetId, formatId, c);
  const dark = el.preset === "meor-dark";
  const plain = el.preset === "meor-plain";
  const rule = dark ? "rgba(255,255,255,.16)" : c("token:gray-200");
  const headRule = dark ? c("token:yellow") : c("token:navy");
  const sumW = el.columns.reduce((a, b) => a + b, 0) || 1;
  const sumH = el.rows.reduce((a, r) => a + r.height, 0) || 1;
  const kx = el.width / sumW;
  const ky = el.height / sumH;

  return (
    <foreignObject x={el.x} y={el.y} width={el.width} height={el.height} style={{ overflow: "visible" }}>
      <table
        style={{
          ...base,
          borderCollapse: "collapse",
          tableLayout: "fixed",
          width: el.width,
          background: dark ? c("token:navy-deep") : "transparent",
          color: dark ? "#FFFFFF" : base.color,
        }}
      >
        <colgroup>
          {el.columns.map((w, i) => (
            <col key={i} style={{ width: w * kx }} />
          ))}
        </colgroup>
        <tbody>
          {el.rows.map((row, ri) => {
            const header = ri < el.headerRows;
            const lastHeader = ri === el.headerRows - 1;
            return (
              <tr key={ri} style={{ height: row.height * ky }}>
                {row.cells.map((cell, ci) => {
                  const isEditing = editing && editing.r === ri && editing.c === ci;
                  const isSel = selected && selected.r === ri && selected.c === ci;
                  const own = cell.style ? textCss(cell.style, theme, fontSetId, formatId, c) : {};
                  const style: CSSProperties = {
                    padding: "0.35em 0.6em",
                    verticalAlign: "middle",
                    borderBottom: plain ? undefined : lastHeader ? `2px solid ${headRule}` : `1px solid ${rule}`,
                    background: cell.fill ? c(cell.fill.color) : undefined,
                    fontWeight: header ? 700 : undefined,
                    color: header && dark ? c("token:yellow") : undefined,
                    ...own,
                    outline: isSel || isEditing ? "2px solid #FFC400" : undefined,
                    outlineOffset: -2,
                    overflowWrap: "break-word",
                  };
                  return (
                    <td key={ci} colSpan={cell.colSpan} rowSpan={cell.rowSpan} style={style}>
                      {isEditing ? <EditableCell paragraphs={cell.paragraphs} c={c} editing={editing!} /> : renderParagraphs(cell.paragraphs)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </foreignObject>
  );
}

function EditableCell({ paragraphs, c, editing }: { paragraphs: Paragraph[]; c: C; editing: CellEditing }) {
  const ref = useRef<HTMLDivElement>(null);
  const done = useRef(false);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    node.innerHTML = paragraphsToHtml(paragraphs, (x) => c(x));
    node.focus();
    const range = document.createRange();
    range.selectNodeContents(node);
    const sel = window.getSelection();
    sel?.removeAllRanges();
    sel?.addRange(range);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const finish = (move: "next" | "prev" | null) => {
    if (done.current || !ref.current) return;
    done.current = true;
    editing.onCommit(htmlToParagraphs(ref.current, paragraphs), move);
  };

  return (
    <div
      ref={ref}
      contentEditable
      suppressContentEditableWarning
      data-editing-text
      style={{ outline: "none", minHeight: "1em", cursor: "text", caretColor: "#FFC400" }}
      onBlur={() => finish(null)}
      onKeyDown={(e) => {
        e.stopPropagation();
        if (e.key === "Tab") {
          e.preventDefault();
          finish(e.shiftKey ? "prev" : "next");
        } else if (e.key === "Escape") {
          finish(null);
        }
      }}
      onPaste={(e) => {
        e.preventDefault();
        const text = e.clipboardData.getData("text/plain");
        if (isGrid(text)) {
          done.current = true;
          editing.onPasteGrid(parseGrid(text));
        } else {
          document.execCommand("insertText", false, text);
        }
      }}
    />
  );
}
