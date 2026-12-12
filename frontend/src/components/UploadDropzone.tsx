import { useRef, useState } from "react";
import { FileUp } from "lucide-react";

interface Props {
  onUpload: (file: File) => Promise<void>;
  busy: boolean;
}

export function UploadDropzone({ onUpload, busy }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const chooseFile = (file?: File) => {
    if (file) void onUpload(file);
  };
  return (
    <div
      className={`flex cursor-pointer items-center gap-3 rounded-lg border border-dashed px-3 py-2 transition ${dragging ? "border-accent bg-accent/10" : "border-border hover:border-slate-500"}`}
      onClick={() => inputRef.current?.click()}
      onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files[0]); }}
      role="button"
      tabIndex={0}
      onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") inputRef.current?.click(); }}
    >
      <FileUp size={17} className="text-accent" />
      <span className="text-sm text-slate-300">{busy ? "Uploading…" : "Drop JSON / NDJSON or browse"}</span>
      <input ref={inputRef} className="hidden" type="file" accept=".json,.ndjson,application/json" onChange={(event) => chooseFile(event.target.files?.[0])} />
    </div>
  );
}
