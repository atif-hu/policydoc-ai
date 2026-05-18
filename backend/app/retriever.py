"""Vectorless retrieval: LLM reasons over the document tree to select nodes."""

from typing import Any

from .llm import chat_json, chat_text
from .models import ChatResponse, Citation


def _flatten_tree(nodes: list[dict]) -> list[dict]:
    out: list[dict] = []

    def walk(node_list: list[dict]) -> None:
        for n in node_list:
            out.append(n)
            walk(n.get("nodes") or [])

    walk(nodes)
    return out


def _structure_outline(nodes: list[dict], include_summaries: bool = True) -> list[dict]:
    """Compact tree for LLM reasoning (no full text)."""
    outline = []

    def walk(node_list: list[dict], depth: int = 0) -> None:
        for n in node_list:
            entry = {
                "node_id": n["node_id"],
                "title": n["title"],
                "pages": f"{n['start_index']}-{n['end_index']}",
                "depth": depth,
            }
            if include_summaries and n.get("summary"):
                entry["summary"] = n["summary"]
            outline.append(entry)
            children = n.get("nodes") or []
            if children:
                walk(children, depth + 1)

    walk(nodes)
    return outline


def _get_node_by_id(nodes: list[dict], node_id: str) -> dict | None:
    for n in _flatten_tree(nodes):
        if n["node_id"] == node_id:
            return n
    return None


def _node_text(node: dict, pages: list[dict]) -> str:
    if node.get("text"):
        return node["text"]
    start, end = node["start_index"], node["end_index"]
    chunks = [p["content"] for p in pages if start <= p["page"] <= end]
    return "\n\n".join(chunks)


def retrieve_and_answer(
    question: str,
    structure: list[dict],
    pages: list[dict],
    doc_name: str,
) -> ChatResponse:
    outline = _structure_outline(structure)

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
            f"Document: {doc_name}\n\n"
            f"Index:\n{outline}\n\n"
            f"Question: {question}"
        ),
    )

    reasoning = selection.get("reasoning", "")
    selected_ids: list[str] = selection.get("selected_node_ids", [])

    if not selected_ids:
        selected_ids = [outline[-1]["node_id"]] if outline else []

    contexts: list[dict] = []
    citations: list[Citation] = []

    for nid in selected_ids[:5]:
        node = _get_node_by_id(structure, nid)
        if not node:
            continue
        text = _node_text(node, pages)
        contexts.append(
            {
                "node_id": nid,
                "title": node["title"],
                "pages": f"{node['start_index']}-{node['end_index']}",
                "text": text[:12000],
            }
        )
        citations.append(
            Citation(
                node_id=nid,
                title=node["title"],
                pages=f"pp. {node['start_index']}-{node['end_index']}",
            )
        )

    context_block = "\n\n---\n\n".join(
        f"[{c['node_id']}] {c['title']} (pages {c['pages']})\n{c['text']}"
        for c in contexts
    )

    answer = chat_text(
        system=(
            "You answer questions about policy documents using ONLY the provided excerpts. "
            "Be accurate and concise. Cite sources inline as [node_id] or section title. "
            "If the excerpts do not contain enough information, say so clearly."
        ),
        user=(
            f"Document: {doc_name}\n\n"
            f"Excerpts:\n{context_block}\n\n"
            f"Question: {question}\n\n"
            "Provide a clear answer with citations to the relevant sections."
        ),
    )

    return ChatResponse(
        answer=answer,
        citations=citations,
        selected_node_ids=selected_ids,
        reasoning=reasoning,
    )


def tree_preview(structure: list[dict], max_depth: int = 2) -> list[dict[str, Any]]:
    preview = []

    def walk(nodes: list[dict], depth: int) -> None:
        if depth > max_depth:
            return
        for n in nodes:
            preview.append(
                {
                    "node_id": n["node_id"],
                    "title": n["title"],
                    "pages": f"{n['start_index']}-{n['end_index']}",
                    "summary": (n.get("summary") or "")[:200],
                }
            )
            if depth < max_depth:
                walk(n.get("nodes") or [], depth + 1)

    for root in structure:
        preview.append(
            {
                "node_id": root["node_id"],
                "title": root["title"],
                "pages": f"{root['start_index']}-{root['end_index']}",
                "summary": (root.get("summary") or "")[:200],
            }
        )
        walk(root.get("nodes") or [], 1)
    return preview
