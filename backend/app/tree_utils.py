"""Shared helpers for document tree navigation (used by retriever + LangGraph)."""

from __future__ import annotations

from typing import Any


def flatten_tree(nodes: list[dict]) -> list[dict]:
    out: list[dict] = []

    def walk(node_list: list[dict]) -> None:
        for n in node_list:
            out.append(n)
            walk(n.get("nodes") or [])

    walk(nodes)
    return out


def structure_outline(nodes: list[dict], include_summaries: bool = True) -> list[dict]:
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


def get_node_by_id(nodes: list[dict], node_id: str) -> dict | None:
    for n in flatten_tree(nodes):
        if n["node_id"] == node_id:
            return n
    return None


def node_text(node: dict, pages: list[dict]) -> str:
    if node.get("text"):
        return node["text"]
    start, end = node["start_index"], node["end_index"]
    chunks = [p["content"] for p in pages if start <= p["page"] <= end]
    return "\n\n".join(chunks)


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
