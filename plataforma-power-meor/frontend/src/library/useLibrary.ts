import { useEffect, useState } from "react";
import { api, type Area, type LayoutsResponse, type TemplateInfo } from "../api/client";

const cache = new Map<string, Promise<unknown>>();

function cached<T>(url: string): Promise<T> {
  if (!cache.has(url)) cache.set(url, api.get<T>(url).catch((e) => { cache.delete(url); throw e; }));
  return cache.get(url) as Promise<T>;
}

export function useTemplates(family: string | null, lang: "es" | "en") {
  const [data, setData] = useState<TemplateInfo[] | null>(null);
  useEffect(() => {
    setData(null);
    cached<TemplateInfo[]>(`/api/library/templates?lang=${lang}${family ? `&family=${family}` : ""}`).then(setData).catch(() => setData([]));
  }, [family, lang]);
  return data;
}

export function useLayouts(family: string | null, lang: "es" | "en") {
  const [data, setData] = useState<LayoutsResponse | null>(null);
  useEffect(() => {
    setData(null);
    cached<LayoutsResponse>(`/api/library/layouts?lang=${lang}${family ? `&family=${family}` : ""}`).then(setData).catch(() => setData({ categories: {}, layouts: [] }));
  }, [family, lang]);
  return data;
}

export function useAreas(lang: "es" | "en" = "es") {
  const [data, setData] = useState<Area[]>([]);
  useEffect(() => {
    cached<Area[]>(`/api/library/areas?lang=${lang}`).then(setData).catch(() => setData([]));
  }, [lang]);
  return data;
}
