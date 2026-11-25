// Pure helpers behind the Sources page: search, status filter, sort, the queue, and sizes.
import { describe, expect, it } from "vite-plus/test";
import type { Source } from "../types";
import { formatSize, queueOf, viewSources } from "./view";

const src = (over: Partial<Source>): Source => ({
  id: over.name ?? "x",
  name: "x.pdf",
  kind: "pdf",
  collection: null,
  size: 1000,
  status: "indexed",
  chunks: 1,
  quarantined: 0,
  error: null,
  attempts: 1,
  created_at: "2026-11-20T10:00:00Z",
  ...over,
});

const LIST = [
  src({ name: "Kebijakan-Refund.pdf", size: 1_200_000, created_at: "2026-11-21T10:00:00Z" }),
  src({ name: "FAQ.docx", kind: "docx", size: 340_000, created_at: "2026-11-23T10:00:00Z" }),
  src({
    name: "Daftar-Harga.xlsx",
    kind: "xlsx",
    status: "indexing",
    attempts: 0,
    created_at: "2026-11-24T10:00:00Z",
  }),
  src({
    name: "brosur.png",
    kind: "image",
    status: "failed",
    error: "No readable text",
    created_at: "2026-11-22T10:00:00Z",
  }),
];
const names = (list: Source[]) => list.map((s) => s.name);

describe("viewSources", () => {
  it("lists newest first by default", () => {
    expect(names(viewSources(LIST, {}))).toEqual([
      "Daftar-Harga.xlsx",
      "FAQ.docx",
      "brosur.png",
      "Kebijakan-Refund.pdf",
    ]);
  });

  it("searches names without caring about case, spaces or dashes", () => {
    expect(names(viewSources(LIST, { query: "  kebijakan refund " }))).toEqual([
      "Kebijakan-Refund.pdf",
    ]);
    expect(names(viewSources(LIST, { query: "HARGA" }))).toEqual(["Daftar-Harga.xlsx"]);
    expect(viewSources(LIST, { query: "tidak-ada" })).toEqual([]);
  });

  it("filters by status", () => {
    expect(names(viewSources(LIST, { status: "failed" }))).toEqual(["brosur.png"]);
    expect(viewSources(LIST, { status: "all" })).toHaveLength(4);
  });

  it("sorts by name, size and kind", () => {
    expect(names(viewSources(LIST, { sort: "name" }))).toEqual([
      "brosur.png",
      "Daftar-Harga.xlsx",
      "FAQ.docx",
      "Kebijakan-Refund.pdf",
    ]);
    expect(names(viewSources(LIST, { sort: "size" }))[0]).toBe("Kebijakan-Refund.pdf");
    expect(names(viewSources(LIST, { sort: "kind" }))).toEqual([
      "FAQ.docx",
      "brosur.png",
      "Kebijakan-Refund.pdf",
      "Daftar-Harga.xlsx",
    ]);
  });

  it("never changes the list it was given", () => {
    const before = names(LIST);
    viewSources(LIST, { sort: "name", query: "a" });
    expect(names(LIST)).toEqual(before);
  });
});

describe("queueOf", () => {
  it("holds only what is waiting or failed, waiting first, oldest first", () => {
    const more = [
      ...LIST,
      src({ name: "lama.pdf", status: "indexing", created_at: "2026-11-19T10:00:00Z" }),
    ];
    expect(names(queueOf(more))).toEqual(["lama.pdf", "Daftar-Harga.xlsx", "brosur.png"]);
    expect(queueOf([src({})])).toEqual([]);
  });
});

describe("formatSize", () => {
  it("uses KB below a megabyte and never shows zero", () => {
    expect(formatSize(1)).toBe("1 KB");
    expect(formatSize(340_000)).toBe("340 KB");
    expect(formatSize(1_200_000)).toBe("1.2 MB");
    expect(formatSize(20_000_000)).toBe("20 MB");
  });
});
