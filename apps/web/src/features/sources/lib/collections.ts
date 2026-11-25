import type { Source } from "../types";

// The API's limit for a collection label.
export const COLLECTION_CHARS = 40;

/** Each collection label in use, once, A to Z. */
export function collectionsOf(sources: Pick<Source, "collection">[]): string[] {
  const labels = new Set(sources.flatMap((s) => (s.collection ? [s.collection] : [])));
  return [...labels].sort((a, b) => a.localeCompare(b));
}

/** The same cleanup the API applies: runs of whitespace become one space; blank means no collection. */
export function cleanCollection(value: string): string | null {
  return value.split(/\s+/).filter(Boolean).join(" ") || null;
}
