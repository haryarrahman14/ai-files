import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { JobState } from "../types";
import { getActivity, getSummary, listJobs } from "./requests";

export const jobKeys = {
  all: ["jobs"] as const,
  queue: (state: JobState) => ["jobs", state] as const,
};

// One query for the cards and the list, so they never disagree; it polls every 2 s while anything waits or runs.
export const useQueue = (state: JobState) =>
  useQuery({
    queryKey: jobKeys.queue(state),
    queryFn: async () => {
      const [jobs, summary, activity] = await Promise.all([
        listJobs(state),
        getSummary(),
        getActivity(),
      ]);
      return { jobs, summary, activity };
    },
    placeholderData: keepPreviousData,
    refetchInterval: (q) => {
      const summary = q.state.data?.summary;
      return summary && summary.waiting + summary.running > 0 ? 2000 : false;
    },
  });
