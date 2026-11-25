import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { LayoutGrid, List, Search, Trash, Upload, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { HttpError } from "../../api";
import { toast } from "../shell/toast";
import { type Source, fileUrl, uploadSource, useSources } from "./api";
import { SourceDetail, useSourceActions } from "./detail";
import { checkFile } from "./validate";
import {
  type Sort,
  type Status,
  STATUS,
  count,
  ext,
  formatSize,
  shortReason,
  viewSources,
} from "./view";

// A file that is not (yet) in the server's list: uploading, or refused by the browser check or the server.
type Local = { key: number; name: string; size: number; reason: string | null };
type Layout = "list" | "grid";

let nextKey = 0;
const FILTERS: [Status, string][] = [
  ["all", "All"],
  ["indexed", "Indexed"],
  ["indexing", "Processing"],
  ["failed", "Failed"],
];
const SORTS: [Sort, string][] = [
  ["new", "Newest"],
  ["name", "Name"],
  ["size", "Size"],
  ["kind", "Type"],
];

function refusal(error: unknown) {
  if (!(error instanceof HttpError)) return "Upload failed, try again";
  if (error.status === 409) return "Already uploaded";
  return shortReason(error.message, "Upload failed, try again");
}

// The list row's status: chunk and quarantine counts for indexed files, the reason for failed ones.
function statusOf(s: Source): [string, string] {
  const [tone, label] = STATUS[s.status];
  if (s.status === "indexed" && s.quarantined)
    return [
      "run",
      s.chunks
        ? `${label} · ${count(s.chunks, "chunk")} · ${s.quarantined} quarantined`
        : "Quarantined · holds instructions for an AI",
    ];
  if (s.status === "indexed") return [tone, `${label} · ${count(s.chunks, "chunk")}`];
  if (s.error) return [tone, `${label} · ${shortReason(s.error, "try uploading again")}`];
  return [tone, label];
}

// The list/grid choice is a per-browser convenience; storage can be missing or blocked.
const LAYOUT_KEY = "sources-layout";
function readLayout(): Layout {
  try {
    return localStorage.getItem(LAYOUT_KEY) === "grid" ? "grid" : "list";
  } catch {
    return "list";
  }
}
function saveLayout(layout: Layout) {
  try {
    localStorage.setItem(LAYOUT_KEY, layout);
  } catch {}
}

export function Sources() {
  const queryClient = useQueryClient();
  const sources = useSources();
  const actions = useSourceActions();
  const { open, tab } = useSearch({ from: "/sources" });
  const navigate = useNavigate({ from: "/sources" });
  const show = (id?: string, tab?: "chunks") =>
    navigate({ search: id ? { open: id, ...(tab && { tab }) } : {} });

  const [local, setLocal] = useState<Local[]>([]);
  const [over, setOver] = useState(false);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<Status>("all");
  const [sort, setSort] = useState<Sort>("new");
  const [layout, setLayout] = useState<Layout>("list");
  useEffect(() => setLayout(readLayout()), []); // after hydration: the server cannot read it
  const picker = useRef<HTMLInputElement>(null);

  const all = sources.data ?? [];
  const indexed = all.filter((s) => s.status === "indexed");
  const chunks = indexed.reduce((sum, s) => sum + s.chunks, 0);
  const shown = viewSources(all, { query, status, sort });
  const filtered = query.trim() !== "" || status !== "all";

  function add(files: File[]) {
    for (const file of files) {
      const key = nextKey++;
      const reason = checkFile(file);
      setLocal((rows) => [
        ...rows,
        { key, name: file.name, size: file.size, reason: reason && `Refused · ${reason}` },
      ]);
      if (reason) continue;
      // ponytail: every file uploads at once; queue them if people drop dozens at a time
      uploadSource(file).then(
        async () => {
          await queryClient.invalidateQueries({ queryKey: ["sources"] });
          setLocal((rows) => rows.filter((r) => r.key !== key));
          toast(`Uploaded · ${file.name}`);
        },
        (error) => {
          setLocal((rows) =>
            rows.map((r) => (r.key === key ? { ...r, reason: `Refused · ${refusal(error)}` } : r)),
          );
          toast("Upload failed", "bad");
        },
      );
    }
  }

  return (
    <section id="sources">
      <div className="wrap">
        <div className="head">
          <h1>Files</h1>
          <span className="mute sm">
            {indexed.length} indexed · {count(chunks, "chunk")}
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
          <strong>Drop documents here</strong>
          <span className="mute sm">PDF, Word, Excel or images · up to 20 MB each</span>
          <br />
          <button className="btn" onClick={() => picker.current?.click()}>
            Choose files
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

        {all.length > 0 && (
          <div className="tools">
            <label className="field">
              <Search className="i" />
              <input
                type="search"
                placeholder="Search documents"
                aria-label="Search documents"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <div className="seg" role="group" aria-label="Status">
              {FILTERS.map(([key, text]) => (
                <button
                  key={key}
                  aria-pressed={status === key}
                  className={status === key ? "on" : undefined}
                  onClick={() => setStatus(key)}
                >
                  {text}
                </button>
              ))}
            </div>
            <select
              className="pick"
              aria-label="Sort"
              value={sort}
              onChange={(e) => setSort(e.target.value as Sort)}
            >
              {SORTS.map(([key, text]) => (
                <option key={key} value={key}>
                  {text}
                </option>
              ))}
            </select>
            <div className="seg" role="group" aria-label="Layout">
              {(
                [
                  ["list", "List", List],
                  ["grid", "Grid", LayoutGrid],
                ] as const
              ).map(([key, text, Icon]) => (
                <button
                  key={key}
                  aria-label={text}
                  aria-pressed={layout === key}
                  className={layout === key ? "on" : undefined}
                  onClick={() => {
                    setLayout(key);
                    saveLayout(key);
                  }}
                >
                  <Icon className="size-4" />
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="scroll">
          {local.length > 0 && (
            <ul className="files">
              {local.map((r) => (
                <li key={`local-${r.key}`}>
                  <Row
                    name={r.name}
                    size={r.size}
                    status={r.reason ? ["bad", r.reason] : ["run", "Uploading…"]}
                  />
                  {r.reason && (
                    <RowButton
                      label={`Dismiss ${r.name}`}
                      onClick={() => setLocal((rows) => rows.filter((x) => x.key !== r.key))}
                    >
                      <X className="size-4" />
                    </RowButton>
                  )}
                </li>
              ))}
            </ul>
          )}

          {sources.isSuccess && all.length === 0 && local.length === 0 && (
            <div className="empty">
              <strong>No documents yet</strong>
              <span className="mute sm">The AI answers only from documents you upload here.</span>
            </div>
          )}
          {all.length > 0 && shown.length === 0 && (
            <div className="empty">
              <strong>Nothing matches</strong>
              <span className="mute sm">Try other words or change the filter.</span>
              {filtered && (
                <button
                  className="btn soft"
                  onClick={() => {
                    setQuery("");
                    setStatus("all");
                  }}
                >
                  Clear filters
                </button>
              )}
            </div>
          )}

          {shown.length > 0 && layout === "list" && (
            <ul className="files">
              {shown.map((s) => (
                <li key={s.id}>
                  <button
                    className="open"
                    onClick={() => show(s.id, s.quarantined ? "chunks" : undefined)}
                  >
                    <Row name={s.name} size={s.size} status={statusOf(s)} />
                  </button>
                  <RowButton label={`Delete ${s.name}`} onClick={() => actions.remove(s)}>
                    <Trash className="size-4 text-(--bad)" />
                  </RowButton>
                </li>
              ))}
            </ul>
          )}
          {shown.length > 0 && layout === "grid" && (
            <ul className="cards">
              {shown.map((s) => {
                const [tone, label] = STATUS[s.status];
                return (
                  <li key={s.id}>
                    <button onClick={() => show(s.id)}>
                      <span className="tile">
                        {ext(s.name)}
                        {s.kind === "image" && (
                          <img
                            src={fileUrl(s.id)}
                            alt=""
                            loading="lazy"
                            onError={(e) => e.currentTarget.remove()}
                          />
                        )}
                      </span>
                      <b>{s.name}</b>
                      <span className="sm">
                        <span className="mute">{formatSize(s.size)} · </span>
                        <span className={`st ${tone}`}>{label}</span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
      {open && <SourceDetail key={open} id={open} tab={tab} onClose={() => show()} />}
    </section>
  );
}

function Row({
  name,
  size,
  status: [tone, label],
}: {
  name: string;
  size: number;
  status: [string, string];
}) {
  return (
    <>
      <span className="ext">{ext(name)}</span>
      <div>
        <b>{name}</b>
        <span className="mute sm">{formatSize(size)}</span>
        {/* on a phone the status goes under the name, so the name keeps the width */}
        <span className={`st ${tone} narrow`} title={label}>
          {label}
        </span>
      </div>
      <span className={`st ${tone} wide max-w-[45%]`} title={label}>
        {label}
      </span>
    </>
  );
}

function RowButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button className="icon edge -my-1" aria-label={label} onClick={onClick}>
      {children}
    </button>
  );
}
