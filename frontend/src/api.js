const API = "/api";

export async function healthCheck() {
  const res = await fetch(`${API}/health`);
  if (!res.ok) throw new Error("Backend unavailable");
  return res.json();
}

export async function listDocuments() {
  const res = await fetch(`${API}/documents`);
  if (!res.ok) throw new Error("Failed to load documents");
  return res.json();
}

export async function uploadPdf(file, onProgress) {
  const form = new FormData();
  form.append("file", file);
  onProgress?.("Uploading PDF…");

  const res = await fetch(`${API}/upload`, { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Upload failed");
  }
  onProgress?.("Building document tree…");
  return res.json();
}

export async function chat(documentId, question) {
  const res = await fetch(`${API}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_id: documentId, question }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Chat failed");
  }
  return res.json();
}

export async function getDocumentTree(documentId) {
  const res = await fetch(`${API}/documents/${documentId}/tree`);
  if (!res.ok) throw new Error("Failed to load tree");
  return res.json();
}
