import { queryOptions, useQuery } from "@tanstack/react-query";
import { listMessages, listRooms } from "./requests";

export const roomKeys = { all: ["rooms"] as const };
// Not under "rooms": the rooms list is refetched after every answer, the messages must not be.
export const messageKeys = { room: (roomId: string) => ["messages", roomId] as const };

export const roomsQuery = queryOptions({ queryKey: roomKeys.all, queryFn: listRooms });
export const useRooms = () => useQuery(roomsQuery);

// staleTime: the cache also holds the streaming answer and error notes; a refetch would drop them.
export const useMessages = (roomId: string) =>
  useQuery({
    queryKey: messageKeys.room(roomId),
    queryFn: () => listMessages(roomId),
    staleTime: Infinity,
  });
