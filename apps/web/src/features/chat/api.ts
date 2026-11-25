import { API, request } from "../../api";

export type Citation = { source_id: string; name: string; page: number | null };
export type Room = { id: string; title: string; preview: string | null };
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tag?: string; // local only: marks an error note shown in the thread
};

const room = (id: string) => `/rooms/${encodeURIComponent(id)}`;

// The server sends no title until the room's first message.
type RoomOut = Omit<Room, "title"> & { title: string | null };
const titled = (r: RoomOut): Room => ({ ...r, title: r.title ?? "Room baru" });
export const listRooms = () => request<RoomOut[]>("/rooms").then((rooms) => rooms.map(titled));
export const createRoom = () => request<RoomOut>("/rooms", { method: "POST" }).then(titled);
export const renameRoom = (id: string, title: string) =>
  request<RoomOut>(room(id), {
    method: "PATCH",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ title }),
  }).then(titled);
export const deleteRoom = (id: string) => request<void>(room(id), { method: "DELETE" });
export const listMessages = (id: string) => request<ChatMessage[]>(`${room(id)}/messages`);
export const postMessage = (id: string, content: string) =>
  fetch(`${API}${room(id)}/messages`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ content }),
  });
