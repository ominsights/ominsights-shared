# shared_layer/logging/middleware.py
"""FastAPI middleware for automatic request logging and context setup.

Handles:
- Trace ID extraction from X-Trace-ID header (cross-service propagation)
- LogContext setup at request start (trace_id, business_id, session_id)
- Request entry/completion logging with method, path, status, duration
- Context cleanup after request to prevent leakage between requests
- X-Trace-ID header on every response for client-side correlation

Usage:
    app.add_middleware(LoggingMiddleware, service="context-engine")
"""

import time
from typing import Callable, Optional
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from shared_layer.logging.context import LogContext
from shared_layer.logging.structured_logger import StructuredLogger

# Header name used for cross-service trace propagation
TRACE_ID_HEADER = "X-Trace-ID"

# Paths to skip logging (health checks, static assets)
_SKIP_PATHS = {"/health", "/healthz", "/docs", "/redoc", "/openapi.json", "/favicon.ico", "/metrics"}


class LoggingMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for automatic request logging and context setup.

    Features:
    - Extracts trace_id from X-Trace-ID header OR request.state.trace_id
    - Sets LogContext at request start so all downstream logs carry context
    - Logs request entry and completion with timing
    - Adds X-Trace-ID to every response for client-side correlation
    - Clears context after request to prevent leakage
    """

    def __init__(self, app: Callable, service: Optional[str] = None):
        super().__init__(app)
        if not service:
            raise ValueError("LoggingMiddleware requires a service name")
        self.logger = StructuredLogger.get_logger(service)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = str(request.url.path)

        # Skip noisy infrastructure paths
        if path in _SKIP_PATHS:
            return await call_next(request)

        start_time = time.perf_counter()

        # Trace ID: prefer incoming header (cross-service), fall back to request.state,
        # then generate one so normal browser-originated requests are traceable.
        trace_id = (
            request.headers.get(TRACE_ID_HEADER)
            or getattr(request.state, "trace_id", None)
            or f"trace_{uuid4().hex}"
        )
        request.state.trace_id = trace_id

        # Set initial context — business_id/session_id added by handler after body parse
        LogContext.set(trace_id=trace_id)

        query_params = dict(request.query_params) if request.query_params else None

        self.logger.info(
            "Request started",
            method=request.method,
            path=path,
            query_params=query_params,
        )

        try:
            response = await call_next(request)

            duration_ms = (time.perf_counter() - start_time) * 1000
            self.logger.info(
                "Request completed",
                method=request.method,
                path=path,
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
            )

            # Propagate trace_id to client for correlation
            if trace_id:
                response.headers[TRACE_ID_HEADER] = trace_id

            return response

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            self.logger.error(
                "Request failed",
                exc_info=e,
                method=request.method,
                path=path,
                duration_ms=round(duration_ms, 2),
            )
            raise

        finally:
            LogContext.clear()


def setup_request_context(
    trace_id: Optional[str] = None,
    business_id: Optional[str] = None,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    request_id: Optional[str] = None,
) -> None:
    """Set full request context after body is parsed.

    Call this at the start of your route handler once you have the
    business_id and session_id from the request body or JWT.
    All subsequent log entries in this request will carry these values.

    Args:
        trace_id: Request trace ID (from X-Trace-ID header)
        business_id: Business/tenant identifier
        session_id: Session identifier
        user_id: Authenticated user ID
        request_id: Application-level request ID (e.g., req_xxx)

    Usage:
        @router.post("/v1/context-engine")
        async def handler(request: Request, body: RequestModel):
            setup_request_context(
                trace_id=getattr(request.state, "trace_id", None),
                business_id=body.business_id,
                session_id=body.session_id,
                request_id=body.request_id,
            )
    """
    LogContext.set(
        trace_id=trace_id,
        business_id=business_id,
        session_id=session_id,
        user_id=user_id,
        request_id=request_id,
    )
