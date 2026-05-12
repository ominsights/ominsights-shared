# shared_layer/logging/dev_middleware.py
"""
Development-only middleware that logs full request/response bodies.

Designed for local development so an AI agent (or human) can read one log file
and understand the entire request flow across all services.

Usage:
    from shared_layer.logging.dev_middleware import DevLoggingMiddleware

    app.add_middleware(DevLoggingMiddleware, service_name="business-service")

Output goes to stdout (captured by start_all.sh into logs/).
"""

import json
import re
import time
import traceback
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, StreamingResponse


MAX_BODY_LOG = 2000  # Truncate bodies beyond this to keep logs readable
MAX_CAPTURE_BODY_BYTES = 200_000
REDACTED = "[REDACTED]"
SENSITIVE_KEYS = {
    "access_token",
    "authorization",
    "client_secret",
    "cookie",
    "current_password",
    "id_token",
    "new_password",
    "password",
    "refresh_token",
    "refresh_token_hash",
    "secret",
    "set-cookie",
    "set_cookie",
    "token",
}
PII_KEYS = {"email", "phone", "phone_number"}
BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
FORM_SECRET_RE = re.compile(
    r"((?:password|access_token|refresh_token|id_token|token|authorization|api_key|apikey|secret)=)[^&\s]+",
    re.IGNORECASE,
)
FORM_PII_RE = re.compile(r"((?:email|phone|phone_number)=)[^&\s]+", re.IGNORECASE)
SECRET_VALUE_PATTERNS = [
    re.compile(r"mongodb(?:\+srv)?://[^@\s]+@", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9\-_]{20,}", re.IGNORECASE),
    re.compile(r"llx-[A-Za-z0-9\-_]{20,}", re.IGNORECASE),
    re.compile(r"eci_(?:live|test)_[A-Za-z0-9\-_]+", re.IGNORECASE),
    re.compile(r"rzp_(?:live|test)_[A-Za-z0-9\-_]+", re.IGNORECASE),
]


def _truncate(text: str, limit: int = MAX_BODY_LOG) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"... [truncated, {len(text)} chars total]"


def _sensitive_key(key: Any) -> bool:
    normalized = str(key).strip().lower().replace("-", "_")
    return normalized in SENSITIVE_KEYS or normalized.endswith("_token") or normalized.endswith("_secret")


def _pii_key(key: Any) -> bool:
    normalized = str(key).strip().lower().replace("-", "_")
    return (
        normalized in PII_KEYS
        or normalized.endswith("_email")
        or normalized.endswith("_phone")
        or normalized.endswith("_phone_number")
    )


def _sanitize(value: Any, key: Any = None) -> Any:
    if _sensitive_key(key):
        return REDACTED
    if _pii_key(key):
        return REDACTED
    if isinstance(value, dict):
        return {item_key: _sanitize(item_value, item_key) for item_key, item_value in value.items()}
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    return value


def _redact_text(raw: str) -> str:
    redacted = BEARER_RE.sub(f"Bearer {REDACTED}", raw)
    redacted = EMAIL_RE.sub(REDACTED, redacted)
    redacted = FORM_SECRET_RE.sub(lambda match: f"{match.group(1)}{REDACTED}", redacted)
    redacted = FORM_PII_RE.sub(lambda match: f"{match.group(1)}{REDACTED}", redacted)
    for pattern in SECRET_VALUE_PATTERNS:
        redacted = pattern.sub(REDACTED, redacted)
    return redacted


def _safe_body(raw: str) -> str:
    """Try to pretty-print sanitized JSON, fall back to redacted raw string."""
    try:
        return json.dumps(_sanitize(json.loads(raw)), indent=2, default=str)
    except Exception:
        return _redact_text(raw)


def _should_capture_request_body(content_type: str, content_length: str | None) -> bool:
    """Return whether local dev logging should consume and print the request body.

    Multipart and binary uploads must not be consumed here: FastAPI still needs
    the stream for UploadFile parsing, and logging file bytes is both slow and
    unsafe for legal documents. Large text/json bodies are also skipped to keep
    local debugging from turning into an accidental load test.
    """
    normalized = (content_type or "").lower()
    if normalized.startswith("multipart/") or "multipart/form-data" in normalized:
        return False
    if normalized.startswith("application/octet-stream") or normalized.startswith("image/"):
        return False
    try:
        if content_length and int(content_length) > MAX_CAPTURE_BODY_BYTES:
            return False
    except ValueError:
        return False
    return True


class DevLoggingMiddleware(BaseHTTPMiddleware):
    """Logs full request + response for local dev debugging.

    Captures:
      - Method, path, query params, headers (select)
      - Request body (JSON or form)
      - Response status, body (JSON), timing
      - Exceptions with traceback
    """

    def __init__(self, app, service_name: str = "unknown"):
        super().__init__(app)
        self.service = service_name

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        path = request.url.path

        # Skip noisy health/docs endpoints
        if path in ("/health", "/docs", "/redoc", "/openapi.json", "/favicon.ico"):
            return await call_next(request)

        # ── Read request body ───────────────────────────────────────────
        req_body = ""
        content_type = request.headers.get("content-type", "")
        if _should_capture_request_body(content_type, request.headers.get("content-length")):
            try:
                body_bytes = await request.body()
                if body_bytes:
                    req_body = body_bytes.decode("utf-8", errors="replace")
            except Exception:
                req_body = "<could not read body>"
        else:
            req_body = "<body omitted: upload/binary/large payload>"

        # ── Log request ─────────────────────────────────────────────────
        sep = "─" * 70
        print(f"\n┌{sep}", flush=True)
        print(f"│ [{self.service}] ▶ {request.method} {path}", flush=True)
        if request.query_params:
            print(f"│ Query: {_sanitize(dict(request.query_params))}", flush=True)

        # Log select headers
        auth = request.headers.get("authorization", "")
        if auth:
            print(f"│ Auth: {REDACTED}", flush=True)

        if req_body:
            print(f"│ Body ({content_type}):", flush=True)
            for line in _truncate(_safe_body(req_body)).split("\n"):
                print(f"│   {line}", flush=True)

        # ── Call the actual endpoint ────────────────────────────────────
        try:
            response = await call_next(request)
        except Exception as exc:
            duration = (time.perf_counter() - start) * 1000
            print(f"│ ✗ EXCEPTION after {duration:.0f}ms", flush=True)
            print(f"│ {type(exc).__name__}: {exc}", flush=True)
            for line in traceback.format_exc().split("\n"):
                print(f"│   {line}", flush=True)
            print(f"└{sep}\n", flush=True)
            raise

        # ── Read response body ──────────────────────────────────────────
        duration = (time.perf_counter() - start) * 1000
        resp_body = ""
        try:
            resp_body_bytes = b""
            async for chunk in response.body_iterator:
                if isinstance(chunk, str):
                    resp_body_bytes += chunk.encode("utf-8")
                else:
                    resp_body_bytes += chunk
            resp_body = resp_body_bytes.decode("utf-8", errors="replace")

            # Rebuild the response since we consumed the iterator
            response = Response(
                content=resp_body_bytes,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        except Exception:
            resp_body = "<could not read response>"

        # ── Log response ────────────────────────────────────────────────
        status = response.status_code
        icon = "✓" if status < 400 else "✗"
        print(f"│ {icon} {status} ({duration:.0f}ms)", flush=True)
        if resp_body:
            print(f"│ Response:", flush=True)
            for line in _truncate(_safe_body(resp_body)).split("\n"):
                print(f"│   {line}", flush=True)
        print(f"└{sep}\n", flush=True)

        return response
