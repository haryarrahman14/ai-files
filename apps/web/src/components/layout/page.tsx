import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

// Every page is a section that rises in; Files and Queue keep their content in one padded column.
export function Page({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={cn("flex min-h-0 w-full animate-rise", className)}>{children}</section>
  );
}

export function PageColumn({ children }: { children: ReactNode }) {
  return <div className="flex min-h-0 w-full flex-col px-7 max-md:px-4">{children}</div>;
}

export function PageHeader({ title, children }: { title: ReactNode; children?: ReactNode }) {
  return (
    <div className="pt-5 pb-3.5">
      <h1 className="text-xl leading-[1.4] font-semibold tracking-[-0.015em]">{title}</h1>
      {children && <span className="text-[13px] text-muted-foreground">{children}</span>}
    </div>
  );
}

// The rest of the page scrolls under the toolbar; the inset keeps focus rings and card frames from being cut.
export function PageScroll({ children }: { children: ReactNode }) {
  return <div className="-mx-1.5 min-h-0 flex-1 overflow-auto px-1.5 pt-1.5 pb-5">{children}</div>;
}
