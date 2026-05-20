import asyncio
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from shared_layer.logging import (
    DevLoggingMiddleware,
    LogContext,
    LoggingMiddleware,
    StructuredLogger,
    TRACE_ID_HEADER,
    log_operation,
)
from shared_layer.logging.dev_middleware import _should_capture_request_body


@pytest.fixture(autouse=True)
def reset_logging_state():
    StructuredLogger.reset_instances()
    LogContext.clear()
    yield
    StructuredLogger.reset_instances()
    LogContext.clear()


def _json_lines(output: str) -> list[dict]:
    return [json.loads(line) for line in output.splitlines() if line.strip().startswith("{")]


def test_structured_logger_requires_explicit_service_and_redacts_sensitive_fields(capsys):
    with pytest.raises(ValueError):
        StructuredLogger.get_logger("")

    logger = StructuredLogger.get_logger("contract-test")
    assert logger is StructuredLogger.get_logger("contract-test")

    LogContext.set(trace_id="trace-1", business_id="biz-1")
    logger.info(
        "contract event",
        duration_ms=12.3,
        password="secret",
        token_usage={"input": 10},
    )

    entries = _json_lines(capsys.readouterr().out)
    assert len(entries) == 1
    entry = entries[0]
    assert entry["service"] == "contract-test"
    assert entry["trace_id"] == "trace-1"
    assert entry["business_id"] == "biz-1"
    assert entry["message"] == "contract event"
    assert entry["metrics"]["duration_ms"] == 12.3
    assert entry["metrics"]["token_usage"] == {"input": 10}
    assert entry["password"] == "[REDACTED]"


def test_structured_logger_honors_explicit_trace_id_without_context(capsys):
    logger = StructuredLogger.get_logger("contract-test")

    logger.info("traceable event", trace_id="trace-from-call")

    entries = _json_lines(capsys.readouterr().out)
    assert entries[0]["trace_id"] == "trace-from-call"


def test_structured_logger_flattens_legacy_extra_dict(capsys):
    logger = StructuredLogger.get_logger("contract-test")

    logger.warning("legacy extra", extra={"business_id": "biz-legacy", "trace_id": "trace-legacy"})

    entry = _json_lines(capsys.readouterr().out)[0]
    assert entry["trace_id"] == "trace-legacy"
    assert entry["business_id"] == "biz-legacy"
    assert "extra" not in entry


def test_log_context_set_extra_and_clear_are_flattened_for_log_entries():
    LogContext.set(trace_id="trace-2", session_id="sess-1")
    LogContext.set_extra("component_detail", "loader")

    assert LogContext.get().trace_id == "trace-2"
    assert LogContext.get_dict() == {
        "trace_id": "trace-2",
        "session_id": "sess-1",
        "component_detail": "loader",
    }

    LogContext.clear()
    assert LogContext.get_dict() == {}


def test_log_operation_wraps_sync_and_async_functions(capsys):
    @log_operation(component="Contracts", service="contract-logger")
    def add(left: int, right: int) -> int:
        return left + right

    @log_operation(component="Contracts", service="contract-logger")
    async def async_add(left: int, right: int) -> int:
        return left + right

    assert add(2, 3) == 5
    assert asyncio.run(async_add(3, 4)) == 7

    messages = [entry["message"] for entry in _json_lines(capsys.readouterr().out)]
    assert "Starting add" in messages
    assert "Completed add" in messages
    assert "Starting async_add" in messages
    assert "Completed async_add" in messages


def test_logging_middleware_sets_trace_header_and_clears_context():
    app = FastAPI()
    app.add_middleware(LoggingMiddleware, service="contract-api")

    @app.get("/ping")
    async def ping():
        assert LogContext.get_dict()["trace_id"] == "trace-from-client"
        return {"ok": True}

    response = TestClient(app).get("/ping", headers={TRACE_ID_HEADER: "trace-from-client"})

    assert response.status_code == 200
    assert response.headers[TRACE_ID_HEADER] == "trace-from-client"
    assert LogContext.get_dict() == {}


def test_logging_middleware_requires_service_name():
    async def app(scope, receive, send):
        return None

    with pytest.raises(ValueError):
        LoggingMiddleware(app, service=None)


def test_dev_logging_middleware_is_constructable_with_service_name():
    async def app(scope, receive, send):
        return None

    middleware = DevLoggingMiddleware(app, service_name="contract-dev")

    assert middleware.service == "contract-dev"


def test_dev_logging_middleware_skips_upload_and_large_bodies():
    assert _should_capture_request_body("application/json", "1024") is True
    assert _should_capture_request_body("multipart/form-data; boundary=x", "1024") is False
    assert _should_capture_request_body("application/octet-stream", "1024") is False
    assert _should_capture_request_body("image/png", "1024") is False
    assert _should_capture_request_body("application/json", "300000") is False
