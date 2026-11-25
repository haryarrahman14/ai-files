import { createFileRoute } from "@tanstack/react-router";
import { Sources } from "../features/sources/sources";

// ?open=<id> shows that document's detail.
export const Route = createFileRoute("/sources")({
  validateSearch: (search: Record<string, unknown>): { open?: string } =>
    typeof search.open === "string" ? { open: search.open } : {},
  component: Sources,
});
