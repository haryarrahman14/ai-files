import { useEffect, useState } from "react";

export type Layout = "list" | "grid";

// The list/grid choice is a per-browser convenience; storage can be missing or blocked.
const KEY = "sources-layout";

function read(): Layout {
  try {
    return localStorage.getItem(KEY) === "grid" ? "grid" : "list";
  } catch {
    return "list";
  }
}

export function useLayoutPreference() {
  const [layout, setLayout] = useState<Layout>("list");
  useEffect(() => setLayout(read()), []); // after hydration: the server cannot read it
  const choose = (next: Layout) => {
    setLayout(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {}
  };
  return [layout, choose] as const;
}
