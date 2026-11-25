import { Toaster as Sonner, type ToasterProps } from "sonner";

// A quiet pill at the top centre with a coloured dot: `toast.success("Saved")`, `toast.error("Couldn't save")`.
const dot = (tone: string) => <i className={`size-[7px] flex-none rounded-full ${tone}`} />;

function Toaster(props: ToasterProps) {
  return (
    <Sonner
      position="top-center"
      duration={3200}
      visibleToasts={3}
      expand
      gap={8}
      offset={16}
      icons={{ success: dot("bg-ok"), error: dot("bg-destructive") }}
      toastOptions={{
        unstyled: true,
        classNames: {
          toast:
            "left-0! right-0! mx-auto flex w-fit! max-w-[calc(100vw-32px)] items-center gap-2.5 rounded-full bg-card py-[9px] pr-[18px] pl-3.5 text-sm text-foreground shadow-[inset_0_0_0_1px_var(--border),0_12px_32px_rgba(14,18,48,0.18)]",
          icon: "flex",
        },
      }}
      {...props}
    />
  );
}

export { Toaster };
