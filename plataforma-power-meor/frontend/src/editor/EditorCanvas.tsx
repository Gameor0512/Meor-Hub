/* Lienzo de edición.
   Capa visual: SlideRenderer (SVG), la misma que miniaturas y versiones, para
   que lo que se edita sea exactamente lo que se ve en todas partes.
   Capa de interacción: Konva encima, con un "proxy" invisible por elemento
   que recibe selección, arrastre, transformación y giro. */
import type Konva from "konva";
import { useEffect, useMemo, useRef, useState, type DragEvent, type RefObject } from "react";
import { Layer, Line, Rect, Stage, Transformer } from "react-konva";
import { SlideRenderer } from "../components/SlideRenderer";
import type { PageFormat, Paragraph, Slide, SlideElement } from "../model/document";
import { bbox, els, intersects, snapBox, snapTargets, type Box } from "./ops";
import { cellAt, scaleTable } from "./tableOps";

interface Props {
  slide: Slide;
  format: PageFormat;
  fontSetId: string;
  scale: number;
  margins: { x: number; top: number; bottom: number };
  selection: string[];
  onSelect: (ids: string[]) => void;
  editable: boolean;
  canEditLocked: boolean;
  showGuides: boolean;
  editingTextId: string | null;
  onEditText: (id: string | null) => void;
  onTextCommit: (id: string, paragraphs: Paragraph[]) => void;
  onBegin: () => void;
  onLive: (fn: (s: Slide) => Slide) => void;
  onEnd: () => void;
  onDropFiles: (files: File[], at: { x: number; y: number }) => void;
  /** Contenedor gris alrededor de la lámina: también inicia selección por área. */
  outerRef?: RefObject<HTMLElement>;
  folio?: number;
  editingCell?: { id: string; r: number; c: number } | null;
  selectedCell?: { id: string; r: number; c: number } | null;
  onEditCell?: (cell: { id: string; r: number; c: number } | null) => void;
  onCellCommit?: (id: string, r: number, c: number, paragraphs: Paragraph[], move: "next" | "prev" | null) => void;
  onCellPaste?: (id: string, r: number, c: number, grid: string[][]) => void;
  onEditChart?: (id: string) => void;
}

const GUIDE = "#FFC400";
const SNAP_PX = 6;
const MIN_HIT = 10;

export function EditorCanvas(p: Props) {
  const { slide, format, scale, selection } = p;
  const W = format.width;
  const H = format.height;
  const trRef = useRef<Konva.Transformer>(null);
  const stageRef = useRef<Konva.Stage>(null);
  const [hover, setHover] = useState<string | null>(null);
  const [marquee, setMarquee] = useState<Box | null>(null);
  const [snapLines, setSnapLines] = useState<{ x: number[]; y: number[] }>({ x: [], y: [] });
  const surfaceRef = useRef<HTMLDivElement>(null);
  const dragStart = useRef<{ anchor: string; pos: Map<string, { x: number; y: number }> } | null>(null);

  const list = els(slide);
  const byId = useMemo(() => new Map(list.map((e) => [e.id, e])), [list]);
  const movable = (e: SlideElement) => p.editable && !e.hidden && (!e.locked || p.canEditLocked);
  const selected = selection.map((id) => byId.get(id)).filter(Boolean) as SlideElement[];
  const transformable = selected.filter(movable);
  const editing = p.editingTextId !== null || !!p.editingCell;

  // Conectar el Transformer con los proxies seleccionados.
  useEffect(() => {
    const tr = trRef.current;
    const stage = stageRef.current;
    if (!tr || !stage) return;
    const nodes = editing ? [] : transformable.map((e) => stage.findOne(`#${e.id}`)).filter(Boolean) as Konva.Node[];
    tr.nodes(nodes);
    tr.getLayer()?.batchDraw();
  });

  const keepRatio = transformable.some((e) => e.type === "icon" || e.type === "logo" || e.type === "image");
  const cornersOnly = transformable.length === 1 && (transformable[0].type === "icon" || transformable[0].type === "logo");

  // --- Selección por área --------------------------------------------------
  // Se sigue con eventos de ventana para que funcione aunque empiece fuera de la
  // lámina (zona gris), útil cuando una fotografía cubre toda la lámina.
  const startMarquee = (clientX: number, clientY: number, additive: boolean) => {
    const r = surfaceRef.current?.getBoundingClientRect();
    if (!r) return;
    const toSlide = (cx: number, cy: number) => ({ x: (cx - r.left) / scale, y: (cy - r.top) / scale });
    const s = toSlide(clientX, clientY);
    const startSel = selection;
    const items = list;
    let box: Box | null = null;
    const move = (ev: MouseEvent) => {
      const pt = toSlide(ev.clientX, ev.clientY);
      box = { x: Math.min(s.x, pt.x), y: Math.min(s.y, pt.y), width: Math.abs(pt.x - s.x), height: Math.abs(pt.y - s.y) };
      setMarquee(box);
    };
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      const b = box as Box | null;
      if (!b || b.width * scale < 4 || b.height * scale < 4) {
        if (!additive) p.onSelect([]);
      } else {
        const hit = items.filter((e) => !e.hidden && intersects(b, e)).map((e) => e.id);
        p.onSelect(additive ? Array.from(new Set([...startSel, ...hit])) : hit);
      }
      setMarquee(null);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };

  const onStageDown = (e: Konva.KonvaEventObject<MouseEvent>) => {
    if (e.target !== e.target.getStage()) return;
    startMarquee(e.evt.clientX, e.evt.clientY, e.evt.shiftKey);
  };

  const startRef = useRef(startMarquee);
  startRef.current = startMarquee;
  useEffect(() => {
    const outer = p.outerRef?.current;
    if (!outer) return;
    const down = (e: MouseEvent) => {
      if (e.target === outer || (e.target as HTMLElement).classList?.contains("canvas-page")) {
        // Cerrar primero la edición de texto activa para que se guarde.
        const active = document.activeElement as HTMLElement | null;
        if (active?.isContentEditable) active.blur();
        e.preventDefault();
        startRef.current(e.clientX, e.clientY, e.shiftKey);
      }
    };
    outer.addEventListener("mousedown", down);
    return () => outer.removeEventListener("mousedown", down);
  }, [p.outerRef]);

  // --- Selección por clic ----------------------------------------------------
  const onProxyDown = (e: Konva.KonvaEventObject<MouseEvent>, id: string) => {
    e.cancelBubble = true;
    if (e.evt.shiftKey) {
      p.onSelect(selection.includes(id) ? selection.filter((x) => x !== id) : [...selection, id]);
    } else if (!selection.includes(id)) {
      p.onSelect([id]);
    }
  };

  // --- Arrastre de grupo con ajuste a guías ---------------------------------
  const onDragStart = (id: string) => {
    const ids = selection.includes(id) ? selection : [id];
    if (!selection.includes(id)) p.onSelect([id]);
    const pos = new Map<string, { x: number; y: number }>();
    for (const sid of ids) {
      const el = byId.get(sid);
      if (el && movable(el)) pos.set(sid, { x: el.x, y: el.y });
    }
    dragStart.current = { anchor: id, pos };
    p.onBegin();
  };

  const onDragMove = (e: Konva.KonvaEventObject<globalThis.DragEvent>, id: string) => {
    const st = dragStart.current;
    const el = byId.get(id);
    if (!st || !el) return;
    const start = st.pos.get(id)!;
    let dx = e.target.x() - el.width / 2 - start.x;
    let dy = e.target.y() - el.height / 2 - start.y;
    const moving = [...st.pos.entries()].map(([sid, s]) => {
      const m = byId.get(sid)!;
      return { x: s.x + dx, y: s.y + dy, width: m.width, height: m.height };
    });
    const { tx, ty } = snapTargets(slide, new Set(st.pos.keys()), { x: 0, y: 0, width: W, height: H }, p.margins);
    const snap = e.evt.altKey ? null : snapBox(bbox(moving), tx, ty, SNAP_PX / scale);
    if (snap) {
      dx += snap.dx;
      dy += snap.dy;
      setSnapLines({ x: snap.linesX, y: snap.linesY });
    }
    e.target.position({ x: start.x + dx + el.width / 2, y: start.y + dy + el.height / 2 });
    p.onLive((s) => ({
      ...s,
      elements: els(s).map((x) => {
        const o = st.pos.get(x.id);
        return o ? { ...x, x: round(o.x + dx), y: round(o.y + dy) } : x;
      }),
    }));
  };

  const onDragEnd = () => {
    dragStart.current = null;
    setSnapLines({ x: [], y: [] });
    p.onEnd();
  };

  // --- Transformación (escala sin deformar texto; giro con imanes) ----------
  const onTransform = (e: Konva.KonvaEventObject<Event>, id: string) => {
    const n = e.target as Konva.Rect;
    const w = Math.max(1, n.width() * n.scaleX());
    const h = Math.max(1, n.height() * n.scaleY());
    n.setAttrs({ width: w, height: h, scaleX: 1, scaleY: 1, offsetX: w / 2, offsetY: h / 2 });
    const cx = n.x();
    const cy = n.y();
    const rot = normalizeRotation(n.rotation());
    p.onLive((s) => ({
      ...s,
      elements: els(s).map((x) => {
        if (x.id !== id) return x;
        // Las tablas escalan columnas y filas en proporción al nuevo marco.
        const sized = x.type === "table" ? scaleTable(x, round(w), round(h)) : { ...x, width: round(w), height: round(h) };
        return { ...sized, x: round(cx - w / 2), y: round(cy - h / 2), rotation: rot };
      }),
    }));
  };

  // --- Archivos soltados -----------------------------------------------------
  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (!p.editable) return;
    const files = Array.from(e.dataTransfer.files).filter((f) => f.type.startsWith("image/"));
    if (!files.length) return;
    const r = (e.currentTarget as HTMLDivElement).getBoundingClientRect();
    p.onDropFiles(files, { x: (e.clientX - r.left) / scale, y: (e.clientY - r.top) / scale });
  };

  const lockedSelected = selected.filter((e) => !movable(e));

  return (
    <div
      ref={surfaceRef}
      className="editor-surface"
      style={{ width: W * scale, height: H * scale }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={onDrop}
    >
      <SlideRenderer
        slide={slide}
        format={format}
        fontSetId={p.fontSetId}
        editingTextId={p.editingTextId}
        onTextCommit={p.onTextCommit}
        folio={p.folio}
        editingCell={p.editingCell}
        selectedCell={p.selectedCell}
        onCellCommit={p.onCellCommit}
        onCellPaste={p.onCellPaste}
        style={{ position: "absolute", inset: 0 }}
      />
      <Stage
        ref={stageRef}
        width={W * scale}
        height={H * scale}
        scaleX={scale}
        scaleY={scale}
        style={{ position: "absolute", inset: 0, pointerEvents: editing ? "none" : "auto" }}
        onMouseDown={onStageDown}
      >
        <Layer>
          {p.showGuides && (
            <>
              <Line points={[p.margins.x, 0, p.margins.x, H]} stroke="#8FA3BD" strokeWidth={1} dash={[4, 4]} strokeScaleEnabled={false} listening={false} />
              <Line points={[W - p.margins.x, 0, W - p.margins.x, H]} stroke="#8FA3BD" strokeWidth={1} dash={[4, 4]} strokeScaleEnabled={false} listening={false} />
              <Line points={[0, p.margins.top, W, p.margins.top]} stroke="#8FA3BD" strokeWidth={1} dash={[4, 4]} strokeScaleEnabled={false} listening={false} />
              <Line points={[0, H - p.margins.bottom, W, H - p.margins.bottom]} stroke="#8FA3BD" strokeWidth={1} dash={[4, 4]} strokeScaleEnabled={false} listening={false} />
              <Line points={[W / 2, 0, W / 2, H]} stroke="#8FA3BD" strokeWidth={1} dash={[2, 6]} strokeScaleEnabled={false} listening={false} />
              <Line points={[0, H / 2, W, H / 2]} stroke="#8FA3BD" strokeWidth={1} dash={[2, 6]} strokeScaleEnabled={false} listening={false} />
            </>
          )}

          {list.map((el) => {
            if (el.hidden) return null;
            const pad = Math.max(0, (MIN_HIT / scale - Math.min(el.width, el.height)) / 2);
            const isSel = selection.includes(el.id);
            return (
              <Rect
                key={el.id}
                id={el.id}
                x={el.x + el.width / 2}
                y={el.y + el.height / 2}
                width={el.width}
                height={el.height}
                offsetX={el.width / 2}
                offsetY={el.height / 2}
                rotation={el.rotation}
                fill="rgba(0,0,0,0)"
                stroke={hover === el.id && !isSel ? "#8FA3BD" : undefined}
                strokeWidth={1}
                strokeScaleEnabled={false}
                draggable={movable(el)}
                hitFunc={(ctx, shape) => {
                  ctx.beginPath();
                  ctx.rect(-pad, -pad, shape.width() + pad * 2, shape.height() + pad * 2);
                  ctx.closePath();
                  ctx.fillStrokeShape(shape);
                }}
                onMouseEnter={() => setHover(el.id)}
                onMouseLeave={() => setHover((h) => (h === el.id ? null : h))}
                onMouseDown={(e) => onProxyDown(e, el.id)}
                onDblClick={() => {
                  if (!movable(el)) return;
                  if (el.type === "text") p.onEditText(el.id);
                  else if (el.type === "chart") p.onEditChart?.(el.id);
                  else if (el.type === "table") {
                    const pt = stageRef.current?.getPointerPosition();
                    const cell = pt && cellAt(el, pt.x / scale, pt.y / scale);
                    if (cell) p.onEditCell?.({ id: el.id, ...cell });
                  }
                }}
                onDragStart={() => onDragStart(el.id)}
                onDragMove={(e) => onDragMove(e, el.id)}
                onDragEnd={onDragEnd}
                onTransformStart={p.onBegin}
                onTransform={(e) => onTransform(e, el.id)}
                onTransformEnd={p.onEnd}
              />
            );
          })}

          {lockedSelected.map((el) => (
            <Rect
              key={`lock-${el.id}`}
              x={el.x}
              y={el.y}
              width={el.width}
              height={el.height}
              stroke="#E0AC00"
              strokeWidth={1.5}
              dash={[6, 4]}
              strokeScaleEnabled={false}
              listening={false}
            />
          ))}

          {snapLines.x.map((x, i) => (
            <Line key={`sx${i}`} points={[x, 0, x, H]} stroke={GUIDE} strokeWidth={1} strokeScaleEnabled={false} listening={false} />
          ))}
          {snapLines.y.map((y, i) => (
            <Line key={`sy${i}`} points={[0, y, W, y]} stroke={GUIDE} strokeWidth={1} strokeScaleEnabled={false} listening={false} />
          ))}

          {marquee && (
            <Rect {...marquee} fill="rgba(255,196,0,0.08)" stroke={GUIDE} strokeWidth={1} strokeScaleEnabled={false} listening={false} />
          )}

          <Transformer
            ref={trRef}
            rotateEnabled
            rotationSnaps={[0, 45, 90, 135, 180, 225, 270, 315]}
            rotationSnapTolerance={4}
            keepRatio={keepRatio}
            enabledAnchors={cornersOnly ? ["top-left", "top-right", "bottom-left", "bottom-right"] : undefined}
            flipEnabled={false}
            anchorSize={9}
            anchorCornerRadius={1}
            anchorStroke="#142D4E"
            anchorFill="#FFFFFF"
            borderStroke="#FFC400"
            borderStrokeWidth={1.5}
            rotateAnchorOffset={24}
            boundBoxFunc={(oldBox, newBox) => (Math.abs(newBox.width) < 1 || Math.abs(newBox.height) < 1 ? oldBox : newBox)}
          />
        </Layer>
      </Stage>
    </div>
  );
}

const round = (v: number) => Math.round(v * 10) / 10;

function normalizeRotation(r: number) {
  let v = Math.round(r * 10) / 10;
  while (v > 180) v -= 360;
  while (v < -180) v += 360;
  return v;
}
