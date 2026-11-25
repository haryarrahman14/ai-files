import { expect, it } from "vite-plus/test";
import { ago, count } from "./format";

it("counts in the singular for one, the plural otherwise", () => {
  expect(count(1, "chunk")).toBe("1 chunk");
  expect(count(0, "chunk")).toBe("0 chunks");
  expect(count(3, "document")).toBe("3 documents");
});

it("says how long ago a time was, in the largest whole unit", () => {
  const now = Date.parse("2026-11-25T12:00:00Z");
  expect(ago("2026-11-25T11:59:30Z", now)).toBe("just now");
  expect(ago("2026-11-25T11:55:00Z", now)).toBe("5 minutes ago");
  expect(ago("2026-11-25T09:00:00Z", now)).toBe("3 hours ago");
  expect(ago("2026-11-24T12:00:00Z", now)).toBe("yesterday");
});
