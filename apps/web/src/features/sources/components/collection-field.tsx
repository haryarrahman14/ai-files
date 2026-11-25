import { useState } from "react";
import { toast } from "sonner";
import { useSetSourceCollection } from "../api/mutations";
import { useSources } from "../api/queries";
import { cleanCollection, collectionsOf } from "../lib/collections";
import type { Source } from "../types";
import { CollectionInput } from "./collection-input";

// A document's collection, edited in place: saved when the field loses focus or on Enter.
export function CollectionField({ source }: { source: Source }) {
  const collections = collectionsOf(useSources().data ?? []);
  const save = useSetSourceCollection();
  const [value, setValue] = useState(source.collection ?? "");

  function commit() {
    const next = cleanCollection(value);
    setValue(next ?? "");
    if (next === source.collection) return;
    save.mutate(
      { id: source.id, collection: next },
      {
        onSuccess: () => toast.success(next ? `Moved to ${next}` : "Removed from its collection"),
        onError: () => {
          setValue(source.collection ?? "");
          toast.error("Couldn't change the collection");
        },
      },
    );
  }

  return (
    <CollectionInput
      aria-label="Collection"
      collections={collections}
      className="w-full max-w-40 text-right"
      value={value}
      onChange={(e) => setValue(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  );
}
