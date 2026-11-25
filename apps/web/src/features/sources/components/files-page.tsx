import { Trash, X } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/empty-state";
import { Page, PageColumn, PageHeader, PageScroll } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { count } from "@/lib/format";
import { useSources } from "../api/queries";
import { useLayoutPreference } from "../hooks/use-layout-preference";
import { useSourceActions } from "../hooks/use-source-actions";
import { useUploads } from "../hooks/use-uploads";
import type { DetailTab } from "../lib/search-params";
import { collectionsOf } from "../lib/collections";
import { statusOf } from "../lib/status";
import { type Sort, type Status, viewSources } from "../lib/view";
import { FileGrid } from "./file-grid";
import { FileList, FileListItem, FileRow } from "./file-list";
import { FilesToolbar } from "./files-toolbar";
import { SourceDetailDialog } from "./source-detail-dialog";
import { UploadDropZone } from "./upload-drop-zone";

const rowButton = "-my-1";

// Sources / Files: upload, find and open the documents the AI answers from.
export function FilesPage({
  open,
  tab,
  onOpen,
}: {
  open?: string;
  tab?: DetailTab;
  onOpen: (id?: string, tab?: DetailTab) => void;
}) {
  const sources = useSources();
  const actions = useSourceActions();
  const uploads = useUploads();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<Status>("all");
  const [sort, setSort] = useState<Sort>("new");
  const [layout, setLayout] = useLayoutPreference();

  const all = sources.data ?? [];
  const indexed = all.filter((s) => s.status === "indexed");
  const chunks = indexed.reduce((sum, s) => sum + s.chunks, 0);
  const shown = viewSources(all, { query, status, sort });
  const filtered = query.trim() !== "" || status !== "all";

  return (
    <Page>
      <PageColumn>
        <PageHeader title="Files">
          {indexed.length} indexed · {count(chunks, "chunk")}
        </PageHeader>
        <UploadDropZone collections={collectionsOf(all)} onFiles={uploads.add} />
        {all.length > 0 && (
          <FilesToolbar
            query={query}
            status={status}
            sort={sort}
            layout={layout}
            onQuery={setQuery}
            onStatus={setStatus}
            onSort={setSort}
            onLayout={setLayout}
          />
        )}

        <PageScroll>
          {uploads.local.length > 0 && (
            <FileList>
              {uploads.local.map((r) => (
                <FileListItem key={r.key}>
                  <FileRow
                    name={r.name}
                    size={r.size}
                    status={r.reason ? ["bad", r.reason] : ["run", "Uploading…"]}
                  />
                  {r.reason && (
                    <Button
                      variant="edge"
                      size="icon"
                      className={rowButton}
                      aria-label={`Dismiss ${r.name}`}
                      onClick={() => uploads.dismiss(r.key)}
                    >
                      <X className="size-4" />
                    </Button>
                  )}
                </FileListItem>
              ))}
            </FileList>
          )}

          {sources.isSuccess && all.length === 0 && uploads.local.length === 0 && (
            <EmptyState
              title="No documents yet"
              description="The AI answers only from documents you upload here."
            />
          )}
          {all.length > 0 && shown.length === 0 && (
            <EmptyState title="Nothing matches" description="Try other words or change the filter.">
              {filtered && (
                <Button
                  variant="soft"
                  className="mt-3.5"
                  onClick={() => {
                    setQuery("");
                    setStatus("all");
                  }}
                >
                  Clear filters
                </Button>
              )}
            </EmptyState>
          )}

          {shown.length > 0 && layout === "list" && (
            <FileList>
              {shown.map((s) => (
                <FileListItem key={s.id}>
                  <button
                    className="flex min-w-0 flex-1 items-center gap-3.5 text-left active:transform-none"
                    onClick={() => onOpen(s.id, s.quarantined ? "chunks" : undefined)}
                  >
                    <FileRow name={s.name} size={s.size} status={statusOf(s)} />
                  </button>
                  <Button
                    variant="edge"
                    size="icon"
                    className={rowButton}
                    aria-label={`Delete ${s.name}`}
                    onClick={() => actions.remove(s)}
                  >
                    <Trash className="size-4 text-destructive" />
                  </Button>
                </FileListItem>
              ))}
            </FileList>
          )}
          {shown.length > 0 && layout === "grid" && (
            <FileGrid sources={shown} onOpen={(id) => onOpen(id)} />
          )}
        </PageScroll>
      </PageColumn>
      {open && <SourceDetailDialog key={open} id={open} tab={tab} onClose={() => onOpen()} />}
    </Page>
  );
}
