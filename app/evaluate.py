from __future__ import annotations

import json
from pathlib import Path

from app.config import PROJECT_ROOT
from app.pipeline import CitedeskPipeline


def load_gold(path: Path | None = None) -> list[dict]:
    gold_path = path or (PROJECT_ROOT / "eval" / "gold.json")
    return json.loads(gold_path.read_text(encoding="utf-8"))


def hit_at_k(retrieved_doc_ids: list[str], expected: list[str]) -> bool:
    expected_set = set(expected)
    return any(doc_id in expected_set or any(doc_id.endswith(e) or e in doc_id for e in expected) for doc_id in retrieved_doc_ids)


async def run_eval(pipeline: CitedeskPipeline) -> dict:
    rows = []
    gold = load_gold()
    retrieval_hits = 0
    citation_ok = 0
    answer_ok = 0
    for item in gold:
        result = await pipeline.query(item["question"], include_trace=True)
        retrieved = [hit.chunk.doc_id for hit in (result.retrieval.reranked if result.retrieval else [])]
        retrieval_hit = hit_at_k(retrieved, item["must_sources"])
        cites_verified = bool(result.citations) and all(c.verified for c in result.citations)
        haystack = (result.answer + " " + " ".join(c.quote for c in result.citations)).lower()
        facts_present = all(fact.lower() in haystack for fact in item.get("must_include", []))
        retrieval_hits += int(retrieval_hit)
        citation_ok += int(cites_verified)
        answer_ok += int(facts_present)
        rows.append(
            {
                "question": item["question"],
                "retrieval_hit": retrieval_hit,
                "citations_verified": cites_verified,
                "facts_present": facts_present,
                "groundedness": result.groundedness,
                "generator": result.generator,
                "answer": result.answer,
            }
        )
    n = len(gold) or 1
    return {
        "n": len(gold),
        "retrieval_hit_rate": round(retrieval_hits / n, 3),
        "citation_verification_rate": round(citation_ok / n, 3),
        "fact_hit_rate": round(answer_ok / n, 3),
        "rows": rows,
    }
