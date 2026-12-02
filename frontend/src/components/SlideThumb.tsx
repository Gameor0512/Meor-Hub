import type { PageFormat, Slide } from "../model/document";
import { SlideRenderer } from "./SlideRenderer";

/** Miniatura con proporción fija según el formato (16:9 o carta). */
export function SlideThumb({ slide, format, fontSetId, maxHeight, folio }: { slide: Slide; format: PageFormat; fontSetId: string; maxHeight?: number; folio?: number }) {
  const ratio = format.width / format.height;
  return (
    <div style={{ width: maxHeight ? maxHeight * ratio : "100%", maxWidth: "100%", aspectRatio: `${format.width} / ${format.height}`, overflow: "hidden", background: "#fff" }}>
      <SlideRenderer slide={slide} format={format} fontSetId={fontSetId} folio={folio} />
    </div>
  );
}
