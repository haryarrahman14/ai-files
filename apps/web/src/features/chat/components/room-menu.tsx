import { Ellipsis, Pencil, Trash } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useRoomActions } from "../hooks/use-room-actions";
import type { Room } from "../types";
import { RenameRoomDialog } from "./rename-room-dialog";

// Rename and Delete for one room, under its ⋯ button. The button shows on hover, on the open room, and while open.
export function RoomMenu({ room, openId }: { room: Room; openId: string }) {
  const [renaming, setRenaming] = useState(false);
  const actions = useRoomActions(openId);
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button
              variant="ghost"
              size="icon-sm"
              className="mr-1.5 opacity-0 group-hover/room:opacity-100 group-data-active/room:opacity-100 focus-visible:opacity-100 data-popup-open:opacity-100"
              aria-label={`Menu ${room.title}`}
            />
          }
        >
          <Ellipsis className="size-4" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" sideOffset={6}>
          <DropdownMenuItem onClick={() => setRenaming(true)}>
            <Pencil className="size-4" />
            Rename
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={() => actions.remove(room)}>
            <Trash className="size-4" />
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {renaming && <RenameRoomDialog room={room} onClose={() => setRenaming(false)} />}
    </>
  );
}
