import { request } from "@/lib/api-client";
import type { Source } from "@/features/sources/types";
import type { Activity, Job, JobState, Summary } from "../types";

export const listJobs = (state: JobState) => request<Job[]>(`/jobs?state=${state}`);
export const getSummary = () => request<Summary>("/jobs/summary");
export const getActivity = () => request<Activity>("/jobs/activity");
export const cancelJob = (id: string) =>
  request<Source>(`/sources/${encodeURIComponent(id)}/cancel`, { method: "POST" });
export const retryFailed = () =>
  request<{ count: number }>("/jobs/retry-failed", { method: "POST" });
