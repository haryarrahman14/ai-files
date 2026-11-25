import { useState } from "react";
import { toast } from "sonner";
import { useUploadSource } from "../api/mutations";
import { uploadRefusal } from "../lib/status";
import { checkFile } from "../lib/validate";

// A file that is not (yet) in the server's list: uploading, or refused by the browser check or the server.
export type LocalFile = { key: number; name: string; size: number; reason: string | null };

let nextKey = 0;

export function useUploads() {
  const upload = useUploadSource();
  const [local, setLocal] = useState<LocalFile[]>([]);
  const dismiss = (key: number) => setLocal((rows) => rows.filter((r) => r.key !== key));

  // collection: the label every file of this drop gets (null for none)
  function add(files: File[], collection: string | null) {
    for (const file of files) {
      const key = nextKey++;
      const reason = checkFile(file);
      setLocal((rows) => [
        ...rows,
        { key, name: file.name, size: file.size, reason: reason && `Refused · ${reason}` },
      ]);
      if (reason) continue;
      // every file uploads at once; queue them if people drop dozens at a time
      upload.mutateAsync({ file, collection }).then(
        () => {
          dismiss(key);
          toast.success(`Uploaded · ${file.name}`);
        },
        (error) => {
          setLocal((rows) =>
            rows.map((r) =>
              r.key === key ? { ...r, reason: `Refused · ${uploadRefusal(error)}` } : r,
            ),
          );
          toast.error("Upload failed");
        },
      );
    }
  }

  return { local, add, dismiss };
}
