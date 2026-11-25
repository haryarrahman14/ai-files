import { Badge } from "@/components/ui/badge";
import { fileUrl } from "../api/requests";
import { STATUS, ext, formatSize } from "../lib/view";
import type { Source } from "../types";

// Cards with a thumbnail tile: the image itself for images, the extension for the rest.
export function FileGrid({ sources, onOpen }: { sources: Source[]; onOpen: (id: string) => void }) {
  return (
    <ul className="my-5 grid grid-cols-[repeat(auto-fill,minmax(168px,1fr))] gap-3.5 max-md:grid-cols-2 max-md:gap-4">
      {sources.map((s) => {
        const [tone, label] = STATUS[s.status];
        return (
          <li key={s.id} className="min-w-0">
            <button
              className="flex w-full flex-col gap-0.5 rounded-card bg-card px-2 pt-2 pb-3 text-left shadow-edge hover:shadow-lift active:transform-[scale(0.98)]"
              onClick={() => onOpen(s.id)}
            >
              <span className="relative mb-2 grid aspect-[4/3] place-items-center overflow-hidden rounded-xl bg-background text-[13px] font-bold tracking-[0.04em] text-muted-foreground shadow-[inset_0_0_0_1px_var(--border)]">
                {ext(s.name)}
                {s.kind === "image" && (
                  <img
                    src={fileUrl(s.id)}
                    alt=""
                    loading="lazy"
                    className="absolute inset-0 size-full object-cover"
                    onError={(e) => e.currentTarget.remove()}
                  />
                )}
              </span>
              <b className="truncate px-1 font-[550]">{s.name}</b>
              <span className="px-1 text-[13px]">
                <span className="text-muted-foreground">{formatSize(s.size)} · </span>
                <Badge variant={tone}>{label}</Badge>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
