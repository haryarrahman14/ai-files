import { useId } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { COLLECTION_CHARS } from "../lib/collections";

type Props = Omit<React.ComponentProps<typeof Input>, "list" | "maxLength"> & {
  collections: string[];
};

// A collection label: free text, with the labels already in use offered by the browser's own suggestion list.
export function CollectionInput({ collections, className, ...props }: Props) {
  const list = useId();
  return (
    <>
      <Input
        list={list}
        maxLength={COLLECTION_CHARS}
        autoComplete="off"
        placeholder="No collection"
        className={cn("py-1.5 text-[13.5px]", className)}
        {...props}
      />
      <datalist id={list}>
        {collections.map((c) => (
          <option key={c} value={c} />
        ))}
      </datalist>
    </>
  );
}
