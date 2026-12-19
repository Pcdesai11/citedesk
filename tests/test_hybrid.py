from app.lexical import BM25Index
from app.models import Chunk
from app.retrieval import reciprocal_rank_fusion
from app.models import ScoredChunk


def _chunk(cid: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=cid,
        doc_id=cid.split(":")[0],
        title=cid,
        section="s",
        source_path=cid,
        text=text,
        ordinal=0,
    )


def test_bm25_prefers_exact_policy_id():
    index = BM25Index()
    index.build(
        [
            _chunk("pto", "Full-time employees receive 18 days of paid time off. Policy ID HR-PTO-2026."),
            _chunk("remote", "Hybrid employees work from the office on Tuesday and Thursday."),
            _chunk("meals", "Meal expenses during travel are reimbursable up to 75 dollars."),
        ]
    )
    hits = index.search("HR-PTO-2026", k=3)
    assert hits
    assert hits[0].chunk.chunk_id == "pto"


def test_bm25_ignores_stopword_only_overlap():
    index = BM25Index()
    index.build(
        [
            _chunk("faq", "What is Helios Control Plane? The public product name is Helios Cloud."),
            _chunk("oncall", "SEV-1 incidents must be acknowledged within 15 minutes."),
            _chunk("pto", "Full-time employees receive 18 days of paid time off."),
        ]
    )
    hits = index.search("What is the SEV-1 acknowledgment time?", k=2)
    assert hits
    assert hits[0].chunk.chunk_id == "oncall"


def test_rrf_promotes_docs_found_by_both_channels():
    dense = [
        ScoredChunk(chunk=_chunk("a", "alpha"), score=0.9, rank=1),
        ScoredChunk(chunk=_chunk("b", "bravo"), score=0.8, rank=2),
    ]
    lexical = [
        ScoredChunk(chunk=_chunk("b", "bravo"), score=4.2, rank=1),
        ScoredChunk(chunk=_chunk("c", "charlie"), score=3.1, rank=2),
    ]
    fused = reciprocal_rank_fusion([dense, lexical], limit=3)
    assert fused[0].chunk.chunk_id == "b"
    assert {hit.chunk.chunk_id for hit in fused} == {"a", "b", "c"}
