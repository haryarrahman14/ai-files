import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { shortReason } from "@/features/sources/lib/view";
import { count, when } from "@/lib/format";
import { OUTCOME } from "../lib/describe";
import { STAGES, duration } from "../lib/pipeline";
import type { Attempt } from "../types";

// Every attempt, folded away: what happened, when, how long each stage took, and why it stopped.
export function AttemptHistory({ attempts }: { attempts: Attempt[] }) {
  return (
    <details className="col-[2/-1] [contain:inline-size]">
      <summary className="w-fit cursor-pointer text-[13px] text-muted-foreground">
        History · {count(attempts.length, "attempt")}
      </summary>
      <div className="mt-2.5">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Attempt</TableHead>
              <TableHead>Result</TableHead>
              <TableHead>Started</TableHead>
              {STAGES.map((s) => (
                <TableHead key={s.key}>{s.label}</TableHead>
              ))}
              <TableHead>Reason</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {attempts.map((a) => {
              const [tone, label] = OUTCOME[a.outcome];
              return (
                <TableRow key={a.number}>
                  <TableCell>{a.number}</TableCell>
                  <TableCell>
                    <Badge variant={tone}>{label}</Badge>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{when(a.started_at)}</TableCell>
                  {STAGES.map((s) => {
                    const ms = a.timings[s.key];
                    return (
                      <TableCell key={s.key} className={ms == null ? "text-muted-foreground" : ""}>
                        {ms == null ? "—" : duration(ms)}
                      </TableCell>
                    );
                  })}
                  <TableCell>
                    {a.error ? (
                      <Badge variant="bad" dot={false}>
                        {shortReason(a.error, "Something went wrong")}
                      </Badge>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
    </details>
  );
}
