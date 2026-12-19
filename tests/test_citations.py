from app.citations import citations_from_model, groundedness_score, verify_citations
from app.models import Chunk, ScoredChunk


def _hit() -> ScoredChunk:
    chunk = Chunk(
        chunk_id="hb:0001",
        doc_id="helios-labs/employee-handbook",
        title="Helios Labs Employee Handbook",
        section="Paid time off",
        source_path="employee-handbook.md",
        text="Full-time employees receive 18 days of paid time off per calendar year, plus 3 personal days.",
        ordinal=1,
    )
    return ScoredChunk(chunk=chunk, score=0.9, rank=1)


def test_verbatim_quote_verifies():
    hits = [_hit()]
    citations = citations_from_model(
        [
            {
                "source": 1,
                "chunk_id": "hb:0001",
                "quote": "Full-time employees receive 18 days of paid time off per calendar year",
                "claim": "18 PTO days",
            }
        ],
        hits,
    )
    verified = verify_citations(citations, hits)
    assert verified[0].verified is True
    assert groundedness_score(verified) == 1.0


def test_fabricated_quote_fails_verification():
    hits = [_hit()]
    citations = citations_from_model(
        [
            {
                "source": 1,
                "chunk_id": "hb:0001",
                "quote": "Full-time employees receive 30 days of paid vacation and a sabbatical",
                "claim": "30 PTO days",
            }
        ],
        hits,
    )
    verified = verify_citations(citations, hits)
    assert verified[0].verified is False
    assert groundedness_score(verified) == 0.0
