import type { ReactNode } from "react";
import { Badge, type Tone } from "@/components/ui/badge";
import { cardVariants } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { formatSize } from "../lib/view";
import { FileExt } from "./file-ext";

// A list is one white panel, its rows split by hairlines.
export function FileList({ children }: { children: ReactNode }) {
  return <ul className={cn(cardVariants(), "my-5")}>{children}</ul>;
}

export function FileListItem({ children }: { children: ReactNode }) {
  return (
    <li className="flex items-center gap-3.5 border-b px-4 py-3 transition-colors first:rounded-t-[15px] last:rounded-b-[15px] last:border-b-0 hover:bg-accent max-md:gap-3 max-md:p-3">
      {children}
    </li>
  );
}

// Extension, name, size and the status tag. On a phone the tag goes under the name, so the name keeps the width.
export function FileRow({
  name,
  size,
  status: [tone, label],
}: {
  name: string;
  size: number;
  status: [Tone, string];
}) {
  return (
    <>
      <FileExt name={name} />
      <div className="min-w-0 flex-1">
        <b className="block truncate font-[550]">{name}</b>
        <span className="text-[13px] text-muted-foreground">{formatSize(size)}</span>
        <Badge variant={tone} title={label} className="mt-1 hidden max-md:table">
          {label}
        </Badge>
      </div>
      <Badge variant={tone} title={label} className="max-w-[45%] max-md:hidden">
        {label}
      </Badge>
    </>
  );
}
