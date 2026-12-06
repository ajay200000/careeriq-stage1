# CareerIQ — AI Career Intelligence Platform

CareerIQ is a full-stack AI career assistant. Upload resumes and job
descriptions, ask grounded questions with citations, compare a candidate
against a role, and evaluate retrieval quality. The backend is a FastAPI
service with hybrid RAG; the frontend is a React + TypeScript single-page app.

The project is built in stages, and the current codebase includes through
**Stage 7 — Production Engineering**:

- **Stage 1–2** — document ingestion, PDF/DOCX extraction, metadata storage
- **Stage 3–4** — semantic retrieval, grounded QA, citation validation
- **Stage 5** — career intelligence: resume/JD profiles and fit scoring
- **Stage 6** — hybrid retrieval, BM25, RRF, reranking, retrieval evaluation
- **Stage 7** — authentication, per-user isolation, security hardening,
  observability, Docker, CI and cloud deployment

---

## Feature overview

| Area | What it does |
| --- | --- |
| Documents | Upload PDF/DOCX resumes and job descriptions, extract and store text |
| Grounded QA | Answer questions from retrieved context with validated citations |
| Hybrid RAG | Vector search + BM25 + Reciprocal Rank Fusion + reranking |
| Evaluation | Precision@k, Recall@k, MRR, nDCG@k, hit rate and answer-quality metrics |
| Career match | Structured skill/experience comparison with a transparent score |
| Accounts | Email/password registration, Argon2id hashing, JWT access tokens |
| Isolation | Every document, analysis, retrieval and evaluation is scoped to its owner |
| Security | Rate limiting, security headers, CORS/host allow-lists, HTTPS/HSTS |
| Operations | `/health`, `/ready`, Prometheus `/metrics`, JSON logs, request IDs |
| Delivery | Dockerfiles, Docker Compose, GitHub Actions CI, Render blueprint |

---

## Architecture

```text
┌────────────────────┐        HTTPS / JSON        ┌──────────────────────────┐
│  React SPA (Vite)  │ ─────────────────────────▶ │  FastAPI application     │
│  Auth + RAG + Lab  │ ◀───────────────────────── │  JWT auth + rate limits  │
└────────────────────┘                            └────────────┬─────────────┘
                                                             │
                        ┌────────────────────────────────────┼───────────────────────┐
                        │                                    │                       │
                 ┌──────▼──────┐                    ┌────────▼────────┐     ┌────────▼────────┐
                 │   SQLite    │                    │   ChromaDB      │     │  Ollama (LLM)   │
                 │ users/docs  │                    │ vector chunks   │     │  local Qwen3    │
                 │ analyses    │                    │ + BM25 index    │     │                 │
                 └─────────────┘                    └─────────────────┘     └─────────────────┘
```

- SQLite stores users, document metadata, extracted text, cached profiles and
  career analyses. WAL mode is enabled.
- ChromaDB stores chunk embeddings with `owner_id` metadata for filtering.
- A cached in-memory BM25 index is built from the same chunks and invalidated
  whenever a document is indexed.
- Ollama is used for structured profile extraction and grounded answers. If
  Ollama is unavailable, endpoints return `503` instead of fabricating output.

---

## Repository layout

```text
backend/
  app/
    api/            auth, documents, rag, evaluation, career routers
    career/         profile extraction, skill matching, scoring
    rag/            chunking, embeddings, BM25, fusion, hybrid, rerank,
                    evaluation, answer service, LLM client
    security/       passwords, JWT, auth dependencies, rate limiting
    config.py       environment-driven settings
    database.py     SQLite schema and data access
    main.py         app factory, middleware, health/readiness/metrics
    observability.py logging, request IDs, Prometheus metrics
  tests/            unit, API, auth and isolation tests
  Dockerfile
frontend/
  src/
    components/     AuthPanel, RetrievalLab, CareerAnalysis
    lib/api.ts      typed API client with token handling
    App.tsx         upload, ask, retrieval controls
  Dockerfile
  nginx.conf
docker-compose.yml
render.yaml
.env.example
.github/workflows/ci.yml
```

---

## Local development

### Prerequisites

- Python 3.12 and [`uv`](https://docs.astral.sh/uv/)
- Node.js 22+
- Optional: [Ollama](https://ollama.com/) with a Qwen3 model for answers and
  profile extraction

### Backend

```powershell
cd backend
uv python install 3.12
uv python pin 3.12
uv sync
uv run uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Health: http://127.0.0.1:8000/health
- Readiness: http://127.0.0.1:8000/ready
- Swagger UI: http://127.0.0.1:8000/docs (development only)

Create a local `.env` from the example at the repository root if you want to
override defaults. Environment variables are read by the backend process.

```powershell
# From the repository root
Copy-Item .env.example .env
# Then edit .env and set CAREERIQ_SECRET_KEY
```

In development, a warning-level insecure secret is used if
`CAREERIQ_SECRET_KEY` is unset. **Production refuses to start without a strong
secret.**

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

The Vite dev server runs at http://localhost:5173. Point it at the API with
`VITE_API_BASE_URL` in `frontend/.env.local`:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

### Ollama

```powershell
ollama pull qwen3:4b
ollama serve
```

Relevant variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama endpoint |
| `OLLAMA_MODEL` | `qwen3:4b` | Generation/extraction model |
| `CAREERIQ_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Dense embeddings |
| `CAREERIQ_RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L6-v2` | Optional CrossEncoder |

---

## Authentication

All `/api/v1/documents`, `/api/v1/career`, and most `/api/v1/rag` endpoints
require a Bearer token. `GET /api/v1/rag/evaluation/dataset`, `/health`,
`/ready`, `/metrics` and `/` are public.

1. Register (or sign in) to receive a JWT:

```powershell
$body = @{
    email = "you@example.com"
    password = "a-long-password"
    full_name = "Your Name"
} | ConvertTo-Json

$auth = Invoke-RestMethod `
    -Uri http://127.0.0.1:8000/api/v1/auth/register `
    -Method Post `
    -ContentType "application/json" `
    -Body $body

$token = $auth.access_token
```

2. Send the token on protected requests:

```powershell
$headers = @{ Authorization = "Bearer $token" }

Invoke-RestMethod `
    -Uri http://127.0.0.1:8000/api/v1/documents `
    -Headers $headers
```

Authentication details:

- Passwords are hashed with **Argon2id** and verified in constant-time-safe
  code paths. Unknown accounts still perform a dummy verification to reduce
  account-enumeration timing leaks.
- Tokens are **HS256 JWT** access tokens with `sub`, `email`, `iat`, `exp`,
  `iss=careeriq` and `aud=careeriq-api`.
- The default lifetime is 60 minutes (`CAREERIQ_ACCESS_TOKEN_EXPIRE_MINUTES`).
- The SPA stores the token in `localStorage` and clears it automatically on any
  `401` response.
- Disabled accounts are rejected even with a valid signature.
- Registration can be disabled with `CAREERIQ_ALLOW_REGISTRATION=false`.
- The Swagger UI can use the OAuth2 password flow via `POST /api/v1/auth/token`.

### Auth API

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Create an account, returns token + user |
| `POST` | `/api/v1/auth/login` | Email/password login |
| `POST` | `/api/v1/auth/token` | OAuth2 form login for Swagger |
| `GET` | `/api/v1/auth/me` | Current authenticated user |

---

## API reference

### Documents

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/documents/upload` | Upload a PDF/DOCX (`multipart/form-data`) |
| `GET` | `/api/v1/documents` | List the current user's documents |
| `GET` | `/api/v1/documents/{id}` | Document metadata and text preview |

Uploads are limited to 10 MB by default (`CAREERIQ_MAX_UPLOAD_BYTES`). Only PDF
and DOCX are accepted; extraction failures return `422`, unsupported types
`400`, and oversized files `413`.

### RAG and evaluation

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/rag/index/{document_id}` | Chunk and embed a document |
| `GET` | `/api/v1/rag/stats` | Indexed chunk count for the current user |
| `POST` | `/api/v1/rag/search` | Vector, BM25 or hybrid retrieval |
| `POST` | `/api/v1/rag/ask` | Grounded answer with citations |
| `POST` | `/api/v1/rag/evaluate` | Evaluate retrieval configurations |
| `GET` | `/api/v1/rag/evaluation/dataset` | Bundled labelled evaluation dataset |

`/rag/search` and `/rag/ask` accept:

| Field | Default | Description |
| --- | --- | --- |
| `retrieval_mode` | `hybrid` | `vector`, `bm25` or `hybrid` |
| `candidate_k` | `top_k * 4` | Depth of each source (max 100) |
| `rrf_k` | `60` | RRF rank constant |
| `vector_weight` | `1.0` | Dense contribution to RRF |
| `bm25_weight` | `1.0` | Lexical contribution to RRF |
| `rerank` | `false` | Rerank fused candidates |
| `rerank_strategy` | `lexical` | `lexical`, `cross_encoder` or `none` |
| `document_id` / `document_type` | none | Scope retrieval |

Example search:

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
    -Headers @{ Authorization = "Bearer $token" } `
    -ContentType "application/json" `
    -Body $body
```

### Career intelligence

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/career/extract/{document_id}` | Extract a structured resume/JD profile |
| `POST` | `/api/v1/career/match` | Compare a resume with a job description |
| `GET` | `/api/v1/career/analysis/{analysis_id}` | Retrieve a saved analysis |

The match response includes an overall score, required/preferred skill coverage,
missing skills, experience comparison, per-skill evidence, and warnings. The
score is deterministic and transparent; LLM extraction only supplies structured
facts, never the score itself.

---

## Hybrid RAG design

1. **Dense retrieval** — ChromaDB cosine similarity returns semantic candidates.
2. **Lexical retrieval** — BM25 (via `rank-bm25`) is built from the same chunks,
   preserving exact technology names such as `c++`, `node.js` and `fastapi`.
3. **Rank fusion** — Reciprocal Rank Fusion combines both lists without
   normalising incompatible scores:
   `score = Σ weight / (rrf_k + rank)`.
4. **Reranking** — a deterministic lexical reranker (term coverage + phrase
   bonus) is the default. `cross_encoder` is opt-in and automatically falls
   back to lexical if the model cannot be loaded.
5. **Grounded answering** — the LLM receives only final chunks. Citation IDs
   are validated; unsupported citations or missing evidence fail closed with
   `insufficient_evidence: true`.

The BM25 index is cached in memory and invalidated after indexing.

### Evaluation dataset

The bundled dataset is at `backend/app/rag/eval_data/sample_eval.jsonl`. Each
line supports portable labels:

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

`relevant_terms` keeps labels portable across uploads; `relevant_chunk_ids`
supports exact labels. `match_all` requires every term to appear.

Metrics: **Precision@k**, **Recall@k**, **MRR**, **nDCG@k**, **hit rate**.
With `"include_answers": true`, the evaluator also reports answer relevance,
lexical groundedness, citation precision, citation count and
insufficient-evidence accuracy. These are regression heuristics, not proof of
factual correctness.

---

## Security

Stage 7 hardening includes:

- **Authentication** on all private routes via a reusable `CurrentUser`
  dependency.
- **Owner-scoped data access** in SQLite queries, Chroma metadata filters, BM25
  filtering and evaluation corpora.
- **Argon2id** password hashing; login failures do not reveal whether an email
  exists.
- **Sliding-window rate limiting** per client IP on login and registration
  (`429` with `Retry-After`).
- **Security headers**: `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, and
  `Cache-Control: no-store` on API responses.
- **HSTS** when `CAREERIQ_ENFORCE_HTTPS=true`.
- **CORS allow-list** via `CAREERIQ_ALLOWED_ORIGINS` and **TrustedHost**
  allow-list via `CAREERIQ_ALLOWED_HOSTS`.
- **Docs disabled by default in production**; enable explicitly with
  `CAREERIQ_DOCS_ENABLED=true`.
- **Upload size limit** enforced before extraction.
- **Disabled-account checks** on every authenticated request.

### Production environment variables

See `.env.example` for the complete list.

| Variable | Default | Notes |
| --- | --- | --- |
| `CAREERIQ_ENV` | `development` | Set `production` in deployments |
| `CAREERIQ_SECRET_KEY` | dev-only value | Required in production, minimum 32 chars |
| `CAREERIQ_ALLOWED_ORIGINS` | localhost dev origins | Comma-separated |
| `CAREERIQ_ALLOWED_HOSTS` | empty | Comma-separated; empty disables the check |
| `CAREERIQ_ENFORCE_HTTPS` | `true` in production | Adds HSTS |
| `CAREERIQ_DOCS_ENABLED` | `true` in dev | Set `false` in production |
| `CAREERIQ_METRICS_TOKEN` | empty | Protects `/metrics` when set |
| `CAREERIQ_RATE_LIMIT_ENABLED` | `true` | Toggle auth rate limits |
| `CAREERIQ_LOGIN_RATE_LIMIT` | `10` | Requests per window |
| `CAREERIQ_REGISTER_RATE_LIMIT` | `5` | Requests per window |
| `CAREERIQ_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window size |
| `CAREERIQ_MAX_UPLOAD_BYTES` | `10485760` | Upload limit |
| `CAREERIQ_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token lifetime |
| `CAREERIQ_ALLOW_REGISTRATION` | `true` | Disable public sign-ups |
| `CAREERIQ_LOG_LEVEL` | `INFO` | Python log level |
| `CAREERIQ_LOG_JSON` | `true` in production | Structured JSON logs |
| `WEB_CONCURRENCY` | `1` | Uvicorn workers |

> The in-process rate limiter is per worker. With multiple workers or replicas,
> add a platform-level rate limit or move counters to Redis. SQLite also
> requires a single writer; use one worker per instance and a managed database
> before scaling horizontally.

---

## Monitoring and operations

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Service banner and version |
| `GET /health` | Liveness probe (no dependencies) |
| `GET /ready` | Checks SQLite, ChromaDB and reports indexed chunk count |
| `GET /metrics` | Prometheus exposition format |

Every response carries `X-Request-ID` (incoming IDs are preserved). Each API
request emits a structured log line with method, path, status, duration and
request ID. Prometheus metrics include:

- `careeriq_http_requests_total{method,path,status}`
- `careeriq_http_request_duration_seconds{method,path}`

If `CAREERIQ_METRICS_TOKEN` is set, call `/metrics` with
`Authorization: Bearer <token>` or `X-Metrics-Token`.

Suggested alerts: 5xx rate, p95 latency, `/ready` failures, auth `429` spikes,
and disk usage on the data volume.

---

## Testing

```powershell
cd backend
uv run ruff check app tests
uv run python -m pytest tests -q
```

Use `python -m pytest` rather than bare `pytest` so the `app` package resolves
correctly. The suite covers chunking, retrieval, fusion, reranking, evaluation
metrics, answer citation validation, document upload, authentication, token
handling and per-user isolation.

Frontend:

```powershell
cd frontend
npm run lint
npm run build
```

CI (`.github/workflows/ci.yml`) runs backend lint/tests, frontend lint/build,
and builds both Docker images on every push and pull request.

---

## Docker

### Compose (recommended for local production-like runs)

```powershell
Copy-Item .env.example .env
# Edit .env and set a long CAREERIQ_SECRET_KEY
docker compose up --build
```

- Frontend: http://localhost:8080
- API: http://localhost:8000
- API docs: http://localhost:8000/docs

The API runs as a non-root user, stores `/app/data` on the `careeriq-data`
volume, and exposes a container health check. The web image is an nginx static
build with SPA fallback, gzip, immutable asset caching and hardened headers.

The frontend is compiled at build time, so set the public API URL before
building:

```powershell
$env:VITE_API_BASE_URL = "https://api.example.com"
docker compose up --build
```

### Images directly

```powershell
docker build -t careeriq-api ./backend
docker build --build-arg VITE_API_BASE_URL=https://api.example.com -t careeriq-web ./frontend
```

The backend image installs CPU PyTorch through `sentence-transformers`, so the
first build pulls a large dependency set. Build and push in CI for repeatable
deployments.

---

## Cloud deployment

### Render

`render.yaml` defines:

- a Docker web service for the API with a 5 GB persistent disk at `/app/data`,
  a generated secret and a generated metrics token;
- a static site for the frontend with SPA rewrites and security headers.

Steps:

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository.
3. Set `CAREERIQ_SECRET_KEY` when prompted (or keep the generated value).
4. After the first deploy, set:
   - `CAREERIQ_ALLOWED_ORIGINS` to the frontend URL,
   - `CAREERIQ_ALLOWED_HOSTS` to the API hostname,
   - `VITE_API_BASE_URL` to the API URL, then redeploy the static site.
5. Attach Ollama or another LLM endpoint if you want `/rag/ask` and profile
   extraction enabled. Without it those endpoints return `503`.

### Any container platform

The same two images run on Fly.io, Railway, ECS, Cloud Run, Kubernetes or a VM:

1. Provision a persistent volume for `/app/data`.
2. Set the environment variables from `.env.example`.
3. Run the API behind a TLS-terminating proxy and set
   `CAREERIQ_ENFORCE_HTTPS=true`.
4. Set `CAREERIQ_ALLOWED_ORIGINS` and `CAREERIQ_ALLOWED_HOSTS` to real hosts.
5. Use one API replica while SQLite/ChromaDB are local. For horizontal scaling,
   move metadata to Postgres, vectors to a managed vector store, rate limits to
   Redis, and object storage for uploads.

---

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `ModuleNotFoundError: No module named 'app'` | Run `uv run python -m pytest tests -q` from `backend` |
| `401 Authentication required` | Sign in and send `Authorization: Bearer <token>` |
| `403 Registration is disabled` | Set `CAREERIQ_ALLOW_REGISTRATION=true` |
| `503` from `/rag/ask` or `/career/extract` | Start Ollama and pull the configured model |
| `/rag/evaluate` returns `409` | Index at least one document first |
| Login returns `429` | Wait for the rate-limit window or raise the limit |
| API fails to start in production | Set `CAREERIQ_SECRET_KEY` to 32+ characters |
| CORS errors in the browser | Add the exact frontend origin to `CAREERIQ_ALLOWED_ORIGINS` |

---

## Limitations

- No refresh tokens, password reset, email verification or RBAC yet.
- Ollama is a local single-node dependency; production needs a managed model
  endpoint for availability.
- Citation validation does not guarantee factual support.
- Lexical reranking is fast but weaker than a tuned cross-encoder.
- SQLite and local ChromaDB limit horizontal scaling.
- Retrieval evaluation heuristics are regression signals, not ground truth.
