import { createFileRoute } from "@tanstack/react-router";
import { QueuePage } from "@/features/jobs/components/queue-page";
import { detailSearch } from "@/features/sources/lib/search-params";
import { pageHead } from "@/lib/site";

// Sources / Queue. ?open=<id> shows that document's detail over the queue, the same as on Files.
export const Route = createFileRoute("/sources_/queue")({
  validateSearch: detailSearch,
  head: () => pageHead("Queue", "/sources/queue"),
  component: QueueRoute,
});

function QueueRoute() {
  const { open, tab } = Route.useSearch();
  const navigate = Route.useNavigate();
  return <QueuePage open={open} tab={tab} onCloseDetail={() => navigate({ search: {} })} />;
}
