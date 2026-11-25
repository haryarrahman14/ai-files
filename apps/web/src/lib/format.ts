// Formatters shared by every feature.

/** "1 chunk", "3 chunks". */
export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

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

/** "25 Nov 2026, 14:05". */
export const when = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(iso),
  );
