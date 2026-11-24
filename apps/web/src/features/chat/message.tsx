import type { Citation } from "./api";

type Props = { role: "user" | "assistant"; content: string; citations: Citation[]; tag?: string };

// Model output is untrusted: it is only ever a React text node, never HTML or markdown.
export function Message({ role, content, citations, tag }: Props) {
  return (
    <div className={`msg ${role === "user" ? "me" : "bot"} whitespace-pre-wrap`} data-role={role}>
      {tag && <span className="tag">{tag}</span>}
      {content}
      {citations.length > 0 && (
        <div className="cites">
          {citations.map((c) => (
            <span key={`${c.source_id}-${c.page}`}>
              {c.page == null ? c.name : `${c.name} · hal. ${c.page}`}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
