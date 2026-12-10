/* Tipos del modelo nativo. La fuente de verdad es backend/app/schemas/document.py;
   document.gen.ts se regenera con `npm run gen:types`. */
export type {
  ChartElement,
  DocumentMeta,
  IconElement,
  ImageElement,
  LogoElement,
  PageFormat,
  Paragraph,
  PresentationDocument,
  ShapeElement,
  Slide,
  TableElement,
  TextElement,
  TextRun,
  TextStyle,
} from "./document.gen";

import type {
  ChartElement,
  IconElement,
  ImageElement,
  LogoElement,
  ShapeElement,
  TableElement,
  TextElement,
} from "./document.gen";

export type SlideElement =
  | TextElement
  | ImageElement
  | ShapeElement
  | IconElement
  | LogoElement
  | TableElement
  | ChartElement;

export const ELEMENT_LABEL: Record<SlideElement["type"], string> = {
  text: "Texto",
  image: "Imagen",
  shape: "Forma",
  icon: "Ícono",
  logo: "Logotipo",
  table: "Tabla",
  chart: "Gráfica",
};
