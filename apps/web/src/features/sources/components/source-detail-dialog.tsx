import { Download, RotateCw, Trash, X } from "lucide-react";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useSource, useSources } from "../api/queries";
import { fileUrl } from "../api/requests";
import { useSourceActions } from "../hooks/use-source-actions";
import type { DetailTab } from "../lib/search-params";
import { STATUS, shortReason } from "../lib/view";
import { FileExt } from "./file-ext";
import { SourceChunks } from "./source-chunks";
import { SourceFacts } from "./source-facts";
import { SourcePreview } from "./source-preview";

const actionClass =
  "justify-start gap-2.5 rounded-xl max-md:flex-1 max-md:justify-center max-md:gap-1.5 max-md:px-2.5 max-md:py-2 max-md:text-sm";

// One document over the page: the preview or the text the AI reads on the left, facts and actions on the right.
// On a phone it comes up from the bottom edge, facts first.
export function SourceDetailDialog({
  id,
  tab: initial = "preview",
  onClose,
}: {
  id: string;
  tab?: DetailTab;
  onClose: () => void;
}) {
  const listed = useSources();
  const one = useSource(id);
  const s = one.data ?? listed.data?.find((x) => x.id === id);
  const [tab, setTab] = useState<DetailTab>(initial);
  const actions = useSourceActions();
  const onOpenChange = (open: boolean) => !open && onClose();

  if (!s) {
    const missing = !one.isPending && !listed.isPending;
    return (
      <Dialog open onOpenChange={onOpenChange}>
        <DialogContent className="gap-2 p-6">
          <DialogTitle>{missing ? "Document not found" : "Loading…"}</DialogTitle>
          {missing && <DialogDescription>It may have been deleted.</DialogDescription>}
          <div className="mt-4 flex justify-end">
            <Button variant="soft" onClick={onClose}>
              Close
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    );
  }

  const [tone, label] = STATUS[s.status];
  const reason = s.status === "failed" && shortReason(s.error ?? "", "Couldn't read the file");
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="h-[min(720px,calc(100dvh-48px))] max-h-none w-[min(960px,calc(100vw-48px))] max-md:top-auto max-md:bottom-0 max-md:left-0 max-md:h-[calc(100dvh-24px)] max-md:w-full max-md:translate-x-0 max-md:translate-y-0 max-md:rounded-b-none max-md:rounded-t-main">
        <header className="flex items-center gap-3.5 border-b pt-[18px] pr-[18px] pb-3.5 pl-[22px] max-md:pt-4 max-md:pr-3 max-md:pb-3 max-md:pl-4">
          <FileExt name={s.name} />
          <div className="min-w-0 flex-1">
            <DialogTitle className="truncate">{s.name}</DialogTitle>
            <Badge variant={tone}>{label}</Badge>
          </div>
          <Button variant="ghost" size="icon" aria-label="Close" onClick={onClose}>
            <X className="icon" />
          </Button>
        </header>
        <div className="flex min-h-0 flex-1 max-md:flex-col max-md:overflow-auto">
          <Tabs
            value={tab}
            onValueChange={setTab}
            className="min-w-0 flex-1 gap-3.5 px-[22px] pt-4 pb-[22px] max-md:order-1 max-md:flex-none max-md:px-4 max-md:pt-0 max-md:pb-4"
          >
            <TabsList>
              <TabsTrigger value="preview">Preview</TabsTrigger>
              <TabsTrigger value="chunks">What the AI reads</TabsTrigger>
            </TabsList>
            {(["preview", "chunks"] as const).map((value) => (
              <TabsContent
                key={value}
                value={value}
                className="min-h-0 flex-1 overflow-auto rounded-panel border bg-card max-md:h-[60dvh] max-md:flex-none"
              >
                {value === "preview" ? (
                  <SourcePreview source={s} />
                ) : (
                  <SourceChunks id={s.id} status={s.status} />
                )}
              </TabsContent>
            ))}
          </Tabs>
          <aside className="w-[280px] flex-none overflow-auto border-l px-[22px] pt-4 pb-[22px] max-md:w-auto max-md:overflow-visible max-md:border-l-0 max-md:px-4 max-md:pt-3 max-md:pb-4">
            <SourceFacts source={s} />
            {reason && (
              <p className="mt-3.5">
                <Badge variant="bad" dot={false} title={reason}>
                  {reason}
                </Badge>
              </p>
            )}
            <div className="mt-4 flex flex-col gap-2 max-md:flex-row max-md:flex-wrap">
              <Button
                variant="soft"
                className={actionClass}
                nativeButton={false}
                render={<a href={fileUrl(s.id, true)} download />}
              >
                <Download className="size-4" />
                Download
              </Button>
              <Button variant="soft" className={actionClass} onClick={() => actions.reindex(s)}>
                <RotateCw className="size-4" />
                Reindex
              </Button>
              <Button
                variant="soft"
                className={`${actionClass} text-destructive`}
                onClick={async () => (await actions.remove(s)) && onClose()}
              >
                <Trash className="size-4" />
                Delete
              </Button>
            </div>
          </aside>
        </div>
      </DialogContent>
    </Dialog>
  );
}
