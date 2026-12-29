"""Application factory. Run with: uvicorn app.main:create_app --factory"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.api.routes import assistant, repositories, system
from app.core.config import Settings, get_settings
from app.core.errors import NotFoundError, register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import BodySizeLimitMiddleware, RequestContextMiddleware
from app.core.security import RateLimiter, require_token
from app.db.session import build_engine
from app.services.container import build_services

logger = logging.getLogger(__name__)


def _serve_frontend(app: FastAPI, static_dir: Path) -> None:
    root = static_dir.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise NotFoundError("Not found")
        target = (root / path).resolve()
        if not (target.is_relative_to(root) and target.is_file()):
            target = root / "index.html"  # client-side routes
        return FileResponse(target)


def create_app(settings: Settings | None = None, **overrides) -> FastAPI:
    """`overrides` are passed to build_services (tests inject fakes)."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = build_engine(settings.database_url)
    session_factory = sessionmaker(engine, expire_on_commit=False)
    services = build_services(settings, session_factory, **overrides)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("CodeMind AI starting (%s)", settings.environment)
        try:
            services.indexer.recover_interrupted()
        except SQLAlchemyError:
            logger.error("Database not ready. Run: alembic upgrade head")
        yield
        services.indexer.shutdown()
        engine.dispose()

    production = settings.environment == "production"
    app = FastAPI(
        title="CodeMind AI",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if production else "/api/docs",
        openapi_url=None if production else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.services = services
    app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)

    # The last middleware added runs first.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_error_handlers(app)
    app.include_router(system.router, prefix="/api")
    protected = [Depends(require_token)]
    app.include_router(repositories.router, prefix="/api", dependencies=protected)
    app.include_router(assistant.router, prefix="/api", dependencies=protected)
    if settings.static_dir and settings.static_dir.is_dir():
        _serve_frontend(app, settings.static_dir)
    return app
