"""Build a PageIndex-style hierarchical document tree from PDF pages."""

import re
from typing import Any

from .llm import chat_json

HEADING_PATTERNS = [
    re.compile(r"^(?:\d+\.)+\s+[A-Z].{2,80}$"),
    re.compile(r"^(?:Chapter|Section|Article|Part)\s+\d+", re.I),
    re.compile(r"^[A-Z][A-Z0-9\s\-]{4,60}$"),
    re.compile(r"^\d+\.\s+[A-Z].{2,80}$"),
]


def _looks_like_heading(line: str) -> bool:
    line = line.strip()
    if not line or len(line) > 120:
        return False
    if len(line.split()) > 14:
        return False
    return any(p.match(line) for p in HEADING_PATTERNS)


def _detect_sections(pages: list[dict]) -> list[dict]:
    """Heuristic section boundaries from heading-like lines."""
    sections: list[dict] = []
    current = {"title": "Introduction", "start_page": 1, "text_parts": []}

    for page in pages:
        page_num = page["page"]
        content = page["content"]
        lines = [ln.strip() for ln in content.splitlines() if ln.strip()]

        heading = None
        for line in lines[:8]:
            if _looks_like_heading(line):
                heading = line[:200]
                break

        if heading and page_num > current["start_page"] and current["text_parts"]:
            sections.append(
                {
                    "title": current["title"],
                    "start_page": current["start_page"],
                    "end_page": page_num - 1,
                    "text": "\n\n".join(current["text_parts"]),
                }
            )
            current = {"title": heading, "start_page": page_num, "text_parts": []}

        current["text_parts"].append(content)
        current["end_page"] = page_num

    if current["text_parts"]:
        sections.append(
            {
                "title": current["title"],
                "start_page": current["start_page"],
                "end_page": current.get("end_page", current["start_page"]),
                "text": "\n\n".join(current["text_parts"]),
            }
        )

    if len(sections) <= 1 and len(pages) > 5:
        return _chunk_by_pages(pages, chunk_size=5)
    return sections


def _chunk_by_pages(pages: list[dict], chunk_size: int = 5) -> list[dict]:
    sections = []
    for i in range(0, len(pages), chunk_size):
        chunk = pages[i : i + chunk_size]
        start = chunk[0]["page"]
        end = chunk[-1]["page"]
        text = "\n\n".join(p["content"] for p in chunk)
        sections.append(
            {
                "title": f"Pages {start}–{end}",
                "start_page": start,
                "end_page": end,
                "text": text,
            }
        )
    return sections


def _assign_node_ids(nodes: list[dict], prefix: str = "") -> None:
    for i, node in enumerate(nodes, start=1):
        node_id = f"{prefix}{i:04d}"
        node["node_id"] = node_id
        children = node.get("nodes") or []
        if children:
            _assign_node_ids(children, prefix=node_id)


def _sections_to_tree(sections: list[dict], doc_title: str) -> list[dict]:
    tree = []
    for sec in sections:
        tree.append(
            {
                "title": sec["title"],
                "start_index": sec["start_page"],
                "end_index": sec["end_page"],
                "text": sec["text"][:50000],
                "summary": "",
                "nodes": [],
            }
        )
    root = {
        "title": doc_title,
        "start_index": sections[0]["start_page"] if sections else 1,
        "end_index": sections[-1]["end_page"] if sections else 1,
        "text": "",
        "summary": "",
        "nodes": tree,
    }
    _assign_node_ids([root])
    return [root]


def _enrich_summaries(tree: list[dict], doc_title: str) -> list[dict]:
    """Use LLM to generate section summaries for the tree index."""
    flat = []

    def walk(nodes: list[dict]) -> None:
        for n in nodes:
            flat.append(n)
            walk(n.get("nodes") or [])

    walk(tree)

    sections_for_llm = []
    for n in flat:
        if n.get("nodes"):
            continue
        preview = (n.get("text") or "")[:2500]
        sections_for_llm.append(
            {
                "node_id": n["node_id"],
                "title": n["title"],
                "pages": f"{n['start_index']}-{n['end_index']}",
                "text_preview": preview,
            }
        )

    if not sections_for_llm:
        return tree

    result = chat_json(
        system=(
            "You build document index summaries for vectorless RAG. "
            "Return JSON: {\"doc_description\": \"...\", \"summaries\": "
            "[{\"node_id\": \"...\", \"summary\": \"1-2 sentence summary\"}]}"
        ),
        user=(
            f"Document: {doc_title}\n\n"
            f"Sections:\n{sections_for_llm[:40]}\n\n"
            "Write concise summaries capturing what each section covers."
        ),
    )

    summary_map = {s["node_id"]: s["summary"] for s in result.get("summaries", [])}
    doc_desc = result.get("doc_description", "")

    def apply(nodes: list[dict]) -> None:
        for n in nodes:
            if n["node_id"] in summary_map:
                n["summary"] = summary_map[n["node_id"]]
            apply(n.get("nodes") or [])

    apply(tree)
    tree[0]["doc_description"] = doc_desc
    return tree


def build_document_tree(pages: list[dict], filename: str) -> dict[str, Any]:
    """Full pipeline: pages -> hierarchical tree with summaries."""
    doc_title = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
    sections = _detect_sections(pages)
    tree = _sections_to_tree(sections, doc_title)
    tree = _enrich_summaries(tree, doc_title)
    doc_description = tree[0].pop("doc_description", "") if tree else ""
    return {
        "doc_name": doc_title,
        "doc_description": doc_description,
        "page_count": len(pages),
        "structure": tree,
        "pages": pages,
    }
