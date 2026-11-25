import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { when } from "@/lib/format";
import { KIND, MAX_ATTEMPTS, STATUS, formatSize } from "../lib/view";
import type { Source } from "../types";
import { CollectionField } from "./collection-field";

// The facts are a small key/value table: a hairline box, rows split by hairlines.
export function SourceFacts({ source: s }: { source: Source }) {
  const [tone, label] = STATUS[s.status];
  const facts: [string, ReactNode][] = [
    ["Type", KIND[s.kind]],
    ["Collection", <CollectionField key={s.id} source={s} />],
    ["Size", formatSize(s.size)],
    ["Uploaded", s.created_at ? when(s.created_at) : "—"],
    ["Status", <Badge variant={tone}>{label}</Badge>],
    ["Attempts", s.attempts != null ? `${s.attempts} of ${MAX_ATTEMPTS}` : "—"],
    ["Chunks", String(s.chunks)],
    ["Quarantined", String(s.quarantined)],
  ];
  return (
    <dl className="rounded-[14px] border">
      {facts.map(([k, v]) => (
        <div
          key={k}
          className="flex items-center justify-between gap-3 border-t px-3.5 py-2 text-[13.5px] first:border-t-0"
        >
          <dt className="shrink-0 text-muted-foreground">{k}</dt>
          <dd className="min-w-0 flex-1 text-right tabular-nums">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
