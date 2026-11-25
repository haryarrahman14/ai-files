import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { type VariantProps, cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

// Pills: solid ink for the main action, `soft` (white, hairline, a hint of lift) for the rest.
// Icon buttons are rounded squares: `ghost` sits on a surface, `edge` stands on its own.
const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center font-medium whitespace-nowrap select-none disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground shadow-[0_1px_2px_rgba(14,18,48,0.12)] hover:bg-primary/90",
        soft: "bg-card text-foreground shadow-edge hover:bg-[color-mix(in_srgb,var(--foreground)_3%,var(--card))]",
        danger: "bg-destructive text-primary-foreground",
        ghost: "text-muted-foreground hover:bg-accent hover:text-foreground",
        edge: "bg-card text-muted-foreground shadow-edge hover:bg-[color-mix(in_srgb,var(--foreground)_3%,var(--card))] hover:text-foreground",
      },
      size: {
        default: "gap-2 rounded-full px-[18px] py-[7px]",
        sm: "gap-1.5 rounded-full px-4 py-1.5 text-[13px]",
        icon: "size-8 rounded-[10px]",
        "icon-sm": "size-7 rounded-[10px]",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

function Button({
  className,
  variant,
  size,
  ...props
}: ButtonPrimitive.Props & VariantProps<typeof buttonVariants>) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}

export { Button, buttonVariants };
