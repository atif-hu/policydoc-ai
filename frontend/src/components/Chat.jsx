import { useState } from "react";
import ReactMarkdown from "react-markdown";
import ThemeToggle from "./ThemeToggle";

export default function Chat({
  messages,
  loading,
  onSend,
  disabled,
  activeDoc,
}) {
  const [input, setInput] = useState("");

  const submit = () => {
    const q = input.trim();
    if (!q || loading || disabled) return;
    onSend(q);
    setInput("");
  };

  const handleKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <div className="main">
      <header className="chat-header">
        <div className="chat-header-text">
          <h2>{activeDoc ? activeDoc.filename : "PolicyDoc AI"}</h2>
          <p>
            {activeDoc
              ? `${activeDoc.page_count} pages · Vectorless PageIndex RAG`
              : "Upload a policy PDF to start"}
          </p>
        </div>
        <div className="theme-toggle-mobile">
          <ThemeToggle />
        </div>
      </header>

      <div className="messages">
        {messages.length === 0 && !loading && (
          <div className="empty-state">
            <img
              className="empty-state-logo"
              src="/policydocAI-logo.png"
              alt=""
            />
            <h3>Ask anything about your policy document</h3>
            <p>
              No vector database — the LLM reasons over a hierarchical document
              tree to find relevant sections.
            </p>
            <div className="flow-diagram">{`PDF upload
↓
PageIndex tree (sections, summaries, pages)
↓
Your question
↓
LLM selects relevant node IDs
↓
Answer + citations`}</div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`message ${msg.role}`}>
            <div className="bubble">
              {msg.role === "assistant" ? (
                <ReactMarkdown>{msg.content}</ReactMarkdown>
              ) : (
                <p>{msg.content}</p>
              )}
              {msg.reasoning && (
                <div className="reasoning">
                  <strong>Tree navigation</strong>
                  {msg.reasoning}
                </div>
              )}
              {msg.citations?.length > 0 && (
                <div className="citations">
                  {msg.citations.map((c) => (
                    <span key={c.node_id} className="citation-chip">
                      [{c.node_id}]
                      <span>
                        {c.title} · {c.pages}
                      </span>
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="message assistant">
            <div className="bubble">
              <div className="typing">
                <span />
                <span />
                <span />
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="input-area">
        <div className="input-row">
          <textarea
            rows={1}
            placeholder={
              disabled
                ? "Upload a document first…"
                : "e.g. What is the leave policy for part-time staff?"
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKey}
            disabled={disabled || loading}
          />
          <button
            className="send-btn"
            onClick={submit}
            disabled={disabled || loading || !input.trim()}
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
