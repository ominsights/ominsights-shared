# shared_layer/logging/structured_logger.py
"""Centralized structured logger with automatic context injection.

Every log entry is a self-contained JSON object. Field order is intentional:
  1. timestamp, level, service, environment  — envelope
  2. trace_id                                — cross-service correlation
  3. business_id, session_id                 — tenant context
  4. component, execution_id, tool_slug      — operation context
  5. message, location                       — what happened and where
  6. metrics {}                              — all numeric/timing fields grouped
  7. custom fields                           — anything else
  8. exception {}                            — last, can be large

Metrics block groups all _ms, _count, _tokens, and known metric keys so
AI analysis can aggregate them without parsing free-form fields.

Token usage is NOT redacted — it's essential for cost analysis.

Usage:
    logger = StructuredLogger.get_logger("context-engine")
    logger.info("Tool selected", tool="document_search", confidence=0.95)
    logger.error("Persistence failed", exc_info=e, session_id="sess_xxx")
"""

import json
import logging
import os
import sys
import traceback
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from shared_layer.logging.context import LogContext
from shared_layer.logging.filters import SensitiveDataFilter

_ENVIRONMENT = os.environ.get("ENVIRONMENT", "local")

# Fields that belong in the metrics block for easy aggregation
_METRIC_SUFFIXES = ("_ms", "_count", "_tokens", "_bytes", "_score")
_METRIC_KEYS = frozenset({
    "duration_ms", "latency_ms", "token_usage", "input_tokens", "output_tokens",
    "total_tokens", "response_length", "query_length", "result_count",
    "history_message_count", "summary_length", "budget_utilization",
    "startup_duration_ms", "warm_ms", "similarity_score",
})


class StructuredLogger:
    """Centralized structured logger with automatic context injection.

    Singleton per service name. Requires an explicit service name —
    never falls back to "service_undefined".
    """

    _instances: Dict[str, "StructuredLogger"] = {}

    def __init__(self, service: str, level: Optional[str] = None, filter_sensitive: bool = True):
        if not service or service == "service_undefined":
            raise ValueError(
                "StructuredLogger requires an explicit service name. "
                "Use StructuredLogger.get_logger('my-service')."
            )
        self.service = service
        self.level = self._parse_level(level or os.environ.get("LOG_LEVEL", "INFO"))
        self.filter = SensitiveDataFilter() if filter_sensitive else None
        logging.basicConfig(level=self.level, format="%(message)s", stream=sys.stdout)

    @classmethod
    def get_logger(cls, service: str) -> "StructuredLogger":
        """Get or create a logger singleton for the given service name.

        Args:
            service: Canonical service name, e.g. "context-engine", "mcp-server".
                     Required — raises ValueError if empty.
        """
        if not service:
            raise ValueError("service name is required for StructuredLogger.get_logger()")
        if service not in cls._instances:
            cls._instances[service] = cls(service=service)
        return cls._instances[service]

    @classmethod
    def reset_instances(cls) -> None:
        """Reset all singletons. For testing only."""
        cls._instances.clear()

    def _parse_level(self, level: str) -> int:
        return {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "WARN": logging.WARNING,
            "ERROR": logging.ERROR,
        }.get(level.upper(), logging.INFO)

    def set_level(self, level: str) -> None:
        self.level = self._parse_level(level)

    def _should_log(self, level: int) -> bool:
        return level >= self.level

    def _get_location(self, stack_level: int = 4) -> str:
        try:
            frame = sys._getframe(stack_level)
            return f"{os.path.basename(frame.f_code.co_filename)}:{frame.f_code.co_name}:{frame.f_lineno}"
        except (ValueError, AttributeError):
            return "unknown"

    def _is_metric(self, key: str) -> bool:
        return key in _METRIC_KEYS or any(key.endswith(s) for s in _METRIC_SUFFIXES)

    def _build_log_entry(
        self,
        level: str,
        message: str,
        stack_level: int = 4,
        exc_info: Optional[Exception] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        legacy_extra = extra.pop("extra", None)
        if isinstance(legacy_extra, dict):
            extra = {**legacy_extra, **extra}
        elif legacy_extra is not None:
            extra["extra"] = legacy_extra

        ctx = LogContext.get_dict()
        explicit_trace_id = extra.get("trace_id")

        entry: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "service": self.service,
            "environment": _ENVIRONMENT,
            "trace_id": explicit_trace_id or ctx.get("trace_id", "unknown"),
        }

        # Tenant context
        for field in ("business_id", "session_id", "user_id", "request_id"):
            if ctx.get(field):
                entry[field] = ctx[field]

        # Operation context
        for field in ("component", "execution_id", "tool_slug", "query_id"):
            if ctx.get(field):
                entry[field] = ctx[field]

        entry["message"] = message
        entry["location"] = self._get_location(stack_level)

        # Preserve additional LogContext fields such as Lambda cold_start or
        # lambda_function without making every runtime-specific field first-class.
        for key, value in ctx.items():
            if key not in entry and key not in extra:
                extra[key] = value

        # Separate metrics into their own block for easy aggregation
        metrics: Dict[str, Any] = {}
        for key, value in extra.items():
            if key in entry or value is None:
                continue
            if self._is_metric(key):
                metrics[key] = value
            else:
                entry[key] = value

        if metrics:
            entry["metrics"] = metrics

        if exc_info:
            entry["exception"] = {
                "type": type(exc_info).__name__,
                "message": str(exc_info),
                "traceback": traceback.format_exc(),
            }

        if self.filter:
            entry = self.filter.filter_dict(entry)

        return entry

    def _log(
        self,
        level: int,
        level_name: str,
        message: str,
        exc_info: Optional[Exception] = None,
        **extra: Any,
    ) -> None:
        if not self._should_log(level):
            return
        entry = self._build_log_entry(level_name, message, stack_level=5, exc_info=exc_info, **extra)
        print(json.dumps(entry, default=str), flush=True)

    def debug(self, message: str, **extra: Any) -> None:
        self._log(logging.DEBUG, "DEBUG", message, **extra)

    def info(self, message: str, **extra: Any) -> None:
        self._log(logging.INFO, "INFO", message, **extra)

    def warning(self, message: str, **extra: Any) -> None:
        self._log(logging.WARNING, "WARNING", message, **extra)

    def error(self, message: str, exc_info: Optional[Exception] = None, **extra: Any) -> None:
        self._log(logging.ERROR, "ERROR", message, exc_info=exc_info, **extra)

    def exception(self, message: str, exc: Optional[Exception] = None, **extra: Any) -> None:
        self.error(message, exc_info=exc or sys.exc_info()[1], **extra)

    # ── Pipeline boundary markers ─────────────────────────────────────────────

    def stage_start(self, stage: str, **extra: Any) -> None:
        """Log the start of a named pipeline stage."""
        self.info(f"▶ {stage}", stage=stage, stage_event="start", **extra)

    def stage_end(self, stage: str, duration_ms: float, **extra: Any) -> None:
        """Log the end of a named pipeline stage with timing."""
        self.info(f"◀ {stage}", stage=stage, stage_event="end", duration_ms=round(duration_ms, 2), **extra)

    def boundary(self, label: str, **extra: Any) -> None:
        """Log a clear boundary between major system sections."""
        self.info(f"── {label} ──", boundary=label, **extra)

    # ── Lambda compatibility stub ─────────────────────────────────────────────
    def inject_lambda_context(self, correlation_id_path: Any) -> None:
        pass
