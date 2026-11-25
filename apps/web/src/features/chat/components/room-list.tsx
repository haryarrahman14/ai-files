import { Link } from "@tanstack/react-router";
import { Plus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useCreateRoom } from "../api/mutations";
import { useRooms } from "../api/queries";
import { RoomMenu } from "./room-menu";

// Rows split by straight hairlines, inset from the rounded corners; the open room is lifted onto a white panel,
// and the hairlines next to a lifted or hovered row go.
const row = cn(
  "group/room relative flex w-full items-center rounded-xl transition-colors hover:bg-accent",
  "data-active:bg-card data-active:shadow-edge",
  "not-first:before:absolute not-first:before:inset-x-3 not-first:before:top-0 not-first:before:border-t not-first:before:content-['']",
  "hover:before:hidden data-active:before:hidden [:hover+&]:before:hidden [[data-active]+&]:before:hidden",
);

export function RoomList({ roomId, className }: { roomId: string; className?: string }) {
  const rooms = useRooms().data ?? [];
  const create = useCreateRoom();
  return (
    <div className={cn("flex flex-col px-2.5 py-4", className)}>
      <h2 className="flex items-center pt-1 pr-1.5 pb-3 pl-2.5 text-[15px] font-medium">
        Rooms
        {rooms.length > 0 && <Badge variant="count">{rooms.length}</Badge>}
        <Button
          variant="edge"
          size="icon"
          className="ml-auto"
          aria-label="New room"
          disabled={create.isPending}
          onClick={() => create.mutate()}
        >
          <Plus className="icon" />
        </Button>
      </h2>
      <ul>
        {rooms.map((r) => (
          <li key={r.id} data-active={r.id === roomId || undefined} className={row}>
            <Link
              to="/chat/$roomId"
              params={{ roomId: r.id }}
              className="flex min-w-0 flex-1 items-center gap-[11px] py-2.5 pr-1 pl-3"
            >
              <div className="min-w-0">
                <b className="block truncate font-[550]">{r.title}</b>
                <span className="block truncate text-[13px] text-muted-foreground">
                  {r.preview}
                </span>
              </div>
            </Link>
            <RoomMenu room={r} openId={roomId} />
          </li>
        ))}
      </ul>
    </div>
  );
}
