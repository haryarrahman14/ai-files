import { Input as InputPrimitive } from "@base-ui/react/input";
import { type VariantProps, cva } from "class-variance-authority";
import type * as React from "react";
import { cn } from "@/lib/utils";

// `box`: a field of its own. `bare`: the text inside a wrapper that draws the field (search, composer).
const inputVariants = cva(
  "min-w-0 text-foreground outline-none placeholder:text-muted-foreground disabled:opacity-50",
  {
    variants: {
      variant: {
        box: "rounded-xl border bg-card px-3.5 py-2.5 focus:border-ring focus-visible:outline-none",
        bare: "flex-1 bg-transparent focus-visible:outline-none",
      },
    },
    defaultVariants: { variant: "box" },
  },
);

function Input({
  className,
  variant,
  type,
  ...props
}: React.ComponentProps<"input"> & VariantProps<typeof inputVariants>) {
  return (
    <InputPrimitive
      type={type}
      data-slot="input"
      className={cn(inputVariants({ variant }), className)}
      {...props}
    />
  );
}

export { Input };
