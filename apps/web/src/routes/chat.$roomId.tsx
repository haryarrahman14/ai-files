import { createFileRoute } from "@tanstack/react-router";
import { Rooms } from "../features/chat/rooms";
import { Thread } from "../features/chat/thread";

export const Route = createFileRoute("/chat/$roomId")({ component: Chat });

function Chat() {
  const { roomId } = Route.useParams();
  return (
    <section id="chat">
      <Rooms roomId={roomId} />
      <Thread key={roomId} roomId={roomId} />
    </section>
  );
}
