import { cn } from "@/lib/utils";

// How many documents wait in the queue, beside the Queue link (or over its icon, where there is no label).
export function NavCount({ n, className }: { n: number; className?: string }) {
  if (n <= 0) return null;
  return (
    <span
      aria-label={`${n} in the queue`}
      className={cn(
        "ml-auto min-w-5 rounded-full bg-shell-hover px-1.5 text-center text-[11px] leading-5 font-semibold text-shell-text tabular-nums transition-opacity",
        className,
      )}
    >
      {n}
    </span>
  );
}
