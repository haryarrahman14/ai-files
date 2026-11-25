import { createFileRoute } from "@tanstack/react-router";
import { Sources } from "../features/sources/sources";

// ?open=<id> shows that document's detail; &tab=chunks opens it on "What the AI reads".
export const detailSearch = (search: Record<string, unknown>): { open?: string; tab?: "chunks" } =>
  typeof search.open === "string"
    ? { open: search.open, ...(search.tab === "chunks" && { tab: "chunks" as const }) }
    : {};

export const Route = createFileRoute("/sources")({
  validateSearch: detailSearch,
  component: Sources,
});
