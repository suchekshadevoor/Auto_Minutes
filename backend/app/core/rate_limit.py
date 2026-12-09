from collections import defaultdict, deque
import time
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window per-client IP rate limiter for API routes."""

    def __init__(self, app):
        super().__init__(app)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in {"/", "/health", "/api/health"} or request.method == "OPTIONS":
            return await call_next(request)

        limit = get_settings().rate_limit_requests_per_minute
        if limit <= 0:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._buckets[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()

        if len(bucket) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
            )

        bucket.append(now)
        return await call_next(request)
