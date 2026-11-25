import { Check, Copy } from "lucide-react";
import { useState } from "react";
import type { Citation } from "./api";

type Props = {
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tag?: string;
  onCite?: (sourceId: string) => void;
};

// Model output is untrusted: it is only ever a React text node, never HTML or markdown.
export function Message({ role, content, citations, tag, onCite }: Props) {
  const copyable = role === "assistant" && content !== "" && tag !== "Gagal";
  return (
    <div className={`msg ${role === "user" ? "me" : "bot"} whitespace-pre-wrap`} data-role={role}>
      {tag && <span className="tag">{tag}</span>}
      {content}
      {(citations.length > 0 || copyable) && (
        <div className="cites">
          {citations.map((c) => (
            <button key={`${c.source_id}-${c.page}`} onClick={() => onCite?.(c.source_id)}>
              {c.page == null ? c.name : `${c.name} · hal. ${c.page}`}
            </button>
          ))}
          {copyable && <CopyButton text={content} />}
        </div>
      )}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      className="copy"
      aria-label={done ? "Tersalin" : "Salin jawaban"}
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
