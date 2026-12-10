/* Estado del documento en edición: historial (deshacer/rehacer), gestos
   continuos (arrastrar, transformar) que cuentan como un solo paso, y guardado
   automático con control de revisión. */
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Presentation, type SaveResult } from "../api/client";
import type { PresentationDocument } from "../model/document";

export type SaveState = "guardado" | "pendiente" | "guardando" | "error" | "conflicto";
type Doc = PresentationDocument;

const HISTORY_LIMIT = 100;
const SAVE_DELAY = 800;

export function useDocumentEditor(id: string | undefined, onError: (msg: string) => void) {
  const [presentation, setPresentation] = useState<Presentation | null>(null);
  const [doc, setDocState] = useState<Doc | null>(null);
  const [revision, setRevision] = useState(0);
  const [saveState, setSaveState] = useState<SaveState>("guardado");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [historySize, setHistorySize] = useState({ past: 0, future: 0 });

  const docRef = useRef<Doc | null>(null);
  const revRef = useRef(0);
  const dirty = useRef(false);
  const saving = useRef(false);
  const timer = useRef<number | undefined>(undefined);
  const past = useRef<Doc[]>([]);
  const future = useRef<Doc[]>([]);
  const gestureBase = useRef<Doc | null>(null);
  const lastCoalesce = useRef<{ key: string; at: number } | null>(null);

  const setDoc = (d: Doc) => {
    docRef.current = d;
    setDocState(d);
  };
  const syncHistory = () => setHistorySize({ past: past.current.length, future: future.current.length });

  // Cada carga lleva un número: solo se aplica la respuesta de la más reciente. Sin esto,
  // una respuesta lenta y anterior podía llegar después de editar y borrar el cambio en pantalla.
  const loadSeq = useRef(0);
  const load = useCallback(() => {
    if (!id) return;
    const mine = ++loadSeq.current;
    api
      .get<Presentation>(`/api/presentations/${id}`)
      .then((p) => {
        if (mine !== loadSeq.current) return;
        setPresentation(p);
        setDoc(p.document);
        revRef.current = p.revision;
        setRevision(p.revision);
        dirty.current = false;
        past.current = [];
        future.current = [];
        syncHistory();
        setSaveState("guardado");
      })
      .catch((e: Error) => { if (mine === loadSeq.current) setLoadError(e.message); });
  }, [id]);

  useEffect(load, [load]);

  const flush = useCallback(async () => {
    window.clearTimeout(timer.current);
    if (!dirty.current || saving.current || !docRef.current) return;
    saving.current = true;
    dirty.current = false;
    setSaveState("guardando");
    const sent = docRef.current;
    try {
      const r = await api.put<SaveResult>(`/api/presentations/${id}/document`, { document: sent, revision: revRef.current });
      revRef.current = r.revision;
      setRevision(r.revision);
      setSaveState(dirty.current ? "pendiente" : "guardado");
      if (r.warnings.length) onError(r.warnings.join(" "));
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setSaveState("conflicto");
        onError("La presentación cambió en otra sesión. Recárguela para continuar.");
      } else {
        dirty.current = true;
        setSaveState("error");
        onError((e as Error).message);
      }
    } finally {
      saving.current = false;
      if (dirty.current) timer.current = window.setTimeout(flush, SAVE_DELAY);
    }
  }, [id, onError]);

  const schedule = useCallback(() => {
    dirty.current = true;
    setSaveState("pendiente");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(flush, SAVE_DELAY);
  }, [flush]);

  /** Cambio discreto: entra al historial y se guarda. Con `coalesce`, los cambios
      seguidos con la misma clave (p. ej. escribir un nombre) cuentan como un paso. */
  const commit = useCallback(
    (fn: (d: Doc) => Doc, coalesce?: string) => {
      const cur = docRef.current;
      if (!cur) return;
      const next = fn(cur);
      if (next === cur) return;
      const now = Date.now();
      const merge = coalesce && lastCoalesce.current?.key === coalesce && now - lastCoalesce.current.at < 1500 && past.current.length > 0;
      lastCoalesce.current = coalesce ? { key: coalesce, at: now } : null;
      if (!merge) past.current = [...past.current.slice(-HISTORY_LIMIT + 1), cur];
      future.current = [];
      syncHistory();
      setDoc(next);
      schedule();
    },
    [schedule],
  );

  /** Inicio de un gesto continuo (arrastrar, transformar). */
  const begin = useCallback(() => {
    gestureBase.current = docRef.current;
  }, []);

  /** Actualización durante el gesto: se ve, pero no entra al historial todavía. */
  const live = useCallback((fn: (d: Doc) => Doc) => {
    const cur = docRef.current;
    if (cur) setDoc(fn(cur));
  }, []);

  /** Fin del gesto: un solo paso de historial y guardado. */
  const end = useCallback(() => {
    const base = gestureBase.current;
    gestureBase.current = null;
    if (!base || base === docRef.current) return;
    past.current = [...past.current.slice(-HISTORY_LIMIT + 1), base];
    future.current = [];
    syncHistory();
    schedule();
  }, [schedule]);

  const undo = useCallback(() => {
    const prev = past.current.pop();
    if (!prev || !docRef.current) return;
    future.current.push(docRef.current);
    syncHistory();
    setDoc(prev);
    schedule();
  }, [schedule]);

  const redo = useCallback(() => {
    const next = future.current.pop();
    if (!next || !docRef.current) return;
    past.current.push(docRef.current);
    syncHistory();
    setDoc(next);
    schedule();
  }, [schedule]);

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (dirty.current || saving.current) e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      void flush();
    };
  }, [flush]);

  return {
    presentation,
    setPresentation,
    doc,
    docRef,
    revRef,
    revision,
    saveState,
    loadError,
    canUndo: historySize.past > 0,
    canRedo: historySize.future > 0,
    commit,
    begin,
    live,
    end,
    undo,
    redo,
    flush,
    reload: load,
  };
}
