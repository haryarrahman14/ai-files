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
        // The Clipboard API needs a secure context (https or localhost); elsewhere nothing is copied.
        navigator.clipboard?.writeText(text).then(
          () => {
            setDone(true);
            setTimeout(() => setDone(false), 1500);
          },
          () => {},
        );
      }}
    >
      {done ? <Check className="size-4" /> : <Copy className="size-4" />}
    </button>
  );
}
