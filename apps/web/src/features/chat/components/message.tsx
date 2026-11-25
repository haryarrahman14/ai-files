import { FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { Citation, Feedback } from "../types";
import { CopyButton } from "./copy-button";
import { FeedbackButtons } from "./feedback-buttons";

type Props = {
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tag?: string;
  feedback?: Feedback | null;
  onCite?: (sourceId: string) => void;
  onRate?: (value: Feedback) => void; // given for a finished answer only
};

export const bubble =
  "max-w-[82%] animate-[rise_0.5s_var(--ease-out)_backwards] rounded-[20px] bg-card px-4 py-[11px] shadow-edge max-md:max-w-[90%]";

// A chat bubble. Model output is untrusted: it is only ever a React text node, never HTML or markdown.
// Inside an answer's bubble: the documents it came from, each a small button that opens the document.
// Under it: the actions on the answer.
export function Message({ role, content, citations, tag, feedback, onCite, onRate }: Props) {
  const copyable = role === "assistant" && content !== "" && tag !== "Failed";
  return (
    <div data-role={role} className="flex flex-col gap-1">
      <div
        className={cn(
          bubble,
          "whitespace-pre-wrap",
          role === "user"
            ? "self-end rounded-br-md bg-primary text-primary-foreground shadow-none"
            : "self-start rounded-bl-md",
        )}
      >
        {tag && (
          <Badge variant={tag === "Failed" ? "bad" : "run"} dot={false} className="mb-1.5 table">
            {tag}
          </Badge>
        )}
        {content}
        {citations.length > 0 && (
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {citations.map((c) => (
              <button
                key={`${c.source_id}-${c.page}`}
                className="flex max-w-full items-center gap-[5px] rounded-full bg-background py-[3px] pr-2.5 pl-2 text-xs leading-[18px] whitespace-nowrap text-muted-foreground shadow-edge hover:text-foreground"
                onClick={() => onCite?.(c.source_id)}
              >
                <FileText className="size-3.5 shrink-0" />
                <span className="truncate">
                  {c.page == null ? c.name : `${c.name} · p. ${c.page}`}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
      {copyable && (
        <div className="flex items-center gap-0.5 pl-1.5">
          <CopyButton text={content} />
          {onRate && <FeedbackButtons value={feedback} onRate={onRate} />}
        </div>
      )}
    </div>
  );
}
