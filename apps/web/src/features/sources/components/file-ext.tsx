import { cn } from "@/lib/utils";
import { ext } from "../lib/view";

// The file's extension on a small tinted tile, where an icon would otherwise go.
export function FileExt({ name, className }: { name: string; className?: string }) {
  return (
    <span
      className={cn(
        "grid size-[38px] flex-none place-items-center rounded-[11px] bg-background text-[10px] font-bold tracking-[0.04em] text-muted-foreground shadow-[inset_0_0_0_1px_var(--border)]",
        className,
      )}
    >
      {ext(name)}
    </span>
  );
}
