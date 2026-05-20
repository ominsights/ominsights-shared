"""Redis/Valkey client provider.

Redis is intentionally separate from AWS client wiring so Lambda workers that
only need boto3 clients do not pull cache concerns into their composition root.
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse

from shared_layer.logging import StructuredLogger


class RedisClientProvider:
	"""Lazy synchronous and asynchronous Redis clients."""

	def __init__(self, config: Any | None = None):
		self.config = config or {}
		self.logger = StructuredLogger.get_logger("redis-clients")
		self._redis_client = None
		self._async_redis_client = None

	@property
	def redis_client(self):
		if self._redis_client is None:
			redis = _redis_module()
			settings = _redis_settings(self.config)
			self.logger.info("Creating Redis client", host=settings["host"], port=settings["port"], tls=settings["ssl"])
			self._redis_client = redis.Redis(**settings)
		return self._redis_client

	@property
	def async_redis_client(self):
		if self._async_redis_client is None:
			AsyncRedis = _async_redis_class()
			settings = _redis_settings(self.config)
			self.logger.info("Creating async Redis client", host=settings["host"], port=settings["port"], tls=settings["ssl"])
			self._async_redis_client = AsyncRedis(**settings)
		return self._async_redis_client

	def close(self) -> None:
		self._redis_client = None
		self._async_redis_client = None


def _redis_module():
	import redis

	return redis


def _async_redis_class():
	from redis.asyncio import Redis as AsyncRedis

	return AsyncRedis


def _redis_settings(config: Any) -> dict[str, Any]:
	redis_config = _config_section(config, "redis")
	elasticache_config = _config_section(config, "elasticache")
	redis_url = os.getenv("REDIS_URL")

	if redis_url:
		parsed = urlparse(redis_url)
		host = parsed.hostname or "localhost"
		port = parsed.port or 6379
		use_tls = parsed.scheme in {"rediss", "valkeys"}
	elif elasticache_config.get("endpoint"):
		host = elasticache_config.get("endpoint")
		port = elasticache_config.get("port", 6379)
		use_tls = elasticache_config.get("use_tls", True)
	else:
		host = redis_config.get("host", "localhost")
		port = redis_config.get("port", 6379)
		use_tls = redis_config.get("use_tls", False)

	return {
		"host": host,
		"port": port,
		"ssl": use_tls,
		"decode_responses": redis_config.get("decode_responses", True),
		"socket_connect_timeout": redis_config.get("socket_connect_timeout", 5),
		"socket_timeout": redis_config.get("socket_timeout", 5),
		"max_connections": redis_config.get("max_connections", 50),
	}


def _config_section(config: Any, key: str) -> dict[str, Any]:
	if config is None:
		return {}
	if isinstance(config, dict):
		value = config.get(key, {})
	else:
		try:
			value = config.get(key, {})
		except Exception:
			value = {}
	if callable(value):
		try:
			value = value()
		except Exception:
			value = {}
	return value if isinstance(value, dict) else {}
