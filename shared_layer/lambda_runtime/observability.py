"""Lambda-aware observability wrapper built on OmInsights structured logging.

The wrapper is intentionally small: no Powertools dependency and no event-body
logging. It adds cold-start, request-id, and function metadata to LogContext so
existing StructuredLogger output remains the single platform log format.
"""

from __future__ import annotations

import functools
import time
from collections.abc import Callable
from typing import Any, TypeVar

from shared_layer.logging import LogContext, StructuredLogger

F = TypeVar("F", bound=Callable[..., Any])
_COLD_START = True


def lambda_observer(component: str, *, service: str | None = None) -> Callable[[F], F]:
	"""Decorate a synchronous AWS Lambda handler with safe structured metadata."""

	def decorator(func: F) -> F:
		logger = StructuredLogger.get_logger(service or component)

		@functools.wraps(func)
		def wrapper(event: dict[str, Any], context: Any) -> Any:
			global _COLD_START
			cold_start = _COLD_START
			_COLD_START = False
			request_id = getattr(context, "aws_request_id", None)
			function_name = getattr(context, "function_name", None)
			record_count = len(event.get("Records", [])) if isinstance(event, dict) else 0

			LogContext.set(
				request_id=request_id,
				component=component,
				lambda_function=function_name,
				cold_start=cold_start,
			)
			start = time.perf_counter()
			logger.info("Lambda invocation started", record_count=record_count)
			try:
				result = func(event, context)
				duration_ms = (time.perf_counter() - start) * 1000
				logger.info("Lambda invocation completed", duration_ms=round(duration_ms, 2))
				return result
			except Exception as exc:
				duration_ms = (time.perf_counter() - start) * 1000
				logger.error(
					"Lambda invocation failed",
					exc_info=exc,
					duration_ms=round(duration_ms, 2),
					error_type=type(exc).__name__,
				)
				raise
			finally:
				LogContext.clear()

		return wrapper  # type: ignore[return-value]

	return decorator
