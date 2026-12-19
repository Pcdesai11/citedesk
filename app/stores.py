from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

import numpy as np

from app.models import Chunk, ScoredChunk

logger = logging.getLogger(__name__)


class VectorIndex(Protocol):
    name: str

    def reset(self) -> None: ...
    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...
    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]: ...
    def count(self) -> int: ...


class NumpyIndex:
    """Local persistent dense index used when Chroma/Qdrant cannot start."""

    name = "numpy"

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.mkdir(parents=True, exist_ok=True)
        self._chunks: list[Chunk] = []
        self._vectors = np.zeros((0, 1), dtype=np.float32)
        self._load()

    def _meta_path(self) -> Path:
        return self.path / "chunks.json"

    def _vec_path(self) -> Path:
        return self.path / "vectors.npy"

    def _load(self) -> None:
        if self._meta_path().exists() and self._vec_path().exists():
            raw = json.loads(self._meta_path().read_text(encoding="utf-8"))
            self._chunks = [Chunk.model_validate(item) for item in raw]
            self._vectors = np.load(self._vec_path())

    def _save(self) -> None:
        self._meta_path().write_text(
            json.dumps([c.model_dump() for c in self._chunks], indent=2),
            encoding="utf-8",
        )
        np.save(self._vec_path(), self._vectors)

    def reset(self) -> None:
        self._chunks = []
        self._vectors = np.zeros((0, 1), dtype=np.float32)
        for child in self.path.glob("*"):
            child.unlink()

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self._chunks = list(chunks)
        self._vectors = np.asarray(vectors, dtype=np.float32)
        self._save()

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if not self._chunks:
            return []
        query = vector.astype(np.float32)
        query = query / (np.linalg.norm(query) + 1e-9)
        matrix = self._vectors
        norms = np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-9
        sims = (matrix / norms) @ query
        k = min(k, len(self._chunks))
        idxs = np.argpartition(-sims, kth=k - 1)[:k]
        idxs = idxs[np.argsort(-sims[idxs])]
        return [
            ScoredChunk(chunk=self._chunks[i], score=float(sims[i]), rank=rank, channel="dense")
            for rank, i in enumerate(idxs, start=1)
        ]

    def count(self) -> int:
        return len(self._chunks)


class ChromaIndex:
    name = "chroma"

    def __init__(self, path: Path) -> None:
        import chromadb

        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name="citedesk",
            metadata={"hnsw:space": "cosine"},
        )
        self._chunks: dict[str, Chunk] = {}
        self._hydrate()

    def _hydrate(self) -> None:
        if self._collection.count() == 0:
            return
        payload = self._collection.get(include=["documents", "metadatas"])
        for chunk_id, text, meta in zip(
            payload["ids"], payload["documents"], payload["metadatas"], strict=False
        ):
            meta = meta or {}
            self._chunks[chunk_id] = Chunk(
                chunk_id=chunk_id,
                doc_id=str(meta.get("doc_id", "")),
                title=str(meta.get("title", "")),
                section=str(meta.get("section", "")),
                source_path=str(meta.get("source_path", "")),
                text=text or "",
                ordinal=int(meta.get("ordinal", 0)),
            )

    def reset(self) -> None:
        try:
            self._client.delete_collection("citedesk")
        except Exception:  # noqa: BLE001
            pass
        self._collection = self._client.get_or_create_collection(
            name="citedesk",
            metadata={"hnsw:space": "cosine"},
        )
        self._chunks = {}

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self.reset()
        if not chunks:
            return
        self._collection.add(
            ids=[c.chunk_id for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=vectors.astype(float).tolist(),
            metadatas=[
                {
                    "doc_id": c.doc_id,
                    "title": c.title,
                    "section": c.section,
                    "source_path": c.source_path,
                    "ordinal": c.ordinal,
                }
                for c in chunks
            ],
        )
        self._chunks = {c.chunk_id: c for c in chunks}

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[vector.astype(float).tolist()],
            n_results=min(k, self.count()),
            include=["distances", "documents", "metadatas"],
        )
        hits: list[ScoredChunk] = []
        for rank, (chunk_id, distance) in enumerate(
            zip(result["ids"][0], result["distances"][0], strict=False), start=1
        ):
            chunk = self._chunks.get(chunk_id)
            if chunk is None:
                continue
            score = 1.0 - float(distance)
            hits.append(ScoredChunk(chunk=chunk, score=score, rank=rank, channel="dense"))
        return hits

    def count(self) -> int:
        return int(self._collection.count())


class QdrantIndex:
    name = "qdrant"

    def __init__(self, url: str, collection: str, dim: int) -> None:
        from qdrant_client import QdrantClient
        from qdrant_client.http import models as qm

        self._qm = qm
        self.collection = collection
        self._client = QdrantClient(url=url, timeout=10)
        self._dim = dim
        self._chunks: dict[str, Chunk] = {}
        self._ensure(dim)

    def _ensure(self, dim: int) -> None:
        names = [c.name for c in self._client.get_collections().collections]
        if self.collection not in names:
            self._client.create_collection(
                collection_name=self.collection,
                vectors_config=self._qm.VectorParams(size=dim, distance=self._qm.Distance.COSINE),
            )

    def reset(self) -> None:
        self._client.delete_collection(self.collection)
        self._ensure(self._dim)
        self._chunks = {}

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self._dim = int(vectors.shape[1]) if len(vectors) else self._dim
        self.reset()
        if not chunks:
            return
        points = []
        for i, chunk in enumerate(chunks):
            points.append(
                self._qm.PointStruct(
                    id=i + 1,
                    vector=vectors[i].astype(float).tolist(),
                    payload=chunk.model_dump(),
                )
            )
            self._chunks[chunk.chunk_id] = chunk
        self._client.upsert(collection_name=self.collection, points=points)

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        query = vector.astype(float).tolist()
        if hasattr(self._client, "query_points"):
            results = self._client.query_points(
                collection_name=self.collection,
                query=query,
                limit=k,
            ).points
        else:
            results = self._client.search(
                collection_name=self.collection,
                query_vector=query,
                limit=k,
            )
        hits: list[ScoredChunk] = []
        for rank, point in enumerate(results, start=1):
            payload = point.payload or {}
            chunk = Chunk.model_validate(payload)
            hits.append(
                ScoredChunk(chunk=chunk, score=float(point.score), rank=rank, channel="dense")
            )
        return hits

    def count(self) -> int:
        info = self._client.get_collection(self.collection)
        return int(info.points_count or 0)


def build_vector_index(
    *,
    kind: str,
    data_dir: Path,
    qdrant_url: str,
    qdrant_collection: str,
    dim: int,
) -> VectorIndex:
    kind = kind.lower()
    if kind == "numpy":
        logger.info("Using numpy dense index at %s", data_dir / "numpy")
        return NumpyIndex(data_dir / "numpy")
    if kind == "qdrant":
        try:
            index = QdrantIndex(qdrant_url, qdrant_collection, dim)
            logger.info("Using Qdrant at %s", qdrant_url)
            return index
        except Exception as exc:  # noqa: BLE001
            logger.warning("Qdrant unavailable (%s); falling back to Chroma", exc)
    if kind in {"chroma", "qdrant"}:
        try:
            index = ChromaIndex(data_dir / "chroma")
            logger.info("Using ChromaDB at %s", data_dir / "chroma")
            return index
        except Exception as exc:  # noqa: BLE001
            logger.warning("Chroma unavailable (%s); falling back to numpy index", exc)
    return NumpyIndex(data_dir / "numpy")
