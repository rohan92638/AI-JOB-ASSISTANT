"""
FastAPI entry point.

Run (from the backend folder):
    uvicorn app.main:app --reload
Then open http://localhost:8000/docs to try the API in your browser.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import jobs, resume
from app.services.cache import Cache
from app.services.job_fetcher import JobFetcher
from app.services.matcher import load_encoder
from app.services.rate_limit import RateLimiter

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(name)s: %(message)s")
log = logging.getLogger("job-finder")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs ONCE when the server starts: load the model and set up helpers
    app.state.encoder = load_encoder(
        settings.MATCHER_MODE, settings.MODEL_NAME, settings.MATCH_SIM_LOW, settings.MATCH_SIM_HIGH
    )
    app.state.fetcher = JobFetcher(settings, Cache(settings.CACHE_DB_PATH, settings.CACHE_TTL_HOURS))
    app.state.limiter = RateLimiter(settings.RATE_LIMIT_PER_MINUTE)
    if settings.demo_mode:
        log.warning("No job API keys found in backend/.env -> DEMO MODE (sample jobs).")
    log.info("Ready. Matcher: %s", app.state.encoder.name)
    yield


app = FastAPI(
    title="AI Resume-Based Job Finder",
    version="1.0.0",
    description="Upload a resume, get matching jobs ranked by all-MiniLM-L6-v2.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """Any crash: full details go to the backend window, a short message to the user."""
    log.exception("Unexpected error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": f"Something went wrong on the server ({type(exc).__name__}). "
                           "The details are in the backend window."},
    )


app.include_router(resume.router)
app.include_router(jobs.router)


@app.get("/api/health", tags=["health"])
def health():
    encoder = getattr(app.state, "encoder", None)
    return {
        "status": "ok",
        "matcher": encoder.name if encoder else "not loaded",
        "demo_mode": settings.demo_mode,
    }
