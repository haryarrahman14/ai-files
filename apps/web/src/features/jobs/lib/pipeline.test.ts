// Pure helpers behind the job monitor: where a job is in the pipeline, and how long things took.
import { expect, it } from "vite-plus/test";
import { STAGES, duration, spark, stageStates } from "./pipeline";

it("draws a sparkline: tallest value at the top, zero on the floor", () => {
  expect(spark([0, 2, 1], 100, 20)).toBe("M0 20L50 0L100 10");
  expect(spark([0, 0], 10, 4)).toBe("M0 4L10 4");
});

it("lists the pipeline stages in order", () => {
  expect(STAGES.map((s) => s.key)).toEqual(["extract", "chunk", "guard", "embed", "save"]);
  expect(STAGES.map((s) => s.label)).toEqual(["Extract", "Chunk", "Guard", "Embed", "Save"]);
});

it("marks stages done, current and still to come while an attempt runs", () => {
  expect(stageStates({ stage: "guard", outcome: "running" })).toEqual([
    "done",
    "done",
    "current",
    "todo",
    "todo",
  ]);
  expect(stageStates({ stage: "extract", outcome: "running" })).toEqual([
    "current",
    "todo",
    "todo",
    "todo",
    "todo",
  ]);
});

it("marks the stage where an attempt stopped as failed", () => {
  expect(stageStates({ stage: "embed", outcome: "retrying" })).toEqual([
    "done",
    "done",
    "done",
    "failed",
    "todo",
  ]);
  expect(stageStates({ stage: "extract", outcome: "failed" })).toEqual([
    "failed",
    "todo",
    "todo",
    "todo",
    "todo",
  ]);
});

it("marks every stage done when an attempt succeeded", () => {
  expect(stageStates({ stage: "done", outcome: "succeeded" })).toEqual([
    "done",
    "done",
    "done",
    "done",
    "done",
  ]);
});

it("shows durations the way people say them", () => {
  expect(duration(0)).toBe("0 ms");
  expect(duration(340)).toBe("340 ms");
  expect(duration(1_250)).toBe("1.3 s");
  expect(duration(59_000)).toBe("59 s");
  expect(duration(125_000)).toBe("2 min 5 s");
});
