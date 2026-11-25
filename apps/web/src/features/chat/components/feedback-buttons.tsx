import { ThumbsDown, ThumbsUp } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Feedback } from "../types";

const button =
  "rounded-lg p-1 text-muted-foreground hover:bg-accent hover:text-foreground aria-pressed:text-foreground";

// Thumbs up or down on an answer. The pressed one is the rating it has; pressing the other one changes it.
export function FeedbackButtons({
  value,
  onRate,
}: {
  value?: Feedback | null;
  onRate: (value: Feedback) => void;
}) {
  return (
    <div className="flex gap-0.5">
      <button
        className={button}
        aria-label="Good answer"
        aria-pressed={value === "up"}
        onClick={() => onRate("up")}
      >
        <ThumbsUp className={cn("size-4", value === "up" && "fill-current")} />
      </button>
      <button
        className={button}
        aria-label="Bad answer"
        aria-pressed={value === "down"}
        onClick={() => onRate("down")}
      >
        <ThumbsDown className={cn("size-4", value === "down" && "fill-current")} />
      </button>
    </div>
  );
}
