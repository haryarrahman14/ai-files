import { cn } from "@/lib/utils";
import { STAGES, stageStates } from "../lib/pipeline";
import type { Attempt } from "../types";

const BAR = {
  todo: "bg-muted",
  done: "bg-ok",
  current: "animate-[blink_1.6s_infinite] bg-brand",
  failed: "bg-destructive",
};

// One caption says where the job is; the bars only show it.
export function StageSteps({ attempt }: { attempt?: Attempt }) {
  const states = attempt ? stageStates(attempt) : STAGES.map(() => "todo" as const);
  const at = states.findIndex((s) => s === "current" || s === "failed");
  const caption =
    attempt?.stage === "done"
      ? "All steps done"
      : at < 0
        ? "Not started"
        : `${STAGES[at].label} · step ${at + 1} of ${STAGES.length}`;
  return (
    <div className="mt-2.5 mb-2 max-w-[420px]">
      <span
        className={cn(
          "block text-[13px] font-semibold",
          states[at] === "failed" && "text-destructive",
        )}
      >
        {caption}
      </span>
      <ol aria-hidden className="mt-1.5 flex gap-1">
        {states.map((state, i) => (
          <li key={i} className={cn("h-1 flex-1 rounded-[2px]", BAR[state])} />
        ))}
      </ol>
    </div>
  );
}
