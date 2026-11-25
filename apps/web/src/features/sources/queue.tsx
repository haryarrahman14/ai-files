import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { RotateCw, X } from "lucide-react";
import { useEffect, useState } from "react";
import { HttpError } from "../../api";
import { confirmAction } from "../shell/dialog";
import { toast } from "../shell/toast";
import { type Attempt, type Job, type JobState, cancelSource, retryFailed, useJobs } from "./api";
import { SourceDetail, useSourceActions } from "./detail";
import { STAGES, duration, spark, stageStates } from "./jobs";
import { MAX_ATTEMPTS, ago, count, ext, shortReason, when } from "./view";

const TABS = [
  ["active", "Active"],
  ["failed", "Failed"],
  ["done", "Done"],
] as const;
const EMPTY: Record<JobState, [string, string]> = {
  active: ["Nothing in the queue", "New uploads show here while they are processed."],
  failed: ["No failed jobs", "Every document that was tried got indexed."],
  done: ["Nothing finished today", "Jobs done in the last 24 hours show here."],
};
const OUTCOME: Record<Attempt["outcome"], [tone: string, label: string]> = {
  running: ["run", "Running"],
  succeeded: ["ok", "Succeeded"],
  retrying: ["run", "Will retry"],
  failed: ["bad", "Failed"],
};

// Indexing jobs: counts, then the active, failed or done ones, each with where it is and every attempt so far.
export function Queue() {
  const [tab, setTab] = useState<JobState>("active");
  const jobs = useJobs(tab);
  const [list, summary, activity] = jobs.data ?? [[], undefined, undefined];
  const { open, tab: detailTab } = useSearch({ from: "/sources_/queue" });
  const navigate = useNavigate();
  const busy = !!summary && summary.waiting + summary.running > 0;
  const now = useNow(busy);
  const queryClient = useQueryClient();
  const actions = useSourceActions();
  const refresh = () =>
    Promise.all(
      [["jobs"], ["sources"]].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );

  async function cancel(j: Job) {
    const yes = await confirmAction({
      title: `Cancel ${j.name}?`,
      body: "It won't be indexed and moves to Failed, where you can retry it.",
      confirm: "Remove from queue",
    });
    if (!yes) return;
    try {
      await cancelSource(j.id);
      toast("Job cancelled");
    } catch (e) {
      toast(
        e instanceof HttpError && e.status === 409
          ? "It already started, so it can't be cancelled"
          : "Couldn't cancel the job",
        "bad",
      );
    }
    await refresh();
  }

  async function retryAll(n: number) {
    const yes = await confirmAction({
      title: `Retry ${count(n, "failed job")}?`,
      body: "Each file is read again from the start.",
      confirm: "Retry all",
    });
    if (!yes) return;
    try {
      const { count: queued } = await retryFailed();
      toast(`${count(queued, "job")} back in the queue`);
    } catch {
      toast("Couldn't retry the failed jobs", "bad");
    }
    await refresh();
  }

  const counts: Record<JobState, number | undefined> = {
    active: summary && summary.waiting + summary.running,
    failed: summary?.failed,
    done: summary?.done_24h,
  };
  // Failed and Done carry the last 24 hours as a sparkline; Waiting and Running are only ever "now".
  const cards: [label: string, n: number | undefined, note: string, line?: number[]][] = [
    ["Waiting", summary?.waiting, "In line now"],
    ["Running", summary?.running, "Being indexed now"],
    ["Failed", summary?.failed, "Failures per hour, last 24 h", activity?.failed],
    ["Done (24h)", summary?.done_24h, "Finished per hour, last 24 h", activity?.done],
  ];

  return (
    <section id="sources">
      <div className="wrap">
        <div className="head">
          <h1>Queue</h1>
          <span className="mute sm">
            Every document the indexer is working on, gave up on or finished
          </span>
        </div>
        <dl className="stats">
          {cards.map(([label, n, note, line]) => (
            <div key={label} className={line ? "has-line" : undefined}>
              <dt>{label}</dt>
              <dd>{n ?? "—"}</dd>
              {line ? <Spark values={line} label={note} /> : <span className="note">{note}</span>}
            </div>
          ))}
        </dl>
        <div className="tools">
          <div className="seg" role="tablist">
            {TABS.map(([key, text]) => (
              <button
                key={key}
                role="tab"
                aria-selected={tab === key}
                className={tab === key ? "on" : undefined}
                onClick={() => setTab(key)}
              >
                {text}
                {counts[key] != null && <span className="count">{counts[key]}</span>}
              </button>
            ))}
          </div>
          {!!summary?.failed && (
            <button className="btn soft retry-all" onClick={() => retryAll(summary.failed)}>
              <RotateCw className="size-4" />
              Retry all failed
            </button>
          )}
        </div>
        <div className="scroll">
          {jobs.isSuccess && list.length === 0 && (
            <div className="empty">
              <strong>{EMPTY[tab][0]}</strong>
              <span className="mute sm">{EMPTY[tab][1]}</span>
            </div>
          )}
          {jobs.isError && (
            <div className="empty">
              <strong>Couldn't load the queue</strong>
              <span className="mute sm">Check that the API is running.</span>
            </div>
          )}
          <ul className="files jobs">
            {list.map((j) => (
              <JobRow
                key={j.id}
                j={j}
                now={now}
                onRetry={() => actions.reindex(j)}
                onCancel={() => cancel(j)}
              />
            ))}
          </ul>
        </div>
      </div>
      {open && (
        <SourceDetail
          key={open}
          id={open}
          tab={detailTab}
          onClose={() => navigate({ to: "/sources/queue", search: {} })}
        />
      )}
    </section>
  );
}

function JobRow({
  j,
  now,
  onRetry,
  onCancel,
}: {
  j: Job;
  now: number;
  onRetry: () => void;
  onCancel: () => void;
}) {
  const a = j.attempts[0];
  const waiting = j.status === "indexing" && !j.running;
  const [tone, label] =
    j.status === "indexed"
      ? ["ok", "Done"]
      : j.status === "failed"
        ? ["bad", "Failed"]
        : j.running
          ? ["run", "Running"]
          : a
            ? ["run", "Retrying"]
            : ["mute", "Waiting"];
  const error = j.status === "failed" ? j.error : waiting ? a?.error : null;
  const since = (iso: string) => ago(iso, now);

  let meta = `Uploaded ${since(j.created_at)}`;
  if (a) {
    const of = `Attempt ${a.number} of ${MAX_ATTEMPTS}`;
    const end = a.finished_at ?? a.started_at;
    if (j.running) meta = `${of} · running for ${elapsed(now - Date.parse(a.started_at))}`;
    else if (waiting) meta = `${of} · waiting to retry`;
    else if (j.status === "indexed") meta = `Done in ${duration(total(a))} · ${since(end)}`;
    else meta = `${of} · ${since(end)}`;
  } else if (waiting) meta = `Waiting its turn · uploaded ${since(j.created_at)}`;

  return (
    <li className="job">
      <span className="ext">{ext(j.name)}</span>
      <div>
        <Link to="/sources/queue" search={{ open: j.id }} className="name">
          <b>{j.name}</b>
        </Link>
        {(a || waiting) && <Steps attempt={a} />}
        <span className="mute sm block">{meta}</span>
        {error && (
          <div className="reason">
            <span className="st bad why">{shortReason(error, "Something went wrong")}</span>
          </div>
        )}
      </div>
      <div className="jside">
        <span className={`st ${tone}`}>{label}</span>
        {j.status === "failed" && (
          <button className="btn soft" onClick={onRetry}>
            Retry
          </button>
        )}
        {waiting && (
          <button className="btn soft" onClick={onCancel}>
            <X className="size-4" />
            Cancel
          </button>
        )}
      </div>
      {j.attempts.length > 0 && (
        <details className="hist">
          <summary className="mute sm">History · {count(j.attempts.length, "attempt")}</summary>
          <div className="grid-table">
            <table>
              <thead>
                <tr>
                  <th>Attempt</th>
                  <th>Result</th>
                  <th>Started</th>
                  {STAGES.map((s) => (
                    <th key={s.key}>{s.label}</th>
                  ))}
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {j.attempts.map((x) => (
                  <AttemptRow key={x.number} a={x} />
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </li>
  );
}

function Steps({ attempt }: { attempt?: Attempt }) {
  const states = attempt ? stageStates(attempt) : STAGES.map(() => "todo");
  // one caption says where the job is; the bars only show it
  const at = states.findIndex((s) => s === "current" || s === "failed");
  const caption =
    attempt?.stage === "done"
      ? "All steps done"
      : at < 0
        ? "Not started"
        : `${STAGES[at].label} · step ${at + 1} of ${STAGES.length}`;
  return (
    <div className="steps">
      <span className={`cap ${states[at] ?? ""}`}>{caption}</span>
      <ol aria-hidden>
        {states.map((state, i) => (
          <li key={i} className={state} />
        ))}
      </ol>
    </div>
  );
}

// One attempt per row: what happened, when, how long each stage took, and why it stopped.
function AttemptRow({ a }: { a: Attempt }) {
  const [tone, label] = OUTCOME[a.outcome];
  return (
    <tr>
      <td>{a.number}</td>
      <td>
        <span className={`st ${tone}`}>{label}</span>
      </td>
      <td className="mute">{when(a.started_at)}</td>
      {STAGES.map((s) => (
        <td key={s.key} className={a.timings[s.key] == null ? "mute" : undefined}>
          {a.timings[s.key] == null ? "—" : duration(a.timings[s.key]!)}
        </td>
      ))}
      <td>
        {a.error ? (
          <span className="st bad why">{shortReason(a.error, "Something went wrong")}</span>
        ) : (
          <span className="mute">—</span>
        )}
      </td>
    </tr>
  );
}

// 24 hourly counts as a soft area under a line, edge to edge along the bottom of the card.
function Spark({ values, label }: { values: number[]; label: string }) {
  const line = spark(values, 100, 32);
  return (
    <svg
      className="spark"
      viewBox="0 -2 100 36"
      preserveAspectRatio="none"
      role="img"
      aria-label={label}
    >
      <title>{label}</title>
      <path className="area" d={`${line}V34H0Z`} />
      <path className="stroke" d={line} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

const total = (a: Attempt) => Object.values(a.timings).reduce((sum, ms) => sum + (ms ?? 0), 0);
// whole seconds while it ticks, so the number doesn't jitter
const elapsed = (ms: number) => duration(Math.max(1, Math.round(ms / 1000)) * 1000);

// The clock the elapsed times read: it ticks every second while something is waiting or running.
function useNow(ticking: boolean) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!ticking) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [ticking]);
  return ticking ? now : Date.now();
}
