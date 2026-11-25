import { ArrowUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

// The page's main input: white, in the double frame, with a round send button.
export function Composer({ busy, onSend }: { busy: boolean; onSend: (content: string) => void }) {
  return (
    <form
      className="pt-1.5 pb-[22px]"
      onSubmit={(e) => {
        e.preventDefault();
        const content = String(new FormData(e.currentTarget).get("content")).trim();
        if (!content || busy) return;
        e.currentTarget.reset();
        onSend(content);
      }}
    >
      <div className="flex items-center gap-2 rounded-full border bg-card py-[7px] pr-[7px] pl-5 shadow-[var(--shadow-frame),0_10px_28px_rgba(14,18,48,0.08)] transition-colors focus-within:border-ring">
        <Input
          variant="bare"
          name="content"
          aria-label="Message"
          placeholder="Write a message…"
          autoComplete="off"
        />
        <Button
          type="submit"
          size="icon"
          className="size-9 rounded-full shadow-none hover:bg-primary hover:transform-[scale(1.07)] disabled:opacity-100"
          aria-label="Send"
          disabled={busy}
        >
          <ArrowUp className="icon" />
        </Button>
      </div>
    </form>
  );
}
