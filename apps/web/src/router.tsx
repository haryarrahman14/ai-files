import { QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";
import { routeTree } from "./routeTree.gen";

// One query client per router (per request on the server), handed to routes through the context.
export function getRouter() {
  const queryClient = new QueryClient();
  return createRouter({ routeTree, context: { queryClient }, scrollRestoration: true });
}
