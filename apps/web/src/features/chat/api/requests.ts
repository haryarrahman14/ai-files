import { API, request } from "@/lib/api-client";
import type { ChatMessage, Feedback, Room } from "../types";

const room = (id: string) => `/rooms/${encodeURIComponent(id)}`;
const json = (body: unknown) => ({
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

// The server sends no title until the room's first message.
type RoomOut = Omit<Room, "title"> & { title: string | null };
const titled = (r: RoomOut): Room => ({ ...r, title: r.title ?? "New room" });

export const listRooms = () => request<RoomOut[]>("/rooms").then((rooms) => rooms.map(titled));
export const createRoom = () => request<RoomOut>("/rooms", { method: "POST" }).then(titled);
export const renameRoom = ({ id, title }: { id: string; title: string }) =>
  request<RoomOut>(room(id), { method: "PATCH", ...json({ title }) }).then(titled);
// null searches every document again.
export const setRoomCollection = ({ id, collection }: { id: string; collection: string | null }) =>
  request<RoomOut>(room(id), { method: "PATCH", ...json({ collection }) }).then(titled);
export const deleteRoom = (id: string) => request<void>(room(id), { method: "DELETE" });

export const listMessages = (id: string) => request<ChatMessage[]>(`${room(id)}/messages`);
export const rateAnswer = ({ id, value }: { id: string; value: Feedback }) =>
  request<void>(`/messages/${encodeURIComponent(id)}/feedback`, {
    method: "POST",
    ...json({ value }),
  });
// The answer streams back as server-sent events; read the body with readEvents.
export const postMessage = (id: string, content: string) =>
  fetch(`${API}${room(id)}/messages`, { method: "POST", ...json({ content }) });
