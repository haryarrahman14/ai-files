import { useQuery } from "@tanstack/react-query";
import type { Source } from "../types";
import { getSource, listChunks, listSources } from "./requests";

export const sourceKeys = {
  all: ["sources"] as const,
  list: ["sources", "list"] as const,
  detail: (id: string) => ["sources", "detail", id] as const,
  // keyed by status too, so the chunks reload when indexing finishes
  chunks: (id: string, status: Source["status"]) =>
    ["sources", "detail", id, "chunks", status] as const,
};

// The server indexes in the background: poll every 2 s while anything is indexing.
const POLL = 2000;

export const useSources = () =>
  useQuery({
    queryKey: sourceKeys.list,
    queryFn: listSources,
    refetchInterval: (q) => (q.state.data?.some((s) => s.status === "indexing") ? POLL : false),
  });

export const useSource = (id: string) =>
  useQuery({
    queryKey: sourceKeys.detail(id),
    queryFn: () => getSource(id),
    refetchInterval: (q) => (q.state.data?.status === "indexing" ? POLL : false),
  });

export const useChunks = (id: string, status: Source["status"]) =>
  useQuery({ queryKey: sourceKeys.chunks(id, status), queryFn: () => listChunks(id) });
