import { RotateCw } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/empty-state";
import { Page, PageColumn, PageHeader, PageScroll } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SourceDetailDialog } from "@/features/sources/components/source-detail-dialog";
import { useSourceActions } from "@/features/sources/hooks/use-source-actions";
import type { DetailTab } from "@/features/sources/lib/search-params";
import { useQueue } from "../api/queries";
import { useJobActions } from "../hooks/use-job-actions";
import { useNow } from "../hooks/use-now";
import type { JobState } from "../types";
import { JobCard } from "./job-card";
import { SummaryCards } from "./summary-cards";

const TABS: { value: JobState; label: string }[] = [
  { value: "active", label: "Active" },
  { value: "failed", label: "Failed" },
  { value: "done", label: "Done" },
];
const EMPTY: Record<JobState, [title: string, description: string]> = {
  active: ["Nothing in the queue", "New uploads show here while they are processed."],
  failed: ["No failed jobs", "Every document that was tried got indexed."],
  done: ["Nothing finished today", "Jobs done in the last 24 hours show here."],
};

// Sources / Queue: counts, then the active, failed or done jobs, each with where it is and every attempt so far.
export function QueuePage({
  open,
  tab: detailTab,
  onCloseDetail,
}: {
  open?: string;
  tab?: DetailTab;
  onCloseDetail: () => void;
}) {
  const [tab, setTab] = useState<JobState>("active");
  const queue = useQueue(tab);
  const { jobs = [], summary, activity } = queue.data ?? {};
  const now = useNow(!!summary && summary.waiting + summary.running > 0);
  const sourceActions = useSourceActions();
  const jobActions = useJobActions();
  const counts: Record<JobState, number | undefined> = {
    active: summary && summary.waiting + summary.running,
    failed: summary?.failed,
    done: summary?.done_24h,
  };

  return (
    <Page>
      <PageColumn>
        <PageHeader title="Queue">
          Every document the indexer is working on, gave up on or finished
        </PageHeader>
        <SummaryCards summary={summary} activity={activity} />
        <Tabs
          value={tab}
          onValueChange={setTab}
          className="mt-5 flex-row flex-wrap items-center gap-2"
        >
          <TabsList>
            {TABS.map((t) => (
              <TabsTrigger key={t.value} value={t.value}>
                {t.label}
                {counts[t.value] != null && <Badge variant="count">{counts[t.value]}</Badge>}
              </TabsTrigger>
            ))}
          </TabsList>
          {!!summary?.failed && (
            <Button
              variant="soft"
              size="sm"
              className="ml-auto gap-2"
              onClick={() => jobActions.retryAll(summary.failed)}
            >
              <RotateCw className="size-4" />
              Retry all failed
            </Button>
          )}
        </Tabs>
        <PageScroll>
          {queue.isSuccess && jobs.length === 0 && (
            <EmptyState title={EMPTY[tab][0]} description={EMPTY[tab][1]} />
          )}
          {queue.isError && (
            <EmptyState
              title="Couldn't load the queue"
              description="Check that the API is running."
            />
          )}
          <ul className="my-5">
            {jobs.map((j) => (
              <JobCard
                key={j.id}
                job={j}
                now={now}
                onRetry={() => sourceActions.reindex(j)}
                onCancel={() => jobActions.cancel(j)}
              />
            ))}
          </ul>
        </PageScroll>
      </PageColumn>
      {open && <SourceDetailDialog key={open} id={open} tab={detailTab} onClose={onCloseDetail} />}
    </Page>
  );
}
