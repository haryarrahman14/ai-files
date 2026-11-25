import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

// A dashed hairline box, lightly tinted, with muted text in the middle.
export function EmptyState({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mt-5 flex flex-col items-center justify-center gap-0.5 rounded-panel border border-dashed border-dash bg-accent px-5 py-10 text-center text-muted-foreground",
        className,
      )}
    >
      <strong className="text-[15px] font-medium text-foreground">{title}</strong>
      <span className="text-[13px]">{description}</span>
      {children}
    </div>
  );
}
