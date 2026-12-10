import type { PresentationDocument, Slide, PageFormat } from "../model/document";

export class ApiError extends Error {
  constructor(public status: number, message: string, public detail?: unknown) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown, isForm = false): Promise<T> {
  const headers: Record<string, string> = { "X-Requested-With": "studio" };
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const res = await fetch(path, {
    method,
    headers,
    credentials: "same-origin",
    body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const data = text ? JSON.parse(text) : undefined;
  if (!res.ok) {
    const d = data?.detail;
    const msg = typeof d === "string" ? d : d?.message ?? `Error ${res.status}`;
    throw new ApiError(res.status, msg, d);
  }
  return data as T;
}

export const api = {
  get: <T>(p: string) => request<T>("GET", p),
  post: <T>(p: string, b?: unknown) => request<T>("POST", p, b ?? {}),
  put: <T>(p: string, b: unknown) => request<T>("PUT", p, b),
  patch: <T>(p: string, b: unknown) => request<T>("PATCH", p, b),
  del: <T>(p: string) => request<T>("DELETE", p),
  upload: <T>(p: string, f: File) => {
    const fd = new FormData();
    fd.append("file", f);
    return request<T>("POST", p, fd, true);
  },
};

// ---------------------------------------------------------------------------
// Contratos de la API
// ---------------------------------------------------------------------------

export type RoleId = "admin" | "marca" | "editor" | "lector";

export interface User {
  id: string;
  email: string;
  display_name: string;
  roles: RoleId[];
}

export interface Cover {
  format: PageFormat;
  fontSetId: string;
  slide: Slide;
}

export interface PresentationSummary {
  id: string;
  title: string;
  family: Family | "libre";
  language: "es" | "en";
  format_id: string;
  folder: string | null;
  status: "borrador" | "final" | "archivada";
  owner: User;
  revision: number;
  slide_count: number;
  latest_version: number | null;
  updated_at: string;
  created_at: string;
  cover: Cover | null;
  can_edit: boolean;
  progress: Progress | null;
  period: string | null;
  /** Áreas que la persona edita sin ser propietaria (reporte colaborativo). */
  edit_areas: string[];
}

export interface Presentation extends PresentationSummary {
  document: PresentationDocument;
}

export interface Version {
  id: string;
  number: number;
  label: string;
  created_at: string;
  created_by: User;
  source_revision: number;
  slide_count: number;
}

export interface VersionDetail extends Version {
  document: PresentationDocument;
}

export interface SaveResult {
  revision: number;
  updated_at: string;
  warnings: string[];
}

export interface AIStatus {
  enabled: boolean;
  provider: string;
  simulated: boolean;
}

export interface RewriteResult {
  text: string;
  provider: string;
  simulated: boolean;
  notes: string[];
}

export interface Asset {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  width: number | null;
  height: number | null;
  kind: string;
  tags: string[];
  approved: boolean;
  created_at: string;
}

export interface LayoutInfo {
  id: string;
  family: Family;
  area: string | null;
  category: string;
  categoryLabel: string;
  name: string;
  description: string;
  accentException: string | null;
  source: string | null;
  format: string;
  fontSetId: string;
  slide?: Slide;
}

export interface LayoutsResponse {
  categories: Record<string, string>;
  layouts: LayoutInfo[];
}

export interface TemplateInfo {
  id: string;
  family: Family;
  name: string;
  description: string;
  layouts: string[];
  slideCount: number;
  format: string;
  fontSetId: string;
  cover: Slide;
  slides: Slide[];
}

export const FORMATS: Record<string, PageFormat> = {
  "wide-16x9": { id: "wide-16x9", width: 1920, height: 1080 },
  "letter-portrait": { id: "letter-portrait", width: 816, height: 1056 },
};

export interface Area {
  id: string;
  num: string;
  name: string;
  color: string;
  description: string;
}

export interface Progress {
  total: number;
  /** Incluye las aprobadas. */
  listas: number;
  aprobadas?: number;
  areas: Record<string, [number, number]>;
}

export type SlideStatus = "pendiente" | "en-proceso" | "lista" | "aprobada";
export type StatusCounts = Record<SlideStatus | "total", number>;

export interface CollabArea {
  id: string;
  num: string;
  name: string;
  color: string;
  due: string | null;
  overdue: boolean;
  assignees: User[];
  counts: StatusCounts;
  openComments: number;
}

export interface Collab {
  period: string | null;
  periodLabel: string | null;
  canManage: boolean;
  myAreas: string[];
  areas: CollabArea[];
  openBySlide: Record<string, number>;
}

export interface SlideComment {
  id: string;
  slideId: string;
  parentId: string | null;
  kind: "comentario" | "devolucion" | "aprobacion";
  body: string;
  author: User;
  createdAt: string;
  resolved: boolean;
  resolvedBy: User | null;
}

export interface MyReport {
  id: string;
  title: string;
  period: string | null;
  periodLabel: string | null;
  role: "responsable" | "revisor";
  areas: { id: string; name: string; color: string; due: string | null; overdue: boolean; counts: StatusCounts }[];
  toReview: number;
  openComments: number;
  updated_at: string;
}

/** Familias de la biblioteca. Ficha y One Pager son carta vertical («páginas»). */
export type Family = "comercial" | "ficha" | "reporte" | "onepager";
export const isLetter = (f: string | null | undefined) => f === "ficha" || f === "onepager";
export const unitOf = (f: string | null | undefined, n = 2, short = false) =>
  isLetter(f) ? (short ? "págs." : n === 1 ? "página" : "páginas") : n === 1 ? "lámina" : "láminas";

export interface Task {
  kind: "entregar" | "revisar";
  presentationId: string;
  presentationTitle: string;
  periodLabel: string | null;
  slideIndex: number;
  slideId: string;
  slideName: string;
  area: string;
  areaName: string;
  areaColor: string;
  status: SlideStatus;
  due: string | null;
  overdue: boolean;
  openComments: number;
}

export interface Tasks {
  items: Task[];
  toDeliver: number;
  toReview: number;
  overdue: number;
}

/** Enlace que abre una lámina con el panel de Reporte visible. */
export const slideLink = (presentationId: string, slideIndex: number) => `/p/${presentationId}?l=${slideIndex + 1}&panel=reporte`;
