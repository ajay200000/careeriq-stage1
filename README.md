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
