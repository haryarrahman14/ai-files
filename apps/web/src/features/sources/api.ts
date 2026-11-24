import { request } from "../../api";

export type Source = {
  id: string;
  name: string;
  kind: "pdf" | "docx" | "xlsx" | "image";
  size: number;
  status: "indexing" | "indexed" | "failed";
  chunks: number;
  quarantined: number;
  error: string | null;
};

export const listSources = () => request<Source[]>("/sources");
export const deleteSource = (id: string) =>
  request<void>(`/sources/${encodeURIComponent(id)}`, { method: "DELETE" });
export function uploadSource(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<Source>("/sources", { method: "POST", body });
}
