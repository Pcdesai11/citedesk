from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.config import get_settings
from app.pipeline import CitedeskPipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
STATIC_DIR = Path(__file__).resolve().parent / "static"


def ensure_pipeline(app: FastAPI) -> CitedeskPipeline:
    pipeline = getattr(app.state, "pipeline", None)
    if pipeline is None:
        settings = get_settings()
        pipeline = CitedeskPipeline(settings)
        pipeline.startup()
        app.state.pipeline = pipeline
    return pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Local/Docker warm the index at boot. On Vercel, boot stays cheap and the
    # first request downloads models into /tmp and builds the index.
    if not os.getenv("VERCEL"):
        ensure_pipeline(app)
    yield


app = FastAPI(
    title="Citedesk",
    description="Hybrid RAG over internal documents with verified citations.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
