"""Document search: question -> embedding -> ChromaDB -> relevant chunks."""

from typing import Any, Dict, List

from app.rag.embeddings import create_query_embedding
from app.rag.ingest import ensure_ingested
from app.rag.vectorstore import search


def search_rag(query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    if not query or not query.strip():
        return []
    ensure_ingested()
    return [
        {
            "source": "rag",
            "id": result.get("id"),
            "content": result["content"],
            "distance": result.get("distance"),
        }
        for result in search(create_query_embedding(query.strip()), top_k=top_k)
        if result.get("content")
    ]
