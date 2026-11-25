import { ChevronDown, MessagesSquare, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { useCreateRoom } from "../api/mutations";
import { useRooms } from "../api/queries";
import { RoomList } from "./room-list";

// On a phone: one bar that opens every room as a sheet from the bottom, and a button for a new room.
export function RoomsSheet({ roomId }: { roomId: string }) {
  const rooms = useRooms().data ?? [];
  const create = useCreateRoom();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [roomId]); // a new room was opened from the sheet
  return (
    <div className="hidden items-center gap-2 pt-0.5 pb-3 max-md:flex">
      <Button
        variant="soft"
        size="sm"
        className="gap-2 px-3.5 py-[7px]"
        onClick={() => setOpen(true)}
      >
        <MessagesSquare className="size-4" />
        All rooms
        {rooms.length > 0 && (
          <Badge variant="count" className="ml-0">
            {rooms.length}
          </Badge>
        )}
        <ChevronDown className="size-4" />
      </Button>
      <Button
        variant="edge"
        size="icon"
        aria-label="New room"
        disabled={create.isPending}
        onClick={() => create.mutate()}
      >
        <Plus className="icon" />
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="bottom" aria-label="Rooms">
          <SheetTitle className="sr-only">Rooms</SheetTitle>
          {/* picking a room, even the open one, closes the sheet */}
          <div onClickCapture={(e) => (e.target as Element).closest("a") && setOpen(false)}>
            <RoomList roomId={roomId} className="max-h-[70dvh] overflow-y-auto" />
          </div>
        </SheetContent>
      </Sheet>
    </div>
  );
}
