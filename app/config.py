import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ON_VERCEL = bool(os.getenv("VERCEL"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    host: str = Field(default="0.0.0.0", alias="CITEDESK_HOST")
    port: int = Field(default=8090, alias="CITEDESK_PORT")
    corpus_dir: Path = Field(default=PROJECT_ROOT / "corpus", alias="CITEDESK_CORPUS_DIR")
    data_dir: Path = Field(default=PROJECT_ROOT / "data", alias="CITEDESK_DATA_DIR")
    auto_ingest: bool = Field(default=True, alias="CITEDESK_AUTO_INGEST")

    vector_store: str = Field(
        default="numpy" if ON_VERCEL else "chroma",
        alias="CITEDESK_VECTOR_STORE",
    )
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_collection: str = Field(default="citedesk", alias="QDRANT_COLLECTION")

    llm_provider: str = Field(default="auto", alias="CITEDESK_LLM_PROVIDER")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", alias="CITEDESK_OPENAI_MODEL")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-sonnet-4-5", alias="CITEDESK_ANTHROPIC_MODEL")

    embedding_model: str = Field(
        default="BAAI/bge-small-en-v1.5", alias="CITEDESK_EMBEDDING_MODEL"
    )
    rerank_model: str = Field(
        default="Xenova/ms-marco-MiniLM-L-6-v2", alias="CITEDESK_RERANK_MODEL"
    )

    top_k_dense: int = Field(default=12, alias="CITEDESK_TOP_K_DENSE")
    top_k_bm25: int = Field(default=12, alias="CITEDESK_TOP_K_BM25")
    top_k_fused: int = Field(default=16, alias="CITEDESK_TOP_K_FUSED")
    top_k_rerank: int = Field(default=6, alias="CITEDESK_TOP_K_RERANK")
    chunk_size: int = Field(default=700, alias="CITEDESK_CHUNK_SIZE")
    chunk_overlap: int = Field(default=120, alias="CITEDESK_CHUNK_OVERLAP")
    min_rerank_score: float = Field(default=0.02, alias="CITEDESK_MIN_RERANK_SCORE")

    def resolve_paths(self) -> None:
        if not self.corpus_dir.is_absolute():
            self.corpus_dir = PROJECT_ROOT / self.corpus_dir
        if ON_VERCEL:
            # Vercel Functions can only write under /tmp.
            self.data_dir = Path("/tmp/citedesk")
            os.environ.setdefault("FASTEMBED_CACHE_PATH", "/tmp/fastembed_cache")
            os.environ.setdefault("HF_HOME", "/tmp/huggingface")
        elif not self.data_dir.is_absolute():
            self.data_dir = PROJECT_ROOT / self.data_dir


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.resolve_paths()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
