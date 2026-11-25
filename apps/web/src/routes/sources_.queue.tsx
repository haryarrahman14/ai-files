import { createFileRoute } from "@tanstack/react-router";
import { Queue } from "../features/sources/queue";
import { detailSearch } from "./sources";

// ?open=<id> shows that document's detail over the queue, the same as on Sources.
export const Route = createFileRoute("/sources_/queue")({
  validateSearch: detailSearch,
  component: Queue,
});
