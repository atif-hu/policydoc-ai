import { useCallback, useEffect, useState } from "react";
import "./App.css";
import * as api from "./api";
import Chat from "./components/Chat";
import ThemeToggle from "./components/ThemeToggle";
import Upload from "./components/Upload";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const [treePreview, setTreePreview] = useState([]);

  const activeDoc = documents.find((d) => d.id === activeId) || null;

  const refresh = useCallback(async () => {
    try {
      const docs = await api.listDocuments();
      setDocuments(docs);
      if (docs.length && !activeId) {
        setActiveId(docs[0].id);
      }
    } catch {
      /* backend may be down on first load */
    }
  }, [activeId]);

  useEffect(() => {
    api.healthCheck().then(setStatus).catch(() =>
      setStatus({ status: "error", llm_configured: false })
    );
    refresh();
  }, [refresh]);

  const handleUpload = async (file) => {
    setError(null);
    setUploading(true);
    try {
      const result = await api.uploadPdf(file);
      setDocuments((prev) => {
        const filtered = prev.filter((d) => d.id !== result.document.id);
        return [result.document, ...filtered];
      });
      setActiveId(result.document.id);
      setTreePreview(result.tree_preview || []);
      setMessages([
        {
          role: "assistant",
          content: `Indexed **${result.document.filename}** (${result.document.page_count} pages). ${
            result.document.doc_description || "Ask a question about this policy document."
          }`,
        },
      ]);
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  const handleSend = async (question) => {
    if (!activeId) return;
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: question }]);
    setLoading(true);
    try {
      const res = await api.chat(activeId, question);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          citations: res.citations,
          reasoning: res.reasoning,
        },
      ]);
    } catch (e) {
      setError(e.message);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Sorry, something went wrong: ${e.message}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const selectDoc = async (id) => {
    setActiveId(id);
    setMessages([]);
    setTreePreview([]);
    try {
      const data = await fetch(`/api/documents/${id}`).then((r) => r.json());
      setTreePreview(data.tree_preview || []);
    } catch {
      /* ignore */
    }
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="logo">
          <img
            className="logo-image"
            src="/policydocAI-logo.png"
            alt="PolicyDoc AI"
          />
          <div>
            <h1>PolicyDoc AI</h1>
            <p>Vectorless PageIndex RAG</p>
          </div>
        </div>

        <ThemeToggle />

        <span
          className={`badge ${status?.llm_configured ? "" : "offline"}`}
        >
          {status?.llm_configured ? "LLM ready" : "Set OPENAI_API_KEY"}
        </span>

        <Upload onUpload={handleUpload} disabled={uploading} />

        {uploading && (
          <p className="status-text">
            Indexing document (this may take a minute)…
          </p>
        )}
        <div className="doc-list">
          {documents.map((doc) => (
            <button
              key={doc.id}
              type="button"
              className={`doc-item ${doc.id === activeId ? "active" : ""}`}
              onClick={() => selectDoc(doc.id)}
            >
              <div className="name">{doc.filename}</div>
              <div className="meta">{doc.page_count} pages</div>
            </button>
          ))}
        </div>

        {treePreview.length > 0 && (
          <div className="tree-panel">
            <h4>Document index</h4>
            {treePreview.slice(0, 8).map((n) => (
              <div key={n.node_id} className="tree-node" title={n.summary}>
                <span className="id">{n.node_id}</span>
                {n.title}
              </div>
            ))}
          </div>
        )}
      </aside>

      <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
        {error && <div className="error-banner">{error}</div>}
        <Chat
          messages={messages}
          loading={loading}
          onSend={handleSend}
          disabled={!activeId || uploading}
          activeDoc={activeDoc}
        />
      </div>
    </div>
  );
}
