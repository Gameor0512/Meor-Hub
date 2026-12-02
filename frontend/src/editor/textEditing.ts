/* Conversión entre párrafos del modelo y HTML editable (contentEditable).
   Solo conserva el formato que el modelo admite: negrita, cursiva, subrayado,
   color y tamaño por fragmento. Todo lo demás se descarta. */
import type { Paragraph, TextRun } from "../model/document";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

export function paragraphsToHtml(paragraphs: Paragraph[], resolve: (c: string) => string): string {
  if (!paragraphs.length) return "<div><br></div>";
  return paragraphs
    .map((p) => {
      const runs = p.runs
        .filter((r) => r.text)
        .map((r) => {
          const css: string[] = [];
          if (r.bold) css.push("font-weight:700");
          if (r.bold === false) css.push("font-weight:400");
          if (r.italic) css.push("font-style:italic");
          if (r.underline) css.push("text-decoration:underline");
          if (r.color) css.push(`color:${resolve(r.color)}`);
          if (r.fontSize) css.push(`font-size:${r.fontSize}px`);
          const data = `${r.color ? ` data-color="${r.color}"` : ""}${r.fontSize ? ` data-size="${r.fontSize}"` : ""}`;
          return css.length || data ? `<span style="${css.join(";")}"${data}>${esc(r.text)}</span>` : esc(r.text);
        })
        .join("");
      return `<div>${runs || "<br>"}</div>`;
    })
    .join("");
}

interface Fmt {
  bold: boolean | null;
  italic: boolean | null;
  underline: boolean | null;
  color: string | null;
  fontSize: number | null;
}

const same = (a: TextRun, f: Fmt) =>
  a.bold === f.bold && a.italic === f.italic && a.underline === f.underline && a.color === f.color && a.fontSize === f.fontSize;

export function htmlToParagraphs(root: HTMLElement, previous: Paragraph[]): Paragraph[] {
  const paras: TextRun[][] = [[]];
  const current = () => paras[paras.length - 1];

  const push = (text: string, f: Fmt) => {
    const list = current();
    const last = list[list.length - 1];
    if (last && same(last, f)) last.text += text;
    else list.push({ text, ...f, superscript: null });
  };

  const visit = (node: Node, f: Fmt) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const t = (node.textContent ?? "").replace(/ /g, " ");
      if (t) push(t, f);
      return;
    }
    if (!(node instanceof HTMLElement)) return;
    if (node.tagName === "BR") {
      paras.push([]);
      return;
    }
    const g: Fmt = { ...f };
    const tag = node.tagName;
    if (tag === "B" || tag === "STRONG") g.bold = true;
    if (tag === "I" || tag === "EM") g.italic = true;
    if (tag === "U") g.underline = true;
    const fw = node.style.fontWeight;
    if (fw === "bold" || Number(fw) >= 600) g.bold = true;
    else if (fw === "normal" || (fw && Number(fw) < 600)) g.bold = false;
    if (node.style.fontStyle === "italic") g.italic = true;
    else if (node.style.fontStyle === "normal") g.italic = null;
    if (node.style.textDecoration?.includes("underline") || node.style.textDecorationLine?.includes("underline")) g.underline = true;
    if (node.dataset.color) g.color = node.dataset.color;
    if (node.dataset.size) g.fontSize = Number(node.dataset.size);

    const block = tag === "DIV" || tag === "P" || tag === "LI";
    if (block && current().length > 0) paras.push([]);
    node.childNodes.forEach((c) => visit(c, g));
  };

  root.childNodes.forEach((c) => visit(c, { bold: null, italic: null, underline: null, color: null, fontSize: null }));
  while (paras.length > 1 && paras[paras.length - 1].length === 0) paras.pop();

  return paras.map((runs, i) => {
    const tpl = previous[i] ?? previous[previous.length - 1];
    return {
      runs,
      align: tpl?.align ?? null,
      bullet: tpl?.bullet ?? "none",
      level: tpl?.level ?? 0,
      spaceAfter: tpl?.spaceAfter ?? 0,
    };
  });
}

export function plainText(paragraphs: Paragraph[]): string {
  return paragraphs.map((p) => p.runs.map((r) => r.text).join("")).join("\n");
}
