import { Toggle as TogglePrimitive } from "@base-ui/react/toggle";
import { ToggleGroup as ToggleGroupPrimitive } from "@base-ui/react/toggle-group";
import { cn } from "@/lib/utils";

// The segmented control: a tinted pill track; the chosen item sits on it white, with a hairline and a little lift.
// Shared with Tabs, which looks the same.
export const segmentedTrack =
  "flex flex-none gap-0.5 self-start rounded-full bg-accent p-[3px] shadow-[inset_0_0_0_1px_var(--border)]";
export const segmentedItem =
  "flex items-center justify-center rounded-full px-3.5 py-[5px] text-[13px] whitespace-nowrap text-muted-foreground hover:text-foreground";

function ToggleGroup({ className, ...props }: ToggleGroupPrimitive.Props) {
  return (
    <ToggleGroupPrimitive
      data-slot="toggle-group"
      className={cn(segmentedTrack, className)}
      {...props}
    />
  );
}

function ToggleGroupItem({ className, ...props }: TogglePrimitive.Props) {
  return (
    <TogglePrimitive
      data-slot="toggle-group-item"
      className={cn(
        segmentedItem,
        "data-pressed:bg-card data-pressed:text-foreground data-pressed:shadow-edge",
        className,
      )}
      {...props}
    />
  );
}

export { ToggleGroup, ToggleGroupItem };
