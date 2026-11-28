"""
App settings.

Every setting can be changed with an environment variable (or a line in backend/.env).
Example: DATABASE_URL=postgresql://user:pass@host/db
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite needs zero setup, so it's the default for local development.
    # In production we use PostgreSQL (Neon) with the pgvector extension.
    database_url: str = "sqlite:///./hiresignal.db"

    # Used to sign login tokens. MUST be changed in production.
    secret_key: str = "dev-only-secret-key-change-me-in-production-please"
    access_token_minutes: int = 60 * 24  # 1 day

    # "fastembed" = real semantic embeddings (downloads a small ~130MB model once)
    # "hash"      = lightweight offline fallback (no download, less smart)
    embedding_backend: str = "fastembed"

    # Optional: makes match explanations read more naturally. Free key at console.groq.com
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"  # llama-3.3-70b-versatile was retired by Groq in Aug 2026

    # Comma-separated list of frontend URLs allowed to call this API.
    cors_origins: str = "http://localhost:5173"

    # Max AI-copilot requests per user per 10 minutes (protects your free Groq quota)
    copilot_rate_limit: int = 30

    # Fill the database with sample jobs on first start if it is empty.
    auto_seed: bool = True

    @property
    def db_url(self) -> str:
        # Some hosts give "postgres://", but SQLAlchemy needs "postgresql://"
        # Some hosts give "postgres://..."; SQLAlchemy wants "postgresql+psycopg://..." (psycopg v3 driver)
        url = self.database_url.strip()
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def is_postgres(self) -> bool:
        return self.db_url.startswith("postgresql")


settings = Settings()
