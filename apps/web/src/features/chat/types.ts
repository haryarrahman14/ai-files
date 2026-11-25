export type Citation = { source_id: string; name: string; page: number | null };
// collection: when set, the room's questions search only the documents in that collection
export type Room = { id: string; title: string; preview: string | null; collection: string | null };
export type Feedback = "up" | "down";
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  feedback?: Feedback | null; // a reader's rating of an answer
  tag?: string; // local only: marks an error note shown in the thread
  localKey?: string; // local only: the React key of a streamed answer, kept when it gets its server id
};
