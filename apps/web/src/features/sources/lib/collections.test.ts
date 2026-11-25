import { expect, it } from "vite-plus/test";
import { cleanCollection, collectionsOf } from "./collections";

it("lists each collection once, A to Z, and skips sources without one", () => {
  const sources = [
    { collection: "Retur" },
    { collection: null },
    { collection: "Garansi" },
    { collection: "Retur" },
  ];
  expect(collectionsOf(sources)).toEqual(["Garansi", "Retur"]);
});

it("cleans a label the way the API does: one space between words, blank means none", () => {
  expect(cleanCollection("  Garansi   laptop ")).toBe("Garansi laptop");
  expect(cleanCollection("   ")).toBeNull();
  expect(cleanCollection("")).toBeNull();
});
