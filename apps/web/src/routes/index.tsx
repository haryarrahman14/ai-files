import { createFileRoute, redirect } from "@tanstack/react-router";
import { Page, PageColumn, PageHeader } from "@/components/layout/page";
import { roomKeys, roomsQuery } from "@/features/chat/api/queries";
import { createRoom } from "@/features/chat/api/requests";

// Opens the most recent room, or a new one when there is none.
export const Route = createFileRoute("/")({
  ssr: false,
  loader: async ({ context: { queryClient } }) => {
    const [latest] = await queryClient.fetchQuery({ ...roomsQuery, staleTime: 0 });
    const room = latest ?? (await createRoom());
    if (!latest) await queryClient.invalidateQueries({ queryKey: roomKeys.all });
    throw redirect({ to: "/chat/$roomId", params: { roomId: room.id }, replace: true });
  },
  errorComponent: () => (
    <Page>
      <PageColumn>
        <PageHeader title="Can't reach the server">Reload the page in a moment.</PageHeader>
      </PageColumn>
    </Page>
  ),
});
