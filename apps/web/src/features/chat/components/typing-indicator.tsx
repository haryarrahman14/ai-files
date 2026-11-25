import { cn } from "@/lib/utils";
import { bubble } from "./message";

// Three blinking dots in a bubble while the first words of an answer are on their way.
export function TypingIndicator() {
  return (
    <div className={cn(bubble, "rounded-bl-md")} aria-label="Typing">
      {["", "[animation-delay:0.15s]", "[animation-delay:0.3s]"].map((delay, i) => (
        <i
          key={i}
          className={cn(
            "mx-0.5 inline-block size-1.5 animate-blink rounded-full bg-muted-foreground",
            delay,
          )}
        />
      ))}
    </div>
  );
}
