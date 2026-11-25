// Pure helpers behind the Sources and queue pages: search, filter, sort, the queue, and how a source reads.
import type { Source } from "./api";

export type Status = "all" | Source["status"];
export type Sort = "new" | "name" | "size" | "kind";
export type ViewOptions = { query?: string; status?: Status; sort?: Sort };

// "Kebijakan-Refund" and "kebijakan refund" are the same search.
const plain = (text: string) => text.toLowerCase().replace(/[\s\-_.]+/g, "");
const newest = (a: Source, b: Source) => b.created_at.localeCompare(a.created_at);
const oldest = (a: Source, b: Source) => -newest(a, b);
const byName = (a: Source, b: Source) =>
  a.name.localeCompare(b.name, "en", { sensitivity: "base" });
const SORTS: Record<Sort, (a: Source, b: Source) => number> = {
  new: newest,
  name: byName,
  size: (a, b) => b.size - a.size || newest(a, b),
  kind: (a, b) => a.kind.localeCompare(b.kind) || newest(a, b),
};

export function viewSources(
  list: Source[],
  { query = "", status = "all", sort = "new" }: ViewOptions,
) {
  const q = plain(query);
  return list
    .filter((s) => (status === "all" || s.status === status) && plain(s.name).includes(q))
    .sort(SORTS[sort]);
}

/** What still needs the indexer's or the owner's attention: waiting first, then failed, each oldest first. */
export function queueOf(list: Source[]) {
  return [
    ...list.filter((s) => s.status === "indexing").sort(oldest),
    ...list.filter((s) => s.status === "failed").sort(oldest),
  ];
}

const number = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
export const formatSize = (bytes: number) =>
  bytes < 1e6
    ? `${number.format(Math.max(1, Math.round(bytes / 1e3)))} KB`
    : `${number.format(bytes / 1e6)} MB`;

/** "1 chunk", "3 chunks". */
export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export const ext = (name: string) =>
  name.includes(".") ? name.split(".").pop()!.slice(0, 4).toUpperCase() : "?";

export const KIND: Record<Source["kind"], string> = {
  pdf: "PDF",
  docx: "Word",
  xlsx: "Excel",
  image: "Image",
};

export const STATUS: Record<Source["status"], [tone: string, label: string]> = {
  indexed: ["ok", "Indexed"],
  indexing: ["run", "Processing"],
  failed: ["bad", "Failed"],
};

export const MAX_ATTEMPTS = 3;

// Show the server's reasons we recognise as short copy, never the raw text.
export function shortReason(reason: string, fallback: string) {
  const notA = /not an? \.?(\w+) (file|image)/i.exec(reason);
  if (/readable|could not be read|damaged/i.test(reason)) return "Unreadable file";
  if (notA) return `Not a real ${notA[1].toUpperCase()}`;
  if (/supported/i.test(reason)) return "File type not supported";
  if (/empty/i.test(reason)) return "Empty file";
  if (/larger than|too many pixels|too much data/i.test(reason)) return "File too large";
  if (/macros/i.test(reason)) return "Files with macros are not accepted";
  if (/took too long/i.test(reason)) return "Took too long to read";
  if (/attempts/i.test(reason)) return "Failed 3 times";
  if (/model server/i.test(reason)) return "Model unavailable";
  if (/cancelled/i.test(reason)) return "Cancelled";
  if (/stopped/i.test(reason)) return "Interrupted";
  return fallback;
}

const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
/** "5 minutes ago", from an ISO time. */
export function ago(iso: string, now = Date.now()) {
  const s = (new Date(iso).getTime() - now) / 1000;
  for (const [unit, size] of [
    ["day", 86400],
    ["hour", 3600],
    ["minute", 60],
  ] as const)
    if (Math.abs(s) >= size) return relative.format(Math.round(s / size), unit);
  return "just now";
}

export const when = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(iso),
  );
