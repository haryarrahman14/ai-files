import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { Rooms } from "../features/chat/rooms";
import { Thread } from "../features/chat/thread";
import { SourceDetail } from "../features/sources/detail";
import { detailSearch } from "./sources";

// ?open=<id> shows a cited document over the chat, the same detail as on Files.
export const Route = createFileRoute("/chat/$roomId")({
  validateSearch: detailSearch,
  component: Chat,
});

function Chat() {
  const { roomId } = Route.useParams();
  const { open, tab } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  return (
    <section id="chat">
      <Rooms roomId={roomId} />
      <Thread key={roomId} roomId={roomId} />
      {open && (
        <SourceDetail key={open} id={open} tab={tab} onClose={() => navigate({ search: {} })} />
      )}
    </section>
  );
}
