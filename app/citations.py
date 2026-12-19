from __future__ import annotations

import re

from app.models import Chunk, Citation, ScoredChunk
from app.textutil import normalize_for_match, sentence_split, soft_overlap, tokenize

CITE_MARK_RE = re.compile(r"\[(\d+)\]")


def format_context(hits: list[ScoredChunk]) -> str:
    blocks: list[str] = []
    for i, hit in enumerate(hits, start=1):
        chunk = hit.chunk
        blocks.append(
            f"[{i}] chunk_id={chunk.chunk_id} | {chunk.title} | {chunk.section}\n{chunk.text}"
        )
    return "\n\n".join(blocks)


def citations_from_model(
    raw_citations: list[dict],
    hits: list[ScoredChunk],
) -> list[Citation]:
    by_index = {i: hit.chunk for i, hit in enumerate(hits, start=1)}
    by_id = {hit.chunk.chunk_id: hit.chunk for hit in hits}
    citations: list[Citation] = []
    for i, item in enumerate(raw_citations, start=1):
        chunk: Chunk | None = None
        chunk_id = str(item.get("chunk_id") or "")
        if chunk_id and chunk_id in by_id:
            chunk = by_id[chunk_id]
        else:
            source_n = item.get("source") or item.get("cite_id") or item.get("id")
            try:
                chunk = by_index.get(int(str(source_n).strip("[]")))
            except (TypeError, ValueError):
                chunk = None
        if chunk is None:
            citations.append(
                Citation(
                    cite_id=str(i),
                    chunk_id=chunk_id or "unknown",
                    doc_id="",
                    title="",
                    section="",
                    quote=str(item.get("quote") or ""),
                    claim=str(item.get("claim") or ""),
                    verified=False,
                    verification_note="Citation does not point at a retrieved chunk.",
                )
            )
            continue
        source_n = item.get("source") or item.get("cite_id") or i
        citations.append(
            Citation(
                cite_id=str(source_n).strip("[]"),
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                title=chunk.title,
                section=chunk.section,
                quote=str(item.get("quote") or "").strip(),
                claim=str(item.get("claim") or "").strip(),
            )
        )
    return citations


def verify_citations(citations: list[Citation], hits: list[ScoredChunk]) -> list[Citation]:
    by_id = {hit.chunk.chunk_id: hit.chunk for hit in hits}
    verified: list[Citation] = []
    for citation in citations:
        chunk = by_id.get(citation.chunk_id)
        if chunk is None:
            citation.verified = False
            citation.verification_note = "Cited chunk was not in the retrieved evidence."
            verified.append(citation)
            continue
        quote = citation.quote.strip()
        if len(normalize_for_match(quote)) < 12:
            citation.verified = False
            citation.verification_note = "Quote is too short to verify."
            verified.append(citation)
            continue
        haystack = normalize_for_match(chunk.text)
        needle = normalize_for_match(quote)
        if needle and needle in haystack:
            citation.verified = True
            citation.verification_note = "Quote matches the cited chunk."
        else:
            # Allow a near match if most quote tokens appear in order-insensitive overlap.
            q_tokens = tokenize(quote)
            c_tokens = set(tokenize(chunk.text))
            overlap = sum(1 for tok in q_tokens if tok in c_tokens) / (len(q_tokens) or 1)
            if overlap >= 0.92 and len(q_tokens) >= 6:
                citation.verified = True
                citation.verification_note = (
                    "Quote tokens match the cited chunk after normalization."
                )
            else:
                citation.verified = False
                citation.verification_note = "Quote was not found in the cited chunk."
        verified.append(citation)
    return verified


def groundedness_score(citations: list[Citation]) -> float:
    if not citations:
        return 0.0
    return sum(1 for c in citations if c.verified) / len(citations)


def strip_unverified_marks(answer: str, citations: list[Citation]) -> str:
    allowed = {c.cite_id for c in citations if c.verified}
    def repl(match: re.Match[str]) -> str:
        return match.group(0) if match.group(1) in allowed else ""
    cleaned = CITE_MARK_RE.sub(repl, answer)
    return re.sub(r" {2,}", " ", cleaned).strip()


def best_supporting_quote(question: str, chunk: Chunk, max_chars: int = 240) -> str:
    sentences = sentence_split(chunk.text) or [chunk.text]
    ranked = sorted(
        sentences,
        key=lambda s: soft_overlap(question, s),
        reverse=True,
    )
    quote = ranked[0].strip()
    if len(quote) > max_chars:
        quote = quote[: max_chars - 1].rstrip() + "…"
    return quote
