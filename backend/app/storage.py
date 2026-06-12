from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from .config import INDEX_DIR, UPLOAD_DIR
from .models import DocumentMeta


def save_upload(filename: str, content: bytes) -> Path:
    doc_id = str(uuid.uuid4())
    safe_name = f"{doc_id}_{filename}"
    path = UPLOAD_DIR / safe_name
    path.write_bytes(content)
    return path


def save_index(doc_id: str, index_data: dict[str, Any]) -> None:
    path = INDEX_DIR / f"{doc_id}.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)


def load_index(doc_id: str) -> dict[str, Any] | None:
    path = INDEX_DIR / f"{doc_id}.json"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def list_documents() -> list[DocumentMeta]:
    docs: list[DocumentMeta] = []
    for path in INDEX_DIR.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        docs.append(
            DocumentMeta(
                id=path.stem,
                filename=data.get("filename", "unknown.pdf"),
                page_count=data.get("page_count", 0),
                doc_description=data.get("doc_description", ""),
                status="ready",
            )
        )
    return sorted(docs, key=lambda d: d.filename)


def doc_id_from_upload_path(upload_path: Path) -> str:
    return upload_path.name.split("_", 1)[0]
