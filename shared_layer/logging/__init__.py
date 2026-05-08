# shared_layer/logging/__init__.py
"""Centralized logging framework for OmInsights platform.

This package provides a unified logging infrastructure with:
- Structured JSON logging for log aggregation
- Automatic trace_id, business_id, session_id context propagation
- Sensitive data filtering
- Operation logging decorator
- FastAPI middleware integration

Usage:
    from shared_layer.logging import (
        StructuredLogger,
        LogContext,
        log_operation,
        LoggingMiddleware,
        setup_request_context,
    )
    
    # Get logger
    logger = StructuredLogger.get_logger("my-service")
    logger.info("Hello", extra_field="value")
    
    # Use decorator
    @log_operation(component="MyComponent")
    async def my_function():
        ...
    
    # Setup FastAPI
    app.add_middleware(LoggingMiddleware, service="my-service")
"""

from shared_layer.logging.context import LogContext, LogContextData
from shared_layer.logging.decorators import log_operation
from shared_layer.logging.filters import SensitiveDataFilter
from shared_layer.logging.middleware import LoggingMiddleware, TRACE_ID_HEADER, setup_request_context
from shared_layer.logging.dev_middleware import DevLoggingMiddleware
from shared_layer.logging.structured_logger import StructuredLogger

# Backward compatibility - Logger alias
Logger=StructuredLogger

__all__=[# Core
	"StructuredLogger", "Logger",  # Backward compat alias
	# Context
	"LogContext", "LogContextData", "TRACE_ID_HEADER", # Decorators
	"log_operation", # Middleware
	"LoggingMiddleware", "DevLoggingMiddleware", "setup_request_context", # Filters
	"SensitiveDataFilter", ]
