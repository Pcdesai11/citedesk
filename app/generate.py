from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.citations import best_supporting_quote, format_context
from app.config import Settings
from app.models import Citation, ScoredChunk
from app.textutil import sentence_split, soft_overlap, tokenize

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Citedesk, an internal knowledge assistant.
Answer ONLY from the numbered evidence chunks. Do not use outside knowledge.
If the evidence is insufficient, set insufficient_evidence to true and say you cannot find it in the company docs.

Return a JSON object with this shape:
{
  "answer": "prose answer with citation markers like [1]",
  "insufficient_evidence": false,
  "citations": [
    {
      "source": 1,
      "chunk_id": "copy from the evidence header",
      "quote": "verbatim span copied from that chunk",
      "claim": "the specific fact this quote supports"
    }
  ]
}

Rules:
- Every factual sentence must include at least one citation marker.
- Quotes must be copied verbatim from the cited chunk. Do not paraphrase inside quote.
- Prefer short quotes (one sentence).
- If two chunks disagree, say so and cite both.
"""


def resolve_generator(settings: Settings) -> str:
    provider = settings.llm_provider.lower()
    if provider == "openai" or (provider == "auto" and settings.openai_api_key):
        return "openai"
    if provider == "anthropic" or (provider == "auto" and settings.anthropic_api_key):
        return "anthropic"
    return "extractive"


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def extractive_answer(question: str, hits: list[ScoredChunk]) -> dict[str, Any]:
    if not hits:
        return {
            "answer": "I could not find this in the indexed company documents.",
            "insufficient_evidence": True,
            "citations": [],
        }
    q = set(tokenize(question))
    wants_number = bool(q & {"many", "much", "long", "limit", "days", "weeks", "hours"})
    scored_sentences: list[tuple[float, int, str]] = []
    for i, hit in enumerate(hits, start=1):
        table_header = ""
        for sentence in sentence_split(hit.chunk.text):
            if sentence.startswith("#"):
                continue
            if sentence.startswith("|") and set(sentence.replace("|", "").strip()) <= {"-", " "}:
                continue
            if sentence.startswith("|") and not any(ch.isdigit() for ch in sentence):
                table_header = sentence
                continue
            candidate = sentence
            match_text = f"{table_header} {sentence}".strip() if sentence.startswith("|") else sentence
            tokens = set(tokenize(match_text))
            overlap = soft_overlap(question, match_text)
            if not overlap:
                continue
            number_bonus = 0.6 if wants_number and any(tok.isdigit() for tok in tokens) else 0.0
            rank_bonus = 1.5 / i
            id_bonus = 1.0 if any(tok in tokens for tok in q if "-" in tok or tok[-1:].isdigit()) else 0.0
            scored_sentences.append(
                (
                    overlap + number_bonus + rank_bonus + id_bonus + 0.001 * max(hit.score, 0),
                    i,
                    sentence,
                )
            )
    scored_sentences.sort(reverse=True)
    chosen: list[tuple[int, str]] = []
    seen: set[str] = set()
    best = scored_sentences[0][0] if scored_sentences else 0
    for score, idx, sentence in scored_sentences:
        if score < best - 1.0:
            continue
        key = sentence.lower()
        if key in seen:
            continue
        seen.add(key)
        chosen.append((idx, sentence))
        if len(chosen) == 3:
            break
    if not chosen:
        top = hits[0]
        quote = best_supporting_quote(question, top.chunk)
        return {
            "answer": f"{quote} [1]",
            "insufficient_evidence": False,
            "citations": [
                {
                    "source": 1,
                    "chunk_id": top.chunk.chunk_id,
                    "quote": quote,
                    "claim": quote,
                }
            ],
        }
    parts = [f"{sentence} [{idx}]" for idx, sentence in chosen]
    citations = []
    for idx, sentence in chosen:
        chunk = hits[idx - 1].chunk
        quote = sentence if len(sentence) <= 280 else sentence[:280]
        citations.append(
            {
                "source": idx,
                "chunk_id": chunk.chunk_id,
                "quote": quote,
                "claim": sentence,
            }
        )
    return {
        "answer": " ".join(parts),
        "insufficient_evidence": False,
        "citations": citations,
    }


async def _openai_complete(settings: Settings, question: str, hits: list[ScoredChunk]) -> dict[str, Any]:
    payload = {
        "model": settings.openai_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Question: {question}\n\nEvidence:\n{format_context(hits)}",
            },
        ],
    }
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    return _extract_json(content)


async def _anthropic_complete(
    settings: Settings, question: str, hits: list[ScoredChunk]
) -> dict[str, Any]:
    payload = {
        "model": settings.anthropic_model,
        "max_tokens": 1200,
        "temperature": 0,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": f"Question: {question}\n\nEvidence:\n{format_context(hits)}",
            }
        ],
    }
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        content = response.json()["content"][0]["text"]
    return _extract_json(content)


async def generate_answer(
    settings: Settings,
    question: str,
    hits: list[ScoredChunk],
) -> tuple[str, dict[str, Any]]:
    generator = resolve_generator(settings)
    if not hits:
        return generator, {
            "answer": "I could not find this in the indexed company documents.",
            "insufficient_evidence": True,
            "citations": [],
        }
    try:
        if generator == "openai":
            return generator, await _openai_complete(settings, question, hits)
        if generator == "anthropic":
            return generator, await _anthropic_complete(settings, question, hits)
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM generation failed (%s); using extractive fallback", exc)
        generator = "extractive-fallback"
    return generator, extractive_answer(question, hits)


def citations_payload(raw: dict[str, Any]) -> list[dict[str, Any]]:
    citations = raw.get("citations") or []
    return citations if isinstance(citations, list) else []
