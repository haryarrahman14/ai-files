import { expect, it } from "vite-plus/test";
import { HttpError } from "@/lib/api-client";
import type { Source } from "../types";
import { statusOf, uploadRefusal } from "./status";

const source = (over: Partial<Source>): Source => ({
  id: "s1",
  name: "FAQ.pdf",
  kind: "pdf",
  collection: null,
  size: 1000,
  status: "indexed",
  chunks: 3,
  quarantined: 0,
  error: null,
  attempts: 1,
  created_at: "2026-11-25T08:00:00Z",
  ...over,
});

it("an indexed file shows its chunk count", () => {
  expect(statusOf(source({ chunks: 1 }))).toEqual(["ok", "Indexed · 1 chunk"]);
});

it("quarantined chunks turn the tag amber, and a file of only quarantined chunks says why", () => {
  expect(statusOf(source({ chunks: 3, quarantined: 2 }))).toEqual([
    "run",
    "Indexed · 3 chunks · 2 quarantined",
  ]);
  expect(statusOf(source({ chunks: 0, quarantined: 1 }))).toEqual([
    "run",
    "Quarantined · holds instructions for an AI",
  ]);
});

it("a failed file shows the reason as short copy, never the raw text", () => {
  const failed = source({
    status: "failed",
    error: "This file could not be read; it may be damaged.",
  });
  expect(statusOf(failed)).toEqual(["bad", "Failed · Unreadable file"]);
  expect(statusOf(source({ status: "indexing" }))).toEqual(["run", "Processing"]);
});

it("explains an upload refusal", () => {
  expect(uploadRefusal(new HttpError(409, "exists"))).toBe("Already uploaded");
  expect(uploadRefusal(new HttpError(415, "File type is not supported"))).toBe(
    "File type not supported",
  );
  expect(uploadRefusal(new TypeError("Failed to fetch"))).toBe("Upload failed, try again");
});
