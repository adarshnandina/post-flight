import { useRef, useState } from "react";

interface Props {
  busy: boolean;
  error: string | null;
  onFile: (file: File) => void;
  onSample: () => void;
}

export default function Upload({ busy, error, onFile, onSample }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const pick = (files: FileList | null) => {
    const file = files?.[0];
    if (file) onFile(file);
  };

  return (
    <section>
      <div
        className={`dropzone${dragging ? " dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pick(e.dataTransfer.files);
        }}
      >
        <p>{busy ? "Uploading and analysing…" : "Drop a PX4 .ulg flight log here"}</p>
        {busy ? (
          <progress aria-label="Analysing" />
        ) : (
          <div className="actions">
            <button type="button" onClick={() => input.current?.click()}>
              Choose file
            </button>
            <button type="button" onClick={onSample}>
              Load sample flight
            </button>
          </div>
        )}
        <input
          ref={input}
          type="file"
          accept=".ulg"
          hidden
          onChange={(e) => {
            pick(e.target.files);
            e.target.value = ""; // allow re-selecting the same file
          }}
        />
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
