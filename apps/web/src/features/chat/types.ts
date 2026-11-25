export type Citation = { source_id: string; name: string; page: number | null };
export type Room = { id: string; title: string; preview: string | null };
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tag?: string; // local only: marks an error note shown in the thread
};
