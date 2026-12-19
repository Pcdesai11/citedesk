from __future__ import annotations

import hashlib
import logging
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> np.ndarray: ...


class FastEmbedEmbedder:
    def __init__(self, model_name: str) -> None:
        from fastembed import TextEmbedding

        self.name = f"fastembed:{model_name}"
        self._model = TextEmbedding(model_name=model_name)

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = list(self._model.embed(texts))
        return np.asarray(vectors, dtype=np.float32)


class HashingEmbedder:
    """Deterministic fallback so retrieval still works if model download fails."""

    def __init__(self, dim: int = 384) -> None:
        self.name = f"hashing:{dim}"
        self.dim = dim

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            for token in text.lower().split():
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                out[i, idx] += sign
            norm = np.linalg.norm(out[i])
            if norm:
                out[i] /= norm
        return out


def build_embedder(model_name: str) -> Embedder:
    try:
        embedder = FastEmbedEmbedder(model_name)
        embedder.embed(["citedesk warmup"])
        logger.info("Using embedding backend %s", embedder.name)
        return embedder
    except Exception as exc:  # noqa: BLE001
        logger.warning("FastEmbed unavailable (%s); falling back to hashing embeddings", exc)
        return HashingEmbedder()
