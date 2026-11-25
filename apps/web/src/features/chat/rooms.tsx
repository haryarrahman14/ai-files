import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { Ellipsis, Pencil, Plus, Trash } from "lucide-react";
import { useId, useState } from "react";
import { confirmAction, Dialog } from "../shell/dialog";
import { toast } from "../shell/toast";
import { type Room, createRoom, deleteRoom, listRooms, renameRoom } from "./api";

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
        <div key={r.id} className={r.id === roomId ? "room on" : "room"}>
          <Link to="/chat/$roomId" params={{ roomId: r.id }}>
            <b>{r.title}</b>
            <span>{r.preview}</span>
          </Link>
          <RoomMenu room={r} openId={roomId} />
        </div>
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
        <span key={r.id} className={r.id === roomId ? "chip on" : "chip"}>
          <Link to="/chat/$roomId" params={{ roomId: r.id }}>
            {r.title}
          </Link>
          <RoomMenu room={r} openId={roomId} />
        </span>
      ))}
      <button disabled={add.isPending} onClick={() => add.mutate()}>
        + Baru
      </button>
    </div>
  );
}

// Ganti nama and Hapus for one room, in a native popover placed under its button.
function RoomMenu({ room, openId }: { room: Room; openId: string }) {
  const id = useId();
  const [renaming, setRenaming] = useState(false);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  async function remove() {
    const yes = await confirmAction({
      title: `Hapus ${room.title}?`,
      body: "Room dan semua pesannya dihapus permanen.",
      confirm: "Hapus",
    });
    if (!yes) return;
    try {
      await deleteRoom(room.id);
      toast("Room dihapus");
      const rooms = await queryClient.fetchQuery({ queryKey: ["rooms"], queryFn: listRooms });
      queryClient.removeQueries({ queryKey: ["messages", room.id] });
      if (room.id !== openId) return;
      const next = rooms[0] ?? (await createRoom());
      if (!rooms[0]) await queryClient.invalidateQueries({ queryKey: ["rooms"] });
      navigate({ to: "/chat/$roomId", params: { roomId: next.id }, replace: true });
    } catch {
      toast("Gagal menghapus room", "bad");
    }
  }

  return (
    <>
      <button
        className="menu-btn"
        aria-label={`Menu ${room.title}`}
        popoverTarget={id}
        onClick={(e) => e.stopPropagation()}
      >
        <Ellipsis className="size-4" />
      </button>
      <div
        id={id}
        popover="auto"
        className="menu"
        onToggle={(e) => {
          // ponytail: placed by hand under its button; use CSS anchor positioning once Firefox ships it
          if (e.newState !== "open") return;
          const button = e.currentTarget.previousElementSibling!.getBoundingClientRect();
          const menu = e.currentTarget;
          const left = Math.min(button.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 8);
          menu.style.left = `${Math.max(8, left)}px`;
          menu.style.top = `${button.bottom + 6}px`;
        }}
      >
        <button popoverTarget={id} popoverTargetAction="hide" onClick={() => setRenaming(true)}>
          <Pencil className="size-4" />
          Ganti nama
        </button>
        <button className="bad" popoverTarget={id} popoverTargetAction="hide" onClick={remove}>
          <Trash className="size-4" />
          Hapus
        </button>
      </div>
      {renaming && <Rename room={room} onClose={() => setRenaming(false)} />}
    </>
  );
}

function Rename({ room, onClose }: { room: Room; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState(room.title);
  const [busy, setBusy] = useState(false);
  const clean = title.trim();
  return (
    <Dialog label="Ganti nama room" onClose={onClose}>
      <form
        className="ask"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!clean || clean.length > 60) return;
          setBusy(true);
          try {
            await renameRoom(room.id, clean);
            await queryClient.invalidateQueries({ queryKey: ["rooms"] });
            toast("Room diganti nama");
            onClose();
          } catch {
            toast("Gagal mengganti nama", "bad");
            setBusy(false);
          }
        }}
      >
        <h2>Ganti nama room</h2>
        <input
          className="field-input"
          aria-label="Nama room"
          value={title}
          maxLength={60}
          autoFocus
          onFocus={(e) => e.currentTarget.select()}
          onChange={(e) => setTitle(e.target.value)}
        />
        <div className="acts">
          <button type="button" className="btn soft" onClick={onClose}>
            Batal
          </button>
          <button className="btn" disabled={!clean || busy}>
            Simpan
          </button>
        </div>
      </form>
    </Dialog>
  );
}
