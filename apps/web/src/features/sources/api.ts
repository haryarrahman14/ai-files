import { useQuery } from "@tanstack/react-query";
import { API, request } from "../../api";

export type Source = {
  id: string;
  name: string;
  kind: "pdf" | "docx" | "xlsx" | "image";
  size: number;
  status: "indexing" | "indexed" | "failed";
  chunks: number;
  quarantined: number;
  error: string | null;
  attempts: number;
  created_at: string;
};
// quarantined: held back by the upload guard; listed for review, never searched.
export type Chunk = { id: number; page: number | null; text: string; quarantined: boolean };

const one = (id: string) => `/sources/${encodeURIComponent(id)}`;

export const listSources = () => request<Source[]>("/sources");
export const getSource = (id: string) => request<Source>(one(id));
export const listChunks = (id: string) => request<Chunk[]>(`${one(id)}/chunks`);
export const reindexSource = (id: string) =>
  request<Source>(`${one(id)}/reindex`, { method: "POST" });
export const deleteSource = (id: string) => request<void>(one(id), { method: "DELETE" });
export const fileUrl = (id: string, download = false) =>
  `${API}${one(id)}/file${download ? "?download=1" : ""}`;
export const previewUrl = (id: string) => `${API}${one(id)}/preview`;
export function uploadSource(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<Source>("/sources", { method: "POST", body });
}

// The server indexes in the background; poll until nothing is indexing.
export const useSources = () =>
  useQuery({
    queryKey: ["sources"],
    queryFn: listSources,
    refetchInterval: (q) => (q.state.data?.some((s) => s.status === "indexing") ? 2000 : false),
  });
