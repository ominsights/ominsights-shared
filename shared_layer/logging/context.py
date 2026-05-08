# shared_layer/logging/context.py
"""Thread-safe, async-safe context storage for request-scoped logging data.

Uses Python's contextvars — context is isolated per async task/coroutine,
so concurrent requests never bleed into each other.

Usage:
    LogContext.set(trace_id="abc-123", business_id="biz-1", session_id="sess-1")
    ctx = LogContext.get_dict()   # {"trace_id": "abc-123", ...}
    LogContext.clear()            # call in middleware finally block
"""

import contextvars
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

_log_context: contextvars.ContextVar[Dict[str, Any]] = contextvars.ContextVar(
    "log_context", default={}
)


@dataclass
class LogContextData:
    """Typed view of the current log context."""
    trace_id: Optional[str] = None
    business_id: Optional[str] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    request_id: Optional[str] = None
    component: Optional[str] = None
    execution_id: Optional[str] = None
    tool_slug: Optional[str] = None
    query_id: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)


# All first-class context fields in canonical order
_CONTEXT_FIELDS = (
    "trace_id", "business_id", "session_id", "user_id", "request_id",
    "component", "execution_id", "tool_slug", "query_id",
)


class LogContext:
    """Thread-safe, async-safe context for request-scoped logging data."""

    @classmethod
    def set(
        cls,
        trace_id: Optional[str] = None,
        business_id: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        request_id: Optional[str] = None,
        component: Optional[str] = None,
        execution_id: Optional[str] = None,
        tool_slug: Optional[str] = None,
        query_id: Optional[str] = None,
        **extra: Any,
    ) -> None:
        """Set context values. Only non-None values are updated."""
        current = cls._get_dict()
        local = locals()
        for name in _CONTEXT_FIELDS:
            val = local.get(name)
            if val is not None:
                current[name] = val
        if extra:
            current.setdefault("extra", {}).update(extra)
        _log_context.set(current)

    @classmethod
    def get(cls) -> LogContextData:
        """Get current context as a typed dataclass."""
        data = cls._get_dict()
        return LogContextData(
            **{f: data.get(f) for f in _CONTEXT_FIELDS},
            extra=data.get("extra", {}),
        )

    @classmethod
    def get_dict(cls) -> Dict[str, Any]:
        """Get context as a flat dict for log entry injection."""
        data = cls._get_dict()
        result = {f: data[f] for f in _CONTEXT_FIELDS if data.get(f)}
        if data.get("extra"):
            result.update(data["extra"])
        return result

    @classmethod
    def set_extra(cls, key: str, value: Any) -> None:
        """Add a single extra key-value pair to context."""
        current = cls._get_dict()
        current.setdefault("extra", {})[key] = value
        _log_context.set(current)

    @classmethod
    def clear(cls) -> None:
        """Clear all context data. Call in middleware finally block."""
        _log_context.set({})

    @classmethod
    def _get_dict(cls) -> Dict[str, Any]:
        return _log_context.get().copy()
