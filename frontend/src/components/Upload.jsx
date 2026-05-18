import { useRef, useState } from "react";

export default function Upload({ onUpload, disabled }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFile = (file) => {
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) return;
    onUpload(file);
  };

  return (
    <label
      className={`upload-zone ${dragging ? "dragover" : ""}`}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFile(e.dataTransfer.files[0]);
      }}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf"
        disabled={disabled}
        onChange={(e) => handleFile(e.target.files?.[0])}
      />
      <strong>Upload policy PDF</strong>
      <p>Drop file or click · max 50MB</p>
    </label>
  );
}
