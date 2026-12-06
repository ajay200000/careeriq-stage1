from fastapi import FastAPI

app = FastAPI(
    title="CareerIQ API",
    description="API for resume and job-description intelligence.",
    version="0.1.0",
)


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {"message": "CareerIQ API is running"}


@app.get("/health", tags=["system"])
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "careeriq-api"}
