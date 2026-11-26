import { createFileRoute } from "@tanstack/react-router";
import { ChatPage } from "@/features/chat/components/chat-page";
import { detailSearch } from "@/features/sources/lib/search-params";
import { pageHead } from "@/lib/site";

// ?open=<id> shows a cited document over the chat, the same detail as on Files.
export const Route = createFileRoute("/chat/$roomId")({
  validateSearch: detailSearch,
  // a room is private to this browser, so every chat page points at the app's front door
  head: () => pageHead("Chat", "/"),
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
