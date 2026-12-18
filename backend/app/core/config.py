import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()
load_dotenv("backend/.env")


def _cors_list() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]


def _int_env(name: str, default: int) -> int:
    return int(os.getenv(name) or str(default))


MIN_HS256_SECRET_BYTES = 32


def validate_jwt_secret(secret: str, algorithm: str = "HS256") -> None:
    """Validate that JWT_SECRET is present and meets minimum key length for HS256."""
    if not secret or not secret.strip():
        raise ValueError("JWT_SECRET environment variable must be set and non-empty.")
    if algorithm.upper().startswith("HS") and len(secret.encode("utf-8")) < MIN_HS256_SECRET_BYTES:
        raise ValueError(
            f"JWT_SECRET must be at least {MIN_HS256_SECRET_BYTES} bytes for {algorithm}."
        )


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://loglens:loglens@localhost:5432/loglens",
        )
    )
    jwt_secret: str = field(
        default_factory=lambda: os.getenv("JWT_SECRET", "")
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = field(
        default_factory=lambda: _int_env("JWT_EXPIRE_MINUTES", 1440)
    )
    storage_dir: str = field(
        default_factory=lambda: os.getenv("STORAGE_DIR", "storage")
    )
    max_file_size_bytes: int = field(
        default_factory=lambda: _int_env("MAX_FILE_SIZE_MB", 10) * 1024 * 1024
    )
    cors_origins: list[str] = field(default_factory=_cors_list)
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
    )
    llm_analysis_model: str = field(
        default_factory=lambda: (
            os.getenv("LLM_ANALYSIS_MODEL")
            or os.getenv("LLM_MODEL")
            or "openai/gpt-oss-20b"
        )
    )
    llm_investigation_model: str = field(
        default_factory=lambda: (
            os.getenv("LLM_INVESTIGATION_MODEL")
            or os.getenv("LLM_MODEL")
            or "openai/gpt-oss-120b"
        )
    )
    llm_resolution_model: str = field(
        default_factory=lambda: (
            os.getenv("LLM_RESOLUTION_MODEL")
            or os.getenv("LLM_MODEL")
            or "qwen/qwen3.8-27b"
        )
    )
    llm_api_key: str = field(
        default_factory=lambda: os.getenv(
            "LLM_API_KEY", os.getenv("OPENAI_API_KEY", "")
        )
    )
    llm_base_url: str | None = field(
        default_factory=lambda: os.getenv("LLM_BASE_URL") or None
    )
    analysis_evidence_budget: int = field(
        default_factory=lambda: _int_env("ANALYSIS_EVIDENCE_BUDGET", 30)
    )
    investigation_evidence_budget: int = field(
        default_factory=lambda: _int_env("INVESTIGATION_EVIDENCE_BUDGET", 30)
    )
    investigation_group_budget: int = field(
        default_factory=lambda: _int_env("INVESTIGATION_GROUP_BUDGET", 12)
    )
    max_record_raw_chars: int = field(
        default_factory=lambda: _int_env("MAX_RECORD_RAW_CHARS", 250)
    )
    max_llm_payload_chars: int = field(
        default_factory=lambda: _int_env("MAX_LLM_PAYLOAD_CHARS", 14000)
    )


settings = Settings()
