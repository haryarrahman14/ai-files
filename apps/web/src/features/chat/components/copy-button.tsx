import { Check, Copy } from "lucide-react";
import { useState } from "react";

// Copies an answer; the icon turns into a tick for a moment.
export function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      className="ml-auto rounded-lg p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
      aria-label={done ? "Copied" : "Copy answer"}
      onClick={() => {
        const ok = () => {
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        };
        // The Clipboard API needs a secure context; an old-style copy covers plain http on a LAN address.
        (navigator.clipboard?.writeText(text) ?? Promise.reject()).then(ok, () => {
          const area = document.createElement("textarea");
          area.value = text;
          area.style.position = "fixed";
          area.style.opacity = "0";
          document.body.append(area);
          area.select();
          if (document.execCommand("copy")) ok();
          area.remove();
        });
      }}
    >
      {done ? <Check className="size-4" /> : <Copy className="size-4" />}
    </button>
  );
}
