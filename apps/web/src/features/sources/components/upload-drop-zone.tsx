import { Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const ACCEPT = ".pdf,.docx,.xlsx,.png,.jpg,.jpeg,.webp";

// The upload target: a white panel with a dashed hairline. Drop files on it or pick them.
export function UploadDropZone({ onFiles }: { onFiles: (files: File[]) => void }) {
  const [over, setOver] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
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
        onFiles([...e.dataTransfer.files]);
      }}
    >
      <Upload className="icon mx-auto mb-1.5 size-6 text-muted-foreground" />
      <strong className="mb-0.5 block text-[15px] font-medium">Drop documents here</strong>
      <span className="text-[13px] text-muted-foreground">
        PDF, Word, Excel or images · up to 20 MB each
      </span>
      <br />
      <Button className="mt-4" onClick={() => picker.current?.click()}>
        Choose files
      </Button>
      <input
        ref={picker}
        type="file"
        multiple
        hidden
        accept={ACCEPT}
        onChange={(e) => {
          const files = [...(e.currentTarget.files ?? [])];
          e.currentTarget.value = "";
          onFiles(files);
        }}
      />
    </div>
  );
}
