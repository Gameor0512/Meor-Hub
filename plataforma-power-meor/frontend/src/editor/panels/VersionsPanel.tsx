import { useCallback, useEffect, useState } from "react";
import { api, type Version, type VersionDetail } from "../../api/client";
import { SlideThumb } from "../../components/SlideThumb";
import { useToast } from "../../components/Toasts";
import type { PresentationDocument } from "../../model/document";
import { formatDate } from "../../pages/PresentationsPage";

export function VersionsPanel({
  presentationId,
  editable,
  format,
  fontSetId,
  beforeSnapshot,
  onRestored,
}: {
  presentationId: string;
  editable: boolean;
  format: PresentationDocument["format"];
  fontSetId: string;
  beforeSnapshot: () => Promise<void>;
  onRestored: () => void;
}) {
  const toast = useToast();
  const [items, setItems] = useState<Version[] | null>(null);
  const [label, setLabel] = useState("");
  const [preview, setPreview] = useState<VersionDetail | null>(null);
  const reload = useCallback(() => {
    api.get<Version[]>(`/api/presentations/${presentationId}/versions`).then(setItems);
  }, [presentationId]);
  useEffect(reload, [reload]);

  async function snapshot() {
    await beforeSnapshot();
    await api.post(`/api/presentations/${presentationId}/versions`, { label: label.trim() });
    setLabel("");
    toast("Versión guardada.");
    reload();
  }

  async function restore(n: number) {
    if (!confirm(`¿Restaurar la versión ${n}? El estado actual se respalda como una versión nueva antes de restaurar.`)) return;
    await beforeSnapshot();
    await api.post(`/api/presentations/${presentationId}/versions/${n}/restore`);
    toast(`Versión ${n} restaurada.`);
    setPreview(null);
    onRestored();
  }

  return (
    <div className="panel-stack">
      {editable && (
        <div className="field">
          <span>Guardar versión</span>
          <div style={{ display: "flex", gap: 8 }}>
            <input className="input" placeholder="Ej. Enviada a cliente" value={label} maxLength={200} onChange={(e) => setLabel(e.target.value)} />
            <button className="btn btn-primary btn-sm" style={{ height: 40 }} disabled={!label.trim()} onClick={snapshot}>
              Guardar
            </button>
          </div>
        </div>
      )}
      <ol className="version-list">
        {items?.map((v) => (
          <li key={v.id}>
            <button className="version" onClick={() => api.get<VersionDetail>(`/api/presentations/${presentationId}/versions/${v.number}`).then(setPreview)}>
              <span className="vnum">v{v.number}</span>
              <span>
                <strong>{v.label}</strong>
                <small>
                  {v.created_by.display_name} · {formatDate(v.created_at)} · {v.slide_count} {v.slide_count === 1 ? "lámina" : "láminas"}
                </small>
              </span>
            </button>
          </li>
        ))}
      </ol>

      {preview && (
        <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && setPreview(null)}>
          <div className="dialog" style={{ width: "min(960px, calc(100vw - 32px))" }}>
            <header>
              <span className="eyebrow">Versión {preview.number}</span>
              <h2>{preview.label}</h2>
            </header>
            <div className="content version-preview">
              {preview.document.slides.map((s, i) => (
                <SlideThumb key={s.id} slide={s} format={format} fontSetId={fontSetId} folio={i + 1} />
              ))}
            </div>
            <footer>
              <button className="btn btn-ghost" onClick={() => setPreview(null)}>
                Cerrar
              </button>
              {editable && (
                <button className="btn btn-primary" onClick={() => restore(preview.number)}>
                  Restaurar esta versión
                </button>
              )}
            </footer>
          </div>
        </div>
      )}
    </div>
  );
}
