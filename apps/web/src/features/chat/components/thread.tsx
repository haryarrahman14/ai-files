import { useEffect, useRef } from "react";
import { PageHeader } from "@/components/layout/page";
import { useSources } from "@/features/sources/api/queries";
import { HttpError } from "@/lib/api-client";
import { count } from "@/lib/format";
import { useRateAnswer } from "../api/mutations";
import { useMessages, useRooms } from "../api/queries";
import { useSendMessage } from "../hooks/use-send-message";
import { failure } from "../lib/failures";
import { CollectionSelect } from "./collection-select";
import { Composer } from "./composer";
import { Message } from "./message";
import { RoomsSheet } from "./rooms-sheet";
import { TypingIndicator } from "./typing-indicator";

// One room's conversation: the messages, newest at the bottom, and the composer under them.
export function Thread({ roomId, onCite }: { roomId: string; onCite: (sourceId: string) => void }) {
  const messages = useMessages(roomId);
  const room = useRooms().data?.find((r) => r.id === roomId);
  const indexed = useSources().data?.filter(
    (s) => s.status === "indexed" && (!room?.collection || s.collection === room.collection),
  ).length;
  const { send, busy } = useSendMessage(roomId);
  const rate = useRateAnswer(roomId);
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [messages.data]);

  return (
    <div className="flex min-w-0 flex-1 flex-col items-center *:w-full *:max-w-[728px] *:px-6 max-md:*:px-4">
      <div className="flex items-end justify-between gap-3">
        <PageHeader title={room?.title ?? "Chat"}>
          {indexed != null && `Answering from ${count(indexed, "document")}`}
        </PageHeader>
        {room && (
          <div className="pb-3.5">
            <CollectionSelect room={room} />
          </div>
        )}
      </div>
      <RoomsSheet roomId={roomId} />
      <div ref={list} className="flex flex-1 flex-col gap-4 overflow-auto pt-2 pb-6">
        {messages.error && (
          <Message
            role="assistant"
            {...failure(messages.error instanceof HttpError ? messages.error.status : 0)}
          />
        )}
        {messages.data?.map(({ localKey, ...m }, i, all) =>
          busy && i === all.length - 1 && !m.content ? (
            <TypingIndicator key={localKey ?? m.id} />
          ) : (
            <Message
              key={localKey ?? m.id}
              {...m}
              onCite={onCite}
              // only a finished answer from the server can be rated: not a question, an error note, or a stream
              onRate={
                m.role === "assistant" && !m.tag && !m.id.startsWith("pending-")
                  ? (value) => rate.mutate({ id: m.id, value })
                  : undefined
              }
            />
          ),
        )}
      </div>
      <Composer busy={busy} onSend={send} />
    </div>
  );
}
