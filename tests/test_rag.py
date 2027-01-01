from app.rag.ingest import ingest_pdf
from app.rag.rag_tool import search_rag
from app.rag.vectorstore import collection_count, replace_documents
from tests.conftest import word_vectors


def test_sample_pdf_is_indexed_on_first_search():
    assert collection_count() == 0
    results = search_rag("What is the primary technical risk?", top_k=3)
    assert collection_count() > 0
    assert any("database connection" in item["content"] for item in results)


def test_new_document_replaces_the_old_one():
    ingest_pdf()
    chunks = ["Project Y is about solar panels."]
    replace_documents(chunks, word_vectors(chunks))
    assert collection_count() == 1
    assert search_rag("database connection")[0]["content"] == chunks[0]


def test_empty_query():
    assert search_rag("  ") == []
