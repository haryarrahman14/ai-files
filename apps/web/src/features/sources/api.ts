import { keepPreviousData, useQuery } from "@tanstack/react-query";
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

// The job monitor: every indexing attempt with its stage, per-stage ms and outcome.
export type Attempt = {
  number: number;
  stage: "extract" | "chunk" | "guard" | "embed" | "save" | "done";
  outcome: "running" | "succeeded" | "retrying" | "failed";
  error: string | null;
  timings: Partial<Record<Attempt["stage"], number>>;
  started_at: string;
  finished_at: string | null;
};
export type Job = Pick<Source, "id" | "name" | "kind" | "status" | "error" | "created_at"> & {
  running: boolean;
  attempts: Attempt[]; // newest first
};
export type JobState = "active" | "failed" | "done";
export type Summary = { waiting: number; running: number; failed: number; done_24h: number };
export type Activity = { done: number[]; failed: number[] };

export const cancelSource = (id: string) =>
  request<Source>(`${one(id)}/cancel`, { method: "POST" });
export const retryFailed = () =>
  request<{ count: number }>("/jobs/retry-failed", { method: "POST" });

// One query for the cards and the list, so they never disagree; it polls while anything waits or runs.
export const useJobs = (state: JobState) =>
  useQuery({
    queryKey: ["jobs", state],
    queryFn: () =>
      Promise.all([
        request<Job[]>(`/jobs?state=${state}`),
        request<Summary>("/jobs/summary"),
        request<Activity>("/jobs/activity"),
      ]),
    placeholderData: keepPreviousData,
    refetchInterval: (q) => {
      const summary = q.state.data?.[1];
      return summary && summary.waiting + summary.running > 0 ? 2000 : false;
    },
  });
