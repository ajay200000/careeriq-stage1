
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.career import router as career_router
from app.api.documents import router as documents_router
from app.api.evaluation import router as evaluation_router
from app.api.rag import router as rag_router
from app.database import initialize_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application resources."""

    initialize_database()

    yield


app = FastAPI(
    title="CareerIQ API",
    description="AI-powered Career Intelligence Backend",
    version="0.3.0",
    lifespan=lifespan,
)


allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "CareerIQ API is running"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "careeriq-api"
    }


app.include_router(
    documents_router,
    prefix="/api/v1"
)

app.include_router(
    rag_router,
    prefix="/api/v1"
)

app.include_router(
    career_router,
    prefix="/api/v1"
)

app.include_router(
    evaluation_router,
    prefix="/api/v1"
)