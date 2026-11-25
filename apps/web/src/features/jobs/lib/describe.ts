// How a job reads in the queue: its status tag and the one line under its name.
import type { Tone } from "@/components/ui/badge";
import { MAX_ATTEMPTS } from "@/features/sources/lib/view";
import { ago } from "@/lib/format";
import type { Attempt, Job } from "../types";
import { duration } from "./pipeline";

export const OUTCOME: Record<Attempt["outcome"], [tone: Tone, label: string]> = {
  running: ["run", "Running"],
  succeeded: ["ok", "Succeeded"],
  retrying: ["run", "Will retry"],
  failed: ["bad", "Failed"],
};

/** Waiting means queued and not picked up yet, before the first attempt or between retries. */
export const isWaiting = (j: Job) => j.status === "indexing" && !j.running;

export function jobStatus(j: Job): [Tone, string] {
  if (j.status === "indexed") return ["ok", "Done"];
  if (j.status === "failed") return ["bad", "Failed"];
  if (j.running) return ["run", "Running"];
  return j.attempts[0] ? ["run", "Retrying"] : ["mute", "Waiting"];
}

const total = (a: Attempt) => Object.values(a.timings).reduce((sum, ms) => sum + (ms ?? 0), 0);
// whole seconds while it ticks, so the number doesn't jitter
const elapsed = (ms: number) => duration(Math.max(1, Math.round(ms / 1000)) * 1000);

/** "Attempt 2 of 3 · running for 4 s", "Done in 1.2 s · 5 minutes ago", … */
export function jobMeta(j: Job, now: number) {
  const a = j.attempts[0];
  const since = (iso: string) => ago(iso, now);
  if (!a)
    return isWaiting(j)
      ? `Waiting its turn · uploaded ${since(j.created_at)}`
      : `Uploaded ${since(j.created_at)}`;
  const of = `Attempt ${a.number} of ${MAX_ATTEMPTS}`;
  if (j.running) return `${of} · running for ${elapsed(now - Date.parse(a.started_at))}`;
  if (isWaiting(j)) return `${of} · waiting to retry`;
  const end = a.finished_at ?? a.started_at;
  if (j.status === "indexed") return `Done in ${duration(total(a))} · ${since(end)}`;
  return `${of} · ${since(end)}`;
}
