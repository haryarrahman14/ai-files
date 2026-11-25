export type Source = {
  id: string;
  name: string;
  kind: "pdf" | "docx" | "xlsx" | "image";
  collection: string | null; // optional label; a chat room can search one collection only
  size: number;
  status: "indexing" | "indexed" | "failed";
  chunks: number;
  quarantined: number;
  error: string | null;
  attempts: number;
  created_at: string;
};

// quarantined: held back by the upload guard; listed for review, never searched.
export type Chunk = { id: number; page: number | null; text: string; quarantined: boolean };
