import { createFileRoute } from "@tanstack/react-router";
import { Sources } from "../features/sources/sources";

export const Route = createFileRoute("/sources")({ component: Sources });
