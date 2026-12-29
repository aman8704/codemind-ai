# Single image: the API also serves the built UI.
FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
WORKDIR /app/backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    HF_HOME=/app/models PATH=/app/backend/.venv/bin:$PATH \
    CODEMIND_STATIC_DIR=/app/static CODEMIND_DATA_DIR=/app/data \
    CODEMIND_DATABASE_URL=sqlite:////app/data/codemind.db
COPY backend/pyproject.toml backend/uv.lock ./
# Large wheels (torch) stall on slow mirrors with uv's default 30 second timeout.
RUN UV_HTTP_TIMEOUT=600 uv sync --frozen --no-dev --no-cache
# Download the embedding model at build time so the first request is not slow.
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('$EMBEDDING_MODEL')"
COPY backend/ ./
COPY --from=ui /ui/dist /app/static
RUN useradd --create-home --uid 10001 codemind && mkdir -p /app/data && chown codemind /app/data
USER codemind
EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD \
  python -c "import os,urllib.request;urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8010\")}/api/health')"
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8010} --proxy-headers --forwarded-allow-ips='*'"]
