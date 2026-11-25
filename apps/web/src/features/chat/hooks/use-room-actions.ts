import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { toast } from "sonner";
import { confirmAction } from "@/components/confirm-dialog";
import { useDeleteRoom } from "../api/mutations";
import { roomKeys } from "../api/queries";
import { createRoom } from "../api/requests";
import type { Room } from "../types";

// Delete a room behind a confirmation. When it was the open one, move to the next room, or a new one.
export function useRoomActions(openId: string) {
  const deleteRoom = useDeleteRoom();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  return {
    async remove(room: Room) {
      const yes = await confirmAction({
        title: `Delete ${room.title}?`,
        body: "The room and all its messages are deleted for good.",
        confirm: "Delete",
      });
      if (!yes) return;
      try {
        const rooms = await deleteRoom.mutateAsync(room.id);
        toast.success("Room deleted");
        if (room.id !== openId) return;
        const next = rooms[0] ?? (await createRoom());
        if (!rooms[0]) await queryClient.invalidateQueries({ queryKey: roomKeys.all });
        navigate({ to: "/chat/$roomId", params: { roomId: next.id }, replace: true });
      } catch {
        toast.error("Couldn't delete the room");
      }
    },
  };
}
