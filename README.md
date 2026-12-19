# Citedesk

Citedesk is a production-style RAG service over a company's internal documents. It answers questions from the Helios Labs wiki, cites the source chunks, and **verifies every quote** against the retrieved text before showing it as grounded.

Single-PDF chatbots skip the parts hiring managers actually probe: chunking, hybrid retrieval, reranking, and citation checks. Those are the core of this project.

## What it does

- Ingests Markdown, text, and PDF from `corpus/`
- Structure-aware chunking: heading paths stay attached to each chunk, long sections split with overlap
- Hybrid search: dense vectors **and** BM25
- Reciprocal Rank Fusion, then cross-encoder reranking
- Answers from GPT-4o or Claude Sonnet when API keys are present
- Extractive fallback so the demo still runs with no vendor key
- Citation verification: quotes must appear in the cited chunk
- Gold-set eval for retrieval hits, verified citations, and required facts
- Operator console at `/`

## Architecture

```
Question
  │
  ▼
Hybrid retrieve
  ├─ dense vectors  (ChromaDB, Qdrant optional)
  └─ BM25 lexical
  │
  ▼
Reciprocal Rank Fusion
  │
  ▼
Cross-encoder rerank
  │
  ▼
Generate (GPT-4o / Claude / extractive)
  │
  ▼
Verify citations against source chunks
  │
  ▼
Grounded answer + retrieval trace
```

Dense search catches paraphrases ("vacation allowance"). BM25 catches IDs and rare terms (`HR-PTO-2026`, `SEV-1`). Fusion keeps both. Reranking scores query–chunk pairs jointly instead of trusting first-stage ranks.

## Quick start (local)

Use Python 3.11 or 3.12 if you can. On this machine, `py -3.11` is the x64 interpreter with the most reliable wheels.

```powershell
cd C:\Users\priya\Citedesk
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8090
```

Open [http://localhost:8090](http://localhost:8090).

The first start downloads the embedding and rerank models, then indexes the sample corpus.

```powershell
curl http://localhost:8090/api/query `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"How many PTO days do full-time employees get?\"}"
```

Set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in `.env` to generate with GPT-4o or Claude Sonnet. Without a key, Citedesk uses the extractive generator and still verifies citations.

## GitHub and Vercel

The Vercel deploy uses the NumPy dense index and writes models/index files under `/tmp`. Hybrid search, reranking, and citation verification stay the same. ChromaDB and Qdrant remain available locally and in Docker via `requirements-optional.txt`.

```powershell
npx vercel --prod
```

## Docker

```powershell
docker compose up --build
```

| Service | URL |
| --- | --- |
| Citedesk | http://localhost:8090 |
| Qdrant | http://localhost:6333 |

Install optional stores with `pip install -r requirements-optional.txt`. Default local vector store is embedded ChromaDB. To use Qdrant:

```powershell
$env:CITEDESK_VECTOR_STORE = "qdrant"
docker compose up --build
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Index size and backends |
| POST | `/api/ingest` | Rebuild the index from `corpus/` |
| POST | `/api/query` | Hybrid RAG answer with citations |
| GET | `/api/documents` | Indexed document list |
| POST | `/api/eval` | Run `eval/gold.json` |

## Tests

```powershell
pytest -q
```

Unit tests cover chunking, BM25, RRF, citation verification, and extractive answers. They do not need model downloads.

## Sample corpus

`corpus/helios-labs/` is a fictional internal wiki:

- Employee handbook (PTO, hybrid schedule, expenses)
- Benefits guide (401k, parental leave)
- Engineering on-call runbook
- Incident response policy
- Information security policy
- Product FAQ

Drop more `.md` or `.pdf` files into `corpus/` and call `POST /api/ingest`.

## Design notes a reviewer may ask about

**Why hybrid search?** Embedding models miss exact identifiers and policy numbers. BM25 misses paraphrases. RRF needs no score calibration between the two.

**Why verify citations?** Models invent quotes. Citedesk treats an answer as grounded only when each quote is found in the chunk it cites.

**Why heading-aware chunks?** A 700-character window that ignores section titles loses the policy name a user later cites. Each chunk keeps `title` and `section`.

**Why a gold set?** Retrieval hit rate and citation verification rate are measurable. Anecdotes from one demo question are not.
