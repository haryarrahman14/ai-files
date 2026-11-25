import { mergeProps } from "@base-ui/react/merge-props";
import { useRender } from "@base-ui/react/use-render";
import { type VariantProps, cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

// A status is a tinted pill in its own colour with a dot in front; a reason (`dot={false}`) has no dot.
// `count` is the grey number beside a label.
const badgeVariants = cva(
  "inline-block max-w-full shrink-0 truncate rounded-full align-middle font-[550] tabular-nums",
  {
    variants: {
      variant: {
        ok: "text-ok",
        run: "text-warn",
        bad: "text-destructive",
        mute: "text-muted-foreground",
        count:
          "ml-1.5 bg-muted px-[7px] text-[11px] leading-[18px] font-semibold text-muted-foreground",
      },
      dot: { true: "", false: "" },
    },
    compoundVariants: [
      {
        variant: ["ok", "run", "bad", "mute"],
        className: "bg-current/12 px-[9px] py-px text-xs leading-5",
      },
      {
        variant: ["ok", "run", "bad", "mute"],
        dot: true,
        className:
          "before:mr-1.5 before:mb-px before:inline-block before:size-1.5 before:rounded-full before:bg-current before:align-middle before:content-['']",
      },
    ],
    defaultVariants: { variant: "mute", dot: true },
  },
);

type Tone = "ok" | "run" | "bad" | "mute";

function Badge({
  className,
  variant,
  dot,
  render,
  ...props
}: useRender.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return useRender({
    defaultTagName: "span",
    props: mergeProps<"span">({ className: cn(badgeVariants({ variant, dot }), className) }, props),
    render,
    state: { slot: "badge", variant },
  });
}

export { Badge, badgeVariants, type Tone };
