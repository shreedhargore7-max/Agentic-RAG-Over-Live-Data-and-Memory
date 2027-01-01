from pathlib import Path
from typing import List, Dict, Any

import chromadb
import numpy as np


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent.parent

CHROMA_PATH = BASE_DIR / "chroma_db"

COLLECTION_NAME = "pdf_documents"


# ---------------------------------------------------------
# CHROMA CLIENT
# ---------------------------------------------------------

def get_chroma_client():
    """
    Create or connect to the persistent ChromaDB client.
    """

    CHROMA_PATH.mkdir(
        parents=True,
        exist_ok=True,
    )

    return chromadb.PersistentClient(
        path=str(CHROMA_PATH)
    )


# ---------------------------------------------------------
# COLLECTION
# ---------------------------------------------------------

def get_collection():
    """
    Get or create the PDF document collection.
    """

    client = get_chroma_client()

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME
    )

    return collection


# ---------------------------------------------------------
# REPLACE DOCUMENTS
# ---------------------------------------------------------

def replace_documents(
    chunks: List[str],
    embeddings: np.ndarray,
) -> None:
    """
    Store the chunks of a document, replacing everything stored before.
    """

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks must match "
            "number of embeddings."
        )

    get_collection()
    get_chroma_client().delete_collection(COLLECTION_NAME)

    get_collection().add(
        ids=[f"chunk_{index}" for index in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings.tolist(),
    )


# ---------------------------------------------------------
# SEARCH
# ---------------------------------------------------------

def search(
    query_embedding: np.ndarray,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """
    Search ChromaDB using a query embedding.
    """

    if query_embedding is None:
        raise ValueError(
            "query_embedding cannot be None."
        )

    collection = get_collection()

    count = collection.count()

    if count == 0:
        return []

    top_k = min(
        max(top_k, 1),
        count,
    )

    results = collection.query(
        query_embeddings=[
            query_embedding.tolist()
        ],
        n_results=top_k,
    )

    documents = results.get(
        "documents",
        [[]],
    )[0]

    distances = results.get(
        "distances",
        [[]],
    )[0]

    ids = results.get(
        "ids",
        [[]],
    )[0]

    output = []

    for index, document in enumerate(
        documents
    ):

        output.append(
            {
                "source": "rag",
                "id": (
                    ids[index]
                    if index < len(ids)
                    else None
                ),
                "content": document,
                "distance": (
                    distances[index]
                    if index < len(distances)
                    else None
                ),
            }
        )

    return output


# ---------------------------------------------------------
# COLLECTION INFO
# ---------------------------------------------------------

def collection_count() -> int:
    """
    Return the number of stored documents.
    """

    collection = get_collection()

    return collection.count()
