
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="CareerIQ API",
    description="AI-powered career intelligence backend",
    version="0.1.0"
)

# Allow our local React frontend to communicate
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
