import logging

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import require_token
from app.db.session import SessionDep
from app.schemas.system import ConfigResponse, HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request, response: Response, session: SessionDep) -> HealthResponse:
    try:
        # Querying a real table also detects missing migrations.
        session.execute(text("SELECT 1 FROM repositories LIMIT 1"))
        database = "ok"
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        database = "unavailable"
        response.status_code = 503
    return HealthResponse(
        status="ok" if database == "ok" else "degraded",
        database=database,
        version=request.app.version,
    )


@router.get("/config", response_model=ConfigResponse, dependencies=[Depends(require_token)])
def config(request: Request) -> ConfigResponse:
    settings = request.app.state.settings
    return ConfigResponse(
        llm_base_url=settings.llm_base_url,
        llm_model=settings.llm_model,
        llm_api_key_configured=bool(settings.llm_api_key),
        llm_configured=settings.llm_configured,
        test_execution_enabled=settings.enable_test_execution,
        github_token_configured=bool(settings.github_token),
        embedding_model=settings.embedding_model,
    )
