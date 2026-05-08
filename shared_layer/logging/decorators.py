# shared_layer/logging/decorators.py
"""Operation logging decorator for automatic entry/exit/timing/exception logging.

Usage:
    @log_operation(component="MCPClient")
    async def run_tools(self, context):
        ...

    # Produces:
    # {"message": "Starting run_tools", "component": "MCPClient", "operation": "run_tools"}
    # {"message": "Completed run_tools", "metrics": {"duration_ms": 150}, ...}
    # {"message": "Failed run_tools", "error_type": "TimeoutError", "exception": {...}}
"""

import asyncio
import functools
import time
from typing import Any, Callable, Optional, TypeVar

from shared_layer.logging.context import LogContext
from shared_layer.logging.structured_logger import StructuredLogger

F = TypeVar("F", bound=Callable[..., Any])


def log_operation(
    component: Optional[str] = None,
    log_args: bool = False,
    log_result: bool = False,
    level: str = "INFO",
    service: Optional[str] = None,
) -> Callable[[F], F]:
    """Decorator for automatic operation logging.

    Args:
        component: Component name injected into LogContext and log entries.
        log_args: Log function arguments (avoid for sensitive data).
        log_result: Log function return value (avoid for large data).
        level: Log level for entry/exit messages (default: INFO).
        service: Logger service name. Defaults to component name, then "platform".
    """

    def decorator(func: F) -> F:
        _service = service or component or "platform"
        logger = StructuredLogger.get_logger(_service)
        op_name = func.__name__

        def _build_extras() -> dict:
            extras: dict = {"operation": op_name}
            if component:
                extras["component"] = component
            return extras

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            if component:
                LogContext.set(component=component)
            extras = _build_extras()
            if log_args:
                extras["args"] = _safe_repr(args[1:] if args else args)
                extras["kwargs"] = _safe_repr(kwargs)

            _log_at_level(logger, level, f"Starting {op_name}", **extras)
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                duration_ms = (time.perf_counter() - start) * 1000
                done_extras = {**extras, "duration_ms": round(duration_ms, 2)}
                if log_result:
                    done_extras["result"] = _safe_repr(result)
                _log_at_level(logger, level, f"Completed {op_name}", **done_extras)
                return result
            except Exception as e:
                duration_ms = (time.perf_counter() - start) * 1000
                logger.error(
                    f"Failed {op_name}",
                    exc_info=e,
                    duration_ms=round(duration_ms, 2),
                    error_type=type(e).__name__,
                    **extras,
                )
                raise

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            if component:
                LogContext.set(component=component)
            extras = _build_extras()
            if log_args:
                extras["args"] = _safe_repr(args[1:] if args else args)
                extras["kwargs"] = _safe_repr(kwargs)

            _log_at_level(logger, level, f"Starting {op_name}", **extras)
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.perf_counter() - start) * 1000
                done_extras = {**extras, "duration_ms": round(duration_ms, 2)}
                if log_result:
                    done_extras["result"] = _safe_repr(result)
                _log_at_level(logger, level, f"Completed {op_name}", **done_extras)
                return result
            except Exception as e:
                duration_ms = (time.perf_counter() - start) * 1000
                logger.error(
                    f"Failed {op_name}",
                    exc_info=e,
                    duration_ms=round(duration_ms, 2),
                    error_type=type(e).__name__,
                    **extras,
                )
                raise

        if asyncio.iscoroutinefunction(func):
            return async_wrapper  # type: ignore
        return sync_wrapper  # type: ignore

    return decorator


def _log_at_level(logger: StructuredLogger, level: str, message: str, **kwargs: Any) -> None:
    level_map = {
        "DEBUG": logger.debug,
        "INFO": logger.info,
        "WARNING": logger.warning,
        "ERROR": logger.error,
    }
    log_func = level_map.get(level.upper(), logger.info)
    log_func(message, **kwargs)


def _safe_repr(obj: Any, max_length: int = 200) -> str:
    try:
        s = repr(obj)
        return s if len(s) <= max_length else s[:max_length] + "..."
    except Exception:
        return "<unrepresentable>"
