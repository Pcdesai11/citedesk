from __future__ import annotations

import json
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.models import Chunk, ScoredChunk
from app.textutil import bm25_tokens


class BM25Index:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._bm25: BM25Okapi | None = None
        self._corpus_tokens: list[list[str]] = []

    def build(self, chunks: list[Chunk]) -> None:
        self.chunks = list(chunks)
        self._corpus_tokens = [
            bm25_tokens(f"{chunk.section} {chunk.text}") or ["_empty_"]
            for chunk in self.chunks
        ]
        self._bm25 = BM25Okapi(self._corpus_tokens) if self.chunks else None

    def search(self, query: str, k: int) -> list[ScoredChunk]:
        if not self._bm25 or not self.chunks:
            return []
        scores = self._bm25.get_scores(bm25_tokens(query) or ["_empty_"])
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        hits: list[ScoredChunk] = []
        for rank, idx in enumerate(ranked, start=1):
            if scores[idx] <= 0:
                continue
            hits.append(
                ScoredChunk(
                    chunk=self.chunks[idx],
                    score=float(scores[idx]),
                    rank=rank,
                    channel="bm25",
                )
            )
        return hits

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps([c.model_dump() for c in self.chunks], indent=2),
            encoding="utf-8",
        )

    def load(self, path: Path) -> bool:
        if not path.exists():
            return False
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.build([Chunk.model_validate(item) for item in raw])
        return True
