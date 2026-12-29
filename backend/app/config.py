import os
import secrets
import tempfile
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

_WEAK_SECRET_PREFIXES = ("change-this", "marketmind-dev", "secret", "example", "dev-secret")


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _resolve_secret_key(app_env: str) -> str:
    """Require an explicit strong SECRET_KEY in production; use an out-of-repo temp key in dev only."""
    key = os.getenv("SECRET_KEY", "").strip()
    is_weak = len(key) < 32 or key.lower().startswith(_WEAK_SECRET_PREFIXES)
    if not is_weak:
        return key
    if app_env == "production":
        raise RuntimeError(
            "SECRET_KEY must be set to a strong random value (at least 32 characters) in production."
        )
    # Keep non-production secret outside the repository tree so no key file is ever committed/distributed.
    dev_path = Path(tempfile.gettempdir()) / "marketmind_dev_secret.key"
    if not dev_path.exists():
        dev_path.write_text(secrets.token_hex(32), encoding="utf-8")
        try:
            os.chmod(dev_path, 0o600)
        except OSError:
            pass
    return dev_path.read_text(encoding="utf-8").strip()


class Settings:
    APP_NAME: str = "MARKETMIND AI"
    APP_TAGLINE: str = "Autonomous Marketing Intelligence"
    APP_VERSION: str = "1.0.0"

    APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()
    DEMO_MODE: bool = _parse_bool(
        os.getenv("DEMO_MODE"),
        default=(os.getenv("APP_ENV", "development").strip().lower() != "production"),
    )

    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./marketmind.db")
    SECRET_KEY: str = _resolve_secret_key(APP_ENV)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    LLM_ENCRYPTION_KEY: str = os.getenv("LLM_ENCRYPTION_KEY", "").strip()
    TRUST_PROXY_HEADERS: bool = _parse_bool(os.getenv("TRUST_PROXY_HEADERS"), default=False)

    LOGIN_RATE_LIMIT_MAX: int = int(os.getenv("LOGIN_RATE_LIMIT_MAX", "10"))
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "300"))
    REGISTER_RATE_LIMIT_MAX: int = int(os.getenv("REGISTER_RATE_LIMIT_MAX", "5"))
    REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("REGISTER_RATE_LIMIT_WINDOW_SECONDS", "300"))

    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip() and o.strip() != "*"
    ]

    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "none").lower()
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    OPENAI_COMPATIBLE_BASE_URL: str = os.getenv("OPENAI_COMPATIBLE_BASE_URL", "")
    OPENAI_COMPATIBLE_API_KEY: str = os.getenv("OPENAI_COMPATIBLE_API_KEY", "")
    OPENAI_COMPATIBLE_MODEL: str = os.getenv("OPENAI_COMPATIBLE_MODEL", "")


settings = Settings()


def validate_runtime_security() -> None:
    """Validate security invariants during application startup."""
    if settings.APP_ENV == "production":
        _resolve_secret_key(settings.APP_ENV)
        if not settings.CORS_ORIGINS:
            raise RuntimeError("CORS_ORIGINS must specify explicit origins in production.")
