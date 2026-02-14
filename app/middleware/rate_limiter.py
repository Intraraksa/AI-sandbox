"""
Rate Limiter Middleware — Redis-based sliding window rate limiting.
"""

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import settings
from app.db.redis import redis_manager


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware using Redis sliding window counter.
    Limits requests per minute per client IP.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip non-API routes
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        # Skip if Redis is not connected
        if redis_manager.client is None:
            return await call_next(request)

        # Get client identifier
        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{client_ip}"

        try:
            # Increment counter
            current = await redis_manager.incr(key)

            # Set expiry on first request
            if current == 1:
                await redis_manager.expire(key, 60)

            # Check limit
            if current > settings.rate_limit_per_minute:
                ttl = await redis_manager.ttl(key)
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "Rate limit exceeded",
                        "detail": f"Maximum {settings.rate_limit_per_minute} requests per minute",
                        "retry_after_seconds": max(ttl, 1),
                    },
                    headers={"Retry-After": str(max(ttl, 1))},
                )

            response = await call_next(request)

            # Add rate limit headers
            remaining = max(settings.rate_limit_per_minute - current, 0)
            response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_per_minute)
            response.headers["X-RateLimit-Remaining"] = str(remaining)

            return response

        except Exception:
            # If Redis fails, allow the request through
            return await call_next(request)
