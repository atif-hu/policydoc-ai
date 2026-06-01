"""
LangGraph orchestration for PDF → PageIndex-style document tree.
"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..tree_builder import (
    _detect_sections,
    _enrich_summaries,
    _sections_to_tree,
)


class IndexState(TypedDict, total=False):
    pages: list[dict]
    filename: str
    doc_title: str
    sections: list[dict]
    structure: list[dict]
    doc_description: str


def detect_sections_node(state: IndexState) -> dict:
    return {"sections": _detect_sections(state["pages"])}


def build_tree_node(state: IndexState) -> dict:
    tree = _sections_to_tree(state["sections"], state["doc_title"])
    return {"structure": tree}


def enrich_summaries_node(state: IndexState) -> dict:
    tree = _enrich_summaries(state["structure"], state["doc_title"])
    doc_description = tree[0].pop("doc_description", "") if tree else ""
    return {"structure": tree, "doc_description": doc_description}


def _build_index_graph():
    graph = StateGraph(IndexState)
    graph.add_node("detect_sections", detect_sections_node)
    graph.add_node("build_tree", build_tree_node)
    graph.add_node("enrich_summaries", enrich_summaries_node)

    graph.add_edge(START, "detect_sections")
    graph.add_edge("detect_sections", "build_tree")
    graph.add_edge("build_tree", "enrich_summaries")
    graph.add_edge("enrich_summaries", END)

    return graph.compile()


_index_graph = None


def get_index_graph():
    global _index_graph
    if _index_graph is None:
        _index_graph = _build_index_graph()
    return _index_graph


def run_index_graph(pages: list[dict], filename: str) -> dict[str, Any]:
    doc_title = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
    result = get_index_graph().invoke(
        {
            "pages": pages,
            "filename": filename,
            "doc_title": doc_title,
        }
    )
    return {
        "doc_name": doc_title,
        "doc_description": result.get("doc_description", ""),
        "page_count": len(pages),
        "structure": result.get("structure", []),
        "pages": pages,
    }
