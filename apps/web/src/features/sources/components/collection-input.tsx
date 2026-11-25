import type * as React from "react";
import {
  Autocomplete,
  AutocompleteContent,
  AutocompleteInput,
  AutocompleteItem,
} from "@/components/ui/autocomplete";
import type { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { COLLECTION_CHARS } from "../lib/collections";

type Props = Omit<React.ComponentProps<typeof Input>, "value" | "onChange" | "maxLength"> & {
  collections: string[];
  value: string;
  onValueChange: (value: string) => void;
};

// A collection label: free text, with the labels already in use suggested under the field while typing.
export function CollectionInput({ collections, value, onValueChange, className, ...props }: Props) {
  return (
    <Autocomplete items={collections} value={value} onValueChange={onValueChange} openOnInputClick>
      <AutocompleteInput
        maxLength={COLLECTION_CHARS}
        autoComplete="off"
        placeholder="No collection"
        className={cn("py-1.5 text-[13.5px]", className)}
        {...props}
      />
      <AutocompleteContent>
        {(collection: string) => (
          <AutocompleteItem key={collection} value={collection}>
            {collection}
          </AutocompleteItem>
        )}
      </AutocompleteContent>
    </Autocomplete>
  );
}
