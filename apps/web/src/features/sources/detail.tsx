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
  listChunks,
  reindexSource,
  useSources,
} from "./api";
import { KIND, MAX_ATTEMPTS, STATUS, ext, formatSize, indonesian, when } from "./view";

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
        title: `Hapus ${s.name}?`,
        body: "File dan semua chunk-nya dihapus. AI tidak lagi menjawab dari dokumen ini.",
        confirm: "Hapus",
      });
      if (!yes) return false;
      try {
        await deleteSource(s.id);
        toast("Dokumen dihapus");
        await queryClient.invalidateQueries({ queryKey: ["sources"] });
        return true;
      } catch {
        toast("Gagal menghapus dokumen", "bad");
        return false;
      }
    },
    async reindex(s: Source) {
      const yes = await confirmAction({
        title: `Index ulang ${s.name}?`,
        body: "Chunk lama diganti; file dibaca ulang dari awal oleh model.",
        confirm: "Index ulang",
      });
      if (!yes) return false;
      try {
        await reindexSource(s.id);
        toast("Index ulang dimulai");
        await refresh(s.id);
        return true;
      } catch {
        toast("Index ulang gagal dimulai", "bad");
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
      <Dialog label="Dokumen" onClose={onClose}>
        <div className="ask">
          <h2>{missing ? "Dokumen tidak ditemukan" : "Memuat…"}</h2>
          {missing && <p className="mute">Mungkin sudah dihapus.</p>}
          <div className="acts">
            <button className="btn soft" onClick={onClose}>
              Tutup
            </button>
          </div>
        </div>
      </Dialog>
    );
  }

  const [tone, label] = STATUS[s.status];
  const facts: [string, string][] = [
    ["Jenis", KIND[s.kind]],
    ["Ukuran", formatSize(s.size)],
    ["Diunggah", s.created_at ? when(s.created_at) : "—"],
    ["Status", label],
    ["Percobaan", s.attempts != null ? `${s.attempts} dari ${MAX_ATTEMPTS}` : "—"],
    ["Chunk", String(s.chunks)],
    ["Dikarantina", String(s.quarantined)],
  ];

  return (
    <Dialog label={s.name} className="big" onClose={onClose}>
      <header className="dhead">
        <span className="ext">{ext(s.name)}</span>
        <div>
          <h2>{s.name}</h2>
          <span className={`st ${tone}`}>{label}</span>
        </div>
        <button className="icon" aria-label="Tutup" onClick={onClose}>
          <X className="i" />
        </button>
      </header>
      <div className="dbody">
        <div className="dmain">
          <div className="seg" role="tablist">
            {(
              [
                ["preview", "Pratinjau"],
                ["chunks", "Isi yang dibaca AI"],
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
            <p className="err">{indonesian(s.error ?? "", "File gagal dibaca")}</p>
          )}
          <div className="acts stack">
            <a className="btn soft" href={fileUrl(s.id, true)} download>
              <Download className="size-4" />
              Unduh
            </a>
            <button className="btn soft" onClick={() => actions.reindex(s)}>
              <RotateCw className="size-4" />
              Index ulang
            </button>
            <button
              className="btn soft bad"
              onClick={async () => (await actions.remove(s)) && onClose()}
            >
              <Trash className="size-4" />
              Hapus
            </button>
          </div>
        </aside>
      </div>
    </Dialog>
  );
}

function Preview({ s }: { s: Source }) {
  if (s.kind === "image") return <img className="shot" src={fileUrl(s.id)} alt={s.name} />;
  if (s.kind === "pdf") return <iframe className="pdf" src={fileUrl(s.id)} title={s.name} />;
  return (
    <div className="empty">
      <strong>{KIND[s.kind]} tidak bisa ditampilkan di sini</strong>
      <span className="mute sm">Unduh untuk membuka file aslinya.</span>
      <a className="btn" href={fileUrl(s.id, true)} download>
        Unduh
      </a>
    </div>
  );
}

// The text the AI answers from, exactly as stored. Plain text only: it came out of an untrusted file.
// Keyed by status too, so the list reloads when indexing finishes.
function Chunks({ id, status }: { id: string; status: Source["status"] }) {
  const chunks = useQuery({ queryKey: ["chunks", id, status], queryFn: () => listChunks(id) });
  if (chunks.isPending) return <p className="mute sm">Memuat…</p>;
  if (chunks.error) return <p className="mute sm">Isi belum bisa dimuat.</p>;
  if (!chunks.data.length)
    return (
      <div className="empty">
        <strong>Belum ada chunk</strong>
        <span className="mute sm">Isi muncul setelah dokumen terindeks.</span>
      </div>
    );
  return (
    <ol className="chunks">
      {chunks.data.map((c) => (
        <li key={c.id}>
          {c.page != null && <span className="mute sm">hal. {c.page}</span>}
          <p>{c.text}</p>
        </li>
      ))}
    </ol>
  );
}
