"""
App settings, read from environment variables (and the backend/.env file).

Every setting has a safe default, so the app starts even with an empty .env.
If no job API keys are set, the app runs in DEMO MODE with sample jobs.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# backend/ folder (this file is backend/app/config.py)
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"

# Load backend/.env if it exists. Real environment variables win.
load_dotenv(BACKEND_DIR / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _key(name: str) -> str:
    """Read an API key. Placeholders from .env.example ("your_...") count as empty."""
    value = os.getenv(name, "").strip()
    return "" if value.lower().startswith("your_") else value


def _list(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings:
    # --- Job APIs ---
    JSEARCH_API_KEY: str = _key("JSEARCH_API_KEY")
    JSEARCH_HOST: str = os.getenv("JSEARCH_HOST", "jsearch.p.rapidapi.com").strip()
    JSEARCH_COUNTRY: str = os.getenv("JSEARCH_COUNTRY", "in").strip()

    ADZUNA_APP_ID: str = _key("ADZUNA_APP_ID")
    ADZUNA_APP_KEY: str = _key("ADZUNA_APP_KEY")
    ADZUNA_COUNTRY: str = os.getenv("ADZUNA_COUNTRY", "in").strip()

    # Company career boards (public, free). Comma-separated board names,
    # e.g. GREENHOUSE_COMPANIES=razorpay,postman   LEVER_COMPANIES=cred
    GREENHOUSE_COMPANIES: list[str] = _list("GREENHOUSE_COMPANIES")
    LEVER_COMPANIES: list[str] = _list("LEVER_COMPANIES")

    # --- Behaviour ---
    MAX_JOBS: int = _int("MAX_JOBS", 50)
    REQUEST_TIMEOUT_SECONDS: int = _int("REQUEST_TIMEOUT_SECONDS", 8)
    CACHE_TTL_HOURS: int = _int("CACHE_TTL_HOURS", 6)
    CACHE_DB_PATH: str = os.getenv("CACHE_DB_PATH", str(BACKEND_DIR / "job_cache.sqlite3"))
    MAX_UPLOAD_MB: int = _int("MAX_UPLOAD_MB", 5)

    # Requests allowed per IP per minute (upload + search each)
    RATE_LIMIT_PER_MINUTE: int = _int("RATE_LIMIT_PER_MINUTE", 10)

    # "minilm" = all-MiniLM-L6-v2 (real app). "simple" = fast word-count
    # matcher used in tests or if the model can't be loaded.
    MATCHER_MODE: str = os.getenv("MATCHER_MODE", "minilm").strip().lower()
    MODEL_NAME: str = os.getenv("MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
    # Cosine similarity range stretched to 0-100% (measure with scripts/calibrate.py)
    MATCH_SIM_LOW: float = _float("MATCH_SIM_LOW", 0.15)
    MATCH_SIM_HIGH: float = _float("MATCH_SIM_HIGH", 0.70)

    # Search tuning
    JSEARCH_PAGES: int = _int("JSEARCH_PAGES", 2)  # each page = ~10 jobs; may count as extra API calls
    MIN_RESULTS_BEFORE_FALLBACK: int = _int("MIN_RESULTS_BEFORE_FALLBACK", 10)

    # Frontend URLs allowed to call the API (CORS)
    CORS_ORIGINS: list[str] = _list("CORS_ORIGINS") or [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def demo_mode(self) -> bool:
        """True when no job source is configured -> use sample jobs."""
        has_jsearch = bool(self.JSEARCH_API_KEY)
        has_adzuna = bool(self.ADZUNA_APP_ID and self.ADZUNA_APP_KEY)
        has_boards = bool(self.GREENHOUSE_COMPANIES or self.LEVER_COMPANIES)
        return not (has_jsearch or has_adzuna or has_boards)


settings = Settings()
