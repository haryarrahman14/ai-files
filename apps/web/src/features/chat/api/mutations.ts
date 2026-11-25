import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { messageKeys, roomKeys, roomsQuery } from "./queries";
import { createRoom, deleteRoom, renameRoom } from "./requests";

// A new room opens as soon as it exists.
export function useCreateRoom() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: createRoom,
    onSuccess: async (room) => {
      await queryClient.invalidateQueries({ queryKey: roomKeys.all });
      navigate({ to: "/chat/$roomId", params: { roomId: room.id } });
    },
  });
}

export function useRenameRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: renameRoom,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: roomKeys.all }),
  });
}

/** Deletes a room; resolves to the rooms that are left. */
export function useDeleteRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await deleteRoom(id);
      queryClient.removeQueries({ queryKey: messageKeys.room(id) });
      return queryClient.fetchQuery({ ...roomsQuery, staleTime: 0 });
    },
  });
}
