from __future__ import annotations

import logging
import time
from typing import Any

from app.citations import (
    citations_from_model,
    groundedness_score,
    strip_unverified_marks,
    verify_citations,
)
from app.config import Settings
from app.embeddings import Embedder, build_embedder
from app.generate import citations_payload, generate_answer, resolve_generator
from app.ingest import document_count, load_chunks
from app.lexical import BM25Index
from app.models import Chunk, IngestResponse, QueryResponse, RetrievalTrace, ScoredChunk
from app.rerank import build_reranker
from app.retrieval import reciprocal_rank_fusion
from app.stores import VectorIndex, build_vector_index

logger = logging.getLogger(__name__)


class CitedeskPipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.embedder: Embedder | None = None
        self.reranker = None
        self.vectors: VectorIndex | None = None
        self.bm25 = BM25Index()
        self.chunks: list[Chunk] = []

    @property
    def bm25_path(self):
        return self.settings.data_dir / "index" / "bm25_chunks.json"

    def startup(self) -> None:
        self.embedder = build_embedder(self.settings.embedding_model)
        probe = self.embedder.embed(["dimension probe"])
        dim = int(probe.shape[1])
        self.vectors = build_vector_index(
            kind=self.settings.vector_store,
            data_dir=self.settings.data_dir,
            qdrant_url=self.settings.qdrant_url,
            qdrant_collection=self.settings.qdrant_collection,
            dim=dim,
        )
        self.reranker = build_reranker(self.settings.rerank_model)
        loaded = self.bm25.load(self.bm25_path)
        if loaded:
            self.chunks = list(self.bm25.chunks)
        if self.settings.auto_ingest and (not loaded or self.vectors.count() == 0):
            self.ingest()

    def ingest(self) -> IngestResponse:
        assert self.embedder is not None and self.vectors is not None
        chunks = load_chunks(self.settings)
        if not chunks:
            raise RuntimeError(f"No documents found in {self.settings.corpus_dir}")
        vectors = self.embedder.embed(
            [f"{chunk.title}\n{chunk.section}\n{chunk.text}" for chunk in chunks]
        )
        self.vectors.upsert(chunks, vectors)
        self.bm25.build(chunks)
        self.bm25.save(self.bm25_path)
        self.chunks = chunks
        return IngestResponse(
            documents=document_count(chunks),
            chunks=len(chunks),
            vector_store=self.vectors.name,
            embedding_model=self.embedder.name,
        )

    def retrieve(self, question: str, top_k: int | None = None) -> RetrievalTrace:
        assert self.embedder is not None and self.vectors is not None and self.reranker is not None
        query_vec = self.embedder.embed([question])[0]
        dense = self.vectors.search(query_vec, self.settings.top_k_dense)
        lexical = self.bm25.search(question, self.settings.top_k_bm25)
        fused = reciprocal_rank_fusion(
            [dense, lexical],
            limit=self.settings.top_k_fused,
        )
        k = top_k or self.settings.top_k_rerank
        reranked = self.reranker.rerank(question, fused, k)
        return RetrievalTrace(dense=dense, bm25=lexical, fused=fused, reranked=reranked)

    async def query(
        self,
        question: str,
        *,
        top_k: int | None = None,
        include_trace: bool = True,
    ) -> QueryResponse:
        timings: dict[str, float] = {}
        t0 = time.perf_counter()
        trace = self.retrieve(question, top_k=top_k)
        timings["retrieve_ms"] = (time.perf_counter() - t0) * 1000

        evidence = list(trace.reranked[: max(3, self.settings.top_k_rerank)])
        if not evidence:
            evidence = trace.fused[:3]

        t1 = time.perf_counter()
        generator, raw = await generate_answer(self.settings, question, evidence)
        timings["generate_ms"] = (time.perf_counter() - t1) * 1000

        t2 = time.perf_counter()
        citations = citations_from_model(citations_payload(raw), evidence)
        citations = verify_citations(citations, evidence)
        score = groundedness_score(citations)
        insufficient = bool(raw.get("insufficient_evidence")) or not evidence
        answer = str(raw.get("answer") or "").strip()
        if citations and score < 1:
            answer = strip_unverified_marks(answer, citations)
        grounded = (not insufficient) and bool(citations) and score >= 0.99
        if citations and score < 0.5:
            grounded = False
            answer = (
                answer
                + "\n\nCitedesk withheld unverified citations. Treat remaining claims as unconfirmed."
            ).strip()
        timings["verify_ms"] = (time.perf_counter() - t2) * 1000
        timings["total_ms"] = (time.perf_counter() - t0) * 1000

        return QueryResponse(
            question=question,
            answer=answer or "I could not produce a grounded answer from the company documents.",
            grounded=grounded,
            insufficient_evidence=insufficient,
            citations=citations,
            groundedness=round(score, 3),
            generator=generator,
            retrieval=trace if include_trace else None,
            latency_ms={key: round(value, 1) for key, value in timings.items()},
        )

    def stats(self) -> dict[str, Any]:
        return {
            "chunks": len(self.chunks),
            "documents": document_count(self.chunks),
            "vector_store": self.vectors.name if self.vectors else "uninitialized",
            "generator": resolve_generator(self.settings),
            "embedding_backend": self.embedder.name if self.embedder else "uninitialized",
            "rerank_backend": getattr(self.reranker, "name", "uninitialized"),
        }
