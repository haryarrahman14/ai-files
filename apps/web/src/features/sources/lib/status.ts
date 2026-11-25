import type { Tone } from "@/components/ui/badge";
import { HttpError } from "@/lib/api-client";
import { count } from "@/lib/format";
import type { Source } from "../types";
import { STATUS, shortReason } from "./view";

/** A list row's status tag: chunk and quarantine counts for indexed files, the reason for failed ones. */
export function statusOf(s: Source): [Tone, string] {
  const [tone, label] = STATUS[s.status];
  if (s.status === "indexed" && s.quarantined)
    return [
      "run",
      s.chunks
        ? `${label} · ${count(s.chunks, "chunk")} · ${s.quarantined} quarantined`
        : "Quarantined · holds instructions for an AI",
    ];
  if (s.status === "indexed") return [tone, `${label} · ${count(s.chunks, "chunk")}`];
  if (s.error) return [tone, `${label} · ${shortReason(s.error, "try uploading again")}`];
  return [tone, label];
}

/** Why the server refused an upload, as short copy. */
export function uploadRefusal(error: unknown) {
  if (!(error instanceof HttpError)) return "Upload failed, try again";
  if (error.status === 409) return "Already uploaded";
  return shortReason(error.message, "Upload failed, try again");
}
