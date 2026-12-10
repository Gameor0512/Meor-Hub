import { Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type Asset } from "../api/client";
import { useToast } from "../components/Toasts";

/** Diálogo para subir una imagen o elegir una de la biblioteca de recursos. */
export function AssetPicker({ onPick, onClose }: { onPick: (a: Asset) => void; onClose: () => void }) {
  const toast = useToast();
  const [items, setItems] = useState<Asset[] | null>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.get<Asset[]>("/api/assets").then(setItems).catch((e: Error) => toast(e.message, "error"));
  }, [toast]);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setBusy(true);
    try {
      const a = await api.upload<Asset>("/api/assets", files[0]);
      onPick(a);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog" style={{ width: "min(880px, calc(100vw - 32px))" }} role="dialog" aria-modal>
        <header>
          <span className="eyebrow">Imagen</span>
          <h2>Subir o elegir de la biblioteca</h2>
        </header>
        <div className="content">
          <div className="drop-zone" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files); }}>
            <Upload size={20} />
            <span>Arrastre una imagen aquí o</span>
            <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => input.current?.click()}>
              {busy ? "Subiendo…" : "Elegir archivo"}
            </button>
            <small>JPG, PNG o WebP · hasta 25 MB. Las fotografías oficiales de SharePoint se integran más adelante.</small>
            <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => upload(e.target.files)} />
          </div>
          <div className="asset-grid">
            {items?.map((a) => (
              <button key={a.id} className="asset" onClick={() => onPick(a)} title={a.filename}>
                <img src={`/api/assets/${a.id}/content`} alt={a.filename} loading="lazy" />
                <span>{a.filename}</span>
                {a.approved && <em className="badge badge-success">Aprobada</em>}
              </button>
            ))}
            {items?.length === 0 && <p className="muted-note">Aún no hay imágenes en la biblioteca.</p>}
          </div>
        </div>
        <footer>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
        </footer>
      </div>
    </div>
  );
}
