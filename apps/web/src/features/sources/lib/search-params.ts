// ?open=<id> shows that document's detail over the page; &tab=chunks opens it on "What the AI reads".
export type DetailTab = "preview" | "chunks";
export type DetailSearch = { open?: string; tab?: "chunks" };

export const detailSearch = (search: Record<string, unknown>): DetailSearch =>
  typeof search.open === "string"
    ? { open: search.open, ...(search.tab === "chunks" && { tab: "chunks" as const }) }
    : {};
