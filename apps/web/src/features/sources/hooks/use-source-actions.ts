import { toast } from "sonner";
import { confirmAction } from "@/components/confirm-dialog";
import { useDeleteSource, useReindexSource } from "../api/mutations";
import type { Source } from "../types";

// Delete and reindex, each behind a confirmation, each ending in a toast. Resolve to true when done.
export function useSourceActions() {
  const deleteSource = useDeleteSource();
  const reindexSource = useReindexSource();
  return {
    async remove(s: Pick<Source, "id" | "name">) {
      const yes = await confirmAction({
        title: `Delete ${s.name}?`,
        body: "The file and all its chunks are removed. The AI stops answering from it.",
        confirm: "Delete",
      });
      if (!yes) return false;
      try {
        await deleteSource.mutateAsync(s.id);
        toast.success("Document deleted");
        return true;
      } catch {
        toast.error("Couldn't delete the document");
        return false;
      }
    },
    async reindex(s: Pick<Source, "id" | "name">) {
      const yes = await confirmAction({
        title: `Reindex ${s.name}?`,
        body: "Old chunks are replaced; the file is read again from the start.",
        confirm: "Reindex",
      });
      if (!yes) return false;
      try {
        await reindexSource.mutateAsync(s.id);
        toast.success("Reindex started");
        return true;
      } catch {
        toast.error("Couldn't start the reindex");
        return false;
      }
    },
  };
}
