from __future__ import annotations

from collections import defaultdict

from app.models import Chunk, ScoredChunk


def reciprocal_rank_fusion(
    rankings: list[list[ScoredChunk]],
    *,
    k: int = 60,
    limit: int = 16,
) -> list[ScoredChunk]:
    scores: dict[str, float] = defaultdict(float)
    by_id: dict[str, Chunk] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            chunk_id = hit.chunk.chunk_id
            scores[chunk_id] += 1.0 / (k + rank)
            by_id[chunk_id] = hit.chunk
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
    return [
        ScoredChunk(chunk=by_id[chunk_id], score=score, rank=rank, channel="rrf")
        for rank, (chunk_id, score) in enumerate(ordered, start=1)
    ]
