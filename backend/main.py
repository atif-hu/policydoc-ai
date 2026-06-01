import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import cors_origin_list, settings
from app.models import ChatRequest, ChatResponse, DocumentMeta, UploadResponse
from app.pdf_parser import extract_pages
from app.retriever import retrieve_and_answer, tree_preview
from app.storage import list_documents, load_index, save_index, save_upload
from app.tree_builder import build_document_tree

app = FastAPI(
    title="PolicyDoc AI",
    description="Vectorless RAG assistant for long policy documents (PageIndex-style)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origin_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_configured": bool(settings.openai_api_key),
        "model": settings.openai_model,
        "orchestration": "langgraph",
    }


@app.get("/api/graph/rag")
def rag_graph_info():
    """LangGraph RAG pipeline structure (Mermaid diagram)."""
    from app.graph.rag_graph import get_rag_graph_mermaid

    return {"mermaid": get_rag_graph_mermaid()}


@app.get("/api/documents", response_model=list[DocumentMeta])
def get_documents():
    return list_documents()


@app.get("/api/documents/{document_id}")
def get_document(document_id: str):
    data = load_index(document_id)
    if not data:
        raise HTTPException(404, "Document not found")
    return {
        "document": DocumentMeta(
            id=document_id,
            filename=data.get("filename", ""),
            page_count=data.get("page_count", 0),
            doc_description=data.get("doc_description", ""),
        ),
        "tree_preview": tree_preview(data.get("structure", [])),
    }


@app.get("/api/documents/{document_id}/tree")
def get_tree(document_id: str):
    data = load_index(document_id)
    if not data:
        raise HTTPException(404, "Document not found")

    def strip_text(nodes: list) -> list:
        out = []
        for n in nodes:
            entry = {
                "node_id": n["node_id"],
                "title": n["title"],
                "start_index": n["start_index"],
                "end_index": n["end_index"],
                "summary": n.get("summary", ""),
                "nodes": strip_text(n.get("nodes") or []),
            }
            out.append(entry)
        return out

    return {"structure": strip_text(data.get("structure", []))}


@app.post("/api/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported")

    if not settings.openai_api_key:
        raise HTTPException(
            503,
            "OPENAI_API_KEY is required for indexing. Set it in .env at project root.",
        )

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 50MB)")

    upload_path = save_upload(file.filename, content)
    doc_id = upload_path.name.split("_", 1)[0]

    try:
        pages = extract_pages(upload_path)
        if not pages or not any(p["content"] for p in pages):
            raise HTTPException(400, "Could not extract text from PDF (scanned PDFs may need OCR)")

        index_data = build_document_tree(pages, file.filename)
        index_data["id"] = doc_id
        index_data["filename"] = file.filename
        save_index(doc_id, index_data)
    except ValueError as e:
        raise HTTPException(503, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"Indexing failed: {e}") from e

    return UploadResponse(
        document=DocumentMeta(
            id=doc_id,
            filename=file.filename,
            page_count=index_data["page_count"],
            doc_description=index_data.get("doc_description", ""),
            status="ready",
        ),
        tree_preview=tree_preview(index_data["structure"]),
    )


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    if not settings.openai_api_key:
        raise HTTPException(503, "OPENAI_API_KEY is required for chat.")

    data = load_index(request.document_id)
    if not data:
        raise HTTPException(404, "Document not found")

    try:
        return retrieve_and_answer(
            question=request.question,
            structure=data.get("structure", []),
            pages=data.get("pages", []),
            doc_name=data.get("doc_name", data.get("filename", "Document")),
        )
    except ValueError as e:
        raise HTTPException(503, str(e)) from e


@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str):
    from app.config import INDEX_DIR, UPLOAD_DIR

    index_path = INDEX_DIR / f"{document_id}.json"
    if not index_path.exists():
        raise HTTPException(404, "Document not found")
    index_path.unlink()
    for p in UPLOAD_DIR.glob(f"{document_id}_*"):
        p.unlink()
    return {"deleted": document_id}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=settings.backend_port, reload=True)
