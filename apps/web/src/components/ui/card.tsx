import type * as React from "react";
import { type VariantProps, cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

// White content surfaces in a cloud console's style.
// `panel`: a hairline box (lists, facts, previews). `framed`: a soft tinted ring around the hairline (summary and job cards).
const cardVariants = cva("border bg-card text-card-foreground", {
  variants: {
    variant: {
      panel: "rounded-panel",
      framed: "rounded-card shadow-frame",
    },
  },
  defaultVariants: { variant: "panel" },
});

function Card({
  className,
  variant,
  ...props
}: React.ComponentProps<"div"> & VariantProps<typeof cardVariants>) {
  return <div data-slot="card" className={cn(cardVariants({ variant }), className)} {...props} />;
}

export { Card, cardVariants };
