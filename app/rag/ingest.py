"""Index a PDF for document search.

    python -m app.rag.ingest                 # the bundled data/sample.pdf
    python -m app.rag.ingest path/to/my.pdf
"""

import sys
from pathlib import Path

from app.chunking import split_text
from app.config import PROJECT_ROOT
from app.pdf_loader import load_pdf
from app.rag.embeddings import create_embeddings
from app.rag.vectorstore import collection_count, replace_documents

SAMPLE_PDF = PROJECT_ROOT / "data" / "sample.pdf"


def ingest_pdf(path: Path = SAMPLE_PDF) -> int:
    """Replace the indexed document. Returns the number of chunks."""
    chunks = split_text(load_pdf(str(path)), chunk_size=500, overlap=100)
    replace_documents(chunks, create_embeddings(chunks))
    return len(chunks)


def ensure_ingested() -> None:
    """Index the sample PDF on first use, so a new install has documents."""
    if collection_count() == 0:
        ingest_pdf()


if __name__ == "__main__":
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else SAMPLE_PDF
    print(f"Indexed {ingest_pdf(pdf)} chunks from {pdf.name}.")
