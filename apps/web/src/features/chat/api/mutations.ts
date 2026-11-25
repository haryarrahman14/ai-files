import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { toast } from "sonner";
import type { ChatMessage, Feedback } from "../types";
import { messageKeys, roomKeys, roomsQuery } from "./queries";
import { createRoom, deleteRoom, rateAnswer, renameRoom, setRoomCollection } from "./requests";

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

export function useSetRoomCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: setRoomCollection,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: roomKeys.all }),
  });
}

// The rating shows at once; if the server refuses it, the previous one comes back.
export function useRateAnswer(roomId: string) {
  const queryClient = useQueryClient();
  const key = messageKeys.room(roomId);
  const setFeedback = (id: string, feedback: Feedback | null | undefined) =>
    queryClient.setQueryData<ChatMessage[]>(key, (old = []) =>
      old.map((m) => (m.id === id ? { ...m, feedback } : m)),
    );
  return useMutation({
    mutationFn: rateAnswer,
    onMutate: ({ id, value }) => {
      const before = queryClient
        .getQueryData<ChatMessage[]>(key)
        ?.find((m) => m.id === id)?.feedback;
      setFeedback(id, value);
      return { before };
    },
    onError: (_, { id }, context) => {
      setFeedback(id, context?.before);
      toast.error("Couldn't save your rating");
    },
  });
}

/** Deletes a room; resolves to the rooms that are left. */
export function useDeleteRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await deleteRoom(id);
      queryClient.removeQueries({ queryKey: messageKeys.room(id) });
      return queryClient.query({ ...roomsQuery, staleTime: 0 });
    },
  });
}
