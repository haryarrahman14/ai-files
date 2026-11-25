import { expect, it } from "vite-plus/test";
import { detailSearch } from "./search-params";

it("keeps a document id and the chunks tab, and drops anything else", () => {
  expect(detailSearch({ open: "s1", tab: "chunks" })).toEqual({ open: "s1", tab: "chunks" });
  expect(detailSearch({ open: "s1", tab: "other", extra: 1 })).toEqual({ open: "s1" });
  expect(detailSearch({ tab: "chunks" })).toEqual({});
  expect(detailSearch({ open: 5 })).toEqual({});
});
