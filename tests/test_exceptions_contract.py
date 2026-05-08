import asyncio
import json

import pytest
from fastapi import FastAPI, HTTPException

from shared_layer.exceptions import (
    CentralizedExceptionHandler,
    ErrorCode,
    ErrorCodeRegistry,
    OmInsightsException,
    api_handler,
    register_exception_handlers,
    reset_default_handler,
)


@pytest.fixture(autouse=True)
def reset_exception_registry():
    ErrorCodeRegistry.clear()
    reset_default_handler()
    yield
    ErrorCodeRegistry.clear()
    reset_default_handler()


def test_ominsights_exception_preserves_context_and_serializes():
    cause = RuntimeError("root cause")
    exc = OmInsightsException.from_context(
        "Could not process",
        stage="context_loading",
        component="Loader",
        cause=cause,
        business_id="biz-1",
    )

    assert str(exc) == "Could not process | Details: {'business_id': 'biz-1'}"
    assert exc.__cause__ is cause
    assert exc.to_dict()["details"] == {"business_id": "biz-1"}
    assert exc.to_dict()["stage"] == "context_loading"
    assert exc.to_dict()["component"] == "Loader"


def test_error_code_registry_uses_exception_inheritance():
    class ParentError(Exception):
        pass

    class ChildError(ParentError):
        pass

    ErrorCodeRegistry.register(ParentError, "OM-VAL-002", 422)

    assert ErrorCodeRegistry.get_code(ChildError("bad")) == "OM-VAL-002"
    assert ErrorCodeRegistry.get_http_status(ChildError("bad")) == 422
    assert ErrorCodeRegistry.get_code(RuntimeError("unknown")) == ErrorCode.UNKNOWN_ERROR.value
    assert ErrorCodeRegistry.get_http_status(RuntimeError("unknown")) == 500


def test_centralized_exception_handler_returns_stable_json_response():
    ErrorCodeRegistry.register(ValueError, "OM-VAL-001", 400)
    handler = CentralizedExceptionHandler(debug_mode=True)

    response = handler.handle(ValueError("invalid input"), trace_id="trace-1")
    body = json.loads(response.body)

    assert response.status_code == 400
    assert body["success"] is False
    assert body["error_code"] == "OM-VAL-001"
    assert body["message"] == "invalid input"
    assert body["trace_id"] == "trace-1"
    assert "stack_trace" in body


def test_centralized_exception_handler_filters_sensitive_messages():
    handler = CentralizedExceptionHandler(debug_mode=False)

    response = handler.handle(RuntimeError("password=secret"), trace_id="trace-2")
    body = json.loads(response.body)

    assert response.status_code == 500
    assert body["message"] == CentralizedExceptionHandler.FILTERED_MESSAGE
    assert "stack_trace" not in body


def test_api_handler_wraps_async_exceptions_with_custom_handler():
    ErrorCodeRegistry.register(ValueError, "OM-VAL-001", 400)
    handler = CentralizedExceptionHandler(debug_mode=False)

    @api_handler(handler=handler)
    async def route():
        raise ValueError("bad request")

    response = asyncio.run(route())
    body = json.loads(response.body)

    assert response.status_code == 400
    assert body["error_code"] == "OM-VAL-001"
    assert body["message"] == "bad request"


def test_api_handler_preserves_fastapi_http_exception():
    @api_handler()
    async def route():
        raise HTTPException(status_code=409, detail="conflict")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(route())

    assert exc_info.value.status_code == 409


def test_register_exception_handlers_adds_generic_fastapi_handler():
    app = FastAPI()

    handler = register_exception_handlers(app)

    assert isinstance(handler, CentralizedExceptionHandler)
    assert Exception in app.exception_handlers
