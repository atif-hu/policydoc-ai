# PolicyDoc AI

**Vectorless RAG assistant for long policy documents** — inspired by [PageIndex](https://github.com/VectifyAI/PageIndex). No vector database, no chunk embeddings. An LLM reasons over a hierarchical document tree (section titles, summaries, page ranges, node IDs) to find relevant content and answer with citations.

## Architecture

```
User uploads PDF
        │
        ▼
PDF parser (PyMuPDF)
        │
        ▼
Hierarchical document tree
  (section title, summary, page range, node_id, text)
        │
        ▼
User asks a question
        │
        ▼
LangGraph RAG pipeline
  prepare_outline → select_nodes → extract_context → generate_answer
        │
        ▼
Final LLM answer + citations
        │
        ▼
React chat UI
```

## Quick start

### 1. Prerequisites

- Python 3.10+
- Node.js 18+
- [OpenAI API key](https://platform.openai.com/api-keys)

### 2. Configure

```bash
cd policydoc-ai
copy .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...
```

### 3. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
python main.py
```

API runs at http://127.0.0.1:8000 — docs at http://127.0.0.1:8000/docs

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

### 5. Try it

1. Upload any public policy PDF (university handbook, employee policy, government doc).
2. Wait for indexing (builds tree + LLM summaries).
3. Ask questions like:
   - *What is the grievance procedure?*
   - *How many vacation days do new employees get?*
   - *What are the remote work requirements?*

## LangGraph orchestration

Both **indexing** and **Q&A** run as [LangGraph](https://langchain-ai.github.io/langgraph/) state machines (no vector DB):

| Graph | Steps |
|-------|--------|
| **Index** | `detect_sections` → `build_tree` → `enrich_summaries` |
| **RAG** | `prepare_outline` → `select_nodes` → `extract_context` → `generate_answer` |

View the RAG graph as Mermaid: `GET http://127.0.0.1:8000/api/graph/rag`

## Project structure

```
policydoc-ai/
├── backend/
│   ├── main.py              # FastAPI routes
│   └── app/
│       ├── graph/
│       │   ├── rag_graph.py   # LangGraph Q&A pipeline
│       │   └── index_graph.py # LangGraph indexing pipeline
│       ├── pdf_parser.py    # PyMuPDF page extraction
│       ├── tree_builder.py  # Section heuristics (used by index graph)
│       ├── retriever.py     # Entry → rag_graph
│       └── storage.py       # JSON document store
├── frontend/
│   └── src/                 # React chat UI
└── .env.example
```

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health + LLM config status |
| POST | `/api/upload` | Upload & index PDF |
| GET | `/api/documents` | List indexed documents |
| POST | `/api/chat` | Ask a question |
| GET | `/api/documents/{id}/tree` | View document tree |

## How it differs from classic RAG

| Classic vector RAG | PolicyDoc AI (PageIndex-style) |
|--------------------|----------------------------------|
| Chunk + embed text | Preserve document hierarchy |
| Similarity search | LLM reasons over tree index |
| Opaque scores | Explainable node selection |
| Vector DB required | JSON tree + LLM only |

## Tips for demos

- Use text-based PDFs (not scanned images) for best results.
- University policies, employee handbooks, and API docs work well.
- Larger PDFs take longer to index (multiple LLM calls for summaries).

## Optional: official PageIndex package

This project implements the same *pattern* as [VectifyAI/PageIndex](https://github.com/VectifyAI/PageIndex) in a self-contained stack. For production-grade tree building on complex PDFs, you can swap `tree_builder.py` for the official SDK:

```bash
pip install pageindex
```

## License

MIT — demo/educational use.

## Deploy on AWS EC2

See **[deploy/DEPLOY-EC2.md](deploy/DEPLOY-EC2.md)** for step-by-step EC2 launch, security group, SSH, and one-command setup (`deploy/setup-ec2.sh`).
