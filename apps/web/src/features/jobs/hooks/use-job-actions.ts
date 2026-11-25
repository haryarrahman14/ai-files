import { toast } from "sonner";
import { confirmAction } from "@/components/confirm-dialog";
import { HttpError } from "@/lib/api-client";
import { count } from "@/lib/format";
import { useCancelJob, useRetryFailed } from "../api/mutations";
import type { Job } from "../types";

// Cancel one waiting job, or retry every failed one: each behind a confirmation, each ending in a toast.
export function useJobActions() {
  const cancelJob = useCancelJob();
  const retryFailed = useRetryFailed();
  return {
    async cancel(j: Pick<Job, "id" | "name">) {
      const yes = await confirmAction({
        title: `Cancel ${j.name}?`,
        body: "It won't be indexed and moves to Failed, where you can retry it.",
        confirm: "Remove from queue",
      });
      if (!yes) return;
      try {
        await cancelJob.mutateAsync(j.id);
        toast.success("Job cancelled");
      } catch (e) {
        toast.error(
          e instanceof HttpError && e.status === 409
            ? "It already started, so it can't be cancelled"
            : "Couldn't cancel the job",
        );
      }
    },
    async retryAll(failed: number) {
      const yes = await confirmAction({
        title: `Retry ${count(failed, "failed job")}?`,
        body: "Each file is read again from the start.",
        confirm: "Retry all",
      });
      if (!yes) return;
      try {
        const { count: queued } = await retryFailed.mutateAsync();
        toast.success(`${count(queued, "job")} back in the queue`);
      } catch {
        toast.error("Couldn't retry the failed jobs");
      }
    },
  };
}
