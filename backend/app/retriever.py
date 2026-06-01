"""Vectorless retrieval entrypoint — delegates to LangGraph RAG pipeline."""

from .graph.rag_graph import run_rag_graph
from .models import ChatResponse
from .tree_utils import tree_preview

__all__ = ["retrieve_and_answer", "tree_preview"]


def retrieve_and_answer(
    question: str,
    structure: list[dict],
    pages: list[dict],
    doc_name: str,
) -> ChatResponse:
    return run_rag_graph(
        question=question,
        structure=structure,
        pages=pages,
        doc_name=doc_name,
    )
