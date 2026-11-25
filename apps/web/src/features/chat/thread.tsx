import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { ArrowUp } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { HttpError } from "../../api";
import { useSources } from "../sources/api";
import { count } from "../sources/view";
import { type ChatMessage, type Citation, listMessages, postMessage } from "./api";
import { Message } from "./message";
import { RoomSwitch, useRooms } from "./rooms";
import { readEvents } from "./stream";

const FAILURES: Record<number, string> = {
  404: "This room no longer exists.",
  422: "Couldn't process that message. Try a shorter one.",
  429: "Too many messages. Wait a moment, then try again.",
  503: "The model is unavailable. Try again shortly.",
};
const failure = (status = 0) => ({
  tag: "Failed",
  content: FAILURES[status] ?? "Can't reach the server. Try again.",
  citations: [],
});

export function Thread({ roomId }: { roomId: string }) {
  const queryClient = useQueryClient();
  const key = ["messages", roomId];
  // staleTime: the cache also holds the streaming answer and error notes, a refetch would drop them
  const messages = useQuery({
    queryKey: key,
    queryFn: () => listMessages(roomId),
    staleTime: Infinity,
  });
  const room = useRooms().data?.find((r) => r.id === roomId);
  const sources = useSources().data;
  const navigate = useNavigate();
  const cite = (id: string) =>
    navigate({ to: "/chat/$roomId", params: { roomId }, search: { open: id } });
  const indexed = sources?.filter((s) => s.status === "indexed").length;
  const [busy, setBusy] = useState(false);
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [messages.data]);

  async function send(content: string) {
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
          patch({ citations: (data as { citations: Citation[] }).citations });
        }
      }
      if (!finished) cut();
    } catch {
      cut();
    } finally {
      setBusy(false);
      queryClient.invalidateQueries({ queryKey: ["rooms"] });
    }
  }

  return (
    <div className="thread">
      <div className="head">
        <h1>{room?.title ?? "Chat"}</h1>
        {indexed != null && (
          <span className="mute sm">Answering from {count(indexed, "document")}</span>
        )}
      </div>
      <RoomSwitch roomId={roomId} />
      <div className="msgs" ref={list}>
        {messages.error && (
          <Message
            role="assistant"
            {...failure(messages.error instanceof HttpError ? messages.error.status : 0)}
          />
        )}
        {messages.data?.map((m, i, all) =>
          busy && i === all.length - 1 && !m.content ? (
            <div key={m.id} className="msg bot typing" aria-label="Typing">
              <i />
              <i />
              <i />
            </div>
          ) : (
            <Message key={m.id} {...m} onCite={cite} />
          ),
        )}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const content = String(new FormData(e.currentTarget).get("content")).trim();
          if (!content || busy) return;
          e.currentTarget.reset();
          send(content);
        }}
      >
        <div className="composer">
          <input
            name="content"
            aria-label="Message"
            placeholder="Write a message…"
            autoComplete="off"
          />
          <button className="send" aria-label="Send" disabled={busy}>
            <ArrowUp className="i" />
          </button>
        </div>
      </form>
    </div>
  );
}
