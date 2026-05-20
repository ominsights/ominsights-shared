"""Compatibility import path for shared AWS clients.

New code should import `AwsClientProvider` from `shared_layer.aws.clients`.
`AWSClientProvider` keeps Redis properties for older CE callers that still use
`core.aws_clients().redis_client`.
"""

from __future__ import annotations

from typing import Any

from shared_layer.aws.clients import AwsClientProvider
from shared_layer.cache.redis import RedisClientProvider


class AWSClientProvider(AwsClientProvider):
	"""Backward-compatible provider name used by existing services."""

	def __init__(self, config: Any | None = None, **kwargs: Any):
		super().__init__(config=config, **kwargs)
		self._redis_provider = RedisClientProvider(config=config)
	
	@property
	def redis_client(self):
		return self._redis_provider.redis_client
	
	@property
	def async_redis_client(self):
		return self._redis_provider.async_redis_client
	
	def close(self):
		super().close()
		self._redis_provider.close()


__all__ = ["AWSClientProvider", "AwsClientProvider"]
