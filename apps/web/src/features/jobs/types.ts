import type { Source } from "@/features/sources/types";

// The job monitor: every indexing attempt with its stage, per-stage ms and outcome.
export type Attempt = {
  number: number;
  stage: "extract" | "chunk" | "guard" | "embed" | "save" | "done";
  outcome: "running" | "succeeded" | "retrying" | "failed";
  error: string | null;
  timings: Partial<Record<Attempt["stage"], number>>;
  started_at: string;
  finished_at: string | null;
};

export type Job = Pick<Source, "id" | "name" | "kind" | "status" | "error" | "created_at"> & {
  running: boolean;
  attempts: Attempt[]; // newest first
};

export type JobState = "active" | "failed" | "done";
export type Summary = { waiting: number; running: number; failed: number; done_24h: number };
/** Jobs finished and failed per hour, the last 24 hours. */
export type Activity = { done: number[]; failed: number[] };
