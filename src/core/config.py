"""Central application configuration.

Single source of truth for settings. Grouped by concern but kept in one
``Settings`` class so ``get_settings()`` stays cheap and cache-friendly.

Legacy code imports ``from helpers.config import get_settings``; that module now
re-exports from here, so both paths return the same cached instance.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SRC_DIR = Path(__file__).resolve().parent.parent  # .../src

# Resolve .env regardless of the current working directory (repo root, src/, or
# a container). First match wins; a real environment variable always overrides.
_ENV_FILES = (
    _SRC_DIR / ".env",
    _SRC_DIR.parent / ".env",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(p) for p in _ENV_FILES],
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # ─────────────────────────── App ────────────────────────────
    APP_NAME: str = "ai-realestate"
    APP_VERSION: str = "0.1.0"
    ENV: Literal["local", "dev", "staging", "prod"] = "local"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v1"
    # CORS — mobile (Expo web) + developer portal origins. "*" only for local dev.
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["*"])

    # ─────────────────────────── Database ───────────────────────
    POSTGRES_USERNAME: str = "postgres"
    POSTGRES_PASSWORD: SecretStr = SecretStr("postgres")
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_MAIN_DATABASE: str = "realestate"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ASYNC_DATABASE_URL(self) -> str:  # noqa: N802
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USERNAME}:"
            f"{self.POSTGRES_PASSWORD.get_secret_value()}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_MAIN_DATABASE}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def SYNC_DATABASE_URL(self) -> str:  # noqa: N802
        """psycopg (v3) sync URL — used by Alembic and the LangGraph checkpointer."""
        return (
            f"postgresql+psycopg://{self.POSTGRES_USERNAME}:"
            f"{self.POSTGRES_PASSWORD.get_secret_value()}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_MAIN_DATABASE}"
        )

    # ─────────────────────────── Redis (optional) ───────────────
    REDIS_URL: str | None = None  # unset → in-process fallback

    # ─────────────────────────── Auth / security ────────────────
    JWT_SECRET: SecretStr = SecretStr("change-me-in-prod")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    PASSWORD_HASH_SCHEME: Literal["argon2", "bcrypt"] = "argon2"

    # ─────────────────────────── Security posture ───────────────
    # Hardening switches (security spec §21, §35, §44–47, §69, §105–107).
    # Defaults are safe for local dev; `validate_production()` rejects the
    # permissive ones when ENV=prod.
    SECURITY_HEADERS_ENABLED: bool = True
    CSP_POLICY: str | None = None  # None → CSP_DEFAULT in core.http_security
    HSTS_MAX_AGE: int = 31_536_000  # 1 year
    HSTS_ENABLED: bool = True  # emitted only on https requests
    TRUSTED_HOSTS: list[str] = Field(default_factory=lambda: ["*"])
    # Request body ceiling enforced before the route sees anything (§69).
    MAX_REQUEST_BYTES: int = 100 * 1024 * 1024  # covers the 80 MB 3D ceiling
    MAX_JSON_BYTES: int = 1 * 1024 * 1024

    # ─────────────────────────── Rate limiting (§21–22) ─────────
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    RATE_LIMIT_PUBLIC: int = 120       # unauthenticated reads / min
    RATE_LIMIT_AUTHENTICATED: int = 300
    RATE_LIMIT_SEARCH: int = 60
    RATE_LIMIT_AI: int = 20            # /chat and other LLM turns
    RATE_LIMIT_VOICE_TOKEN: int = 6    # Gemini Live session mints / min
    RATE_LIMIT_UPLOAD: int = 20
    RATE_LIMIT_ADMIN: int = 60
    RATE_LIMIT_PASSWORD: int = 5       # login / register / reset per min
    # Progressive delay on repeated auth failures (§10). Never a permanent lock.
    LOGIN_FAILURE_THRESHOLD: int = 5
    LOGIN_FAILURE_WINDOW_SECONDS: int = 900
    LOGIN_BLOCK_BASE_SECONDS: int = 30
    LOGIN_BLOCK_MAX_SECONDS: int = 900

    # ─────────────────────────── AI guardrails (§22–23) ─────────
    AI_MAX_PROMPT_CHARS: int = 4000
    AI_MAX_TOOL_CALLS_PER_TURN: int = 12
    AI_MAX_GRAPH_STEPS: int = 25
    AI_TURN_TIMEOUT_SECONDS: int = 60
    AI_MAX_CONTEXT_CHARS: int = 24_000
    AI_MAX_RETRIEVED_CHARS: int = 4000  # per retrieved chunk fed to a model

    # ─────────────────────────── Voice abuse limits (§7) ────────
    VOICE_MAX_CONCURRENT_SESSIONS: int = 2
    VOICE_MAX_SESSIONS_PER_DAY: int = 40
    VOICE_MAX_SESSION_SECONDS: int = 900

    # ─────────────────────────── Session / MFA (§9, §11) ────────
    # How long a team invitation link stays usable. Short enough that a
    # leaked link ages out on its own, long enough to survive a weekend.
    INVITATION_EXPIRE_DAYS: int = 7
    MFA_ISSUER: str = "AI Real Estate"
    MFA_REQUIRED_FOR_ADMINS: bool = False  # flip on once admins have enrolled
    PASSWORD_RESET_TTL_MINUTES: int = 30

    # ─────────────────────────── External fetch / SSRF (§32) ────
    # Hostnames the backend may reach when it follows a user-supplied URL.
    # Empty list = no outbound fetching of user URLs at all (current default).
    URL_FETCH_ALLOWED_HOSTS: list[str] = Field(default_factory=list)
    URL_ALLOW_HTTP: bool = True  # dev convenience; forced False in prod

    # ─────────────────────────── Ingestion limits (§84) ─────────
    IMPORT_MAX_ROWS: int = 20_000
    IMPORT_MAX_COLUMNS: int = 60
    IMPORT_MAX_MB: int = 15
    IMPORT_TIMEOUT_SECONDS: int = 60
    IMAGE_MAX_MB: int = 8

    # ─────────────────────────── File upload ────────────────────
    FILE_ALLOWED_TYPES: list[str] = Field(
        default_factory=lambda: [
            "text/plain",
            "application/pdf",
            "text/csv",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ]
    )
    FILE_MAX_SIZE: int = 25  # MB
    FILE_DEFAULT_CHUNK_SIZE: int = 512_000  # bytes, streaming read size

    # ─────────────────────────── LLM ────────────────────────────
    GENERATION_BACKEND: Literal["OPENAI", "COHERE", "GEMINI"] = "OPENAI"
    EMBEDDING_BACKEND: Literal["OPENAI", "COHERE"] = "COHERE"

    OPENAI_API_KEY: SecretStr | None = None
    OPENAI_API_URL: str | None = None
    COHERE_API_KEY: SecretStr | None = None
    GEMINI_API_KEY: SecretStr | None = None

    GENERATION_MODEL_ID: str = "gpt-4o-mini"
    GENERATION_MODEL_ID_LITERAL: list[str] = Field(
        default_factory=lambda: ["gpt-4o-mini", "gpt-4o"]
    )
    # D1: Cohere multilingual v3, 1024 dims. Changing the size => full re-embed.
    EMBEDDING_MODEL_ID: str = "embed-multilingual-v3.0"
    EMBEDDING_MODEL_SIZE: int = 1024

    INPUT_DEFAULT_MAX_CHARACTERS: int = 1024
    GENERATION_DEFAULT_MAX_TOKENS: int = 1024
    GENERATION_DEFAULT_TEMPERATURE: float = 0.1

    # ─────────────────────────── Vector DB ──────────────────────
    VECTOR_DB_BACKEND: Literal["PGVECTOR", "QDRANT"] = "PGVECTOR"
    VECTOR_DB_PATH: str = "qdrant_db"
    VECTOR_DB_DISTANCE_METHOD: Literal["cosine", "dot"] = "cosine"
    VECTOR_DB_PGVEC_INDEX_THRESHOLD: int = 100

    # ─────────────────────────── Hybrid retrieval ───────────────
    RETRIEVAL_VECTOR_TOP_K: int = 20
    RETRIEVAL_FTS_TOP_K: int = 20
    RETRIEVAL_RRF_K: int = 60
    RETRIEVAL_FINAL_TOP_K: int = 8
    # vector hits below this cosine similarity don't count as "support"
    RETRIEVAL_MIN_VECTOR_SCORE: float = 0.25
    RERANK_ENABLED: bool = False
    RERANK_BACKEND: Literal["COHERE"] = "COHERE"
    RERANK_MODEL_ID: str = "rerank-multilingual-v3.0"

    # ─────────────────────────── Voice (Gemini Live) ────────────
    # NOTE: verify the exact current Live model id against Gemini docs before enabling.
    GEMINI_LIVE_MODEL: str = "gemini-3.1-flash-live-preview"
    GEMINI_LIVE_VOICE: str = "Aoede"
    GEMINI_LIVE_EPHEMERAL_TOKEN_TTL: int = 600  # seconds
    GEMINI_LIVE_SESSION_TTL: int = 1800  # seconds
    GEMINI_LIVE_INPUT_SAMPLE_RATE: int = 16000
    GEMINI_LIVE_OUTPUT_SAMPLE_RATE: int = 24000
    VOICE_STORE_TRANSCRIPTS: bool = True
    VOICE_STORE_AUDIO: bool = False

    # ─────────────────────────── Object storage ────────────────
    S3_ENDPOINT_URL: str | None = None  # set for MinIO; unset => real AWS
    S3_BUCKET: str = "realestate-assets"
    S3_REGION: str = "us-east-1"
    S3_ACCESS_KEY: SecretStr | None = None
    S3_SECRET_KEY: SecretStr | None = None
    S3_PUBLIC_BASE_URL: str | None = None  # CDN / public prefix for read URLs
    S3_PRESIGN_EXPIRE_SECONDS: int = 900
    # Local-filesystem fallback when no S3 credentials are configured (dev/tests).
    LOCAL_STORAGE_DIR: str = "assets/storage"
    DOC_MAX_MB: int = 25
    MODEL_3D_MAX_MB: int = 80
    MODEL_3D_ALLOWED_FORMATS: list[str] = Field(default_factory=lambda: ["glb", "gltf"])

    # ─────────────────────────── Inventory freshness ───────────
    INVENTORY_FRESHNESS_DAYS: int = 14
    INVENTORY_STALE_EXCLUDES_FROM_RECO: bool = True

    # ─────────────────────────── Investment assumptions ────────
    # All ESTIMATE / ASSUMPTION — never presented as guaranteed (spec §18, §39).
    ASSUMED_GROSS_RENTAL_YIELD: float = 0.06
    ASSUMED_VACANCY_RATE: float = 0.10
    ASSUMED_MGMT_COST_RATE: float = 0.08  # of gross rent
    ASSUMED_ANNUAL_APPRECIATION: float = 0.10

    # ─────────────────────────── Recommendation weights ────────
    # Must sum to 1.0 (validated by RecommendationService at load).
    RECO_WEIGHT_FINANCIAL: float = 0.30
    RECO_WEIGHT_LOCATION: float = 0.20
    RECO_WEIGHT_UNIT: float = 0.15
    RECO_WEIGHT_PAYMENT: float = 0.15
    RECO_WEIGHT_DELIVERY: float = 0.10
    RECO_WEIGHT_DEVELOPER: float = 0.05
    RECO_WEIGHT_INVESTMENT: float = 0.05

    # ─────────────────────────── Observability ─────────────────
    LANGSMITH_TRACING: bool = False
    LANGSMITH_API_KEY: SecretStr | None = None
    LANGSMITH_PROJECT: str = "ai-realestate"
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    # ─────────────────────────── i18n ──────────────────────────
    PRIMARY_LANG: str = "ar"
    DEFAULT_LANG: str = "en"

    # ─────────────────────────── Audit log (§57, §102) ──────────
    AUDIT_ENABLED: bool = True
    AUDIT_RETENTION_DAYS: int = 365

    # ─────────────────────────── Production guardrails ──────────
    @property
    def is_prod(self) -> bool:
        return self.ENV in ("staging", "prod")

    def production_issues(self) -> list[str]:
        """Configuration that must never reach staging/production (§44, §60, §5)."""
        issues: list[str] = []
        if self.DEBUG:
            issues.append("DEBUG must be false outside local/dev")
        if self.JWT_SECRET.get_secret_value() in ("change-me-in-prod", "", "secret"):
            issues.append("JWT_SECRET is still the default placeholder")
        if len(self.JWT_SECRET.get_secret_value()) < 32:
            issues.append("JWT_SECRET must be at least 32 characters")
        if "*" in self.CORS_ORIGINS:
            issues.append("CORS_ORIGINS must list explicit origins, never '*'")
        if any(o.startswith("http://") for o in self.CORS_ORIGINS):
            issues.append("CORS_ORIGINS must be https:// in production")
        if "*" in self.TRUSTED_HOSTS:
            issues.append("TRUSTED_HOSTS must list explicit hostnames")
        if self.POSTGRES_PASSWORD.get_secret_value() in ("postgres", "password", ""):
            issues.append("POSTGRES_PASSWORD is a well-known default")
        if not self.RATE_LIMIT_ENABLED:
            issues.append("RATE_LIMIT_ENABLED must stay true")
        if not self.SECURITY_HEADERS_ENABLED:
            issues.append("SECURITY_HEADERS_ENABLED must stay true")
        if self.REDIS_URL is None:
            issues.append("REDIS_URL must be set so rate limits are shared across workers")
        if self.URL_ALLOW_HTTP:
            issues.append("URL_ALLOW_HTTP must be false in production")
        if self.VOICE_STORE_AUDIO:
            issues.append("VOICE_STORE_AUDIO must stay false (§101)")
        return issues

    def validate_production(self) -> None:
        """Raise on an unsafe production configuration. Called at startup."""
        if not self.is_prod:
            return
        issues = self.production_issues()
        if issues:
            raise RuntimeError(
                f"unsafe configuration for ENV={self.ENV}: " + "; ".join(issues)
            )

    # ─────────────────────────── Back-compat aliases ───────────
    # Legacy names still referenced by not-yet-migrated modules.
    @property
    def INPUT_DAFAULT_MAX_CHARACTERS(self) -> int:  # noqa: N802 (legacy typo)
        return self.INPUT_DEFAULT_MAX_CHARACTERS

    @property
    def GENERATION_DAFAULT_MAX_TOKENS(self) -> int:  # noqa: N802
        return self.GENERATION_DEFAULT_MAX_TOKENS

    @property
    def GENERATION_DAFAULT_TEMPERATURE(self) -> float:  # noqa: N802
        return self.GENERATION_DEFAULT_TEMPERATURE


@lru_cache
def get_settings() -> Settings:
    return Settings()
