import { Page } from "@/components/layout/page";
import { SourceDetailDialog } from "@/features/sources/components/source-detail-dialog";
import type { DetailTab } from "@/features/sources/lib/search-params";
import { RoomList } from "./room-list";
import { Thread } from "./thread";

// Chat: the rooms on the left, the open room's thread, and a cited document over both when one is open.
export function ChatPage({
  roomId,
  open,
  tab,
  onOpenDocument,
}: {
  roomId: string;
  open?: string;
  tab?: DetailTab;
  onOpenDocument: (id?: string) => void;
}) {
  return (
    <Page>
      <RoomList roomId={roomId} className="w-[272px] flex-none border-r max-md:hidden" />
      <Thread key={roomId} roomId={roomId} onCite={onOpenDocument} />
      {open && (
        <SourceDetailDialog key={open} id={open} tab={tab} onClose={() => onOpenDocument()} />
      )}
    </Page>
  );
}
