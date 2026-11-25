import { Link } from "@tanstack/react-router";
import { useSources } from "./api";
import { useSourceActions } from "./detail";
import { MAX_ATTEMPTS, STATUS, ago, ext, indonesian, queueOf } from "./view";

// What is waiting to be indexed or has failed. useSources polls while anything is indexing.
export function Queue() {
  const sources = useSources();
  const actions = useSourceActions();
  const queue = queueOf(sources.data ?? []);

  return (
    <section id="sources">
      <div className="wrap">
        <div className="head">
          <h1>Antrean</h1>
          <span className="mute sm">Dokumen yang sedang diproses atau gagal</span>
        </div>
        {sources.isSuccess && queue.length === 0 && (
          <div className="empty">
            <strong>Antrean kosong</strong>
            <span className="mute sm">Semua dokumen sudah terindeks.</span>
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
                      {waiting
                        ? "Menunggu giliran"
                        : `percobaan ${s.attempts} dari ${MAX_ATTEMPTS}`}
                      {" · "}
                      {ago(s.created_at)}
                    </span>
                    {s.status === "failed" && (
                      <span className="st bad block truncate">
                        {indonesian(s.error ?? "", "File gagal dibaca")}
                      </span>
                    )}
                  </div>
                  <span className={`st ${tone}`}>{waiting ? "Menunggu" : label}</span>
                </Link>
                {s.status === "failed" && (
                  <button className="btn soft" onClick={() => actions.reindex(s)}>
                    Coba lagi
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
