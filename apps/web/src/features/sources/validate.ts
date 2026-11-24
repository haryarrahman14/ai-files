export const MAX_BYTES = 20_000_000;
const TYPES = ["pdf", "docx", "xlsx", "png", "jpg", "jpeg", "webp"];

/** Returns why the file is refused, or null when it may be uploaded. */
export function checkFile(file: File): string | null {
  const ext = file.name.includes(".") ? file.name.split(".").pop()!.toLowerCase() : "";
  if (!TYPES.includes(ext)) return "Jenis file tidak didukung";
  if (file.size === 0) return "File kosong";
  if (file.size > MAX_BYTES) return "Lebih dari 20 MB";
  return null;
}
