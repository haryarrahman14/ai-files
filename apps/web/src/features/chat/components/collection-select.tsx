import { toast } from "sonner";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useSources } from "@/features/sources/api/queries";
import { collectionsOf } from "@/features/sources/lib/collections";
import { useSetRoomCollection } from "../api/mutations";
import type { Room } from "../types";

const EVERY = "__every__"; // Base UI's select needs a value for "no filter"

// Which documents the room's questions search: all of them, or one collection. Hidden while no source has one.
export function CollectionSelect({ room }: { room: Room }) {
  const collections = collectionsOf(useSources().data ?? []);
  const save = useSetRoomCollection();
  if (collections.length === 0 && !room.collection) return null;

  // a filter whose last source was relabelled is still listed, so the select can show what is set
  const labels =
    room.collection && !collections.includes(room.collection)
      ? [...collections, room.collection]
      : collections;
  const items = [
    { value: EVERY, label: "All documents" },
    ...labels.map((c) => ({ value: c, label: c })),
  ];
  return (
    <Select
      items={items}
      value={room.collection ?? EVERY}
      onValueChange={(next) => {
        const collection = !next || next === EVERY ? null : next;
        save.mutate(
          { id: room.id, collection },
          { onError: () => toast.error("Couldn't change which documents this room searches") },
        );
      }}
    >
      <SelectTrigger aria-label="Search in">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {items.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
