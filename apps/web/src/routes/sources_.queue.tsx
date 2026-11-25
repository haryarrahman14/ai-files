import { createFileRoute } from "@tanstack/react-router";
import { Queue } from "../features/sources/queue";

export const Route = createFileRoute("/sources_/queue")({ component: Queue });
