import { ArrowDown, ArrowLeft, ArrowUp, Copy, Download, History, Layers, Plus, Shapes, SlidersHorizontal, Sparkles, Trash2 } from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Asset, type Presentation } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { BrandIcon } from "../brand/BrandIcon";
import { resolveColor, useBrand } from "../brand/BrandContext";
import { SlideThumb } from "../components/SlideThumb";
import { useToast } from "../components/Toasts";
import { AssetPicker } from "../editor/AssetPicker";
import { ChartDataDialog } from "../editor/ChartDataDialog";
import { chartElement } from "../editor/chartOps";
import { insertRow, pasteGrid, setCell, tableElement } from "../editor/tableOps";
import { LayoutPicker } from "../library/LayoutPicker";
import { EditorCanvas } from "../editor/EditorCanvas";
import { iconElement, imageElement, isDarkAt, logoElement, shapeElement, textElement } from "../editor/factories";
import { InsertBar } from "../editor/InsertBar";
import { Inspector } from "../editor/Inspector";
import { LayersPanel } from "../editor/LayersPanel";
import { align, cloneElements, distribute, els, mapElements, newId, removeElements, reorder, type AlignMode, type LayerMove } from "../editor/ops";
import { AIPanel } from "../editor/panels/AIPanel";
import { VersionsPanel } from "../editor/panels/VersionsPanel";
import { useDocumentEditor, type SaveState } from "../editor/useDocumentEditor";
import type { Paragraph, PresentationDocument, Slide, SlideElement } from "../model/document";
import "../styles/studio.css";
import "../styles/editor.css";

type Panel = "propiedades" | "capas" | "biblioteca" | "versiones" | "ia";
type PickTarget = { mode: "insert"; at?: { x: number; y: number } } | { mode: "replace"; id: string };

function cloneSlide(s: Slide): Slide {
  return { ...structuredClone(s), id: newId("sl"), elements: cloneElements(els(s)).map((e, i) => ({ ...e, locked: els(s)[i].locked })), name: s.name ? `${s.name} (copia)` : null };
}

const isTyping = (t: EventTarget | null) =>
  t instanceof HTMLElement && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));

export function StudioPage() {
  const { id } = useParams<{ id: string }>();
  const nav = useNavigate();
  const toast = useToast();
  const { can } = useAuth();
  const { theme } = useBrand();
  const onError = useCallback((m: string) => toast(m, "error"), [toast]);
  const ed = useDocumentEditor(id, onError);
  const { doc, presentation: p } = ed;

  const [current, setCurrent] = useState(0);
  const [selection, setSelection] = useState<string[]>([]);
  const [editingText, setEditingText] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel>("propiedades");
  const [showGuides, setShowGuides] = useState(false);
  const [zoom, setZoom] = useState("fit");
  const [pick, setPick] = useState<PickTarget | null>(null);
  const [layoutPicker, setLayoutPicker] = useState(false);
  const [editingCell, setEditingCell] = useState<{ id: string; r: number; c: number } | null>(null);
  const [selectedCell, setSelectedCell] = useState<{ id: string; r: number; c: number } | null>(null);
  const [chartEditor, setChartEditor] = useState<string | null>(null);

  useEffect(() => {
    // La celda seleccionada solo vale mientras su tabla siga seleccionada.
    if (selectedCell && !(selection.length === 1 && selection[0] === selectedCell.id)) setSelectedCell(null);
  }, [selection]); // eslint-disable-line react-hooks/exhaustive-deps
  const [versionsKey, setVersionsKey] = useState(0);
  const clipboard = useRef<SlideElement[]>([]);
  const canvasRef = useRef<HTMLDivElement>(null);
  const [area, setArea] = useState({ w: 900, h: 600 });

  useLayoutEffect(() => {
    const el = canvasRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setArea({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(el);
    return () => ro.disconnect();
  }, [doc !== null]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (doc && current >= doc.slides.length) setCurrent(Math.max(0, doc.slides.length - 1));
  }, [doc, current]);

  const slide = doc?.slides[Math.min(current, (doc?.slides.length ?? 1) - 1)];
  const format = doc?.format;
  const editable = !!p?.can_edit && ed.saveState !== "conflicto";
  const canEditLocked = can("marca");
  const unit = format?.id === "letter-portrait" ? "página" : "lámina";

  const scale = useMemo(() => {
    if (!format) return 0.5;
    if (zoom !== "fit") return Number(zoom);
    return Math.max(0.1, Math.min((area.w - 64) / format.width, (area.h - 48) / format.height));
  }, [format, zoom, area]);

  const margins = useMemo(() => {
    const l = format && theme?.layout[format.id];
    return { x: l?.marginX ?? 96, top: l?.marginTop ?? 80, bottom: l?.marginBottom ?? 80 };
  }, [format, theme]);

  // --- Operaciones sobre la lámina actual -------------------------------------
  const onSlideFn = (fn: (s: Slide) => Slide) => (d: PresentationDocument) => ({ ...d, slides: d.slides.map((s, i) => (i === current ? fn(s) : s)) });
  const commitSlide = (fn: (s: Slide) => Slide, coalesce?: string) => ed.commit(onSlideFn(fn), coalesce);
  const liveSlide = (fn: (s: Slide) => Slide) => ed.live(onSlideFn(fn));

  const allowed = (ids: string[]) => {
    if (!slide) return [];
    const map = new Map(els(slide).map((e) => [e.id, e]));
    return ids.filter((i) => map.get(i) && (!map.get(i)!.locked || canEditLocked));
  };

  const insert = (el: SlideElement) => {
    commitSlide((s) => ({ ...s, elements: [...s.elements, el] }));
    setSelection([el.id]);
    setPanel("propiedades");
  };

  const darkAtCenter = () => (slide && format ? isDarkAt(theme, slide, format.width / 2, format.height / 2) : false);

  const deleteSelection = () => {
    const ok = allowed(selection);
    if (ok.length < selection.length) toast("Los elementos bloqueados por Marca no se eliminan.", "error");
    if (!ok.length) return;
    commitSlide((s) => removeElements(s, ok));
    setSelection([]);
  };

  const duplicateSelection = () => {
    if (!slide || !selection.length) return;
    const copies = cloneElements(els(slide).filter((e) => selection.includes(e.id)), 24);
    commitSlide((s) => ({ ...s, elements: [...s.elements, ...copies] }));
    setSelection(copies.map((c) => c.id));
  };

  const paste = () => {
    if (!clipboard.current.length) return;
    const ids = new Set(slide ? els(slide).map((e) => e.id) : []);
    const offset = clipboard.current.some((c) => ids.has(c.id)) ? 24 : 0;
    const copies = cloneElements(clipboard.current, offset);
    clipboard.current = copies;
    commitSlide((s) => ({ ...s, elements: [...s.elements, ...copies] }));
    setSelection(copies.map((c) => c.id));
  };

  const doAlign = (mode: AlignMode) => format && commitSlide((s) => align(s, allowed(selection), mode, { x: 0, y: 0, width: format.width, height: format.height }));
  const doDistribute = (axis: "h" | "v") => commitSlide((s) => distribute(s, allowed(selection), axis));
  const doReorder = (mode: LayerMove) => commitSlide((s) => reorder(s, allowed(selection), mode));

  const nudge = (dx: number, dy: number) => {
    const ok = allowed(selection);
    if (ok.length) commitSlide((s) => mapElements(s, ok, (e) => ({ ...e, x: e.x + dx, y: e.y + dy })));
  };

  const onTextCommit = (elId: string, paragraphs: Paragraph[]) => {
    setEditingText(null);
    const before = slide && els(slide).find((e) => e.id === elId);
    if (before?.type === "text" && JSON.stringify(before.paragraphs) === JSON.stringify(paragraphs)) return;
    commitSlide((s) => mapElements(s, [elId], (e) => (e.type === "text" ? { ...e, paragraphs } : e)));
  };

  const goSlide = (i: number) => {
    setCurrent(i);
    setSelection([]);
    setEditingText(null);
    setEditingCell(null);
  };

  // --- Tablas -----------------------------------------------------------------------
  const editCell = (cell: { id: string; r: number; c: number }) => {
    setSelection([cell.id]);
    setSelectedCell(cell);
    setEditingCell(cell);
  };

  const onCellCommit = (id: string, r: number, c: number, paragraphs: Paragraph[], move: "next" | "prev" | null) => {
    const t = slide && els(slide).find((e) => e.id === id);
    if (!t || t.type !== "table") return setEditingCell(null);
    let next: { r: number; c: number } | null = null;
    let grow = false;
    if (move === "next") {
      next = c + 1 < t.columns.length ? { r, c: c + 1 } : { r: r + 1, c: 0 };
      if (next.r >= t.rows.length) grow = true;
    } else if (move === "prev") {
      next = c > 0 ? { r, c: c - 1 } : r > 0 ? { r: r - 1, c: t.columns.length - 1 } : null;
    }
    const changed = JSON.stringify(t.rows[r]?.cells[c]?.paragraphs) !== JSON.stringify(paragraphs);
    if (changed || grow) {
      commitSlide((s) => mapElements(s, [id], (e) => {
        if (e.type !== "table") return e;
        const updated = changed ? setCell(e, r, c, paragraphs) : e;
        return grow ? insertRow(updated, updated.rows.length) : updated;
      }));
    }
    setSelectedCell({ id, ...(next ?? { r, c }) });
    setEditingCell(next ? { id, ...next } : null);
  };

  const onCellPaste = (id: string, r: number, c: number, grid: string[][]) => {
    commitSlide((s) => mapElements(s, [id], (e) => (e.type === "table" ? pasteGrid(e, r, c, grid) : e)));
    setEditingCell(null);
    setSelectedCell({ id, r, c });
    toast("Se pegaron " + grid.length + " filas en la tabla.");
  };

  // --- Imágenes -----------------------------------------------------------------
  const placeAsset = (a: Asset, target: PickTarget) => {
    if (!format) return;
    if (target.mode === "replace") {
      commitSlide((s) => mapElements(s, [target.id], (e) =>
        e.type === "image" ? { ...e, assetId: a.id, naturalWidth: a.width, naturalHeight: a.height, crop: null, placeholder: null, name: e.name ?? a.filename } : e,
      ));
    } else {
      insert(imageElement(a, format, target.at));
    }
  };

  const onDropFiles = async (files: File[], at: { x: number; y: number }) => {
    for (const [i, f] of files.entries()) {
      try {
        const a = await api.upload<Asset>("/api/assets", f);
        placeAsset(a, { mode: "insert", at: { x: at.x + i * 32, y: at.y + i * 32 } });
      } catch (e) {
        toast(`${f.name}: ${(e as Error).message}`, "error");
      }
    }
  };

  // --- Láminas ------------------------------------------------------------------
  const slideOps = {
    insertSlide: (s: Slide) => {
      ed.commit((d) => ({ ...d, slides: [...d.slides.slice(0, current + 1), s, ...d.slides.slice(current + 1)] }));
      goSlide(current + 1);
      setLayoutPicker(false);
    },
    add: () => {
      setLayoutPicker(false);
      const blank: Slide = { id: newId("sl"), name: null, layoutId: null, background: { color: "token:white", assetId: null, scrim: null }, elements: [], notes: "", hidden: false };
      ed.commit((d) => ({ ...d, slides: [...d.slides.slice(0, current + 1), blank, ...d.slides.slice(current + 1)] }));
      goSlide(current + 1);
    },
    duplicate: () => {
      ed.commit((d) => ({ ...d, slides: [...d.slides.slice(0, current + 1), cloneSlide(d.slides[current]), ...d.slides.slice(current + 1)] }));
      goSlide(current + 1);
    },
    remove: () => {
      if (!doc || doc.slides.length <= 1) return toast(`La presentación necesita al menos una ${unit}.`, "error");
      ed.commit((d) => ({ ...d, slides: d.slides.filter((_, i) => i !== current) }));
      goSlide(Math.max(0, current - 1));
    },
    move: (dir: -1 | 1) => {
      const to = current + dir;
      if (!doc || to < 0 || to >= doc.slides.length) return;
      ed.commit((d) => {
        const s = [...d.slides];
        [s[current], s[to]] = [s[to], s[current]];
        return { ...d, slides: s };
      });
      setCurrent(to);
    },
  };

  // --- Atajos de teclado ----------------------------------------------------------
  const keyHandler = useRef<(e: KeyboardEvent) => void>(() => {});
  keyHandler.current = (e: KeyboardEvent) => {
    if (!slide || isTyping(e.target) || editingText || editingCell || pick || chartEditor) return;
    const mod = e.ctrlKey || e.metaKey;
    const k = e.key.toLowerCase();
    if (mod && k === "z" && !e.shiftKey) { e.preventDefault(); if (editable) ed.undo(); return; }
    if (mod && (k === "y" || (k === "z" && e.shiftKey))) { e.preventDefault(); if (editable) ed.redo(); return; }
    if (mod && k === "a") { e.preventDefault(); setSelection(els(slide).filter((x) => !x.hidden).map((x) => x.id)); return; }
    if (k === "escape") { setSelection([]); return; }
    if (mod && k === "c") { clipboard.current = structuredClone(els(slide).filter((x) => selection.includes(x.id))); return; }
    if (!editable) return;
    if (mod && k === "x") { clipboard.current = structuredClone(els(slide).filter((x) => selection.includes(x.id))); deleteSelection(); return; }
    if (mod && k === "v") { e.preventDefault(); paste(); return; }
    if (mod && k === "d") { e.preventDefault(); duplicateSelection(); return; }
    if (mod && (e.key === "]" || e.key === "}")) { e.preventDefault(); doReorder(e.shiftKey ? "front" : "forward"); return; }
    if (mod && (e.key === "[" || e.key === "{")) { e.preventDefault(); doReorder(e.shiftKey ? "back" : "backward"); return; }
    if (k === "delete" || k === "backspace") { e.preventDefault(); deleteSelection(); return; }
    if (k === "enter" && selection.length === 1) {
      const el = els(slide).find((x) => x.id === selection[0]);
      if (el?.type === "text" && allowed([el.id]).length) { e.preventDefault(); setEditingText(el.id); }
      if (el?.type === "table" && allowed([el.id]).length) { e.preventDefault(); editCell({ id: el.id, r: selectedCell?.r ?? 0, c: selectedCell?.c ?? 0 }); }
      if (el?.type === "chart" && allowed([el.id]).length) { e.preventDefault(); setChartEditor(el.id); }
      return;
    }
    const step = e.shiftKey ? 10 : 1;
    const arrows: Record<string, [number, number]> = { arrowleft: [-step, 0], arrowright: [step, 0], arrowup: [0, -step], arrowdown: [0, step] };
    if (arrows[k] && selection.length) { e.preventDefault(); nudge(...arrows[k]); }
  };
  useEffect(() => {
    const h = (e: KeyboardEvent) => keyHandler.current(e);
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  if (ed.loadError) return <div className="page"><div className="error-box">{ed.loadError}</div></div>;
  if (!p || !doc || !slide || !format) return <div className="page"><p className="eyebrow">Cargando…</p></div>;

  const selected = els(slide).filter((e) => selection.includes(e.id));

  async function rename(title: string) {
    const t = title.trim();
    if (!t || t === doc!.meta.title) return;
    ed.commit((d) => ({ ...d, meta: { ...d.meta, title: t } }));
  }

  async function duplicatePresentation() {
    await ed.flush();
    const copy = await api.post<Presentation>(`/api/presentations/${id}/duplicate`);
    toast("Copia creada.");
    nav(`/p/${copy.id}`);
  }

  return (
    <div className="studio">
      <div className="studio-top">
        <Link to="/" className="icon-btn" title="Volver a presentaciones" onClick={() => void ed.flush()}>
          <ArrowLeft size={18} />
        </Link>
        <TitleField value={doc.meta.title} disabled={!editable} onCommit={rename} />
        <SaveBadge state={ed.saveState} revision={ed.revision} />
        {!p.can_edit && <span className="badge badge-muted">Solo lectura</span>}
        <div className="spacer" />
        <button className="btn btn-ghost btn-sm" onClick={duplicatePresentation}>
          <Copy size={14} /> Duplicar
        </button>
        <button className="btn btn-outline btn-sm" onClick={() => setPanel("versiones")}>
          <History size={14} /> Versiones
        </button>
        <button className="btn btn-accent btn-sm" disabled title="La exportación a PPTX y PDF llega en la Parte 5">
          <Download size={14} /> Exportar
        </button>
      </div>

      <div className="studio-body">
        <aside className="rail" aria-label={`${unit}s`}>
          <div className="rail-head">
            <span className="eyebrow">{doc.slides.length} {doc.slides.length === 1 ? unit : `${unit}s`}</span>
            {editable && (
              <button className="icon-btn" onClick={() => setLayoutPicker(true)} title={`Nueva ${unit} desde la biblioteca`}>
                <Plus size={16} />
              </button>
            )}
          </div>
          <ol className="rail-list">
            {doc.slides.map((s, i) => (
              <li key={s.id}>
                <button className={`rail-item ${i === current ? "on" : ""}`} onClick={() => goSlide(i)}>
                  <span className="num">{String(i + 1).padStart(2, "0")}</span>
                  <SlideThumb slide={s} format={format} fontSetId={doc.fontSetId} folio={i + 1} />
                </button>
              </li>
            ))}
          </ol>
          {editable && (
            <div className="rail-actions">
              <button className="icon-btn" onClick={() => slideOps.move(-1)} title="Subir"><ArrowUp size={16} /></button>
              <button className="icon-btn" onClick={() => slideOps.move(1)} title="Bajar"><ArrowDown size={16} /></button>
              <button className="icon-btn" onClick={slideOps.duplicate} title={`Duplicar ${unit}`}><Copy size={16} /></button>
              <button className="icon-btn" onClick={slideOps.remove} title={`Eliminar ${unit}`}><Trash2 size={16} /></button>
            </div>
          )}
        </aside>

        <section className="canvas-col">
          <InsertBar
            editable={editable}
            canUndo={ed.canUndo}
            canRedo={ed.canRedo}
            onUndo={ed.undo}
            onRedo={ed.redo}
            onText={(k) => insert(textElement(k, format, doc.meta.language, darkAtCenter()))}
            onShape={(k) => insert(shapeElement(k, format, darkAtCenter()))}
            onLogo={(v) => insert(logoElement(v, format))}
            onImage={() => setPick({ mode: "insert" })}
            onImagePlaceholder={() => insert(imageElement(null, format))}
            onIcons={() => setPanel("biblioteca")}
            onTable={(r, c) => insert(tableElement(r, c, format, darkAtCenter()))}
            onChart={(t) => insert(chartElement(t, format))}
            showGuides={showGuides}
            onGuides={setShowGuides}
            zoom={zoom}
            onZoom={setZoom}
          />
          <div className="canvas" ref={canvasRef}>
            <div className="canvas-page">
              <EditorCanvas
                slide={slide}
                format={format}
                fontSetId={doc.fontSetId}
                scale={scale}
                margins={margins}
                selection={selection}
                onSelect={setSelection}
                editable={editable}
                canEditLocked={canEditLocked}
                showGuides={showGuides}
                editingTextId={editingText}
                onEditText={setEditingText}
                onTextCommit={onTextCommit}
                onBegin={ed.begin}
                onLive={liveSlide}
                onEnd={ed.end}
                onDropFiles={onDropFiles}
                outerRef={canvasRef}
                folio={current + 1}
                editingCell={editingCell}
                selectedCell={selectedCell}
                onEditCell={(cell) => cell && editCell(cell)}
                onCellCommit={onCellCommit}
                onCellPaste={onCellPaste}
                onEditChart={setChartEditor}
              />
            </div>
          </div>
        </section>

        <aside className="side">
          <nav className="side-tabs five" role="tablist">
            {([
              ["propiedades", "Propiedades", SlidersHorizontal],
              ["capas", "Capas", Layers],
              ["biblioteca", "Íconos", Shapes],
              ["versiones", "Versiones", History],
              ["ia", "Asistente", Sparkles],
            ] as const).map(([k, label, Icon]) => (
              <button key={k} role="tab" aria-selected={panel === k} className={panel === k ? "on" : ""} onClick={() => setPanel(k)}>
                <Icon size={16} />
                {label}
              </button>
            ))}
          </nav>
          <div className="side-body">
            {panel === "propiedades" && (
              <Inspector
                slide={slide}
                selected={selected}
                format={format}
                editable={editable}
                canEditLocked={canEditLocked}
                unit={unit}
                onElements={(ids, fn, key) => commitSlide((s) => mapElements(s, canEditLocked ? ids : allowed(ids), fn), key)}
                onSlide={commitSlide}
                onAlign={doAlign}
                onDistribute={doDistribute}
                onReorder={doReorder}
                onDuplicate={duplicateSelection}
                onDelete={deleteSelection}
                onEditText={setEditingText}
                onPickImage={(elId) => setPick({ mode: "replace", id: elId })}
                selectedCell={selectedCell && selected.length === 1 && selected[0].id === selectedCell.id ? { r: selectedCell.r, c: selectedCell.c } : null}
                onEditCell={editCell}
                onEditChart={setChartEditor}
              />
            )}
            {panel === "capas" && (
              <LayersPanel
                slide={slide}
                selection={selection}
                onSelect={setSelection}
                editable={editable}
                canEditLocked={canEditLocked}
                onToggleHidden={(elId) => commitSlide((s) => mapElements(s, allowed([elId]), (e) => ({ ...e, hidden: !e.hidden })))}
              />
            )}
            {panel === "biblioteca" && (
              <IconLibrary
                editable={editable}
                dark={darkAtCenter()}
                onInsert={(iconId, label) => insert(iconElement(iconId, label, format, darkAtCenter()))}
              />
            )}
            {panel === "versiones" && (
              <VersionsPanel
                key={versionsKey}
                presentationId={p.id}
                editable={editable}
                format={format}
                fontSetId={doc.fontSetId}
                beforeSnapshot={ed.flush}
                onRestored={() => {
                  ed.reload();
                  setVersionsKey((k) => k + 1);
                  setSelection([]);
                }}
              />
            )}
            {panel === "ia" && (
              <AIPanel
                element={selected.length === 1 ? selected[0] : null}
                editable={editable && (selected.length !== 1 || allowed([selected[0].id]).length === 1)}
                language={doc.meta.language}
                onApply={(text) =>
                  commitSlide((s) =>
                    mapElements(s, allowed(selection), (e) =>
                      e.type === "text"
                        ? { ...e, paragraphs: [{ runs: [{ text, bold: null, italic: null, underline: null, color: null, fontSize: null, superscript: null }], align: null, bullet: "none", level: 0, spaceAfter: 0 }] }
                        : e,
                    ),
                  )
                }
              />
            )}
          </div>
        </aside>
      </div>

      {chartEditor && (() => {
        const ch = els(slide).find((e) => e.id === chartEditor);
        if (!ch || ch.type !== "chart") return null;
        return (
          <ChartDataDialog
            el={ch}
            onClose={() => setChartEditor(null)}
            onSave={(patch) => {
              commitSlide((s) => mapElements(s, [ch.id], (e) => (e.type === "chart" ? { ...e, ...patch, name: e.name === "Gráfica (datos de ejemplo)" ? "Gráfica" : e.name } : e)));
              setChartEditor(null);
            }}
          />
        );
      })()}

      {layoutPicker && (
        <LayoutPicker
          family={doc.meta.family === "ficha" ? "ficha" : "comercial"}
          lang={doc.meta.language}
          onPick={slideOps.insertSlide}
          onBlank={slideOps.add}
          onClose={() => setLayoutPicker(false)}
        />
      )}

      {pick && (
        <AssetPicker
          onClose={() => setPick(null)}
          onPick={(a) => {
            placeAsset(a, pick);
            setPick(null);
          }}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------

function TitleField({ value, disabled, onCommit }: { value: string; disabled: boolean; onCommit: (v: string) => void }) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  return (
    <input
      className="title-field"
      style={{ width: `${Math.max(12, v.length + 2)}ch` }}
      value={v}
      disabled={disabled}
      maxLength={200}
      aria-label="Título de la presentación"
      onChange={(e) => setV(e.target.value)}
      onBlur={() => onCommit(v)}
      onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
    />
  );
}

function SaveBadge({ state, revision }: { state: SaveState; revision: number }) {
  const map: Record<SaveState, [string, string]> = {
    guardado: ["badge-success", `Guardado · rev. ${revision}`],
    pendiente: ["badge-muted", "Cambios sin guardar"],
    guardando: ["badge-muted", "Guardando…"],
    error: ["badge-accent", "Error al guardar · reintentará"],
    conflicto: ["badge-accent", "Conflicto · recargue"],
  };
  const [cls, label] = map[state];
  return <span className={`badge ${cls}`}>{label}</span>;
}

function IconLibrary({ editable, dark, onInsert }: { editable: boolean; dark: boolean; onInsert: (id: string, label: string) => void }) {
  const { theme, icons } = useBrand();
  const [q, setQ] = useState("");
  const color = dark ? "token:yellow" : "token:navy";
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (icons?.icons ?? []).filter((i) => !t || i.label.es.toLowerCase().includes(t) || i.label.en.toLowerCase().includes(t) || i.keywords.some((k) => k.includes(t)));
  }, [icons, q]);
  return (
    <div className="panel-stack">
      <div>
        <span className="eyebrow">Íconos MEOR</span>
        <p className="muted-note" style={{ marginTop: 8 }}>
          El centro de la {"lámina"} es {dark ? "oscuro: se insertan en amarillo" : "claro: se insertan en navy"}. Puede cambiar el color en Propiedades.
        </p>
      </div>
      <input className="input" placeholder="Buscar ícono" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className={`icon-pick ${dark ? "dark" : ""}`}>
        {list.map((i) => (
          <button key={i.id} disabled={!editable} title={i.label.es} onClick={() => onInsert(i.id, i.label.es)}>
            <BrandIcon icon={i} size={32} color={resolveColor(theme, color)} />
          </button>
        ))}
      </div>
    </div>
  );
}
