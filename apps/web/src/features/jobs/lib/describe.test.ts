import { expect, it } from "vite-plus/test";
import type { Attempt, Job } from "../types";
import { jobMeta, jobStatus } from "./describe";

const now = Date.parse("2026-11-25T12:00:00Z");
const attempt = (over: Partial<Attempt>): Attempt => ({
  number: 1,
  stage: "embed",
  outcome: "running",
  error: null,
  timings: {},
  started_at: "2026-11-25T11:59:56Z",
  finished_at: null,
  ...over,
});
const job = (over: Partial<Job>): Job => ({
  id: "j1",
  name: "FAQ.pdf",
  kind: "pdf",
  status: "indexing",
  error: null,
  created_at: "2026-11-25T11:55:00Z",
  running: false,
  attempts: [],
  ...over,
});

it("a new upload waits its turn", () => {
  const j = job({});
  expect(jobStatus(j)).toEqual(["mute", "Waiting"]);
  expect(jobMeta(j, now)).toBe("Waiting its turn · uploaded 5 minutes ago");
});

it("a running job counts the seconds of its attempt", () => {
  const j = job({ running: true, attempts: [attempt({})] });
  expect(jobStatus(j)).toEqual(["run", "Running"]);
  expect(jobMeta(j, now)).toBe("Attempt 1 of 3 · running for 4 s");
});

it("a job back in line after a failed attempt is retrying", () => {
  const j = job({
    attempts: [attempt({ outcome: "retrying", finished_at: "2026-11-25T11:59:00Z" })],
  });
  expect(jobStatus(j)).toEqual(["run", "Retrying"]);
  expect(jobMeta(j, now)).toBe("Attempt 1 of 3 · waiting to retry");
});

it("a finished job says how long it took and when", () => {
  const done = attempt({
    stage: "done",
    outcome: "succeeded",
    timings: { extract: 200, embed: 1000 },
    finished_at: "2026-11-25T11:50:00Z",
  });
  const j = job({ status: "indexed", attempts: [done] });
  expect(jobStatus(j)).toEqual(["ok", "Done"]);
  expect(jobMeta(j, now)).toBe("Done in 1.2 s · 10 minutes ago");
});

it("a failed job names its last attempt", () => {
  const last = attempt({ number: 3, outcome: "failed", finished_at: "2026-11-25T11:00:00Z" });
  const j = job({ status: "failed", attempts: [last] });
  expect(jobStatus(j)).toEqual(["bad", "Failed"]);
  expect(jobMeta(j, now)).toBe("Attempt 3 of 3 · 1 hour ago");
});
