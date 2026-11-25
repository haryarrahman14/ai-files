// The ⌘K search: pages, then rooms, then documents, keeping those that hold every word typed.
export type Hit = { kind: "page" | "room" | "doc"; label: string; to: string };

const PAGES: Hit[] = [
  { kind: "page", label: "Chat", to: "/" },
  { kind: "page", label: "Sources / Files", to: "/sources" },
  { kind: "page", label: "Sources / Queue", to: "/sources/queue" },
];
const LIMIT = 12;

export function searchAll(
  query: string,
  rooms: { id: string; title: string }[],
  sources: { id: string; name: string }[],
): Hit[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const all: Hit[] = [
    ...PAGES,
    ...rooms.map((r) => ({
      kind: "room" as const,
      label: r.title,
      to: `/chat/${encodeURIComponent(r.id)}`,
    })),
    ...sources.map((s) => ({
      kind: "doc" as const,
      label: s.name,
      to: `/sources?open=${encodeURIComponent(s.id)}`,
    })),
  ];
  return all
    .filter((hit) => words.every((w) => hit.label.toLowerCase().includes(w)))
    .slice(0, LIMIT);
}
