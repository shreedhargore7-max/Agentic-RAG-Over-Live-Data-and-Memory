from typing import List, Dict, Any

from app.rag.rag_tool import search_rag


# =========================================================
# PROJECT RAG SEARCH
# =========================================================

def search_project_rag(
    query: str,
    top_k: int = 3,
    project_name: str = "",
) -> List[Dict[str, Any]]:
    """
    Search the project PDF using the RAG pipeline.

    Args:
        query:
            Question to search for.

        top_k:
            Number of relevant chunks to retrieve.

        project_name:
            Project name associated with the query.

    Returns:
        List of normalized RAG evidence items.
    """

    # -----------------------------------------------------
    # VALIDATE QUERY
    # -----------------------------------------------------

    if not query or not query.strip():
        return []

    # -----------------------------------------------------
    # BUILD SEARCH QUERY
    # -----------------------------------------------------

    search_query = query.strip()

    if project_name and project_name.strip():

        search_query = (
            f"{project_name.strip()}: "
            f"{search_query}"
        )

    # -----------------------------------------------------
    # SEARCH RAG
    # -----------------------------------------------------

    results = search_rag(
        search_query,
        top_k=top_k,
    )

    # -----------------------------------------------------
    # VALIDATE RESULTS
    # -----------------------------------------------------

    if not isinstance(
        results,
        list,
    ):
        return []

    # -----------------------------------------------------
    # NORMALIZE RESULTS
    # -----------------------------------------------------

    normalized_results: List[
        Dict[str, Any]
    ] = []

    for result in results:

        if not isinstance(
            result,
            dict,
        ):
            continue

        normalized_results.append(
            {
                "source": "rag",
                "project_name": project_name,
                "question": query,
                "id": result.get("id"),
                "content": result.get(
                    "content",
                    "",
                ),
                "distance": result.get(
                    "distance"
                ),
            }
        )

    return normalized_results
