import { API, request } from "@/lib/api-client";
import type { Chunk, Source } from "../types";

const one = (id: string) => `/sources/${encodeURIComponent(id)}`;

export const listSources = () => request<Source[]>("/sources");
export const getSource = (id: string) => request<Source>(one(id));
export const listChunks = (id: string) => request<Chunk[]>(`${one(id)}/chunks`);
export const reindexSource = (id: string) =>
  request<Source>(`${one(id)}/reindex`, { method: "POST" });
export const deleteSource = (id: string) => request<void>(one(id), { method: "DELETE" });

export function uploadSource(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<Source>("/sources", { method: "POST", body });
}

export const fileUrl = (id: string, download = false) =>
  `${API}${one(id)}/file${download ? "?download=1" : ""}`;
// Word and Excel come back as an escaped HTML page.
export const previewUrl = (id: string) => `${API}${one(id)}/preview`;
