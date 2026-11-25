import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useRenameRoom } from "../api/mutations";
import type { Room } from "../types";

const MAX = 60;

export function RenameRoomDialog({ room, onClose }: { room: Room; onClose: () => void }) {
  const rename = useRenameRoom();
  const [title, setTitle] = useState(room.title);
  const clean = title.trim();
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="p-6">
        <form
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!clean || clean.length > MAX) return;
            rename.mutate(
              { id: room.id, title: clean },
              {
                onSuccess: () => {
                  toast.success("Room renamed");
                  onClose();
                },
                onError: () => toast.error("Couldn't rename the room"),
              },
            );
          }}
        >
          <DialogTitle>Rename room</DialogTitle>
          <Input
            className="mt-2"
            aria-label="Room name"
            value={title}
            maxLength={MAX}
            autoFocus
            onFocus={(e) => e.currentTarget.select()}
            onChange={(e) => setTitle(e.target.value)}
          />
          <div className="mt-4 flex justify-end gap-2">
            <Button type="button" variant="soft" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!clean || rename.isPending}>
              Save
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
