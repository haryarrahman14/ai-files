export const MAX_BYTES = 20_000_000;
const TYPES = ["pdf", "docx", "xlsx", "png", "jpg", "jpeg", "webp"];

/** Returns why the file is refused, or null when it may be uploaded. */
export function checkFile(file: File): string | null {
  const ext = file.name.includes(".") ? file.name.split(".").pop()!.toLowerCase() : "";
  if (!TYPES.includes(ext)) return "File type not supported";
  if (file.size === 0) return "Empty file";
  if (file.size > MAX_BYTES) return "Larger than 20 MB";
  return null;
}
