from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    version: str


class ConfigResponse(BaseModel):
    """Non-secret configuration. Keys are reported only as configured or not."""

    llm_base_url: str
    llm_model: str
    llm_api_key_configured: bool
    llm_configured: bool
    test_execution_enabled: bool
    github_token_configured: bool
    embedding_model: str
