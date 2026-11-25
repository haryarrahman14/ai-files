import { createFileRoute, redirect } from "@tanstack/react-router";
import { createRoom, listRooms } from "../features/chat/api";

// Opens the most recent room, or a new one when there is none.
export const Route = createFileRoute("/")({
  ssr: false,
  loader: async () => {
    const [latest] = await listRooms();
    const room = latest ?? (await createRoom());
    throw redirect({ to: "/chat/$roomId", params: { roomId: room.id }, replace: true });
  },
  errorComponent: () => (
    <section>
      <div className="wrap">
        <div className="head">
          <h1>Can't reach the server</h1>
          <span className="mute sm">Reload the page in a moment.</span>
        </div>
      </div>
    </section>
  ),
});
