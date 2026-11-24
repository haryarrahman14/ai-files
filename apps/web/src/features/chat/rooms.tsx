import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { Plus } from "lucide-react";
import { createRoom, listRooms } from "./api";

export const useRooms = () => useQuery({ queryKey: ["rooms"], queryFn: listRooms });

function useNewRoom() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: createRoom,
    onSuccess: async (room) => {
      await queryClient.invalidateQueries({ queryKey: ["rooms"] });
      navigate({ to: "/chat/$roomId", params: { roomId: room.id } });
    },
  });
}

export function Rooms({ roomId }: { roomId: string }) {
  const rooms = useRooms().data ?? [];
  const add = useNewRoom();
  return (
    <div className="rooms">
      <h2>
        Rooms
        <button aria-label="Room baru" disabled={add.isPending} onClick={() => add.mutate()}>
          <Plus className="i" />
        </button>
      </h2>
      {rooms.map((r) => (
        <Link
          key={r.id}
          to="/chat/$roomId"
          params={{ roomId: r.id }}
          className={r.id === roomId ? "room on" : "room"}
        >
          <b>{r.title}</b>
          <span>{r.preview}</span>
        </Link>
      ))}
    </div>
  );
}

// The rooms list on mobile.
export function RoomChips({ roomId }: { roomId: string }) {
  const rooms = useRooms().data ?? [];
  const add = useNewRoom();
  return (
    <div className="chips">
      {rooms.map((r) => (
        <Link
          key={r.id}
          to="/chat/$roomId"
          params={{ roomId: r.id }}
          className={r.id === roomId ? "on" : undefined}
        >
          {r.title}
        </Link>
      ))}
      <button disabled={add.isPending} onClick={() => add.mutate()}>
        + Baru
      </button>
    </div>
  );
}
