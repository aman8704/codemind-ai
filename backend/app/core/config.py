"""Application settings, loaded from environment variables and `backend/.env`."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CODEMIND_",
        env_file=BACKEND_DIR / ".env",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # SQLite by default; set a postgresql+psycopg:// URL to switch databases.
    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'codemind.db'}"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_request_bytes: int = Field(default=1_000_000, gt=0)

    # Secrets are SecretStr so they are masked in logs and reprs.
    github_token: SecretStr | None = None
    llm_api_key: SecretStr | None = None
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = ""
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    llm_timeout_seconds: float = 90
    data_dir: Path = BACKEND_DIR / "data"

    # Access control. Required when environment=production.
    api_token: SecretStr | None = None
    rate_limit_per_minute: int = 20

    # Ingestion limits
    max_file_bytes: int = 200_000
    max_files: int = 1_500
    max_total_bytes: int = 20_000_000
    max_archive_bytes: int = 80_000_000

    # Retrieval. Lower max_context_chars for models with a small context window.
    retrieval_top_k: int = 8
    retrieval_min_score: float = 0.2
    max_context_chars: int = 24_000

    # Running generated tests needs Docker and is off unless explicitly enabled.
    enable_test_execution: bool = False
    sandbox_image: str = "codemind-sandbox"
    sandbox_timeout_seconds: int = 60

    static_dir: Path | None = None
    semgrep_config: str = str(BACKEND_DIR / "app" / "analysis" / "rules" / "semgrep.yml")

    @property
    def llm_configured(self) -> bool:
        host = urlparse(self.llm_base_url).hostname
        local = host in {"localhost", "127.0.0.1", "host.docker.internal"}
        return bool(self.llm_model) and (bool(self.llm_api_key) or local)

    @model_validator(mode="after")
    def require_token_in_production(self) -> "Settings":
        token = self.api_token.get_secret_value() if self.api_token else ""
        if self.environment == "production" and len(token) < 16:
            raise ValueError("CODEMIND_API_TOKEN (16+ characters) is required in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
