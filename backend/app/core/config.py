import os
from pathlib import Path
from dotenv import load_dotenv

# Anchor dotenv path to the backend directory
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env.local", override=True)
# Also load from current working directory if different
load_dotenv()


class Settings:
    PROJECT_NAME: str = os.getenv("APP_NAME", os.getenv("PROJECT_NAME", "MAXX Backend"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/maxx_db",
    )
    DB_ECHO: bool = os.getenv("DB_ECHO", "false").lower() in ("true", "1", "yes")

    # Logging & Privacy
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
    DEBUG_LOG_RAW_CONTENT: bool = os.getenv("DEBUG_LOG_RAW_CONTENT", "false").lower() in ("true", "1", "yes")

    # Local AI (Ollama)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_CHAT_MODEL: str = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5-coder:14b")
    OLLAMA_EMBED_MODEL: str = os.getenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large")

    # Retrieval Scoring Weights (ADR-017: canonical 5-component formula)
    WEIGHT_SIMILARITY: float = 0.55
    WEIGHT_SALIENCE: float = 0.15
    WEIGHT_IMPORTANCE: float = 0.15
    WEIGHT_RETRIEVAL_COUNT: float = 0.10
    WEIGHT_RECENCY: float = 0.05
    RECENCY_HALF_LIFE_HOURS: float = 24.0

    # Memory Deduplication & Diversity
    DEDUP_THRESHOLD: float = 0.20
    MMR_LAMBDA: float = 0.60

    # Intent-Specific Similarity Thresholds (ADR-021)
    SIMILARITY_THRESHOLD_GENERAL: float = 0.70
    SIMILARITY_THRESHOLD_GOALS: float = 0.45
    SIMILARITY_THRESHOLD_PREFERENCES: float = 0.50
    SIMILARITY_THRESHOLD_PROJECTS: float = 0.50
    SIMILARITY_THRESHOLD_SELF_SUMMARY: float = 0.00

    # MMR Limits
    MMR_LIMIT_GENERAL: int = 5
    MMR_LIMIT_GOALS: int = 5
    MMR_LIMIT_PREFERENCES: int = 5
    MMR_LIMIT_PROJECTS: int = 6
    MMR_LIMIT_SELF_SUMMARY: int = 7


settings = Settings()
