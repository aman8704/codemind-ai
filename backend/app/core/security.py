"""Optional bearer-token access control and in-memory rate limiting."""

import hmac
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from app.core.errors import AppError


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


def require_token(request: Request) -> None:
    token = request.app.state.settings.api_token
    if not token:
        return
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not hmac.compare_digest(supplied.encode(), token.get_secret_value().encode()):
        raise UnauthorizedError("A valid access token is required")


class RateLimiter:
    """Sliding one-minute window per client. Per process: use Redis to scale out."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > 60:
                hits.popleft()
            if len(hits) >= self.per_minute:
                raise RateLimitedError("Too many requests. Try again in a minute.")
            hits.append(now)


def rate_limit(request: Request) -> None:
    """Applied to endpoints that call GitHub, the LLM or run subprocesses."""
    client = request.client.host if request.client else "unknown"
    request.app.state.rate_limiter.check(client)
