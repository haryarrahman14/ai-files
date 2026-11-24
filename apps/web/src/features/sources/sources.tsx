import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { HttpError } from "../../api";
import { type Source, deleteSource, listSources, uploadSource } from "./api";
import { checkFile } from "./validate";

// A file that is not (yet) in the server's list: uploading, or refused by the browser check or the server.
type Local = { key: number; name: string; size: number; reason: string | null };

let nextKey = 0;
const number = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const size = (bytes: number) =>
  bytes < 1e6
    ? `${number.format(Math.max(1, Math.round(bytes / 1e3)))} KB`
    : `${number.format(bytes / 1e6)} MB`;
const ext = (name: string) =>
  name.includes(".") ? name.split(".").pop()!.slice(0, 4).toUpperCase() : "?";

// The server explains in English; show the cases we recognise in short Indonesian, never the raw text.
function indonesian(reason: string, fallback: string) {
  const notA = /not an? \.?(\w+) (file|image)/i.exec(reason);
  if (/readable|could not be read|damaged/i.test(reason)) return "File tidak bisa dibaca";
  if (notA) return `isi bukan ${notA[1].toUpperCase()}`;
  if (/supported/i.test(reason)) return "Jenis file tidak didukung";
  if (/empty/i.test(reason)) return "File kosong";
  if (/larger than|too many pixels|too much data/i.test(reason)) return "File terlalu besar";
  if (/macros/i.test(reason)) return "File dengan macro tidak diterima";
  if (/took too long/i.test(reason)) return "Terlalu lama dibaca";
  return fallback;
}

function refusal(error: unknown) {
  if (!(error instanceof HttpError)) return "Gagal mengunggah, coba lagi";
  if (error.status === 409) return "Dokumen ini sudah ada";
  return indonesian(error.message, "Gagal mengunggah, coba lagi");
}

const STATUS: Record<Source["status"], [string, string]> = {
  indexed: ["ok", "Terindeks"],
  indexing: ["run", "Memproses"],
  failed: ["bad", "Gagal"],
};

export function Sources() {
  const queryClient = useQueryClient();
  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: listSources,
    // The server indexes in the background; poll until nothing is indexing.
    refetchInterval: (q) => (q.state.data?.some((s) => s.status === "indexing") ? 2000 : false),
  });
  const remove = useMutation({
    mutationFn: deleteSource,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["sources"] }),
  });
  const [local, setLocal] = useState<Local[]>([]);
  const [over, setOver] = useState(false);
  const picker = useRef<HTMLInputElement>(null);

  const indexed = sources.data?.filter((s) => s.status === "indexed") ?? [];
  const chunks = indexed.reduce((sum, s) => sum + s.chunks, 0);

  function add(files: File[]) {
    for (const file of files) {
      const key = nextKey++;
      const reason = checkFile(file);
      setLocal((rows) => [
        ...rows,
        { key, name: file.name, size: file.size, reason: reason && `Ditolak · ${reason}` },
      ]);
      if (reason) continue;
      // ponytail: every file uploads at once; queue them if people drop dozens at a time
      uploadSource(file).then(
        async () => {
          await queryClient.invalidateQueries({ queryKey: ["sources"] });
          setLocal((rows) => rows.filter((r) => r.key !== key));
        },
        (error) =>
          setLocal((rows) =>
            rows.map((r) => (r.key === key ? { ...r, reason: `Ditolak · ${refusal(error)}` } : r)),
          ),
      );
    }
  }

  return (
    <section id="sources">
      <div className="wrap">
        <div className="head">
          <h1>Sources</h1>
          <span className="mute sm">
            {indexed.length} dokumen terindeks · {chunks} chunk
          </span>
        </div>
        <div
          className={over ? "drop over" : "drop"}
          onDragOver={(e) => {
            e.preventDefault();
            setOver(true);
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setOver(false);
            add([...e.dataTransfer.files]);
          }}
        >
          <Upload className="i" />
          <strong>Taruh dokumen di sini</strong>
          <span className="mute sm">PDF, Word, Excel, atau gambar · maks. 20 MB per file</span>
          <br />
          <button className="btn" onClick={() => picker.current?.click()}>
            Pilih file
          </button>
          <input
            ref={picker}
            type="file"
            multiple
            hidden
            accept=".pdf,.docx,.xlsx,.png,.jpg,.jpeg,.webp"
            onChange={(e) => {
              const files = [...(e.currentTarget.files ?? [])];
              e.currentTarget.value = "";
              add(files);
            }}
          />
        </div>
        <ul className="files">
          {local.map((r) => (
            <Row
              key={`local-${r.key}`}
              name={r.name}
              size={r.size}
              status={r.reason ? ["bad", r.reason] : ["run", "Mengunggah…"]}
              action={
                r.reason
                  ? {
                      label: `Tutup ${r.name}`,
                      icon: <X className="size-4" />,
                      run: () => setLocal((rows) => rows.filter((x) => x.key !== r.key)),
                    }
                  : undefined
              }
            />
          ))}
          {sources.data?.map((s) => {
            const [tone, label] = STATUS[s.status];
            const detail =
              s.status === "indexed"
                ? ` · ${s.chunks} chunk` +
                  (s.quarantined ? ` · ${s.quarantined} bagian dikarantina` : "")
                : s.error
                  ? ` · ${indonesian(s.error, "coba unggah ulang")}`
                  : "";
            const status: [string, string] =
              s.status === "indexed" && s.quarantined
                ? ["run", s.chunks ? label + detail : "Dikarantina · berisi perintah untuk AI"]
                : [tone, label + detail];
            return (
              <Row
                key={s.id}
                name={s.name}
                size={s.size}
                status={status}
                action={{
                  label: `Hapus ${s.name}`,
                  icon: <Trash className="size-4" />,
                  run: () => confirm(`Hapus ${s.name}?`) && remove.mutate(s.id),
                }}
              />
            );
          })}
        </ul>
      </div>
    </section>
  );
}

type RowProps = {
  name: string;
  size: number;
  status: [string, string];
  action?: { label: string; icon: React.ReactNode; run: () => void };
};

function Row({ name, size: bytes, status: [tone, label], action }: RowProps) {
  return (
    <li>
      <span className="ext">{ext(name)}</span>
      <div>
        <b>{name}</b>
        <span className="mute sm">{size(bytes)}</span>
      </div>
      <span className={`st ${tone} max-w-[45%] truncate`} title={label}>
        {label}
      </span>
      {action && (
        <button
          className="-my-1 grid size-8 shrink-0 place-items-center rounded-[10px] text-(--mute) hover:bg-(--card2) hover:text-(--text)"
          aria-label={action.label}
          onClick={action.run}
        >
          {action.icon}
        </button>
      )}
    </li>
  );
}
