from __future__ import annotations

import logging
from pathlib import Path

from app.chunking import chunk_document, discover_documents, read_document
from app.config import Settings
from app.models import Chunk

logger = logging.getLogger(__name__)


def load_chunks(settings: Settings) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in discover_documents(settings.corpus_dir):
        rel = path.relative_to(settings.corpus_dir)
        doc_id = str(rel.with_suffix("")).replace("\\", "/")
        text = read_document(path)
        doc_chunks = chunk_document(
            path=path,
            text=text,
            doc_id=doc_id,
            chunk_size=settings.chunk_size,
            overlap=settings.chunk_overlap,
        )
        logger.info("Chunked %s into %s pieces", doc_id, len(doc_chunks))
        chunks.extend(doc_chunks)
    return chunks


def document_count(chunks: list[Chunk]) -> int:
    return len({chunk.doc_id for chunk in chunks})
