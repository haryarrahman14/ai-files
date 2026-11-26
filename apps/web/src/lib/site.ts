// Where the app lives and how it introduces itself: the canonical address of each page and the card that
// chat apps and social sites show for a shared link. Set VITE_SITE_URL to the public address when deploying;
// on localhost no outside service can fetch the preview.
export const SITE = {
  url: (import.meta.env.VITE_SITE_URL ?? "http://localhost:3007").replace(/\/$/, ""),
  name: "AI Files",
  description: "A support assistant that answers only from your documents, and shows which ones.",
};

/** Head tags for one page: its title, its canonical address, and the same two for link previews. */
export function pageHead(title: string, path: string) {
  const full = `${title} · ${SITE.name}`;
  const url = `${SITE.url}${path}`;
  return {
    meta: [
      { title: full },
      { property: "og:title", content: full },
      { property: "og:url", content: url },
      { name: "twitter:title", content: full },
    ],
    links: [{ rel: "canonical", href: url }],
  };
}
