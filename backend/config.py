"""Configuration module for CyberShield backend.

Uses environment variables so development and production environments
never hardcode secrets or database URLs.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


from urllib.parse import urlparse


def _normalize_database_url(url: str | None) -> str:
    """Normalize PostgreSQL URLs for SQLAlchemy + psycopg compatibility."""
    if not url:
        return f"sqlite:///{(BASE_DIR / 'cybershield.db').as_posix()}"
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _is_production_env() -> bool:
    env_name = (
        os.getenv("CYBERSHIELD_ENV")
        or os.getenv("APP_ENV")
        or os.getenv("FLASK_ENV")
        or ""
    ).strip().lower()
    if env_name in {"production", "prod"}:
        return True
    if env_name in {"development", "dev", "test", "testing"}:
        return False
    return os.getenv("RENDER", "").strip().lower() == "true"


_INSECURE_SECRET_KEYS = {
    "",
    "dev-only-change-in-production-cybershield",
    "replace-with-a-long-random-secret-key",
    "changeme",
    "secret",
    "your-secret-key",
}


def validate_production_config(config_obj: dict) -> list[str]:
    """Validate mandatory security settings when running in production mode.

    Raises RuntimeError on critical misconfigurations (missing/default SECRET_KEY,
    wildcard CORS). Returns a list of non-fatal warning strings.
    """
    if config_obj.get("TESTING") or not config_obj.get("IS_PRODUCTION"):
        return []

    errors: list[str] = []
    warnings: list[str] = []

    secret_key = str(config_obj.get("SECRET_KEY") or "").strip()
    if secret_key in _INSECURE_SECRET_KEYS or len(secret_key) < 24:
        errors.append(
            "SECRET_KEY must be set to a cryptographically strong random value "
            "(at least 24 characters) in production."
        )

    if config_obj.get("DEBUG"):
        errors.append("FLASK_DEBUG must be false in production.")

    origins = config_obj.get("ALLOWED_ORIGINS") or []
    if any(str(o).strip() == "*" for o in origins):
        errors.append("ALLOWED_ORIGINS cannot contain wildcard '*' in production.")

    public_url = str(config_obj.get("PUBLIC_SITE_URL") or "").strip()
    if public_url:
        parsed = urlparse(public_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local"):
            errors.append(
                "PUBLIC_SITE_URL must be a public HTTPS origin (not localhost or HTTP) in production."
            )
    else:
        warnings.append(
            "PUBLIC_SITE_URL is unset: verifiable certificate QR issuance will return 503 "
            "instead of generating localhost fallback URLs."
        )

    if not str(config_obj.get("CERT_ADMIN_TOKEN") or "").strip():
        warnings.append(
            "CERT_ADMIN_TOKEN is unset: admin certificate revocation endpoint will return 503."
        )

    workers = int(config_obj.get("WEB_CONCURRENCY") or 1)
    rl_uri = str(config_obj.get("RATELIMIT_STORAGE_URI") or "memory://").strip().lower()
    if workers > 1 and rl_uri.startswith("memory://"):
        warnings.append(
            f"WEB_CONCURRENCY={workers} with RATELIMIT_STORAGE_URI=memory:// creates separate "
            "per-worker rate limit counters. Configure a shared store (e.g. Redis) or set WEB_CONCURRENCY=1."
        )

    if errors:
        raise RuntimeError("Invalid CyberShield production configuration: " + " | ".join(errors))
    return warnings


def _parse_origins(raw: str | None) -> list[str]:
    if not raw:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-in-production-cybershield")
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.getenv("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {
            "pool_pre_ping": True,
            "pool_size": 2,
            "max_overflow": 3,
            "pool_recycle": 300,
            # Required for Supabase / PgBouncer transaction poolers (port 6543) with psycopg3.
            "connect_args": {"prepare_threshold": None},
        }
        if SQLALCHEMY_DATABASE_URI.startswith("postgresql+psycopg://")
        else {"pool_pre_ping": True}
    )

    # CORS
    ALLOWED_ORIGINS = _parse_origins(os.getenv("ALLOWED_ORIGINS"))

    # Rate Limiting (configurable; set Redis URI when WEB_CONCURRENCY > 1)
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "120 per minute")
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    WEB_CONCURRENCY = int(os.getenv("WEB_CONCURRENCY", "1"))

    # Uploads & Processing Limits
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
    MAX_IMAGE_DIMENSION = int(os.getenv("MAX_IMAGE_DIMENSION", "4096"))
    MAX_AUDIO_SECONDS = int(os.getenv("MAX_AUDIO_SECONDS", "60"))
    MAX_TEXT_LENGTH = int(os.getenv("MAX_TEXT_LENGTH", "10000"))

    # Tesseract OCR
    TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()

    # Faster Whisper (local multilingual speech-to-text; medium + CUDA int8_float16 with CPU int8 fallback)
    WHISPER_MODEL = os.getenv("WHISPER_MODEL", "medium").strip()
    WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cuda").strip()
    WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8_float16").strip()
    WHISPER_BEAM_SIZE = int(os.getenv("WHISPER_BEAM_SIZE", "5"))

    # Local offline translation (NLLB-200 CTranslate2 int8 — en <-> kn <-> hi)
    TRANSLATION_MODEL = os.getenv("TRANSLATION_MODEL", "JustFrederik/nllb-200-distilled-600M-ct2-int8").strip()
    TRANSLATION_ENABLED = os.getenv("TRANSLATION_ENABLED", "true").lower() == "true"

    # Gemini AI (optional ShieldBot integration — BACKEND ONLY!)
    # Public deployments stay in offline 32-FAQ mode by default.
    # Enable GEMINI_ENABLED=true ONLY for eligible adult-only testing.
    GEMINI_ENABLED = os.getenv("GEMINI_ENABLED", "false").lower() == "true"
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    GEMINI_ADULT_TESTING_ONLY = True

    # Environment flags
    IS_PRODUCTION = _is_production_env()
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    TESTING = False

    # Secure HttpOnly server-managed session cookie for quiz-attempt ownership recovery
    # (allows verified certificate issuance after mobile refreshes without exposing tokens to JS)
    SESSION_COOKIE_NAME = "cs_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PRODUCTION

    # Certificate Verification & Security
    # Set PUBLIC_SITE_URL to your deployed frontend origin (e.g. https://your-domain.com)
    # Never hardcode localhost or a production domain inside routes.
    PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "").strip().rstrip("/")
    # Admin token authorizing POST /api/certificates/<id>/revoke (keep secret in env only)
    CERT_ADMIN_TOKEN = os.getenv("CERT_ADMIN_TOKEN", "").strip()


class TestConfig(Config):
    TESTING = True
    IS_PRODUCTION = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    GEMINI_ENABLED = False
    GEMINI_API_KEY = ""
