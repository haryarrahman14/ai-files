import { Autocomplete as AutocompletePrimitive } from "@base-ui/react/autocomplete";
import type * as React from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

// A text field that suggests values while it stays free text: Base UI's Autocomplete, styled like our Select.
const Autocomplete = AutocompletePrimitive.Root;

function AutocompleteInput({ className, ...props }: React.ComponentProps<typeof Input>) {
  return (
    <AutocompletePrimitive.Input
      data-slot="autocomplete-input"
      render={<Input className={className} />}
      {...props}
    />
  );
}

function AutocompleteContent({
  className,
  children,
  sideOffset = 6,
  align = "start",
  ...props
}: Omit<AutocompletePrimitive.Popup.Props, "children"> &
  Pick<AutocompletePrimitive.Positioner.Props, "align" | "sideOffset"> &
  Pick<AutocompletePrimitive.List.Props, "children">) {
  return (
    <AutocompletePrimitive.Portal>
      <AutocompletePrimitive.Positioner
        sideOffset={sideOffset}
        align={align}
        className="isolate z-50"
      >
        <AutocompletePrimitive.Popup
          data-slot="autocomplete-content"
          className={cn(
            "max-h-(--available-height) w-max max-w-(--available-width) min-w-(--anchor-width) origin-(--transform-origin) overflow-y-auto rounded-[14px] border bg-popover p-1.5 text-popover-foreground shadow-float duration-100 data-closed:animate-out data-closed:fade-out-0 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-[side=bottom]:slide-in-from-top-2 data-[side=top]:slide-in-from-bottom-2",
            // nothing to suggest: no empty box under the field
            "has-[[data-slot=autocomplete-list]:empty]:hidden",
            className,
          )}
          {...props}
        >
          <AutocompletePrimitive.List data-slot="autocomplete-list">
            {children}
          </AutocompletePrimitive.List>
        </AutocompletePrimitive.Popup>
      </AutocompletePrimitive.Positioner>
    </AutocompletePrimitive.Portal>
  );
}

function AutocompleteItem({ className, ...props }: AutocompletePrimitive.Item.Props) {
  return (
    <AutocompletePrimitive.Item
      data-slot="autocomplete-item"
      className={cn(
        "flex cursor-pointer items-center rounded-[9px] px-2.5 py-2 text-left text-sm whitespace-nowrap outline-hidden select-none data-highlighted:bg-accent data-highlighted:text-accent-foreground",
        className,
      )}
      {...props}
    />
  );
}

export { Autocomplete, AutocompleteContent, AutocompleteInput, AutocompleteItem };
