# CareerIQ – Stage 1 starter

This starter contains the initial FastAPI backend and a `uv`-managed Python project.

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
uv run pytest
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

### Current Limitations

- No persistent conversational history yet.
- No streaming response yet.
- Citation validation does not guarantee factual support.
- Retrieval thresholds and reranking require further evaluation.
- Local inference performance depends on available hardware.

