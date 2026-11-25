export type Source = {
  id: string;
  name: string;
  kind: "pdf" | "docx" | "xlsx" | "image";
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
