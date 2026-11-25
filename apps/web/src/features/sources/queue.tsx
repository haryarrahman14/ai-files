import { Link } from "@tanstack/react-router";
import { useSources } from "./api";
import { useSourceActions } from "./detail";
import { MAX_ATTEMPTS, STATUS, ago, ext, queueOf, shortReason } from "./view";

// What is waiting to be indexed or has failed. useSources polls while anything is indexing.
export function Queue() {
  const sources = useSources();
  const actions = useSourceActions();
  const queue = queueOf(sources.data ?? []);

  return (
    <section id="sources">
      <div className="wrap">
        <div className="head">
          <h1>Queue</h1>
          <span className="mute sm">Documents being processed or that failed</span>
        </div>
        {sources.isSuccess && queue.length === 0 && (
          <div className="empty">
            <strong>Queue is empty</strong>
            <span className="mute sm">Every document is indexed.</span>
          </div>
        )}
        <ul className="files scroll">
          {queue.map((s) => {
            const [tone, label] = STATUS[s.status];
            const waiting = s.status === "indexing" && !s.attempts;
            return (
              <li key={s.id}>
                <Link to="/sources" search={{ open: s.id }} className="open">
                  <span className="ext">{ext(s.name)}</span>
                  <div>
                    <b>{s.name}</b>
                    <span className="mute sm">
                      {waiting ? "Waiting its turn" : `attempt ${s.attempts} of ${MAX_ATTEMPTS}`}
                      {" · "}
                      {ago(s.created_at)}
                    </span>
                    {s.status === "failed" && (
                      <span className="st bad block truncate">
                        {shortReason(s.error ?? "", "Couldn't read the file")}
                      </span>
                    )}
                  </div>
                  <span className={`st ${tone}`}>{waiting ? "Waiting" : label}</span>
                </Link>
                {s.status === "failed" && (
                  <button className="btn soft" onClick={() => actions.reindex(s)}>
                    Retry
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
