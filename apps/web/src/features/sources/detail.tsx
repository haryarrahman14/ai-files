import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, RotateCw, Trash, X } from "lucide-react";
import { useState } from "react";
import { confirmAction, Dialog } from "../shell/dialog";
import { toast } from "../shell/toast";
import {
  type Source,
  deleteSource,
  fileUrl,
  getSource,
  previewUrl,
  listChunks,
  reindexSource,
  useSources,
} from "./api";
import { KIND, MAX_ATTEMPTS, STATUS, ext, formatSize, shortReason, when } from "./view";

// Delete and reindex, each behind a confirmation, each ending in a toast. Resolve to true when done.
export function useSourceActions() {
  const queryClient = useQueryClient();
  const refresh = (id: string) =>
    Promise.all(
      [["sources"], ["source", id], ["chunks", id]].map((queryKey) =>
        queryClient.invalidateQueries({ queryKey }),
      ),
    );
  return {
    async remove(s: Source) {
      const yes = await confirmAction({
        title: `Delete ${s.name}?`,
        body: "The file and all its chunks are removed. The AI stops answering from it.",
        confirm: "Delete",
      });
      if (!yes) return false;
      try {
        await deleteSource(s.id);
        toast("Document deleted");
        await queryClient.invalidateQueries({ queryKey: ["sources"] });
        return true;
      } catch {
        toast("Couldn't delete the document", "bad");
        return false;
      }
    },
    async reindex(s: Source) {
      const yes = await confirmAction({
        title: `Reindex ${s.name}?`,
        body: "Old chunks are replaced; the file is read again from the start.",
        confirm: "Reindex",
      });
      if (!yes) return false;
      try {
        await reindexSource(s.id);
        toast("Reindex started");
        await refresh(s.id);
        return true;
      } catch {
        toast("Couldn't start the reindex", "bad");
        return false;
      }
    },
  };
}

export function SourceDetail({ id, onClose }: { id: string; onClose: () => void }) {
  const listed = useSources();
  const one = useQuery({
    queryKey: ["source", id],
    queryFn: () => getSource(id),
    refetchInterval: (q) => (q.state.data?.status === "indexing" ? 2000 : false),
  });
  const s = one.data ?? listed.data?.find((x) => x.id === id);
  const [tab, setTab] = useState<"preview" | "chunks">("preview");
  const actions = useSourceActions();

  if (!s) {
    const missing = !one.isPending && !listed.isPending;
    return (
      <Dialog label="Document" onClose={onClose}>
        <div className="ask">
          <h2>{missing ? "Document not found" : "Loading…"}</h2>
          {missing && <p className="mute">It may have been deleted.</p>}
          <div className="acts">
            <button className="btn soft" onClick={onClose}>
              Close
            </button>
          </div>
        </div>
      </Dialog>
    );
  }

  const [tone, label] = STATUS[s.status];
  const facts: [string, string][] = [
    ["Type", KIND[s.kind]],
    ["Size", formatSize(s.size)],
    ["Uploaded", s.created_at ? when(s.created_at) : "—"],
    ["Status", label],
    ["Attempts", s.attempts != null ? `${s.attempts} of ${MAX_ATTEMPTS}` : "—"],
    ["Chunks", String(s.chunks)],
    ["Quarantined", String(s.quarantined)],
  ];

  return (
    <Dialog label={s.name} className="big" onClose={onClose}>
      <header className="dhead">
        <span className="ext">{ext(s.name)}</span>
        <div>
          <h2>{s.name}</h2>
          <span className={`st ${tone}`}>{label}</span>
        </div>
        <button className="icon" aria-label="Close" onClick={onClose}>
          <X className="i" />
        </button>
      </header>
      <div className="dbody">
        <div className="dmain">
          <div className="seg" role="tablist">
            {(
              [
                ["preview", "Preview"],
                ["chunks", "What the AI reads"],
              ] as const
            ).map(([key, text]) => (
              <button
                key={key}
                role="tab"
                aria-selected={tab === key}
                className={tab === key ? "on" : undefined}
                onClick={() => setTab(key)}
              >
                {text}
              </button>
            ))}
          </div>
          <div className="panel" role="tabpanel">
            {tab === "preview" ? <Preview s={s} /> : <Chunks id={s.id} status={s.status} />}
          </div>
        </div>
        <aside className="dside">
          <dl className="facts">
            {facts.map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          {s.status === "failed" && (
            <p className="err">{shortReason(s.error ?? "", "Couldn't read the file")}</p>
          )}
          <div className="acts stack">
            <a className="btn soft" href={fileUrl(s.id, true)} download>
              <Download className="size-4" />
              Download
            </a>
            <button className="btn soft" onClick={() => actions.reindex(s)}>
              <RotateCw className="size-4" />
              Reindex
            </button>
            <button
              className="btn soft bad"
              onClick={async () => (await actions.remove(s)) && onClose()}
            >
              <Trash className="size-4" />
              Delete
            </button>
          </div>
        </aside>
      </div>
    </Dialog>
  );
}

function Preview({ s }: { s: Source }) {
  if (s.kind === "image") return <img className="shot" src={fileUrl(s.id)} alt={s.name} />;
  // Word and Excel come back as an escaped HTML page; like the PDF, its sandbox CSP keeps it inert.
  const src = s.kind === "pdf" ? fileUrl(s.id) : previewUrl(s.id);
  return <iframe className="pdf" src={src} title={s.name} />;
}

// The text the AI answers from, exactly as stored. Plain text only: it came out of an untrusted file.
// Keyed by status too, so the list reloads when indexing finishes.
function Chunks({ id, status }: { id: string; status: Source["status"] }) {
  const chunks = useQuery({ queryKey: ["chunks", id, status], queryFn: () => listChunks(id) });
  if (chunks.isPending) return <p className="mute sm">Loading…</p>;
  if (chunks.error) return <p className="mute sm">Couldn't load the content.</p>;
  if (!chunks.data.length)
    return (
      <div className="empty">
        <strong>No chunks yet</strong>
        <span className="mute sm">They appear once the document is indexed.</span>
      </div>
    );
  return (
    <ol className="chunks">
      {chunks.data.map((c) => (
        <li key={c.id}>
          {c.page != null && <span className="mute sm">p. {c.page}</span>}
          <p>{c.text}</p>
        </li>
      ))}
    </ol>
  );
}
