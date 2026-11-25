import { Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { cleanCollection } from "../lib/collections";
import { CollectionInput } from "./collection-input";

const ACCEPT = ".pdf,.docx,.xlsx,.png,.jpg,.jpeg,.webp";

// The upload target: a white panel with a dashed hairline. Drop files on it or pick them; the collection typed
// under the button is given to every file of the drop.
export function UploadDropZone({
  collections,
  onFiles,
}: {
  collections: string[];
  onFiles: (files: File[], collection: string | null) => void;
}) {
  const [over, setOver] = useState(false);
  const [collection, setCollection] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const drop = (files: File[]) => onFiles(files, cleanCollection(collection));
  return (
    <div
      data-over={over || undefined}
      className={cn(
        "rounded-card border border-dashed border-dash bg-card px-5 py-[30px] text-center transition-colors hover:border-ring",
        "data-over:border-ring data-over:bg-[color-mix(in_srgb,var(--brand)_5%,var(--card))]",
      )}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        drop([...e.dataTransfer.files]);
      }}
    >
      <Upload className="icon mx-auto mb-1.5 size-6 text-muted-foreground" />
      <strong className="mb-0.5 block text-[15px] font-medium">Drop documents here</strong>
      <span className="text-[13px] text-muted-foreground">
        PDF, Word, Excel or images · up to 20 MB each
      </span>
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        <Button onClick={() => picker.current?.click()}>Choose files</Button>
        <CollectionInput
          aria-label="Collection for new uploads"
          placeholder="Collection (optional)"
          collections={collections}
          className="w-48"
          value={collection}
          onChange={(e) => setCollection(e.target.value)}
        />
      </div>
      <input
        ref={picker}
        type="file"
        multiple
        hidden
        accept={ACCEPT}
        onChange={(e) => {
          const files = [...(e.currentTarget.files ?? [])];
          e.currentTarget.value = "";
          drop(files);
        }}
      />
    </div>
  );
}
