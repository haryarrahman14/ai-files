import { useRouter } from "@tanstack/react-router";
import { ChevronRight, FileText, LayoutList, MessagesSquare } from "lucide-react";
import { useState } from "react";
import {
  Command,
  CommandDialog,
  CommandEmpty,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { useRooms } from "@/features/chat/api/queries";
import { useSources } from "@/features/sources/api/queries";
import { searchAll } from "../lib/search";

const ICON = { page: LayoutList, room: MessagesSquare, doc: FileText };
const KIND = { page: "Page", room: "Room", doc: "Document" };

// The ⌘K palette: type, move with the arrow keys, Enter to go, Escape to close.
// It is open while mounted. The matching is ours (searchAll), so cmdk's own filter is off.
export function CommandPalette({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const hits = searchAll(query, useRooms().data ?? [], useSources().data ?? []);
  const go = (to: string) => {
    onClose();
    void router.navigate({ href: to });
  };

  return (
    <CommandDialog open onOpenChange={(open) => !open && onClose()}>
      <Command shouldFilter={false} loop>
        <CommandInput
          autoFocus
          placeholder="Search rooms or documents"
          aria-label="Search rooms or documents"
          value={query}
          onValueChange={setQuery}
        />
        <CommandEmpty>Nothing matches</CommandEmpty>
        {hits.length > 0 && (
          <CommandList>
            {hits.map((hit) => {
              const Icon = ICON[hit.kind];
              return (
                <CommandItem key={hit.to} value={hit.to} onSelect={() => go(hit.to)}>
                  <Icon className="icon text-muted-foreground" />
                  <span className="flex-1 truncate">{hit.label}</span>
                  <span className="text-[13px] text-muted-foreground">{KIND[hit.kind]}</span>
                  <ChevronRight className="icon size-[15px] opacity-0 group-data-[selected=true]/command-item:opacity-100" />
                </CommandItem>
              );
            })}
          </CommandList>
        )}
      </Command>
    </CommandDialog>
  );
}
