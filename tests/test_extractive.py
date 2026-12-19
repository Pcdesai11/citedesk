from app.generate import extractive_answer
from app.models import Chunk, ScoredChunk
from app.citations import citations_from_model, verify_citations


def test_extractive_answer_cites_retrieved_chunk():
    chunk = Chunk(
        chunk_id="sec:0002",
        doc_id="helios-labs/security-policy",
        title="Information Security Policy",
        section="Secrets",
        source_path="security-policy.md",
        text="Secrets must be stored in HashiCorp Vault. Secrets in source control are treated as compromised.",
        ordinal=2,
    )
    hits = [ScoredChunk(chunk=chunk, score=0.8, rank=1)]
    raw = extractive_answer("Where must secrets be stored?", hits)
    assert "Vault" in raw["answer"]
    citations = verify_citations(citations_from_model(raw["citations"], hits), hits)
    assert citations
    assert all(c.verified for c in citations)


def test_extractive_handles_morphology_and_numbers():
    chunk = Chunk(
        chunk_id="ben:0003",
        doc_id="helios-labs/benefits-guide",
        title="Helios Labs Benefits Guide",
        section="Retirement",
        source_path="benefits-guide.md",
        text=(
            "The 401(k) match is 100% of the first 4% of eligible pay. "
            "Matching begins after 90 days of employment. "
            "Vesting of the company match is 50% after one year and 100% after two years."
        ),
        ordinal=3,
    )
    hits = [ScoredChunk(chunk=chunk, score=0.9, rank=1)]
    raw = extractive_answer("When does the 401k match begin?", hits)
    assert "90" in raw["answer"]
