import { createFileRoute } from "@tanstack/react-router";
import { ChatPage } from "@/features/chat/components/chat-page";
import { detailSearch } from "@/features/sources/lib/search-params";

// ?open=<id> shows a cited document over the chat, the same detail as on Files.
export const Route = createFileRoute("/chat/$roomId")({
  validateSearch: detailSearch,
  head: () => ({ meta: [{ title: "Chat · AI Files" }] }),
  component: ChatRoute,
});

function ChatRoute() {
  const { roomId } = Route.useParams();
  const { open, tab } = Route.useSearch();
  const navigate = Route.useNavigate();
  return (
    <ChatPage
      roomId={roomId}
      open={open}
      tab={tab}
      onOpenDocument={(id) => navigate({ search: id ? { open: id } : {} })}
    />
  );
}
