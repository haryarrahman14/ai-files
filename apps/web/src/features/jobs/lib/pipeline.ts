// Pure helpers behind the job monitor: where an attempt is in the pipeline, and how long things took.
import type { Attempt } from "../types";

export const STAGES = [
  { key: "extract", label: "Extract" },
  { key: "chunk", label: "Chunk" },
  { key: "guard", label: "Guard" },
  { key: "embed", label: "Embed" },
  { key: "save", label: "Save" },
] as const;

export type StageState = "done" | "current" | "failed" | "todo";

/** One state per stage: passed, the one running now, the one the attempt stopped at, or not reached. */
export function stageStates({ stage, outcome }: Pick<Attempt, "stage" | "outcome">): StageState[] {
  const at = stage === "done" ? STAGES.length : STAGES.findIndex((s) => s.key === stage);
  return STAGES.map((_, i) =>
    i < at ? "done" : i > at ? "todo" : outcome === "running" ? "current" : "failed",
  );
}

const seconds = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
/** "340 ms", "1.3 s", "2 min 5 s". */
export function duration(ms: number) {
  if (ms < 1000) return `${Math.round(ms)} ms`;
  if (ms < 60_000) return `${seconds.format(ms / 1000)} s`;
  const s = Math.round(ms / 1000);
  return s % 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s / 60} min`;
}

const round = (n: number) => Math.round(n * 10) / 10;
/** An SVG line through the values, w wide and h tall: the tallest value touches the top, zero sits on the floor. */
export function spark(values: number[], w: number, h: number) {
  const top = Math.max(...values) || 1;
  const step = w / (values.length - 1);
  return values
    .map((v, i) => `${i ? "L" : "M"}${round(i * step)} ${round(h - (v / top) * h)}`)
    .join("");
}
