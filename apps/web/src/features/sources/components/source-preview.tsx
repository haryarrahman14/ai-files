import { fileUrl, previewUrl } from "../api/requests";
import type { Source } from "../types";

// The file as it is. Word and Excel come back as an escaped HTML page; like the PDF, its sandbox CSP keeps it inert.
export function SourcePreview({ source: s }: { source: Source }) {
  if (s.kind === "image")
    return (
      <img
        className="m-auto block max-h-full max-w-full object-contain"
        src={fileUrl(s.id)}
        alt={s.name}
      />
    );
  const src = s.kind === "pdf" ? fileUrl(s.id) : previewUrl(s.id);
  return <iframe className="block size-full border-0" src={src} title={s.name} />;
}
