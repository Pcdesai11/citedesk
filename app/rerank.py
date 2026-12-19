from __future__ import annotations

import logging

from app.models import ScoredChunk
from app.textutil import tokenize

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self.name = f"fastembed-rerank:{model_name}"
        self._model = TextCrossEncoder(model_name=model_name)

    def rerank(self, query: str, hits: list[ScoredChunk], k: int) -> list[ScoredChunk]:
        if not hits:
            return []
        documents = [f"{hit.chunk.title}. {hit.chunk.section}. {hit.chunk.text}" for hit in hits]
        scores = list(self._model.rerank(query, documents))
        paired = list(zip(hits, scores, strict=False))
        paired.sort(key=lambda item: float(item[1]), reverse=True)
        out: list[ScoredChunk] = []
        for rank, (hit, score) in enumerate(paired[:k], start=1):
            out.append(
                ScoredChunk(
                    chunk=hit.chunk,
                    score=float(score),
                    rank=rank,
                    channel="rerank",
                )
            )
        return out


class LexicalReranker:
    """Overlap + original fusion score. Used if the cross-encoder cannot load."""

    name = "lexical-overlap"

    def rerank(self, query: str, hits: list[ScoredChunk], k: int) -> list[ScoredChunk]:
        q = set(tokenize(query))
        rescored: list[ScoredChunk] = []
        for hit in hits:
            tokens = set(tokenize(hit.chunk.text))
            overlap = len(q & tokens) / (len(q) or 1)
            score = 0.7 * overlap + 0.3 * float(hit.score)
            rescored.append(
                ScoredChunk(chunk=hit.chunk, score=score, channel="rerank")
            )
        rescored.sort(key=lambda item: item.score, reverse=True)
        for rank, hit in enumerate(rescored[:k], start=1):
            hit.rank = rank
        return rescored[:k]


def build_reranker(model_name: str):
    try:
        reranker = CrossEncoderReranker(model_name)
        reranker.rerank("warmup", [], 1)
        logger.info("Using reranker %s", reranker.name)
        return reranker
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cross-encoder unavailable (%s); using lexical reranker", exc)
        return LexicalReranker()
