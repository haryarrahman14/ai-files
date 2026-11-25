import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { messageKeys, roomKeys } from "../api/queries";
import { postMessage } from "../api/requests";
import { failure } from "../lib/failures";
import { readEvents } from "../lib/stream";
import type { ChatMessage, Citation } from "../types";

// Sends a message and streams the answer into the room's cached messages, token by token.
export function useSendMessage(roomId: string) {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);

  async function send(content: string) {
    const key = messageKeys.room(roomId);
    const pending = `pending-${Date.now()}`;
    const update = (fn: (old: ChatMessage[]) => ChatMessage[]) =>
      queryClient.setQueryData<ChatMessage[]>(key, (old = []) => fn(old));
    const patch = (change: Partial<ChatMessage>) =>
      update((old) => old.map((m) => (m.id === pending ? { ...m, ...change } : m)));

    update((old) => [
      ...old,
      { id: `me-${pending}`, role: "user", content, citations: [] },
      { id: pending, role: "assistant", content: "", citations: [] },
    ]);
    setBusy(true);
    let text = "";
    // A stream that ends without `done` (model failure mid-answer) keeps what arrived and says it was cut off.
    const cut = () => patch(text ? { tag: "Answer cut off, try again" } : failure());
    try {
      const res = await postMessage(roomId, content);
      if (!res.ok || !res.body) return patch(failure(res.status));
      let finished = false;
      for await (const { event, data } of readEvents(res.body)) {
        if (event === "token") patch({ content: (text += data as string) });
        if (event === "done") {
          finished = true;
          const done = data as { id: string; citations: Citation[] };
          // the answer now has its server id (it can be rated); `localKey` keeps the bubble from mounting again
          patch({ id: done.id, localKey: pending, citations: done.citations });
        }
      }
      if (!finished) cut();
    } catch {
      cut();
    } finally {
      setBusy(false);
      // the first message gives the room its title
      queryClient.invalidateQueries({ queryKey: roomKeys.all });
    }
  }

  return { send, busy };
}
