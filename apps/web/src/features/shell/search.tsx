import { useRouter } from "@tanstack/react-router";
import { ChevronRight, FileText, LayoutList, MessagesSquare, Search } from "lucide-react";
import { useState } from "react";
import { useRooms } from "../chat/rooms";
import { useSources } from "../sources/api";
import { Dialog } from "./dialog";
import { searchAll } from "./palette";

const ICON = { page: LayoutList, room: MessagesSquare, doc: FileText };
const KIND = { page: "Page", room: "Room", doc: "Document" };

// The ⌘K palette: type, move with the arrow keys, Enter to go, Escape to close.
export function Palette({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const hits = searchAll(query, useRooms().data ?? [], useSources().data ?? []);
  const at = Math.min(active, hits.length - 1);
  const go = (to: string) => {
    onClose();
    void router.navigate({ href: to });
  };

  return (
    <Dialog label="Search" className="palette" onClose={onClose}>
      <label className="field">
        <Search className="i" />
        <input
          autoFocus
          placeholder="Search rooms or documents"
          aria-label="Search rooms or documents"
          role="combobox"
          aria-expanded
          aria-controls="palette-hits"
          aria-activedescendant={hits[at] ? `hit-${at}` : undefined}
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setActive(0);
          }}
          onKeyDown={(e) => {
            const move = { ArrowDown: 1, ArrowUp: -1 }[e.key];
            if (move) {
              e.preventDefault();
              setActive((at + move + hits.length) % Math.max(1, hits.length));
            }
            if (e.key === "Enter" && hits[at]) {
              e.preventDefault(); // or the same Enter presses a button in the dialog that opens next
              go(hits[at].to);
            }
          }}
        />
      </label>
      {hits.length === 0 ? (
        <p className="mute sm none">Nothing matches</p>
      ) : (
        <ul id="palette-hits" role="listbox" className="hits">
          {hits.map((hit, i) => {
            const Icon = ICON[hit.kind];
            return (
              <li
                key={hit.to}
                id={`hit-${i}`}
                role="option"
                aria-selected={i === at}
                className={i === at ? "on" : undefined}
                onMouseMove={() => setActive(i)}
                onClick={() => go(hit.to)}
              >
                <Icon className="i" />
                <span className="truncate">{hit.label}</span>
                <span className="mute sm">{KIND[hit.kind]}</span>
                <ChevronRight className="i chev" />
              </li>
            );
          })}
        </ul>
      )}
    </Dialog>
  );
}
