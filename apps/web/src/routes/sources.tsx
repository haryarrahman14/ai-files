import { createFileRoute } from "@tanstack/react-router";
import { FilesPage } from "@/features/sources/components/files-page";
import { detailSearch } from "@/features/sources/lib/search-params";
import { pageHead } from "@/lib/site";

// Sources / Files. ?open=<id> shows that document's detail; &tab=chunks opens it on "What the AI reads".
export const Route = createFileRoute("/sources")({
  validateSearch: detailSearch,
  head: () => pageHead("Files", "/sources"),
  component: FilesRoute,
});

function FilesRoute() {
  const { open, tab } = Route.useSearch();
  const navigate = Route.useNavigate();
  return (
    <FilesPage
      open={open}
      tab={tab}
      onOpen={(id, tab) =>
        navigate({ search: id ? { open: id, ...(tab === "chunks" && { tab }) } : {} })
      }
    />
  );
}
