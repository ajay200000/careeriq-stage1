# CareerIQ – AI Career Intelligence Platform

This project contains a FastAPI backend with hybrid RAG retrieval and evaluation,
a React frontend, and a `uv`-managed Python project.

## Backend setup (Windows PowerShell)

```powershell
cd backend
uv python install 3.12
uv python pin 3.12
uv sync
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs.

Run tests and lint checks:

```powershell
uv run python -m pytest tests -q
uv run ruff check .
```

`uv.lock` is generated locally by `uv sync`; commit it to Git for reproducible installs.



## LLM Integration

CareerIQ uses Ollama to run a local Qwen3 model
for document-grounded question answering.

### RAG Workflow

1. User submits a question.
2. The retrieval engine searches ChromaDB.
3. Relevant document chunks are retrieved.
4. The context builder labels each chunk with a source ID.
5. Ollama generates an answer using the supplied context.
6. The response validator checks citation IDs.
7. The API returns an answer and supporting sources.

### LLM Configuration

- Provider: Ollama
- Model: Qwen3 4B
- Inference: Local
- Temperature: 0.1
- Response format: Structured JSON

### Guardrails

- Answer only from retrieved document context.
- Validate source identifiers.
- Return insufficient evidence when appropriate.
- Treat document contents as untrusted input.
- Do not invent candidate qualifications or experience.

## Stage 6 – Advanced RAG and Evaluation

### Hybrid retrieval pipeline

1. **Dense retrieval** – ChromaDB cosine similarity returns semantic candidates.
2. **Lexical retrieval** – a BM25 index is built from the same chunks, so exact
   technology names and acronyms are not lost to embedding noise.
3. **Rank fusion** – Reciprocal Rank Fusion (RRF, default `k=60`) combines both
   ranked lists without needing to normalise cosine and BM25 scores.
4. **Reranking** – fused candidates are reordered by a deterministic lexical
   reranker (default) or an optional sentence-transformers CrossEncoder.
5. **Grounded answering** – the existing LLM answer step runs on the final
   chunks, with citation validation and fail-closed behaviour preserved.

The BM25 index is cached in memory and invalidated whenever a document is
re-indexed.

### Retrieval API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/rag/search` | Vector, BM25 or hybrid retrieval |
| `POST` | `/api/v1/rag/ask` | Grounded answer with retrieval controls |
| `POST` | `/api/v1/rag/evaluate` | Retrieval and answer-quality evaluation |
| `GET` | `/api/v1/rag/evaluation/dataset` | Bundled labelled evaluation dataset |

`/rag/search` and `/rag/ask` accept:

| Field | Default | Description |
| --- | --- | --- |
| `retrieval_mode` | `hybrid` | `vector`, `bm25` or `hybrid` |
| `candidate_k` | `top_k * 4` | Depth of each retrieval source (max 100) |
| `rrf_k` | `60` | RRF rank constant |
| `vector_weight` | `1.0` | Dense contribution to RRF |
| `bm25_weight` | `1.0` | Lexical contribution to RRF |
| `rerank` | `false` | Rerank fused candidates |
| `rerank_strategy` | `lexical` | `lexical`, `cross_encoder` or `none` |

Example:

```powershell
$body = @{
    query = "Which Python and cloud skills are required?"
    top_k = 5
    retrieval_mode = "hybrid"
    rerank = $true
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri http://127.0.0.1:8000/api/v1/rag/search `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

### Evaluation dataset

The bundled dataset lives at
`backend/app/rag/eval_data/sample_eval.jsonl`. Each JSONL line supports:

```json
{
  "id": "Q1",
  "query": "Which programming languages does the candidate know?",
  "relevant_terms": ["python", "java", "typescript"],
  "relevant_chunk_ids": [],
  "document_type": "resume",
  "expected_insufficient": false,
  "match_all": false
}
```

`relevant_terms` makes labels portable across uploads; use
`relevant_chunk_ids` for exact chunk labels. Set `match_all` to require every
term in a retrieved chunk.

### Metrics

Retrieval quality is reported per configuration and per query:

- **Precision@k** – relevant chunks in the top-k results.
- **Recall@k** – relevant chunks found relative to the full corpus.
- **MRR** – reciprocal rank of the first relevant result.
- **nDCG@k** – binary-gain ranking quality.
- **Hit rate** – whether any relevant chunk was retrieved.

Set `"include_answers": true` in `/rag/evaluate` to add answer-quality metrics:
answer relevance, lexical groundedness against citations, citation precision,
citation count and insufficient-evidence accuracy. These heuristics are
regression signals, not proof of factual correctness.

### Reranker configuration

- `CAREERIQ_EMBEDDING_MODEL` – dense embedding model (default:
  `sentence-transformers/all-MiniLM-L6-v2`).
- `CAREERIQ_RERANKER_MODEL` – CrossEncoder used when
  `rerank_strategy="cross_encoder"` (default:
  `cross-encoder/ms-marco-MiniLM-L6-v2`).

If the CrossEncoder cannot be loaded, retrieval falls back to the lexical
reranker so offline environments keep working.

### Current Limitations

- No persistent conversational history yet.
- No streaming response yet.
- Citation validation does not guarantee factual support.
- Lexical reranking is fast but weaker than a tuned cross-encoder.
- Recall@k uses the indexed corpus as its ground truth.
- Local inference performance depends on available hardware.

