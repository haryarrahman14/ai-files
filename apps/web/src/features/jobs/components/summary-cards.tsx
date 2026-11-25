import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { Activity, Summary } from "../types";
import { Sparkline } from "./sparkline";

// Quiet label, big number, and for Failed and Done the last 24 hours along the bottom edge.
// Waiting and Running are only ever "now".
export function SummaryCards({ summary, activity }: { summary?: Summary; activity?: Activity }) {
  const cards: { label: string; n?: number; note: string; line?: number[] }[] = [
    { label: "Waiting", n: summary?.waiting, note: "In line now" },
    { label: "Running", n: summary?.running, note: "Being indexed now" },
    {
      label: "Failed",
      n: summary?.failed,
      note: "Failures per hour, last 24 h",
      line: activity?.failed,
    },
    {
      label: "Done (24h)",
      n: summary?.done_24h,
      note: "Finished per hour, last 24 h",
      line: activity?.done,
    },
  ];
  return (
    <dl className="m-1.5 grid grid-cols-4 gap-[18px] max-md:grid-cols-2 max-md:gap-4">
      {cards.map(({ label, n, note, line }) => (
        <Card
          key={label}
          variant="framed"
          className={cn(
            "relative flex min-h-[118px] flex-col overflow-hidden px-[18px] py-3.5 max-md:min-h-24 max-md:px-3.5 max-md:py-2.5",
            line && "pb-0 max-md:pb-0",
          )}
        >
          <dt className="text-[13px] text-muted-foreground">{label}</dt>
          <dd className="mt-0.5 text-[28px] leading-[1.2] font-semibold tracking-[-0.01em] tabular-nums max-md:text-[22px]">
            {n ?? "—"}
          </dd>
          {line ? (
            <Sparkline values={line} label={note} />
          ) : (
            <span className="mt-auto text-xs text-muted-foreground">{note}</span>
          )}
        </Card>
      ))}
    </dl>
  );
}
