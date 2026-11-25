// The ⌘K search: one list of pages, rooms and documents, filtered by what is typed.
import { expect, it } from "vite-plus/test";
import { searchAll } from "./palette";

const rooms = [
  { id: "r1", title: "Refund pesanan #2291", preview: null },
  { id: "r2", title: "Jam operasional cabang", preview: null },
];
const sources = [
  { id: "s1", name: "Kebijakan-Refund.pdf" },
  { id: "s2", name: "Daftar-Harga.xlsx" },
];

it("with nothing typed, offers the pages, then rooms, then documents", () => {
  const items = searchAll("", rooms, sources);
  expect(items.map((i) => i.kind)).toEqual(["page", "page", "page", "room", "room", "doc", "doc"]);
  expect(items.slice(0, 3).map((i) => i.to)).toEqual(["/", "/sources", "/sources/queue"]);
});

it("matches every word typed, in any order, ignoring case", () => {
  expect(searchAll("refund", rooms, sources).map((i) => i.label)).toEqual([
    "Refund pesanan #2291",
    "Kebijakan-Refund.pdf",
  ]);
  expect(searchAll("cabang jam", rooms, sources).map((i) => i.label)).toEqual([
    "Jam operasional cabang",
  ]);
  expect(searchAll("antrean", rooms, sources).map((i) => i.to)).toEqual(["/sources/queue"]);
  expect(searchAll("zzz", rooms, sources)).toEqual([]);
});

it("each item knows where it goes", () => {
  const [room] = searchAll("pesanan", rooms, sources);
  expect(room.to).toBe("/chat/r1");
  const [doc] = searchAll("harga", rooms, sources);
  expect(doc.to).toBe("/sources?open=s2");
});

it("keeps the list short", () => {
  const many = Array.from({ length: 30 }, (_, i) => ({ id: `d${i}`, name: `dokumen-${i}.pdf` }));
  expect(searchAll("dokumen", [], many)).toHaveLength(12);
});
