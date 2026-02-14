"""
Usage Tracking Middleware — Automatically logs all API requests.
"""

import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.db.mongodb import mongodb


class UsageTrackerMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs every API request for analytics.
    Captures endpoint, method, latency, and status code.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip non-API routes (docs, health, etc.)
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        start_time = time.time()
        response = await call_next(request)
        latency_ms = int((time.time() - start_time) * 1000)

        # Log asynchronously (fire-and-forget)
        try:
            if mongodb.db is not None:
                from datetime import datetime, timezone

                await mongodb.db.api_logs.insert_one({
                    "path": request.url.path,
                    "method": request.method,
                    "status_code": response.status_code,
                    "latency_ms": latency_ms,
                    "user_agent": request.headers.get("user-agent", ""),
                    "created_at": datetime.now(timezone.utc),
                })
        except Exception:
            pass  # Don't let logging errors break the API

        return response
