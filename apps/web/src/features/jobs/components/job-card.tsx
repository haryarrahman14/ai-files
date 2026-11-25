import { Link } from "@tanstack/react-router";
import { X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cardVariants } from "@/components/ui/card";
import { FileExt } from "@/features/sources/components/file-ext";
import { shortReason } from "@/features/sources/lib/view";
import { cn } from "@/lib/utils";
import { isWaiting, jobMeta, jobStatus } from "../lib/describe";
import type { Job } from "../types";
import { AttemptHistory } from "./attempt-history";
import { StageSteps } from "./stage-steps";

// Each job is its own framed card: where it is, the reason it stopped, what you can do, and its attempts.
export function JobCard({
  job: j,
  now,
  onRetry,
  onCancel,
}: {
  job: Job;
  now: number;
  onRetry: () => void;
  onCancel: () => void;
}) {
  const a = j.attempts[0];
  const waiting = isWaiting(j);
  const [tone, label] = jobStatus(j);
  const error = j.status === "failed" ? j.error : waiting ? a?.error : null;
  return (
    <li
      className={cn(
        cardVariants({ variant: "framed" }),
        "m-1.5 mb-5 grid grid-cols-[40px_minmax(0,1fr)_auto] items-start gap-x-3.5 gap-y-1 px-5 py-[18px]",
      )}
    >
      <FileExt name={j.name} />
      <div className="min-w-0">
        <Link to="/sources/queue" search={{ open: j.id }} className="group/name">
          <b className="block truncate font-[550] group-hover/name:underline">{j.name}</b>
        </Link>
        {(a || waiting) && <StageSteps attempt={a} />}
        <span className="block text-[13px] text-muted-foreground">{jobMeta(j, now)}</span>
        {error && (
          <div className="mt-1.5">
            <Badge variant="bad" dot={false}>
              {shortReason(error, "Something went wrong")}
            </Badge>
          </div>
        )}
      </div>
      <div className="flex flex-none flex-col items-end gap-2 max-md:col-[2/-1] max-md:flex-row max-md:flex-wrap max-md:items-center">
        <Badge variant={tone}>{label}</Badge>
        {j.status === "failed" && (
          <Button variant="soft" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
        {waiting && (
          <Button variant="soft" size="sm" onClick={onCancel}>
            <X className="size-4" />
            Cancel
          </Button>
        )}
      </div>
      {j.attempts.length > 0 && <AttemptHistory attempts={j.attempts} />}
    </li>
  );
}
