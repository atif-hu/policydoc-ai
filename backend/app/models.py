from typing import Any

from pydantic import BaseModel, Field


class DocumentMeta(BaseModel):
    id: str
    filename: str
    page_count: int
    doc_description: str = ""
    status: str = "ready"


class TreeNode(BaseModel):
    title: str
    node_id: str
    start_index: int
    end_index: int
    summary: str = ""
    text: str = ""
    nodes: list["TreeNode"] = Field(default_factory=list)


class ChatRequest(BaseModel):
    document_id: str
    question: str


class Citation(BaseModel):
    node_id: str
    title: str
    pages: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    selected_node_ids: list[str]
    reasoning: str = ""


class UploadResponse(BaseModel):
    document: DocumentMeta
    tree_preview: list[dict[str, Any]]
