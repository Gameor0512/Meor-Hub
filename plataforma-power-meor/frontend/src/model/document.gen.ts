/* Generado desde backend/app/schemas/document.py. No editar a mano: npm run gen:types */

export type Schemaversion = 1;
export type Id = "wide-16x9" | "letter-portrait";
export type Width = number;
export type Height = number;
export type Themeid = string;
export type Fontsetid = string;
export type Title = string;
export type Subtitle = string | null;
export type Family = "comercial" | "ficha" | "reporte" | "onepager" | "libre";
export type Language = "es" | "en";
export type Id1 = string;
export type Name = string | null;
/**
 * Layout de la biblioteca del que nació la lámina.
 */
export type Layoutid = string | null;
/**
 * Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).
 */
export type Color = string;
export type Assetid = string | null;
/**
 * Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).
 */
export type Color1 = string;
export type Opacity = number;
export type Id2 = string;
export type Name1 = string | null;
export type X = number;
export type Y = number;
export type Width1 = number;
export type Height1 = number;
export type Rotation = number;
export type Opacity1 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked = boolean;
export type Hidden = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder = string | null;
export type Type = "text";
export type Text = string;
export type Bold = boolean | null;
export type Italic = boolean | null;
export type Underline = boolean | null;
export type Color2 = string | null;
export type Fontsize = number | null;
export type Superscript = boolean | null;
export type Runs = TextRun[];
export type Align = ("left" | "center" | "right" | "justify") | null;
export type Bullet = "none" | "disc" | "number";
export type Level = number;
export type Spaceafter = number;
export type Paragraphs = Paragraph[];
export type Typestyle =
  | "numeral-xl"
  | "numeral-l"
  | "stat"
  | "display"
  | "h1"
  | "h2"
  | "h3"
  | "lead"
  | "body"
  | "caption"
  | "eyebrow"
  | "folio";
export type Fontrole = ("display" | "subhead" | "body" | "eyebrow" | "numeral") | null;
/**
 * Sobrescribe la familia del juego de fuentes.
 */
export type Fontfamily = string | null;
export type Fontsize1 = number | null;
export type Fontweight = number | null;
export type Italic1 = boolean;
/**
 * Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).
 */
export type Color3 = string;
export type Lineheight = number | null;
/**
 * En em.
 */
export type Letterspacing = number | null;
export type Uppercase = boolean | null;
export type Align1 = "left" | "center" | "right" | "justify";
export type Verticalalign = "top" | "middle" | "bottom";
export type Padding = number;
export type Autofit = "none" | "shrink";
export type Id3 = string;
export type Name2 = string | null;
export type X1 = number;
export type Y1 = number;
export type Width2 = number;
export type Height2 = number;
export type Rotation1 = number;
export type Opacity2 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked1 = boolean;
export type Hidden1 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder1 = string | null;
export type Type1 = "image";
/**
 * None = espacio para fotografía pendiente.
 */
export type Assetid1 = string | null;
export type Fit = "cover" | "contain" | "fill";
export type Left = number;
export type Top = number;
export type Right = number;
export type Bottom = number;
export type Alt = string | null;
/**
 * Ancho original del recurso; necesario para recortar sin deformar.
 */
export type Naturalwidth = number | null;
export type Naturalheight = number | null;
export type Id4 = string;
export type Name3 = string | null;
export type X2 = number;
export type Y2 = number;
export type Width3 = number;
export type Height3 = number;
export type Rotation2 = number;
export type Opacity3 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked2 = boolean;
export type Hidden2 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder2 = string | null;
export type Type2 = "shape";
export type Shape = "rect" | "ellipse" | "line" | "triangle" | "parallelogram" | "chevron";
/**
 * Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).
 */
export type Color4 = string;
export type Width4 = number;
export type Dash = "solid" | "dash" | "dot";
export type Opacity4 = number;
export type Fliph = boolean;
export type Flipv = boolean;
export type Id5 = string;
export type Name4 = string | null;
export type X3 = number;
export type Y3 = number;
export type Width5 = number;
export type Height4 = number;
export type Rotation3 = number;
export type Opacity5 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked3 = boolean;
export type Hidden3 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder3 = string | null;
export type Type3 = "icon";
export type Iconid = string;
/**
 * Color hexadecimal (#RRGGBB) o referencia a token del tema (token:navy).
 */
export type Color5 = string;
/**
 * Grosor en la retícula de 48 del ícono.
 */
export type Strokewidth = number;
export type Id6 = string;
export type Name5 = string | null;
export type X4 = number;
export type Y4 = number;
export type Width6 = number;
export type Height5 = number;
export type Rotation4 = number;
export type Opacity6 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked4 = boolean;
export type Hidden4 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder4 = string | null;
export type Type4 = "logo";
export type Variant = "meor-blue" | "meor-white" | "isotipo" | "isotipo-yellow-bg";
export type Id7 = string;
export type Name6 = string | null;
export type X5 = number;
export type Y5 = number;
export type Width7 = number;
export type Height6 = number;
export type Rotation5 = number;
export type Opacity7 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked5 = boolean;
export type Hidden5 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder5 = string | null;
export type Type5 = "table";
/**
 * Ancho de cada columna en px.
 *
 * @minItems 1
 */
export type Columns = number[];
export type Height7 = number;
export type Paragraphs1 = Paragraph[];
export type Colspan = number;
export type Rowspan = number;
export type Cells = TableCell[];
/**
 * @minItems 1
 */
export type Rows = TableRow[];
export type Headerrows = number;
export type Preset = "meor-rules" | "meor-dark" | "meor-plain";
export type Id8 = string;
export type Name7 = string | null;
export type X6 = number;
export type Y6 = number;
export type Width8 = number;
export type Height8 = number;
export type Rotation6 = number;
export type Opacity8 = number;
/**
 * Elemento corporativo bloqueado: no lo edita el rol Editor.
 */
export type Locked6 = boolean;
export type Hidden6 = boolean;
/**
 * Indicación para quien llena la plantilla, p. ej. 'FOTOGRAFÍA OFICIAL MEOR · 1160 × 1080'.
 */
export type Placeholder6 = string | null;
export type Type6 = "chart";
export type Charttype = "column" | "bar" | "line" | "pie" | "doughnut" | "stacked-column";
export type Categories = string[];
export type Name8 = string;
export type Values = (number | null)[];
export type Color6 = string | null;
/**
 * @minItems 1
 */
export type Series = ChartSeries[];
export type Showlegend = boolean;
export type Showdatalabels = boolean;
/**
 * Formato numérico estilo Excel.
 */
export type Numberformat = string;
export type Valueaxistitle = string | null;
export type Categoryaxistitle = string | null;
/**
 * Fuente de los datos. La IA no puede inventarla.
 */
export type Source = string | null;
export type Elements = (
  TextElement | ImageElement | ShapeElement | IconElement | LogoElement | TableElement | ChartElement
)[];
export type Notes = string;
export type Hidden7 = boolean;
/**
 * Área responsable de la lámina (reportes colaborativos).
 */
export type Area = string | null;
/**
 * Avance del área sobre la lámina. «aprobada» solo la asigna quien revisa el reporte.
 */
export type Status = ("pendiente" | "en-proceso" | "lista" | "aprobada") | null;
/**
 * @maxItems 500
 */
export type Slides = Slide[];

export interface PresentationDocument {
  schemaVersion: Schemaversion;
  format: PageFormat;
  themeId: Themeid;
  fontSetId: Fontsetid;
  meta: DocumentMeta;
  slides: Slides;
}
export interface PageFormat {
  id: Id;
  width: Width;
  height: Height;
}
export interface DocumentMeta {
  title: Title;
  subtitle: Subtitle;
  family: Family;
  language: Language;
}
export interface Slide {
  id: Id1;
  name: Name;
  layoutId: Layoutid;
  background: Background;
  elements: Elements;
  notes: Notes;
  hidden: Hidden7;
  area: Area;
  status: Status;
}
export interface Background {
  color: Color;
  assetId: Assetid;
  scrim: Fill | null;
}
export interface Fill {
  color: Color1;
  opacity: Opacity;
}
export interface TextElement {
  id: Id2;
  name: Name1;
  x: X;
  y: Y;
  width: Width1;
  height: Height1;
  rotation: Rotation;
  opacity: Opacity1;
  locked: Locked;
  hidden: Hidden;
  placeholder: Placeholder;
  type: Type;
  paragraphs: Paragraphs;
  style: TextStyle;
  verticalAlign: Verticalalign;
  padding: Padding;
  autoFit: Autofit;
  fill: Fill | null;
}
export interface Paragraph {
  runs: Runs;
  align: Align;
  bullet: Bullet;
  level: Level;
  spaceAfter: Spaceafter;
}
export interface TextRun {
  text: Text;
  bold: Bold;
  italic: Italic;
  underline: Underline;
  color: Color2;
  fontSize: Fontsize;
  superscript: Superscript;
}
/**
 * Estilo de un cuadro de texto. `typeStyle` toma tamaño, interlineado y
 * tracking de la escala del tema; los demás campos lo sobrescriben.
 */
export interface TextStyle {
  typeStyle: Typestyle;
  fontRole: Fontrole;
  fontFamily: Fontfamily;
  fontSize: Fontsize1;
  fontWeight: Fontweight;
  italic: Italic1;
  color: Color3;
  lineHeight: Lineheight;
  letterSpacing: Letterspacing;
  uppercase: Uppercase;
  align: Align1;
}
export interface ImageElement {
  id: Id3;
  name: Name2;
  x: X1;
  y: Y1;
  width: Width2;
  height: Height2;
  rotation: Rotation1;
  opacity: Opacity2;
  locked: Locked1;
  hidden: Hidden1;
  placeholder: Placeholder1;
  type: Type1;
  assetId: Assetid1;
  fit: Fit;
  crop: ImageCrop | null;
  /**
   * Velo navy para texto sobre foto (Design System: 60 %).
   */
  scrim: Fill | null;
  alt: Alt;
  naturalWidth: Naturalwidth;
  naturalHeight: Naturalheight;
}
/**
 * Recorte normalizado (0–1) sobre la imagen original.
 */
export interface ImageCrop {
  left: Left;
  top: Top;
  right: Right;
  bottom: Bottom;
}
export interface ShapeElement {
  id: Id4;
  name: Name3;
  x: X2;
  y: Y2;
  width: Width3;
  height: Height3;
  rotation: Rotation2;
  opacity: Opacity3;
  locked: Locked2;
  hidden: Hidden2;
  placeholder: Placeholder2;
  type: Type2;
  shape: Shape;
  fill: Fill | null;
  stroke: Stroke | null;
  flipH: Fliph;
  flipV: Flipv;
}
export interface Stroke {
  color: Color4;
  width: Width4;
  dash: Dash;
  opacity: Opacity4;
}
export interface IconElement {
  id: Id5;
  name: Name4;
  x: X3;
  y: Y3;
  width: Width5;
  height: Height4;
  rotation: Rotation3;
  opacity: Opacity5;
  locked: Locked3;
  hidden: Hidden3;
  placeholder: Placeholder3;
  type: Type3;
  iconId: Iconid;
  color: Color5;
  strokeWidth: Strokewidth;
}
/**
 * Logotipo oficial. Nunca se recolorea: solo se elige la variante aprobada.
 */
export interface LogoElement {
  id: Id6;
  name: Name5;
  x: X4;
  y: Y4;
  width: Width6;
  height: Height5;
  rotation: Rotation4;
  opacity: Opacity6;
  locked: Locked4;
  hidden: Hidden4;
  placeholder: Placeholder4;
  type: Type4;
  variant: Variant;
}
export interface TableElement {
  id: Id7;
  name: Name6;
  x: X5;
  y: Y5;
  width: Width7;
  height: Height6;
  rotation: Rotation5;
  opacity: Opacity7;
  locked: Locked5;
  hidden: Hidden5;
  placeholder: Placeholder5;
  type: Type5;
  columns: Columns;
  rows: Rows;
  headerRows: Headerrows;
  preset: Preset;
  style: TextStyle;
}
export interface TableRow {
  height: Height7;
  cells: Cells;
}
export interface TableCell {
  paragraphs: Paragraphs1;
  colSpan: Colspan;
  rowSpan: Rowspan;
  fill: Fill | null;
  style: TextStyle | null;
}
export interface ChartElement {
  id: Id8;
  name: Name7;
  x: X6;
  y: Y6;
  width: Width8;
  height: Height8;
  rotation: Rotation6;
  opacity: Opacity8;
  locked: Locked6;
  hidden: Hidden6;
  placeholder: Placeholder6;
  type: Type6;
  chartType: Charttype;
  categories: Categories;
  series: Series;
  showLegend: Showlegend;
  showDataLabels: Showdatalabels;
  numberFormat: Numberformat;
  valueAxisTitle: Valueaxistitle;
  categoryAxisTitle: Categoryaxistitle;
  source: Source;
}
export interface ChartSeries {
  name: Name8;
  values: Values;
  color: Color6;
}
