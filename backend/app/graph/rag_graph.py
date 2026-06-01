"""
LangGraph orchestration for vectorless PageIndex-style RAG.

Graph flow:
  prepare_outline → select_nodes → extract_context → generate_answer
"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..llm import chat_json, chat_text
from ..models import ChatResponse, Citation
from ..tree_utils import get_node_by_id, node_text, structure_outline


class RAGState(TypedDict, total=False):
    question: str
    structure: list[dict]
    pages: list[dict]
    doc_name: str
    outline: list[dict]
    reasoning: str
    selected_node_ids: list[str]
    contexts: list[dict]
    citations: list[dict]
    answer: str


def prepare_outline(state: RAGState) -> dict:
    return {"outline": structure_outline(state["structure"])}


def select_nodes(state: RAGState) -> dict:
    outline = state["outline"]
    selection = chat_json(
        system=(
            "You are a document retrieval expert using vectorless, reasoning-based search. "
            "Given a hierarchical document index (like a smart table of contents), "
            "select the node_ids most relevant to answer the user's question. "
            "Reason step-by-step, then return JSON:\n"
            "{\n"
            '  "reasoning": "brief explanation of navigation path",\n'
            '  "selected_node_ids": ["00010001", "00010002"]\n'
            "}\n"
            "Pick 1-5 leaf or near-leaf sections. Prefer specific sections over the root."
        ),
        user=(
            f"Document: {state['doc_name']}\n\n"
            f"Index:\n{outline}\n\n"
            f"Question: {state['question']}"
        ),
    )
    reasoning = selection.get("reasoning", "")
    selected_ids: list[str] = selection.get("selected_node_ids", [])
    if not selected_ids and outline:
        selected_ids = [outline[-1]["node_id"]]
    return {
        "reasoning": reasoning,
        "selected_node_ids": selected_ids[:5],
    }


def extract_context(state: RAGState) -> dict:
    structure = state["structure"]
    pages = state["pages"]
    contexts: list[dict] = []
    citations: list[dict] = []

    for nid in state.get("selected_node_ids", []):
        node = get_node_by_id(structure, nid)
        if not node:
            continue
        text = node_text(node, pages)
        contexts.append(
            {
                "node_id": nid,
                "title": node["title"],
                "pages": f"{node['start_index']}-{node['end_index']}",
                "text": text[:12000],
            }
        )
        citations.append(
            {
                "node_id": nid,
                "title": node["title"],
                "pages": f"pp. {node['start_index']}-{node['end_index']}",
            }
        )

    return {"contexts": contexts, "citations": citations}


def generate_answer(state: RAGState) -> dict:
    context_block = "\n\n---\n\n".join(
        f"[{c['node_id']}] {c['title']} (pages {c['pages']})\n{c['text']}"
        for c in state.get("contexts", [])
    )
    if not context_block.strip():
        return {
            "answer": (
                "I could not find relevant sections in the document index for this question. "
                "Try rephrasing or asking about a topic that appears in the table of contents."
            )
        }

    answer = chat_text(
        system=(
            "You answer questions about policy documents using ONLY the provided excerpts. "
            "Be accurate and concise. Cite sources inline as [node_id] or section title. "
            "If the excerpts do not contain enough information, say so clearly."
        ),
        user=(
            f"Document: {state['doc_name']}\n\n"
            f"Excerpts:\n{context_block}\n\n"
            f"Question: {state['question']}\n\n"
            "Provide a clear answer with citations to the relevant sections."
        ),
    )
    return {"answer": answer}


def _build_rag_graph():
    graph = StateGraph(RAGState)
    graph.add_node("prepare_outline", prepare_outline)
    graph.add_node("select_nodes", select_nodes)
    graph.add_node("extract_context", extract_context)
    graph.add_node("generate_answer", generate_answer)

    graph.add_edge(START, "prepare_outline")
    graph.add_edge("prepare_outline", "select_nodes")
    graph.add_edge("select_nodes", "extract_context")
    graph.add_edge("extract_context", "generate_answer")
    graph.add_edge("generate_answer", END)

    return graph.compile()


_rag_graph = None


def get_rag_graph():
    global _rag_graph
    if _rag_graph is None:
        _rag_graph = _build_rag_graph()
    return _rag_graph


def run_rag_graph(
    question: str,
    structure: list[dict],
    pages: list[dict],
    doc_name: str,
) -> ChatResponse:
    result = get_rag_graph().invoke(
        {
            "question": question,
            "structure": structure,
            "pages": pages,
            "doc_name": doc_name,
        }
    )
    return ChatResponse(
        answer=result.get("answer", ""),
        citations=[Citation(**c) for c in result.get("citations", [])],
        selected_node_ids=result.get("selected_node_ids", []),
        reasoning=result.get("reasoning", ""),
    )


def get_rag_graph_mermaid() -> str:
    return get_rag_graph().get_graph().draw_mermaid()
