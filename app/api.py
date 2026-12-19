from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.evaluate import run_eval
from app.models import HealthResponse, IngestResponse, QueryRequest, QueryResponse

router = APIRouter()


def _pipeline(request: Request):
    from app.main import ensure_pipeline

    return ensure_pipeline(request.app)


@router.get("/api/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    stats = _pipeline(request).stats()
    status = "ok" if stats["chunks"] else "degraded"
    return HealthResponse(status=status, **stats)


@router.post("/api/ingest", response_model=IngestResponse)
def ingest(request: Request) -> IngestResponse:
    try:
        return _pipeline(request).ingest()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/api/query", response_model=QueryResponse)
async def query(payload: QueryRequest, request: Request) -> QueryResponse:
    pipeline = _pipeline(request)
    if not pipeline.chunks:
        raise HTTPException(status_code=409, detail="Index is empty. POST /api/ingest first.")
    return await pipeline.query(
        payload.question,
        top_k=payload.top_k,
        include_trace=payload.include_trace,
    )


@router.get("/api/documents")
def documents(request: Request) -> dict:
    pipeline = _pipeline(request)
    docs: dict[str, dict] = {}
    for chunk in pipeline.chunks:
        entry = docs.setdefault(
            chunk.doc_id,
            {
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "source_path": chunk.source_path,
                "chunks": 0,
            },
        )
        entry["chunks"] += 1
    return {"documents": list(docs.values())}


@router.post("/api/eval")
async def evaluate(request: Request) -> dict:
    return await run_eval(_pipeline(request))
