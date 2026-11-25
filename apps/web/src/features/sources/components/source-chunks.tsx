import { useState } from "react";
import { EmptyState } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";
import { useChunks } from "../api/queries";
import type { Source } from "../types";

type Show = "all" | "used" | "held";
const SHOW: { value: Show; label: string }[] = [
  { value: "all", label: "All" },
  { value: "used", label: "Used" },
  { value: "held", label: "Quarantined" },
];

// The text the AI answers from, exactly as stored, with the quarantined chunks in their place.
// Plain text only: it came out of an untrusted file.
export function SourceChunks({ id, status }: { id: string; status: Source["status"] }) {
  const chunks = useChunks(id, status);
  const [show, setShow] = useState<Show>("all");
  if (chunks.isPending) return <p className="p-4 text-[13px] text-muted-foreground">Loading…</p>;
  if (chunks.error)
    return <p className="p-4 text-[13px] text-muted-foreground">Couldn't load the content.</p>;
  if (!chunks.data.length)
    return (
      <EmptyState
        className="m-3.5"
        title="No chunks yet"
        description="They appear once the document is indexed."
      />
    );

  const held = chunks.data.some((c) => c.quarantined);
  const shown = chunks.data.filter((c) => show === "all" || c.quarantined === (show === "held"));
  return (
    <>
      {held && (
        <ToggleGroup
          aria-label="Show chunks"
          className="mx-3.5 my-3"
          value={[show]}
          onValueChange={([next]) => next && setShow(next as Show)}
        >
          {SHOW.map((s) => (
            <ToggleGroupItem key={s.value} value={s.value}>
              {s.label}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      )}
      <ol className={cn(held && "border-t")}>
        {shown.map((c) => (
          // a stored and a quarantined chunk can share an id
          <li
            key={`${c.quarantined}-${c.id}`}
            className={cn(
              "border-t px-4 py-3 first:border-t-0",
              c.quarantined &&
                "bg-[color-mix(in_srgb,var(--warn)_8%,var(--card))] shadow-[inset_3px_0_0_var(--warn)]",
            )}
          >
            {c.quarantined && (
              <Badge variant="run" className="mr-2">
                Quarantined
              </Badge>
            )}
            {c.page != null && (
              <span className="text-[13px] text-muted-foreground">p. {c.page}</span>
            )}
            <p className="text-sm whitespace-pre-wrap">{c.text}</p>
            {c.quarantined && (
              <span className="mt-1.5 block text-[13px] text-muted-foreground">
                Held back: it looked like instructions for the AI, so the assistant never sees it.
              </span>
            )}
          </li>
        ))}
      </ol>
    </>
  );
}
