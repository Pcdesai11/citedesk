from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    section: str
    source_path: str
    text: str
    ordinal: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScoredChunk(BaseModel):
    chunk: Chunk
    score: float
    rank: int | None = None
    channel: str | None = None


class RetrievalTrace(BaseModel):
    dense: list[ScoredChunk] = Field(default_factory=list)
    bm25: list[ScoredChunk] = Field(default_factory=list)
    fused: list[ScoredChunk] = Field(default_factory=list)
    reranked: list[ScoredChunk] = Field(default_factory=list)


class Citation(BaseModel):
    cite_id: str
    chunk_id: str
    doc_id: str
    title: str
    section: str
    quote: str
    claim: str = ""
    verified: bool = False
    verification_note: str = ""


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    include_trace: bool = True


class QueryResponse(BaseModel):
    question: str
    answer: str
    grounded: bool
    insufficient_evidence: bool
    citations: list[Citation]
    groundedness: float
    generator: str
    retrieval: RetrievalTrace | None = None
    latency_ms: dict[str, float] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    vector_store: str
    embedding_model: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    chunks: int
    documents: int
    vector_store: str
    generator: str
    embedding_backend: str
    rerank_backend: str
